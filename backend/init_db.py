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
        ("business_name", "Mi Negocio POS"),
        ("business_subtitle", "Restaurante, Gastrobar & POS"),
        ("business_handle", "@minegocio"),
        ("business_nit", "NIT 900.000.000-1"),
        ("business_address", "Dirección de tu Negocio • Colombia"),
        ("business_phone", "+57 300 000 0000"),
        ("business_footer", "¡Gracias por tu preferencia! Vuelve pronto."),
        ("business_logo_url", ""),
        ("business_sector", "restaurante"),
        ("enable_tables", "1"),
        ("enable_kds", "1"),
        ("enable_waiters", "1"),
        ("default_landing_tab", "tables"),
        ("ticket_prefix", "POS"),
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
        ("cajero", "cajero123", "Cajero / Barra", "vendedor"),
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
            # Platos Fuertes & Parrilla
            ("PAI-001", "Bandeja Especial de la Casa", "Platos Fuertes & Parrilla", "Plato Fuerte", "Cocina", 0, 50, 5, 16500, 42000, "Chicharrón carnudo, carne asada, chorizo, arroz, frijoles, maduro, arepa, huevo y aguacate"),
            ("PAI-002", "Cazuela de Frijoles Tradicional", "Platos Fuertes & Parrilla", "Plato Fuerte", "Cocina", 0, 50, 5, 12500, 32000, "Frijoles tradicionales con chicharrón, carne molida, maduritos, aguacate y arroz"),
            ("PAI-003", "Chicharrón Carnudo con Patacón", "Platos Fuertes & Parrilla", "Porción Generosa", "Cocina", 0, 50, 5, 11000, 28000, "Chicharrón crocante acompañado de patacones, limón y ají de la casa"),
            ("PAI-004", "Churrasco a la Parrilla 300g", "Platos Fuertes & Parrilla", "Plato Fuerte", "Cocina", 0, 40, 5, 21000, 48000, "Corte de res 300g al carbón con papas rústicas o patacón y chimichurri"),
            ("PAI-005", "Costillas BBQ Guayaba & Panela", "Platos Fuertes & Parrilla", "Plato Fuerte", "Cocina", 0, 40, 5, 18500, 44000, "Costillas de cerdo glaseadas en salsa de guayaba y panela con yuca frita"),
            ("PAI-006", "Picada Mixta (3-4 Personas)", "Platos Fuertes & Parrilla", "Para Compartir", "Cocina", 0, 30, 3, 36000, 85000, "Chicharrón, morcilla, chorizo, carne asada, pollo, patacones, papa criolla y arepitas"),

            # Pescados & Mariscos
            ("MAR-001", "Mojarra Frita Especial", "Pescados & Mariscos", "Plato Fuerte", "Cocina", 0, 40, 5, 19000, 46000, "Mojarra entera crocante con arroz con coco, patacones y ensalada fresca"),
            ("MAR-002", "Pargo Rojo Frito Especial", "Pescados & Mariscos", "Plato Fuerte", "Cocina", 0, 30, 4, 27000, 62000, "Pargo rojo fresco servido con arroz con coco, patacones y suero costeño"),
            ("MAR-003", "Cazuela de Mariscos Especial", "Pescados & Mariscos", "Plato Fuerte", "Cocina", 0, 35, 4, 25000, 58000, "Camarones, calamar, pulpo y pescado en crema de coco, arroz y patacones"),
            ("MAR-004", "Ceviche de Camarón Costeño", "Pescados & Mariscos", "Copa / Entrada", "Cocina", 0, 40, 5, 14000, 34000, "Camarón fresco en salsa rosada cítrica de la casa con galletas y patacón"),
            ("MAR-005", "Arroz con Camarones & Coco", "Pescados & Mariscos", "Plato Fuerte", "Cocina", 0, 40, 5, 18000, 45000, "Arroz salteado en leche de coco con camarones al ajillo y plátano maduro"),
            ("MAR-006", "Filete de Róbalo al Ajillo", "Pescados & Mariscos", "Plato Fuerte", "Cocina", 0, 35, 4, 22000, 52000, "Filete de róbalo a la plancha bañado en mantequilla de ajo y limón"),

            # Entradas & Para Compartir
            ("ENT-001", "Patacones con Hogao & Guacamole", "Entradas & Para Compartir", "Entrada", "Cocina", 0, 60, 6, 5500, 16000, "6 patacones crocantes servidos con hogao casero y guacamole fresco"),
            ("ENT-002", "Patacón Pisao con Carne & Queso", "Entradas & Para Compartir", "Entrada", "Cocina", 0, 50, 5, 9500, 24000, "Gran patacón relleno de carne desmechada, suero y queso costeño gratinado"),
            ("ENT-003", "Empanadas Típicas x 5", "Entradas & Para Compartir", "Entrada", "Cocina", 0, 60, 8, 5500, 15000, "Crujientes empanadas de papa y carne acompañadas de ají casero"),
            ("ENT-004", "Arepa de Choclo con Quesito", "Entradas & Para Compartir", "Entrada", "Cocina", 0, 60, 8, 5000, 14000, "Arepa dulce de maíz tierno asada con mantequilla y queso campesino"),
            ("ENT-005", "Deditos de Queso Costeño x 6", "Entradas & Para Compartir", "Entrada", "Cocina", 0, 60, 6, 6000, 16000, "Deditos crocantes con salsa de piña y maracuyá"),

            # Cócteles & Micheladas
            ("COC-001", "Margarita Mango Biche Especial", "Cócteles & Micheladas", "Copa 350ml", "Barra", 0, 80, 5, 8500, 26000, "Tequila, triple sec, zumo de limón, mango biche y borde de tajín"),
            ("COC-002", "Piña Colada Tropical", "Cócteles & Micheladas", "Copa 400ml", "Barra", 0, 80, 5, 9000, 28000, "Ron blanco, crema de coco, jugo de piña natural y cereza"),
            ("COC-003", "Mojito de Lulo & Hierbabuena", "Cócteles & Micheladas", "Vaso Alto", "Barra", 0, 80, 5, 8000, 25000, "Ron añejo, pulpa fresca de lulo, hierbabuena, limón y soda"),
            ("COC-004", "Coco Loco Tropical", "Cócteles & Micheladas", "Coco / Copa", "Barra", 0, 60, 5, 10500, 30000, "Ron, tequila, vodka, crema de coco y toque cítrico tropical"),
            ("COC-005", "Michelada Mango Biche / Clásica", "Cócteles & Micheladas", "Vaso Escarchado", "Barra", 0, 90, 6, 4500, 14000, "Cerveza nacional bien fría escarchada con sal, limón y mango biche"),
            ("COC-006", "Jarra de Sangría (1 Litro)", "Cócteles & Micheladas", "Jarra 1L", "Barra", 0, 40, 3, 22000, 65000, "Vino tinto o blanco con frutas tropicales maceradas y toque cítrico"),

            # Cervezas (Inventario controlado)
            ("CER-001", "Cerveza Corona Extra 355ml", "Cervezas", "Botella", "Barra", 1, 72, 12, 5200, 10000, "Bien fría con rodaja de limón"),
            ("CER-002", "Cerveza Club Colombia Dorada 330ml", "Cervezas", "Botella / Lata", "Barra", 1, 96, 12, 3200, 7000, "Cerveza premium colombiana bien fría"),
            ("CER-003", "Cerveza Águila Original 330ml", "Cervezas", "Botella", "Barra", 1, 120, 18, 2700, 6000, "La clásica bien fría"),
            ("CER-004", "Cerveza Águila Light 330ml", "Cervezas", "Botella", "Barra", 1, 84, 12, 2800, 6000, "Suave y refrescante"),
            ("CER-005", "Cerveza Póker 330ml", "Cervezas", "Botella", "Barra", 1, 96, 12, 2600, 6000, "Cerveza tradicional colombiana"),
            ("CER-006", "Cerveza Heineken 330ml", "Cervezas", "Botella", "Barra", 1, 48, 10, 4600, 9500, "Importada premium bien fría"),
            ("CER-007", "Balde x 6 Cervezas Nacionales", "Cervezas", "Balde con Hielo", "Barra", 1, 30, 5, 16200, 33000, "6 cervezas nacionales surtidas en balde con hielo"),

            # Bebidas & Jugos
            ("BEB-001", "Limonada de Coco", "Bebidas & Jugos", "Vaso 400ml", "Barra", 0, 90, 6, 4200, 14000, "Cremosa limonada natural batida con crema y leche de coco"),
            ("BEB-002", "Limonada Cerezada", "Bebidas & Jugos", "Vaso 400ml", "Barra", 0, 90, 6, 3500, 12000, "Refrescante limonada granizada con cerezas"),
            ("BEB-003", "Jugo Natural en Agua", "Bebidas & Jugos", "Vaso 350ml", "Barra", 0, 90, 6, 2500, 9000, "Maracuyá, Mango, Lulo, Mora o Guanábana"),
            ("BEB-004", "Jugo Natural en Leche", "Bebidas & Jugos", "Vaso 350ml", "Barra", 0, 90, 6, 3200, 11000, "Maracuyá, Mango, Lulo, Mora o Guanábana"),
            ("BEB-005", "Gaseosa Coca-Cola / Postobón 350ml", "Bebidas & Jugos", "Botella / Lata", "Barra", 1, 96, 12, 2300, 6000, "Coca-Cola, Sprite, Colombiana, Manzana o Ginger"),
            ("BEB-006", "Agua Manantial / Soda Bretaña", "Bebidas & Jugos", "Botella", "Barra", 1, 72, 12, 1800, 5000, "Agua natural, con gas o Soda Bretaña"),

            # Licores & Botellas (Inventario controlado)
            ("LIC-001", "Aguardiente Antioqueño Tapa Azul 750ml", "Licores & Botellas", "Botella 750ml", "Barra", 1, 18, 4, 48000, 95000, "Sin azúcar, servido con limones y copas"),
            ("LIC-002", "Ron Medellín Añejo 8 Años 750ml", "Licores & Botellas", "Botella 750ml", "Barra", 1, 15, 4, 58000, 115000, "Botella 750ml con hielo y mezclador"),
            ("LIC-003", "Tequila José Cuervo Reposado 750ml", "Licores & Botellas", "Botella 750ml", "Barra", 1, 10, 3, 89000, 165000, "Botella 750ml con sal y limones"),
            ("LIC-004", "Whisky Old Parr 12 Años 750ml", "Licores & Botellas", "Botella 750ml", "Barra", 1, 10, 3, 132000, 230000, "Botella 750ml con balde de hielo"),

            # Postres & Adiciones
            ("ADI-001", "Porción Arroz con Coco", "Postres & Adiciones", "Adición", "Cocina", 0, 60, 5, 2500, 8000, "Arroz tradicional cartagenero con coco y titoté"),
            ("ADI-002", "Porción de Patacones x 4", "Postres & Adiciones", "Adición", "Cocina", 0, 60, 5, 2800, 9000, "4 patacones recién fritos"),
            ("ADI-003", "Aguacate / Queso Asado", "Postres & Adiciones", "Adición", "Cocina", 0, 60, 5, 2500, 7000, "Porción adicional para acompañar"),
            ("ADI-004", "Cocada Artesanal / Tres Leches", "Postres & Adiciones", "Postre", "Cocina", 0, 40, 4, 4500, 12000, "Postre típico de la casa"),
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
