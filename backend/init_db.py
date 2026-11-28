import sqlite3
import os
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "playa_paisa.db")


def hash_password(password: str) -> str:
    return hashlib.sha256(f"playa_paisa_salt_2026_{password.strip()}".encode("utf-8")).hexdigest()


def init_database():
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    cursor = conn.cursor()

    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Products / Menu Items table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        presentation TEXT NOT NULL,
        prep_station TEXT DEFAULT 'Cocina',
        track_stock INTEGER DEFAULT 1,
        is_available INTEGER DEFAULT 1,
        description TEXT DEFAULT '',
        stock_initial INTEGER DEFAULT 0,
        stock_current INTEGER DEFAULT 0,
        stock_min INTEGER DEFAULT 6,
        cost_price REAL NOT NULL,
        sale_price REAL NOT NULL,
        image_url TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("PRAGMA table_info(products);")
    p_cols = [col[1] for col in cursor.fetchall()]
    if "image_url" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN image_url TEXT DEFAULT '';")
    if "prep_station" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN prep_station TEXT DEFAULT 'Cocina';")
    if "track_stock" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN track_stock INTEGER DEFAULT 1;")
    if "is_available" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN is_available INTEGER DEFAULT 1;")
    if "description" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN description TEXT DEFAULT '';")

    # 2. Restaurant Tables table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS restaurant_tables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        zone TEXT NOT NULL DEFAULT 'Zona Playa',
        capacity INTEGER NOT NULL DEFAULT 4,
        status TEXT NOT NULL DEFAULT 'LIBRE',
        reservation_note TEXT DEFAULT '',
        sort_order INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1
    );
    """)

    # 3. Open/Closed Table Orders (Cuentas por Mesa)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS table_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_no TEXT UNIQUE NOT NULL,
        table_id INTEGER NOT NULL,
        waiter_id INTEGER,
        waiter_name TEXT NOT NULL,
        customer_name TEXT DEFAULT '',
        guests INTEGER DEFAULT 2,
        status TEXT NOT NULL DEFAULT 'ABIERTA',
        notes TEXT DEFAULT '',
        sale_id INTEGER,
        paid_amount REAL NOT NULL DEFAULT 0,
        unallocated_paid_amount REAL NOT NULL DEFAULT 0,
        paid_cost REAL NOT NULL DEFAULT 0,
        opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        closed_at TIMESTAMP,
        FOREIGN KEY (table_id) REFERENCES restaurant_tables(id)
    );
    """)

    cursor.execute("PRAGMA table_info(table_orders);")
    to_cols = [col[1] for col in cursor.fetchall()]
    for col_name, col_def in [
        ("paid_amount", "REAL NOT NULL DEFAULT 0"),
        ("unallocated_paid_amount", "REAL NOT NULL DEFAULT 0"),
        ("paid_cost", "REAL NOT NULL DEFAULT 0"),
    ]:
        if col_name not in to_cols:
            cursor.execute(f"ALTER TABLE table_orders ADD COLUMN {col_name} {col_def};")

    # 4. Table Order Items (Rondas & Estado de Cocina/Barra)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS table_order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        table_order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        prep_station TEXT NOT NULL DEFAULT 'Cocina',
        round_no INTEGER NOT NULL DEFAULT 1,
        quantity INTEGER NOT NULL,
        paid_quantity INTEGER NOT NULL DEFAULT 0,
        unit_cost REAL NOT NULL,
        unit_price REAL NOT NULL,
        subtotal_sale REAL NOT NULL,
        item_notes TEXT DEFAULT '',
        prep_status TEXT NOT NULL DEFAULT 'PENDIENTE',
        added_by TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ready_at TIMESTAMP,
        FOREIGN KEY (table_order_id) REFERENCES table_orders(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    cursor.execute("PRAGMA table_info(table_order_items);")
    toi_cols = [col[1] for col in cursor.fetchall()]
    if "paid_quantity" not in toi_cols:
        cursor.execute("ALTER TABLE table_order_items ADD COLUMN paid_quantity INTEGER NOT NULL DEFAULT 0;")

    # 5. Sales table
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
        refund_reason TEXT,
        customer_email TEXT,
        customer_phone TEXT,
        subtotal REAL DEFAULT 0,
        tax_iva REAL DEFAULT 0,
        tax_iva_pct REAL DEFAULT 0,
        tax_impoconsumo REAL DEFAULT 0,
        tax_impoconsumo_pct REAL DEFAULT 0,
        seller_name TEXT DEFAULT 'Super Admin',
        cash_register_id INTEGER,
        table_id INTEGER,
        table_name TEXT DEFAULT '',
        waiter_name TEXT DEFAULT '',
        order_type TEXT DEFAULT 'Mostrador',
        tip_amount REAL DEFAULT 0,
        discount_amount REAL DEFAULT 0,
        cash_amount REAL DEFAULT 0,
        card_amount REAL DEFAULT 0,
        transfer_amount REAL DEFAULT 0,
        payment_breakdown TEXT DEFAULT '',
        card_voucher TEXT DEFAULT '',
        card_brand TEXT DEFAULT '',
        card_last4 TEXT DEFAULT '',
        dataphone_tx_ref TEXT DEFAULT '',
        table_order_id INTEGER,
        payer_label TEXT DEFAULT '',
        split_type TEXT DEFAULT 'full',
        settled_items_json TEXT DEFAULT '',
        refund_cash_register_id INTEGER
    );
    """)

    cursor.execute("PRAGMA table_info(sales);")
    s_cols = [col[1] for col in cursor.fetchall()]
    alter_sales = [
        ("status", "TEXT DEFAULT 'Completada'"),
        ("refund_date", "TIMESTAMP"),
        ("refund_reason", "TEXT"),
        ("customer_email", "TEXT"),
        ("customer_phone", "TEXT"),
        ("subtotal", "REAL DEFAULT 0"),
        ("tax_iva", "REAL DEFAULT 0"),
        ("tax_iva_pct", "REAL DEFAULT 0"),
        ("tax_impoconsumo", "REAL DEFAULT 0"),
        ("tax_impoconsumo_pct", "REAL DEFAULT 0"),
        ("seller_name", "TEXT DEFAULT 'Super Admin'"),
        ("cash_register_id", "INTEGER"),
        ("table_id", "INTEGER"),
        ("table_name", "TEXT DEFAULT ''"),
        ("waiter_name", "TEXT DEFAULT ''"),
        ("order_type", "TEXT DEFAULT 'Mostrador'"),
        ("tip_amount", "REAL DEFAULT 0"),
        ("discount_amount", "REAL DEFAULT 0"),
        ("cash_amount", "REAL DEFAULT 0"),
        ("card_amount", "REAL DEFAULT 0"),
        ("transfer_amount", "REAL DEFAULT 0"),
        ("payment_breakdown", "TEXT DEFAULT ''"),
        ("card_voucher", "TEXT DEFAULT ''"),
        ("card_brand", "TEXT DEFAULT ''"),
        ("card_last4", "TEXT DEFAULT ''"),
        ("dataphone_tx_ref", "TEXT DEFAULT ''"),
        ("table_order_id", "INTEGER"),
        ("payer_label", "TEXT DEFAULT ''"),
        ("split_type", "TEXT DEFAULT 'full'"),
        ("settled_items_json", "TEXT DEFAULT ''"),
        ("refund_cash_register_id", "INTEGER"),
    ]
    for col_name, col_def in alter_sales:
        if col_name not in s_cols:
            cursor.execute(f"ALTER TABLE sales ADD COLUMN {col_name} {col_def};")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_table_order ON sales(table_order_id);")

    # Backfill payment allocation columns for historical sales without explicit split values
    cursor.execute("""
        UPDATE sales
        SET
            cash_amount = CASE WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END,
            card_amount = CASE WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END,
            transfer_amount = CASE WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Datáfono%' AND payment_method NOT LIKE '%Datafono%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END
        WHERE COALESCE(cash_amount, 0) = 0 AND COALESCE(card_amount, 0) = 0 AND COALESCE(transfer_amount, 0) = 0 AND total_sale > 0;
    """)

    # 6. Sale items table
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

    # 7. Purchases table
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

    # 8. Expenses table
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

    # 9. Users table (superadmin, vendedor/cajero, mesero)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'mesero',
        secret_pin_hash TEXT DEFAULT '',
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 10. Sessions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)

    # 11. Audit logs table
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

    # 12. Cash registers table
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
        counted_card REAL DEFAULT 0,
        card_difference REAL DEFAULT 0,
        commission_pct REAL DEFAULT 0,
        retention_pct REAL DEFAULT 0,
        estimated_card_commission REAL DEFAULT 0,
        estimated_card_retention REAL DEFAULT 0,
        estimated_card_net REAL DEFAULT 0,
        notes TEXT,
        total_sales_count INTEGER DEFAULT 0
    );
    """)

    cursor.execute("PRAGMA table_info(cash_registers);")
    cr_cols = [col[1] for col in cursor.fetchall()]
    alter_cr = [
        ("counted_card", "REAL DEFAULT 0"),
        ("card_difference", "REAL DEFAULT 0"),
        ("commission_pct", "REAL DEFAULT 0"),
        ("retention_pct", "REAL DEFAULT 0"),
        ("estimated_card_commission", "REAL DEFAULT 0"),
        ("estimated_card_retention", "REAL DEFAULT 0"),
        ("estimated_card_net", "REAL DEFAULT 0"),
    ]
    for col_name, col_def in alter_cr:
        if col_name not in cr_cols:
            cursor.execute(f"ALTER TABLE cash_registers ADD COLUMN {col_name} {col_def};")

    # 13. Cash movements table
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

    # 14. Sync metadata table for multi-device polling
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sync_meta (
        key TEXT PRIMARY KEY,
        version INTEGER NOT NULL DEFAULT 1,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cursor.execute("INSERT OR IGNORE INTO sync_meta (key, version) VALUES ('global', 1)")

    # 15. Application & Dataphone Settings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS app_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    default_settings = [
        ("dataphone_provider", "SIMULATOR"),
        ("dataphone_terminal_name", "Datáfono Caja Principal"),
        ("dataphone_webhook_url", ""),
        ("dataphone_api_key", ""),
        ("dataphone_commission_pct", "2.9"),
        ("dataphone_retention_pct", "0.0"),
        ("dataphone_voucher_required", "0"),
        ("dataphone_auto_send", "1"),
        ("business_name", "Fredy Burguer"),
        ("business_subtitle", "Lo Más Exótico del Sabor a Cada Mordida"),
        ("business_handle", "@fredyburguer"),
        ("business_nit", ""),
        ("business_address", "Servicio en Mesa & Domicilios • Colombia"),
        ("business_phone", "311 796 2520 / 323 418 6668"),
        ("business_footer", "¡Gracias por tu compra! Fredy Burguer — Siempre con la mejor energía."),
        ("business_logo_url", ""),
        ("business_sector", "restaurante"),
        ("enable_tables", "1"),
        ("enable_kds", "1"),
        ("enable_waiters", "1"),
        ("default_landing_tab", "tables"),
        ("ticket_prefix", "FB"),
    ]
    cursor.executemany("INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", default_settings)

    # 16. Dataphone transactions / terminal connector log
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dataphone_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tx_ref TEXT UNIQUE NOT NULL,
        provider TEXT NOT NULL,
        terminal_name TEXT NOT NULL,
        amount REAL NOT NULL,
        currency TEXT DEFAULT 'COP',
        source_type TEXT DEFAULT 'POS',
        table_id INTEGER,
        sale_id INTEGER,
        status TEXT NOT NULL DEFAULT 'PENDIENTE',
        approval_code TEXT DEFAULT '',
        voucher_no TEXT DEFAULT '',
        card_brand TEXT DEFAULT '',
        card_last4 TEXT DEFAULT '',
        webhook_url TEXT DEFAULT '',
        response_payload TEXT DEFAULT '',
        error_message TEXT DEFAULT '',
        created_by TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 17. Tip Settlements table (Propinas liquidadas a meseros)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tip_settlements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        waiter_name TEXT NOT NULL,
        date_from TEXT DEFAULT '',
        date_to TEXT DEFAULT '',
        total_tips REAL NOT NULL DEFAULT 0,
        cash_tips REAL NOT NULL DEFAULT 0,
        electronic_tips REAL NOT NULL DEFAULT 0,
        sales_count INTEGER NOT NULL DEFAULT 0,
        settled_by TEXT NOT NULL,
        notes TEXT DEFAULT '',
        settled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Idempotent column migrations on existing tables
    def ensure_column(table_name: str, column_name: str, column_def: str):
        cursor.execute(f"PRAGMA table_info({table_name})")
        existing_cols = {row[1] for row in cursor.fetchall()}
        if column_name not in existing_cols:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")

    ensure_column("audit_logs", "event_type", "TEXT DEFAULT ''")
    ensure_column("audit_logs", "metadata_json", "TEXT DEFAULT ''")
    ensure_column("sales", "tip_status", "TEXT DEFAULT 'PENDIENTE'")
    ensure_column("sales", "tip_settled_at", "TEXT DEFAULT ''")
    ensure_column("sales", "tip_settled_by", "TEXT DEFAULT ''")
    ensure_column("sales", "tip_settlement_id", "INTEGER")

    # Backfill normalized event_type for legacy audit rows
    cursor.execute("""
        UPDATE audit_logs
        SET event_type = CASE
            WHEN action LIKE 'APERTURA%' THEN 'APERTURA'
            WHEN action LIKE 'CIERRE%' THEN 'CIERRE'
            WHEN action IN ('MESA_CANCELADA', 'VENTA_DEVUELTA') OR action LIKE 'DATAPHONE_CANCEL%' THEN 'ANULACION'
            WHEN action IN ('ITEM_CANCELADO', 'PRODUCTO_ELIMINADO', 'USUARIO_ELIMINADO', 'GASTO_ELIMINADO', 'MESA_ELIMINADA', 'IMAGEN_ELIMINADA') THEN 'ELIMINACION'
            WHEN action LIKE 'DESCUENTO%' THEN 'DESCUENTO'
            WHEN action LIKE 'CAMBIO_PRECIO%' OR action LIKE 'PRECIO%' THEN 'PRECIO'
            WHEN action LIKE 'PROPINAS%' THEN 'PROPINAS'
            WHEN action LIKE 'VENTA%' THEN 'VENTA'
            ELSE 'OTRO'
        END
        WHERE COALESCE(event_type, '') = ''
    """)

    # Useful indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_table_orders_status ON table_orders(table_id, status);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_table_items_status ON table_order_items(table_order_id, prep_status);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_dataphone_tx_ref ON dataphone_transactions(tx_ref);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_logs_ts ON audit_logs(timestamp);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_logs_event ON audit_logs(event_type, username);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_waiter_tips ON sales(waiter_name, status, tip_status, sale_date);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tip_settlements_waiter ON tip_settlements(waiter_name, settled_at);")

    # Default users
    default_users = [
        ("admin", "admin123", "Administrador General", "superadmin"),
        ("soportelonet", "LoNet#Soporte2026", "Soporte LoNet Solutions", "superadmin"),
        ("cajero", "cajero123", "Cajero / Barra", "vendedor"),
        ("cocinero", "cocinero123", "Cocina Principal (KDS)", "cocinero"),
        ("mesero", "mesero123", "Carlos Mesero", "mesero"),
        ("mesero2", "mesero123", "Laura Mesera", "mesero"),
    ]
    for uname, pwd, fname, role in default_users:
        cursor.execute("SELECT id FROM users WHERE username = ?", (uname,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO users (username, password_hash, full_name, role, is_active)
                VALUES (?, ?, ?, ?, 1)
            """, (uname, hash_password(pwd), fname, role))

    # Default tables if empty
    cursor.execute("SELECT COUNT(*) FROM restaurant_tables")
    if cursor.fetchone()[0] == 0:
        default_tables = [
            ("P1", "Mesa Terraza 1", "Terraza", 4, 1),
            ("P2", "Mesa Terraza 2", "Terraza", 4, 2),
            ("P3", "Mesa Terraza 3", "Terraza", 6, 3),
            ("P4", "Mesa Terraza 4", "Terraza", 6, 4),
            ("P5", "Mesa VIP 5", "Terraza", 8, 5),
            ("P6", "Mesa VIP 6", "Terraza", 8, 6),
            ("K1", "Salón 1", "Salón Principal", 4, 7),
            ("K2", "Salón 2", "Salón Principal", 4, 8),
            ("K3", "Salón 3", "Salón Principal", 6, 9),
            ("K4", "Salón 4", "Salón Principal", 6, 10),
            ("S1", "Lounge 1", "Salón Principal", 4, 11),
            ("S2", "Lounge 2", "Salón Principal", 4, 12),
            ("B1", "Barra 1", "Barra Lounge", 2, 13),
            ("B2", "Barra 2", "Barra Lounge", 2, 14),
        ]
        cursor.executemany("""
            INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active)
            VALUES (?, ?, ?, ?, 'LIBRE', ?, 1)
        """, default_tables)

    # Default multi-sector base catalog if products empty
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        # (code, name, category, presentation, prep_station, track_stock, stock_current, stock_min, cost_price, sale_price, description)
        menu_items = [
            # Hamburguesas
            ("HAM-01", "Hamburguesa Sencilla", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 6500, 16000, "Pan, carne, jamón, tocineta, salsa, verdura, cebolla caramelizada, pepinillos, ripio y queso."),
            ("HAM-02", "Hamburguesa Sencilla de Pollo", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 7200, 18000, "Pan, pechuga, jamón, tocineta, salsa, verdura, cebolla caramelizada, pepinillos, ripio y queso."),
            ("HAM-03", "Hamburguesa Doble Carne", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 9000, 22000, "Pan, doble carne, jamón, tocineta, verdura, pepinillos, ripio, mozzarella y queso cheddar."),
            ("HAM-04", "Hamburguesa Triple Carne", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 10500, 25000, "Pan, triple carne, jamón, tocineta, verdura, pepinillos, ripio, mozzarella y queso cheddar."),
            ("HAM-05", "Hamburguesa Mixta", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 11000, 27000, "Pan, carne, pechuga, jamón, tocineta, verdura, cebolla caramelizada, pepinillos, ripio y queso."),
            ("HAM-06", "Hamburguesa Tóxica", "Hamburguesas", "Unidad", "Cocina", 0, 50, 5, 14500, 35000, "Pan, carne, pechuga, cerdo, embutido, jamón, tocineta, verdura, cebolla caramelizada, pepinillos, ripio y queso."),

            # Perros Calientes
            ("PER-01", "Perro Sencillo", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 3200, 8000, "Perro caliente sencillo."),
            ("PER-02", "Perro Súper", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 4000, 10000, "Perro caliente súper."),
            ("PER-03", "Perro Americano", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 6000, 15000, "Perro caliente estilo americano."),
            ("PER-04", "Choriperro", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 6000, 15000, "Perro caliente con chorizo."),
            ("PER-05", "Perro Suizo", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 6000, 15000, "Perro caliente con salchicha suiza."),
            ("PER-06", "Perro Ranchero", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 6000, 15000, "Perro caliente con salchicha ranchera."),
            ("PER-07", "Choriperro Mega Especial", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 8000, 20000, "Pan, chorizo, pollo, verdura, ripio, queso y tocineta."),
            ("PER-08", "Choricarne", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 8000, 20000, "Pan, chorizo, carne, verdura, ripio, queso y tocineta."),
            ("PER-09", "Perro Salvaje", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 10000, 25000, "Embutido, carne, pollo, cebolla caramelizada, verdura, ripio, queso y tocineta."),
            ("PER-10", "Perro Lobo", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 14000, 35000, "Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta."),
            ("PER-11", "Perro King Kong", "Perros Calientes", "Unidad", "Cocina", 0, 50, 5, 20000, 50000, "Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cerdo, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta."),
            ("PER-12", "Perro Transcaribe", "Perros Calientes", "Unidad Familiar", "Cocina", 0, 50, 5, 26000, 65000, "¡El más grande! Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta."),

            # Salchipapas
            ("SAL-01", "Salchipapa Sencilla", "Salchipapas", "Porción", "Cocina", 0, 50, 5, 4000, 10000, "Salchipapa sencilla."),
            ("SAL-02", "Salchipapa Choributi", "Salchipapas", "Porción", "Cocina", 0, 50, 5, 6500, 16000, "Salchipapa con chorizo y butifarra."),
            ("SAL-03", "Salchipapa Mega Full", "Salchipapas", "Porción", "Cocina", 0, 50, 5, 8000, 20000, "Salchipapa Mega Full."),
            ("SAL-04", "Salchipapa Ranchera", "Salchipapas", "Porción", "Cocina", 0, 50, 5, 8000, 20000, "Salchipapa con salchicha ranchera."),
            ("SAL-05", "Salchipapa Suiza", "Salchipapas", "Porción", "Cocina", 0, 50, 5, 8000, 20000, "Salchipapa con salchicha suiza."),
            ("SAL-06", "Salchipapa Fredyburger", "Salchipapas", "Porción Especial", "Cocina", 0, 50, 5, 12000, 30000, "Salchipapa especial de la casa Fredyburger."),

            # Desgranados
            ("DES-01", "Desgranado Sencillo", "Desgranados", "Porción", "Cocina", 0, 50, 5, 6000, 15000, "Desgranado sencillo."),
            ("DES-02", "Desgranado Florida (Carne o Pollo)", "Desgranados", "Porción", "Cocina", 0, 50, 5, 10000, 25000, "Desgranado Florida con carne o pollo."),
            ("DES-03", "Desgranado Manhattan (Mixto)", "Desgranados", "Porción", "Cocina", 0, 50, 5, 12000, 30000, "Desgranado Manhattan mixto."),
            ("DES-04", "Desgranado Exótico (Con Papa Francesa)", "Desgranados", "Porción Especial", "Cocina", 0, 50, 5, 16000, 40000, "Desgranado Exótico acompañado con papa francesa."),
            ("DES-05", "Desgranado Fredyburger (Trifásico + Papa Francesa)", "Desgranados", "Porción Familiar", "Cocina", 0, 50, 5, 20000, 50000, "Desgranado Fredyburger trifásico con papa francesa."),

            # Patacones
            ("PAT-01", "Patacón Sencillo", "Patacones", "Porción", "Cocina", 0, 50, 5, 4000, 10000, "Patacón sencillo."),
            ("PAT-02", "Patacón Burger", "Patacones", "Porción", "Cocina", 0, 50, 5, 4800, 12000, "Patacón Burger."),
            ("PAT-03", "Patacón con Todo", "Patacones", "Porción", "Cocina", 0, 50, 5, 6800, 17000, "Patacón con todo."),
            ("PAT-04", "Patacón Salvaje", "Patacones", "Porción", "Cocina", 0, 50, 5, 10000, 25000, "Patacón Salvaje."),
            ("PAT-05", "Patacón Burger Extraordinario", "Patacones", "Porción", "Cocina", 0, 50, 5, 10000, 25000, "Patacón Burger Extraordinario."),
            ("PAT-06", "Patacón con Morro", "Patacones", "Porción Especial", "Cocina", 0, 50, 5, 14000, 35000, "Patacón con Morro."),
            ("PAT-07", "Patacón Fredyburger", "Patacones", "Porción Especial", "Cocina", 0, 50, 5, 14000, 35000, "Patacón, carne burger, cerdo, pollo, carne desmechada, lechuga, cebolla, pepinillos, ripio, mozzarella y cheddar."),

            # Arepas
            ("ARE-01", "Arepa Sencilla", "Arepas", "Unidad", "Cocina", 0, 50, 5, 4800, 12000, "Arepa sencilla."),
            ("ARE-02", "Arepa Combinada Plus con Morro", "Arepas", "Unidad", "Cocina", 0, 50, 5, 6800, 17000, "Arepa combinada Plus con Morro."),
            ("ARE-03", "Arepa Marciano", "Arepas", "Unidad", "Cocina", 0, 50, 5, 8800, 22000, "Arepa Marciano."),
            ("ARE-04", "Arepa Fredyburger Burladísimo", "Arepas", "Unidad Especial", "Cocina", 0, 50, 5, 11200, 28000, "Arepa especial Fredyburger Burladísimo."),

            # Picadas
            ("PIC-01", "Picada Sencilla Personal (Pollo o Carne)", "Picadas", "Personal", "Cocina", 0, 50, 5, 7200, 18000, "Picada sencilla personal de pollo o carne."),
            ("PIC-02", "Picada Fredyburger Especial", "Picadas", "Especial", "Cocina", 0, 50, 5, 8800, 22000, "Picada Fredyburger Especial."),
            ("PIC-03", "Picada Mixta", "Picadas", "Para Compartir", "Cocina", 0, 50, 5, 12000, 30000, "Picada Mixta."),
            ("PIC-04", "Picada Salvaje", "Picadas", "Para Compartir", "Cocina", 0, 50, 5, 16000, 40000, "Picada Salvaje."),
            ("PIC-05", "Picada Fredyburger Familiar", "Picadas", "Familiar", "Cocina", 0, 50, 5, 20000, 50000, "Picada Fredyburger Familiar."),
            ("PIC-06", "Picada Plus con Morro", "Picadas", "Familiar Plus", "Cocina", 0, 50, 5, 32000, 80000, "Papa francesa, chorizo, butifarra, pollo, carne, cerdo, verdura, ripio, mozzarella, cebolla caramelizada, pepinillos y tocineta."),

            # Asados
            ("ASA-01", "Asado de Cerdo", "Asados", "Plato", "Cocina", 0, 50, 5, 8000, 20000, "Asado de cerdo."),
            ("ASA-02", "Carne Asada", "Asados", "Plato", "Cocina", 0, 50, 5, 10000, 25000, "Carne asada."),
            ("ASA-03", "Asado Mixto", "Asados", "Plato", "Cocina", 0, 50, 5, 11200, 28000, "Asado mixto."),
            ("ASA-04", "Asado Trifásico \"Lindo Lindo\"", "Asados", "Plato Especial", "Cocina", 0, 50, 5, 14000, 35000, "Asado trifásico Lindo Lindo."),

            # Jugos & Bebidas (Jugos Plus con Morro + Milo)
            ("JUG-01", "Jugo de Mora (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de mora en agua."),
            ("JUG-02", "Jugo de Platanito (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de platanito en agua."),
            ("JUG-03", "Jugo de Maracuyá (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de maracuyá en agua."),
            ("JUG-04", "Jugo de Lulo (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de lulo en agua."),
            ("JUG-05", "Jugo de Tomate de Árbol (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de tomate de árbol en agua."),
            ("JUG-06", "Jugo de Piña (En Agua)", "Jugos & Bebidas", "Vaso en Agua", "Barra", 0, 90, 5, 1800, 5000, "Jugo natural Plus con Morro de piña en agua."),
            ("JUG-07", "Jugo de Mora (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de mora en leche."),
            ("JUG-08", "Jugo de Platanito (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de platanito en leche."),
            ("JUG-09", "Jugo de Maracuyá (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de maracuyá en leche."),
            ("JUG-10", "Jugo de Lulo (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de lulo en leche."),
            ("JUG-11", "Jugo de Tomate de Árbol (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de tomate de árbol en leche."),
            ("JUG-12", "Jugo de Piña (En Leche)", "Jugos & Bebidas", "Vaso en Leche", "Barra", 0, 90, 5, 2600, 7000, "Jugo natural Plus con Morro de piña en leche."),
            ("JUG-13", "Jugo de Milo", "Jugos & Bebidas", "Vaso Frío", "Barra", 0, 90, 5, 2000, 5000, "Jugo frío de Milo Nestlé."),
        ]
        cursor.executemany("""
            INSERT INTO products (
                code, name, category, presentation, prep_station, track_stock,
                is_available, description, stock_initial, stock_current, stock_min,
                cost_price, sale_price, image_url
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, '')
        """, [
            (c, n, cat, pres, st, tr, desc, stk, stk, smin, cost, price)
            for (c, n, cat, pres, st, tr, stk, smin, cost, price, desc) in menu_items
        ])

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_database()
    print("Base de datos POS inicializada y verificada con éxito:", DB_PATH)
