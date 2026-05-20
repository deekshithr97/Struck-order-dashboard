import sqlite3
import os
import threading
import time
from flask import Flask, jsonify, request, render_template
from sync_orders import sync_work_orders, ERP_DB_PATH, MES_DB_PATH

app = Flask(__name__)

# Ensure absolute paths
DB_DIR = os.path.dirname(ERP_DB_PATH)

def get_db_connection(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

# Background sync thread (runs every 60s)
def start_background_sync():
    def run_loop():
        print("[System] Background synchronization thread started.")
        # Delay initial run slightly to allow server startup
        time.sleep(5)
        while True:
            try:
                sync_work_orders()
            except Exception as e:
                print(f"[System] Error in background sync thread: {e}")
            time.sleep(60)
                
    thread = threading.Thread(target=run_loop, daemon=True)
    thread.start()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/dashboard_data', methods=['GET'])
def get_dashboard_data():
    if not os.path.exists(ERP_DB_PATH) or not os.path.exists(MES_DB_PATH):
        return jsonify({"error": "Databases not initialized. Run init_db.py first."}), 500
        
    try:
        # Connect to ERP Database and attach MES Database to query both at once
        conn = get_db_connection(ERP_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("ATTACH DATABASE ? AS mock_mes_db", (MES_DB_PATH,))
        
        # SQL query to get status of all ERP orders, checking if they exist in MES or have failed logs
        query = """
            SELECT 
                erp.order_id,
                erp.material_code,
                erp.quantity,
                erp.status as erp_status,
                erp.created_at as erp_created_at,
                erp.description,
                CASE 
                    WHEN mes.order_id IS NOT NULL THEN 'SYNCED'
                    WHEN log.status = 'FAILED' THEN 'FAILED'
                    WHEN erp.status = 'RELEASED' THEN 'PENDING'
                    ELSE 'DRAFT'
                END as integration_status,
                log.error_message as last_error,
                log.timestamp as last_attempt
            FROM work_orders erp
            LEFT JOIN mock_mes_db.work_orders mes ON erp.order_id = mes.order_id
            LEFT JOIN (
                SELECT l.order_id, l.status, l.error_message, l.timestamp
                FROM integration_logs l
                INNER JOIN (
                    SELECT order_id, MAX(id) as max_id
                    FROM integration_logs
                    GROUP BY order_id
                ) latest ON l.id = latest.max_id
            ) log ON erp.order_id = log.order_id
            ORDER BY erp.order_id DESC
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        # Format results
        erp_orders = []
        synced_count = 0
        failed_count = 0
        pending_count = 0
        draft_count = 0
        
        for row in rows:
            order = dict(row)
            erp_orders.append(order)
            
            # Count statuses
            status = order['integration_status']
            if status == 'SYNCED':
                synced_count += 1
            elif status == 'FAILED':
                failed_count += 1
            elif status == 'PENDING':
                pending_count += 1
            elif status == 'DRAFT':
                draft_count += 1
                
        total_erp = len(erp_orders)
        
        # Calculate success rate based on processed/attempted orders (synced / (synced + failed))
        total_processed = synced_count + failed_count
        success_rate = round((synced_count / total_processed * 100), 1) if total_processed > 0 else 0.0
        
        # Query MES Database separately to get details of RECEIVED orders
        mes_conn = get_db_connection(MES_DB_PATH)
        mes_cursor = mes_conn.cursor()
        mes_cursor.execute("SELECT order_id, material_code, quantity, status, received_at FROM work_orders ORDER BY received_at DESC")
        mes_rows = mes_cursor.fetchall()
        mes_orders = [dict(r) for r in mes_rows]
        mes_conn.close()
        
        # Close ERP Connection
        conn.close()
        
        return jsonify({
            "stats": {
                "total_erp": total_erp,
                "total_mes": len(mes_orders),
                "synced_count": synced_count,
                "failed_count": failed_count,
                "pending_count": pending_count,
                "draft_count": draft_count,
                "success_rate": success_rate
            },
            "erp_orders": erp_orders,
            "mes_orders": mes_orders
        })
        
    except Exception as e:
        return jsonify({"error": f"Database query failed: {str(e)}"}), 500

@app.route('/api/create_order', methods=['POST'])
def create_order():
    data = request.json or {}
    
    order_id = data.get('order_id', '').strip()
    material_code = data.get('material_code', '').strip()
    quantity = data.get('quantity')
    status = data.get('status', 'RELEASED').strip()
    description = data.get('description', '').strip()
    
    if not order_id:
        # Auto generate order ID if empty
        try:
            conn = get_db_connection(ERP_DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(CAST(SUBSTR(order_id, 4) AS INTEGER)) FROM work_orders WHERE order_id LIKE 'WO-%'")
            max_num = cursor.fetchone()[0]
            conn.close()
            next_num = (max_num or 10000) + 1
            order_id = f"WO-{next_num}"
        except Exception as e:
            order_id = f"WO-{int(time.time())}"
            
    # Parse quantity to integer
    try:
        quantity = int(quantity) if quantity is not None and str(quantity).strip() != '' else None
    except ValueError:
        return jsonify({"error": "Quantity must be a valid integer."}), 400
        
    try:
        conn = get_db_connection(ERP_DB_PATH)
        cursor = conn.cursor()
        
        # Check if Order ID already exists
        cursor.execute("SELECT order_id FROM work_orders WHERE order_id = ?", (order_id,))
        if cursor.fetchone():
            conn.close()
            return jsonify({"error": f"Work Order '{order_id}' already exists in ERP."}), 400
            
        cursor.execute(
            "INSERT INTO work_orders (order_id, material_code, quantity, status, description) VALUES (?, ?, ?, ?, ?)",
            (order_id, material_code, quantity, status, description)
        )
        conn.commit()
        conn.close()
        
        return jsonify({
            "message": f"Order {order_id} created successfully in ERP.",
            "order_id": order_id
        }), 201
        
    except Exception as e:
        return jsonify({"error": f"Failed to create order: {str(e)}"}), 500

@app.route('/api/edit_order', methods=['POST'])
def edit_order():
    data = request.json or {}
    order_id = data.get('order_id', '').strip()
    material_code = data.get('material_code', '').strip()
    quantity = data.get('quantity')
    description = data.get('description', '').strip()
    
    if not order_id:
        return jsonify({"error": "Order ID is required."}), 400
        
    try:
        quantity = int(quantity) if quantity is not None and str(quantity).strip() != '' else None
    except ValueError:
        return jsonify({"error": "Quantity must be a valid integer."}), 400
        
    try:
        conn = get_db_connection(ERP_DB_PATH)
        cursor = conn.cursor()
        
        # Ensure order exists in ERP
        cursor.execute("SELECT order_id FROM work_orders WHERE order_id = ?", (order_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({"error": f"Work Order '{order_id}' not found in ERP."}), 404
            
        # Update ERP order: reset status to RELEASED so sync can process it
        cursor.execute(
            "UPDATE work_orders SET material_code = ?, quantity = ?, status = 'RELEASED', description = ? WHERE order_id = ?",
            (material_code, quantity, description, order_id)
        )
        conn.commit()
        conn.close()
        
        return jsonify({"message": f"Order {order_id} updated and set to RELEASED for re-sync."}), 200
        
    except Exception as e:
        return jsonify({"error": f"Failed to update order: {str(e)}"}), 500

@app.route('/api/trigger_sync', methods=['POST'])
def trigger_sync():
    try:
        success = sync_work_orders()
        if success:
            return jsonify({"message": "Integration synchronization executed successfully."}), 200
        else:
            return jsonify({"error": "Synchronization completed with integration-level system errors."}), 500
    except Exception as e:
        return jsonify({"error": f"Sync execution failed: {str(e)}"}), 500

@app.route('/api/logs', methods=['GET'])
def get_logs():
    try:
        conn = get_db_connection(ERP_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, order_id, status, error_message, timestamp FROM integration_logs ORDER BY id DESC LIMIT 50")
        rows = cursor.fetchall()
        logs = [dict(r) for r in rows]
        conn.close()
        return jsonify(logs)
    except Exception as e:
        return jsonify({"error": f"Failed to fetch logs: {str(e)}"}), 500

if __name__ == '__main__':
    start_background_sync()
    app.run(debug=True, host='127.0.0.1', port=5001)
