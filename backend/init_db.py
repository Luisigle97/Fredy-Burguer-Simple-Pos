import sqlite3
import os
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "licorera.db")

def hash_password(password: str) -> str:
    return hashlib.sha256(f"licorera_salt_2026_{password.strip()}".encode("utf-8")).hexdigest()

def init_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # 1. Products table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        presentation TEXT NOT NULL,
        stock_initial INTEGER DEFAULT 0,
        stock_current INTEGER DEFAULT 0,
        stock_min INTEGER DEFAULT 6,
        cost_price REAL NOT NULL,
        sale_price REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Sales table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_no TEXT NOT NULL,
        sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        payment_method TEXT NOT NULL,
        total_sale REAL NOT NULL,
        total_cost REAL NOT NULL,
        total_profit REAL NOT NULL,
        notes TEXT,
        status TEXT DEFAULT 'Completada',
        refund_date TIMESTAMP,
        refund_reason TEXT
    );
    """)

    # Check and add columns if table already existed without them
    cursor.execute("PRAGMA table_info(products);")
    p_columns = [col[1] for col in cursor.fetchall()]
    if "image_url" not in p_columns:
        cursor.execute("ALTER TABLE products ADD COLUMN image_url TEXT;")

    cursor.execute("PRAGMA table_info(sales);")
    columns = [col[1] for col in cursor.fetchall()]
    if "status" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN status TEXT DEFAULT 'Completada';")
    if "refund_date" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN refund_date TIMESTAMP;")
    if "refund_reason" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN refund_reason TEXT;")
    if "customer_email" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN customer_email TEXT;")
    if "customer_phone" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN customer_phone TEXT;")
    if "subtotal" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN subtotal REAL DEFAULT 0;")
    if "tax_iva" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN tax_iva REAL DEFAULT 0;")
    if "tax_iva_pct" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN tax_iva_pct REAL DEFAULT 0;")
    if "tax_impoconsumo" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN tax_impoconsumo REAL DEFAULT 0;")
    if "tax_impoconsumo_pct" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN tax_impoconsumo_pct REAL DEFAULT 0;")
    if "seller_name" not in columns:
        cursor.execute("ALTER TABLE sales ADD COLUMN seller_name TEXT DEFAULT 'Super Admin';")
    
    # 3. Sale items table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sale_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_cost REAL NOT NULL,
        unit_price REAL NOT NULL,
        subtotal_sale REAL NOT NULL,
        subtotal_cost REAL NOT NULL,
        subtotal_profit REAL NOT NULL,
        FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)
    
    # 4. Purchases table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_no TEXT,
        purchase_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        supplier TEXT NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_cost REAL NOT NULL,
        total_cost REAL NOT NULL,
        payment_method TEXT,
        payment_status TEXT DEFAULT 'Pagado',
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)
    
    # 5. Expenses table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        expense_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        category TEXT NOT NULL,
        concept TEXT NOT NULL,
        amount REAL NOT NULL,
        payment_method TEXT NOT NULL,
        recipient TEXT
    );
    """)

    # 6. Users table (Super Admin & Vendedor)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'vendedor',
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 7. Sessions table for persistent login tokens
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    # 8. Audit logs table for account and transaction history
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        user_id INTEGER,
        username TEXT,
        user_fullname TEXT,
        user_role TEXT,
        action TEXT NOT NULL,
        module TEXT NOT NULL,
        details TEXT NOT NULL,
        ip_address TEXT DEFAULT '127.0.0.1',
        status TEXT DEFAULT 'EXITOSO'
    );
    """)

    # 9. Cash registers table (Apertura y Cierre de Caja / Turnos)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cash_registers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        closed_at TIMESTAMP,
        opened_by TEXT NOT NULL,
        closed_by TEXT,
        initial_cash REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'ABIERTA',
        cash_sales REAL DEFAULT 0,
        card_sales REAL DEFAULT 0,
        transfer_sales REAL DEFAULT 0,
        cash_in REAL DEFAULT 0,
        cash_out REAL DEFAULT 0,
        cash_expenses REAL DEFAULT 0,
        cash_refunds REAL DEFAULT 0,
        expected_cash REAL DEFAULT 0,
        counted_cash REAL DEFAULT 0,
        difference REAL DEFAULT 0,
        notes TEXT,
        total_sales_count INTEGER DEFAULT 0
    );
    """)

    # 10. Cash movements table (Entradas y Salidas manuales de efectivo)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cash_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cash_register_id INTEGER NOT NULL,
        movement_type TEXT NOT NULL,
        amount REAL NOT NULL,
        concept TEXT NOT NULL,
        user_name TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (cash_register_id) REFERENCES cash_registers(id) ON DELETE CASCADE
    );
    """)

    # Ensure cash_register_id exists in sales
    cursor.execute("PRAGMA table_info(sales);")
    sales_cols = [col[1] for col in cursor.fetchall()]
    if "cash_register_id" not in sales_cols:
        cursor.execute("ALTER TABLE sales ADD COLUMN cash_register_id INTEGER;")

    # Insert default users if not already created
    cursor.execute("SELECT id FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        cursor.execute("""
            INSERT INTO users (username, password_hash, full_name, role)
            VALUES (?, ?, ?, ?)
        """, ('admin', hash_password('admin123'), 'Super Administrador', 'superadmin'))

    cursor.execute("SELECT id FROM users WHERE username = 'vendedor'")
    if not cursor.fetchone():
        cursor.execute("""
            INSERT INTO users (username, password_hash, full_name, role)
            VALUES (?, ?, ?, ?)
        """, ('vendedor', hash_password('vendedor123'), 'Vendedor de Turno', 'vendedor'))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_database()
    print("Database checked and updated successfully.")
