import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db')
ERP_DB_PATH = os.path.join(DB_DIR, 'mock_erp.db')
MES_DB_PATH = os.path.join(DB_DIR, 'mock_mes.db')

def init_databases():
    # Ensure database directory exists
    os.makedirs(DB_DIR, exist_ok=True)
    
    print("Initializing Mock ERP Database...")
    # Initialize ERP Database
    erp_conn = sqlite3.connect(ERP_DB_PATH)
    erp_cursor = erp_conn.cursor()
    
    # Create work_orders table in ERP
    erp_cursor.execute('''
    CREATE TABLE IF NOT EXISTS work_orders (
        order_id TEXT PRIMARY KEY,
        material_code TEXT,
        quantity INTEGER,
        status TEXT DEFAULT 'DRAFT',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        description TEXT
    )
    ''')
    
    # Create integration_logs table in ERP
    erp_cursor.execute('''
    CREATE TABLE IF NOT EXISTS integration_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id TEXT,
        status TEXT,
        error_message TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Insert initial mock orders into ERP (clear first to make it reproducible)
    erp_cursor.execute("DELETE FROM work_orders")
    erp_cursor.execute("DELETE FROM integration_logs")
    
    initial_erp_orders = [
        ('WO-10001', 'MAT-ALPHA', 100, 'RELEASED', 'Standard assembly order'),
        ('WO-10002', 'MAT-BETA', 250, 'RELEASED', 'Packaging order'),
        ('WO-10003', '', 50, 'RELEASED', 'Stuck order: Empty material code'),
        ('WO-10004', 'MAT-GAMMA', -10, 'RELEASED', 'Stuck order: Negative quantity'),
        ('WO-10005', 'MAT-DELTA', 500, 'DRAFT', 'Draft order (not ready for MES)'),
        ('WO-10006', 'MAT-EPSILON', 120, 'RELEASED', 'Standard subassembly')
    ]
    
    erp_cursor.executemany(
        "INSERT INTO work_orders (order_id, material_code, quantity, status, description) VALUES (?, ?, ?, ?, ?)",
        initial_erp_orders
    )
    
    erp_conn.commit()
    erp_conn.close()
    print("Mock ERP Database initialized successfully.")

    print("Initializing Mock MES Database...")
    # Initialize MES Database
    mes_conn = sqlite3.connect(MES_DB_PATH)
    mes_cursor = mes_conn.cursor()
    
    # Create work_orders table in MES
    mes_cursor.execute('''
    CREATE TABLE IF NOT EXISTS work_orders (
        order_id TEXT PRIMARY KEY,
        material_code TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        status TEXT DEFAULT 'RECEIVED',
        received_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Clear existing orders to be reproducible
    mes_cursor.execute("DELETE FROM work_orders")
    
    mes_conn.commit()
    mes_conn.close()
    print("Mock MES Database initialized successfully.")

if __name__ == '__main__':
    init_databases()
