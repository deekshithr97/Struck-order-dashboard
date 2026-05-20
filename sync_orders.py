import sqlite3
import os
import sys
import time
import argparse

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db')
ERP_DB_PATH = os.path.join(DB_DIR, 'mock_erp.db')
MES_DB_PATH = os.path.join(DB_DIR, 'mock_mes.db')

def sync_work_orders():
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Starting Synchronization Cycle...")
    
    if not os.path.exists(ERP_DB_PATH) or not os.path.exists(MES_DB_PATH):
        print("Error: Database files do not exist. Please run init_db.py first.")
        return False
        
    try:
        # Connect to ERP Database
        erp_conn = sqlite3.connect(ERP_DB_PATH)
        erp_cursor = erp_conn.cursor()
        
        # Attach MES Database
        erp_cursor.execute("ATTACH DATABASE ? AS mock_mes_db", (MES_DB_PATH,))
        
        # Query ERP orders that are 'RELEASED' but do not exist in MES
        query = """
            SELECT erp.order_id, erp.material_code, erp.quantity, erp.status, erp.description
            FROM work_orders erp
            LEFT JOIN mock_mes_db.work_orders mes ON erp.order_id = mes.order_id
            WHERE erp.status = 'RELEASED' AND mes.order_id IS NULL
        """
        erp_cursor.execute(query)
        pending_orders = erp_cursor.fetchall()
        
        if not pending_orders:
            print("No new released orders to synchronize.")
            erp_conn.close()
            return True
            
        print(f"Found {len(pending_orders)} pending orders to process.")
        
        success_count = 0
        failure_count = 0
        
        # We process each order one-by-one to isolate transaction boundaries and log failures individually
        for order in pending_orders:
            order_id, material_code, quantity, status, description = order
            print(f"Processing order {order_id}...")
            
            try:
                # 1. Validation checks
                if not material_code or material_code.strip() == "":
                    raise ValueError(f"Missing Material Code: Work Order '{order_id}' cannot be routed to MES without an assigned Material Code.")
                    
                if quantity is None or quantity <= 0:
                    raise ValueError(f"Invalid Quantity: Production quantity for '{order_id}' must be greater than 0. Found: {quantity}")
                
                # 2. Insert into MES database
                # Since sqlite attached the database, we can insert directly in a single transaction context!
                erp_cursor.execute(
                    "INSERT INTO mock_mes_db.work_orders (order_id, material_code, quantity, status) VALUES (?, ?, ?, ?)",
                    (order_id, material_code, quantity, 'RECEIVED')
                )
                
                # 3. Log success in ERP
                erp_cursor.execute(
                    "INSERT INTO integration_logs (order_id, status, error_message) VALUES (?, ?, ?)",
                    (order_id, 'SUCCESS', None)
                )
                
                print(f"  --> Order {order_id} synced successfully to MES.")
                success_count += 1
                
            except Exception as e:
                error_msg = str(e)
                print(f"  --> Order {order_id} failed synchronization: {error_msg}")
                
                # Log failure in ERP (rollback the insertion if it failed halfway, but log the event)
                # Note: We must make sure we insert the log. Since the INSERT to MES would have failed, 
                # we just insert the log into ERP.
                erp_cursor.execute(
                    "INSERT INTO integration_logs (order_id, status, error_message) VALUES (?, ?, ?)",
                    (order_id, 'FAILED', error_msg)
                )
                failure_count += 1
        
        # Commit all successful inserts and all logged statuses
        erp_conn.commit()
        erp_conn.close()
        
        print(f"Synchronization Cycle Complete. Successes: {success_count}, Failures: {failure_count}")
        return True
        
    except Exception as e:
        print(f"Integration System Error: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="ERP to MES Order Synchronization Agent")
    parser.add_argument('--daemon', action='store_true', help="Run continuously in background (every 60s)")
    args = parser.parse_args()
    
    if args.daemon:
        print("Starting sync agent in daemon mode (runs every 60 seconds)...")
        try:
            while True:
                sync_work_orders()
                time.sleep(60)
        except KeyboardInterrupt:
            print("\nSync agent stopped by user.")
    else:
        sync_work_orders()

if __name__ == '__main__':
    main()
