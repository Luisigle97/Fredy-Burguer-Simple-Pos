<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}

function getPosDb(): PDO {
    $dataDir = dirname(__DIR__) . '/data';
    if (!is_dir($dataDir)) {
        @mkdir($dataDir, 0755, true);
    }
    $dbPath = $dataDir . '/pos_data.db';
    $db = new PDO('sqlite:' . $dbPath);
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $db->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    $db->setAttribute(PDO::ATTR_STRINGIFY_FETCHES, false);
    $db->exec('PRAGMA foreign_keys = ON;');
    $db->exec('PRAGMA busy_timeout = 10000;');
    try {
        $jm = strtolower((string)($db->query('PRAGMA journal_mode')->fetchColumn() ?: ''));
        if ($jm !== 'wal') {
            $db->exec('PRAGMA journal_mode = WAL;');
        }
        $db->exec('PRAGMA synchronous = NORMAL;');
    } catch (Throwable $e) {
    }
    ensurePosSchemaAndSeed($db);
    return $db;
}

function ensureColumnExists(PDO $db, string $table, string $column, string $definition): void {
    $cols = $db->query("PRAGMA table_info({$table})")->fetchAll();
    $names = array_column($cols, 'name');
    if (!in_array($column, $names, true)) {
        $db->exec("ALTER TABLE {$table} ADD COLUMN {$column} {$definition};");
    }
}

function ensurePosSchemaAndSeed(PDO $db): void {
    static $initialized = false;
    if ($initialized) {
        return;
    }

    try {
        $hasSchema = (bool)$db->query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='app_settings'")->fetchColumn();
        if ($hasSchema) {
            $ready = (int)$db->query("SELECT (SELECT COUNT(*) FROM products) > 0 AND (SELECT COUNT(*) FROM users) > 0 AND (SELECT COUNT(*) FROM app_settings) > 0")->fetchColumn();
            if ($ready === 1) {
                seedDefaultPosSettings($db, false);
                $initialized = true;
                return;
            }
        }
    } catch (Throwable $e) {
    }

    $db->exec("
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            presentation TEXT NOT NULL,
            prep_station TEXT NOT NULL DEFAULT 'Cocina',
            track_stock INTEGER NOT NULL DEFAULT 1,
            is_available INTEGER NOT NULL DEFAULT 1,
            description TEXT DEFAULT '',
            stock_initial INTEGER NOT NULL DEFAULT 0,
            stock_current INTEGER NOT NULL DEFAULT 0,
            stock_min INTEGER NOT NULL DEFAULT 6,
            cost_price REAL NOT NULL,
            sale_price REAL NOT NULL,
            image_url TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS restaurant_tables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            zone TEXT NOT NULL DEFAULT 'Terraza',
            capacity INTEGER NOT NULL DEFAULT 4,
            status TEXT NOT NULL DEFAULT 'LIBRE',
            sort_order INTEGER NOT NULL DEFAULT 0,
            reservation_note TEXT DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS table_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT UNIQUE NOT NULL,
            table_id INTEGER NOT NULL,
            waiter_id INTEGER,
            waiter_name TEXT NOT NULL,
            customer_name TEXT DEFAULT '',
            guests INTEGER NOT NULL DEFAULT 2,
            status TEXT NOT NULL DEFAULT 'ABIERTA',
            notes TEXT DEFAULT '',
            opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            closed_at TIMESTAMP,
            sale_id INTEGER,
            paid_amount REAL NOT NULL DEFAULT 0,
            unallocated_paid_amount REAL NOT NULL DEFAULT 0,
            paid_cost REAL NOT NULL DEFAULT 0,
            FOREIGN KEY (table_id) REFERENCES restaurant_tables(id)
        );

        CREATE TABLE IF NOT EXISTS table_order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            prep_station TEXT NOT NULL DEFAULT 'Cocina',
            round_no INTEGER NOT NULL DEFAULT 1,
            quantity INTEGER NOT NULL DEFAULT 1,
            unit_cost REAL NOT NULL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0,
            subtotal_sale REAL NOT NULL DEFAULT 0,
            item_notes TEXT DEFAULT '',
            prep_status TEXT NOT NULL DEFAULT 'PENDIENTE',
            added_by TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ready_at TIMESTAMP,
            paid_quantity INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (table_order_id) REFERENCES table_orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id)
        );

        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_no TEXT UNIQUE NOT NULL,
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
            seller_name TEXT DEFAULT 'Cajero',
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
            payment_breakdown TEXT DEFAULT '[]',
            card_voucher TEXT DEFAULT '',
            card_brand TEXT DEFAULT '',
            card_last4 TEXT DEFAULT '',
            dataphone_tx_ref TEXT DEFAULT '',
            refund_cash_register_id INTEGER,
            table_order_id INTEGER,
            payer_label TEXT DEFAULT '',
            split_type TEXT DEFAULT 'full',
            settled_items_json TEXT DEFAULT '',
            tip_status TEXT DEFAULT 'PENDIENTE',
            tip_settled_at TIMESTAMP,
            tip_settled_by TEXT DEFAULT '',
            tip_settlement_id INTEGER
        );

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
            payment_method TEXT DEFAULT 'Transferencia',
            payment_status TEXT DEFAULT 'Pagado',
            FOREIGN KEY (product_id) REFERENCES products(id)
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            category TEXT NOT NULL,
            concept TEXT NOT NULL,
            amount REAL NOT NULL,
            payment_method TEXT NOT NULL,
            recipient TEXT
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'mesero',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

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
            status TEXT DEFAULT 'EXITOSO',
            event_type TEXT DEFAULT 'OTRO',
            metadata_json TEXT DEFAULT ''
        );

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
            total_sales_count INTEGER DEFAULT 0,
            notes TEXT
        );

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

        CREATE TABLE IF NOT EXISTS sync_meta (
            key TEXT PRIMARY KEY,
            version INTEGER NOT NULL DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT '',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS dataphone_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tx_ref TEXT UNIQUE NOT NULL,
            provider TEXT NOT NULL DEFAULT 'SIMULATOR',
            terminal_name TEXT NOT NULL DEFAULT 'Datáfono Principal',
            amount REAL NOT NULL DEFAULT 0,
            currency TEXT NOT NULL DEFAULT 'COP',
            source_type TEXT NOT NULL DEFAULT 'POS',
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
            created_by TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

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
    ");

    $db->exec("INSERT OR IGNORE INTO sync_meta (key, version, updated_at) VALUES ('global', 1, datetime('now', 'localtime'));");
    seedDefaultPosSettings($db, false);
    seedInitialCatalogAndData($db);
    $initialized = true;
}

function seedDefaultPosSettings(PDO $db, bool $overwrite = false): void {
    $defaultSettings = [
        'business_name' => 'Mi Negocio POS',
        'business_subtitle' => 'Restaurante, Gastrobar & POS',
        'business_handle' => '@minegocio',
        'business_nit' => 'NIT 900.000.000-1',
        'business_address' => 'Dirección de tu Negocio • Colombia',
        'business_phone' => '+57 300 000 0000',
        'business_footer' => '¡Gracias por tu preferencia! Vuelve pronto.',
        'business_logo_url' => '',
        'business_sector' => 'restaurante',
        'enable_tables' => '1',
        'enable_kds' => '1',
        'enable_waiters' => '1',
        'default_landing_tab' => 'tables',
        'ticket_prefix' => 'POS',
        'dataphone_provider' => 'SIMULATOR',
        'dataphone_terminal_name' => 'Datáfono Caja Principal',
        'dataphone_webhook_url' => '',
        'dataphone_api_key' => '',
        'dataphone_commission_pct' => '2.9',
        'dataphone_retention_pct' => '0.0',
        'dataphone_voucher_required' => '0',
        'dataphone_auto_send' => '1',
    ];
    $sql = $overwrite
        ? "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', 'localtime')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', 'localtime')"
        : "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', 'localtime'))";
    $setStmt = $db->prepare($sql);
    foreach ($defaultSettings as $k => $v) {
        $setStmt->execute([$k, $v]);
    }
}

function seedInitialCatalogAndData(PDO $db): void {
    $userCount = (int)$db->query("SELECT COUNT(*) FROM users")->fetchColumn();
    if ($userCount === 0) {
        $uStmt = $db->prepare("INSERT INTO users (username, password_hash, full_name, role, is_active) VALUES (?, ?, ?, ?, 1)");
        $users = [
            ['admin', password_hash('admin123', PASSWORD_BCRYPT), 'Administrador General', 'superadmin'],
            ['cajero', password_hash('cajero123', PASSWORD_BCRYPT), 'Carlos Mendoza (Caja)', 'vendedor'],
            ['mesero', password_hash('mesero123', PASSWORD_BCRYPT), 'Camila Torres', 'mesero'],
            ['mesero2', password_hash('mesero123', PASSWORD_BCRYPT), 'Mateo Rivera', 'mesero'],
        ];
        foreach ($users as $u) {
            $uStmt->execute($u);
        }
    }

    $tblCount = (int)$db->query("SELECT COUNT(*) FROM restaurant_tables")->fetchColumn();
    if ($tblCount === 0) {
        $tStmt = $db->prepare("INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active) VALUES (?, ?, ?, ?, 'LIBRE', ?, 1)");
        $tables = [
            ['T1', 'Mesa Terraza 1', 'Terraza', 4, 1],
            ['T2', 'Mesa Terraza 2', 'Terraza', 4, 2],
            ['T3', 'Mesa Terraza 3', 'Terraza', 6, 3],
            ['T4', 'Mesa Terraza 4', 'Terraza', 4, 4],
            ['T5', 'Mesa VIP 5', 'Terraza', 8, 5],
            ['S1', 'Mesa Salón 1', 'Salón Principal', 4, 6],
            ['S2', 'Mesa Salón 2', 'Salón Principal', 4, 7],
            ['S3', 'Mesa Salón 3', 'Salón Principal', 6, 8],
            ['S4', 'Mesa Salón 4', 'Salón Principal', 2, 9],
            ['B1', 'Barra 1', 'Barra Lounge', 2, 10],
            ['B2', 'Barra 2', 'Barra Lounge', 2, 11],
            ['B3', 'Lounge Central', 'Barra Lounge', 6, 12],
        ];
        foreach ($tables as $t) {
            $tStmt->execute($t);
        }
    }

    $prodCount = (int)$db->query("SELECT COUNT(*) FROM products")->fetchColumn();
    if ($prodCount === 0) {
        $pStmt = $db->prepare("
            INSERT INTO products (code, name, category, presentation, prep_station, track_stock, is_available, description, stock_initial, stock_current, stock_min, cost_price, sale_price, image_url)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, '')
        ");
        $products = [
            ['PF-01', 'Plato Especial de la Casa', 'Platos Fuertes & Parrilla', 'Plato Individual', 'Cocina', 0, 'Proteína a la parrilla con arroz, papas rústicas y ensalada fresca.', 0, 0, 5, 19500, 46000],
            ['PF-02', 'Churrasco a la Parrilla 350g', 'Platos Fuertes & Parrilla', 'Plato 350g', 'Cocina', 0, 'Corte premium sellado al carbón con chimichurri artesanal y guarnición.', 0, 0, 5, 24000, 54000],
            ['PF-03', 'Pechuga Gratinada en Salsa', 'Platos Fuertes & Parrilla', 'Plato Individual', 'Cocina', 0, 'Filete de pechuga a la plancha con queso fundido y champiñones.', 0, 0, 5, 16000, 38000],
            ['PF-04', 'Hamburguesa Artesanal Doble', 'Platos Fuertes & Parrilla', 'Combo + Papas', 'Cocina', 0, 'Pan brioche, doble carne 150g, queso cheddar, tocineta y salsa de la casa.', 0, 0, 5, 14500, 34000],
            ['PM-01', 'Filete de Pescado al Ajillo', 'Pescados & Mariscos', 'Plato Individual', 'Cocina', 0, 'Filete fresco en mantequilla de ajo, arroz cremoso y patacones.', 0, 0, 5, 21000, 48000],
            ['PM-02', 'Ceviche Clásico de Camarón', 'Pescados & Mariscos', 'Copa 300g', 'Cocina', 0, 'Camarones marinados en limón, cebolla morada, cilantro y galletas saladas.', 0, 0, 5, 18000, 42000],
            ['PM-03', 'Cazuela Mixta de Mariscos', 'Pescados & Mariscos', 'Cazuela 450g', 'Cocina', 0, 'Crema especiada de mariscos acompañada de arroz blanco y tostadas.', 0, 0, 5, 25000, 56000],
            ['EN-01', 'Patacones con Hogao y Guacamole', 'Entradas & Para Compartir', 'Porción x5', 'Cocina', 0, 'Crocantes de plátano verde con guacamole fresco y salsa criolla.', 0, 0, 5, 7000, 18000],
            ['EN-02', 'Empanadas Artesanales Mixtas', 'Entradas & Para Compartir', 'Porción x6', 'Cocina', 0, 'Crocantes rellenas de carne desmechada con ají casero.', 0, 0, 5, 7500, 19000],
            ['EN-03', 'Tabla Mixta Para Compartir', 'Entradas & Para Compartir', 'Tabla 2-3 Pax', 'Cocina', 0, 'Selección de cortes, chorizo artesanal, papa criolla y salsas.', 0, 0, 5, 26000, 58000],
            ['CO-01', 'Mojito Clásico Hierbabuena', 'Cócteles & Micheladas', 'Vaso 12oz', 'Barra', 0, 'Ron blanco, hierbabuena fresca, zumo de limón y soda.', 0, 0, 5, 8500, 26000],
            ['CO-02', 'Margarita de Limón / Mango', 'Cócteles & Micheladas', 'Copa', 'Barra', 0, 'Tequila reposado, triple sec y borde escarchado con sal cítrica.', 0, 0, 5, 9500, 28000],
            ['CO-03', 'Piña Colada Cremosa', 'Cócteles & Micheladas', 'Copa Grande', 'Barra', 0, 'Ron añejo, crema de coco y piña natural batida.', 0, 0, 5, 9000, 27000],
            ['CO-04', 'Michelada Clásica Limón y Sal', 'Cócteles & Micheladas', 'Adición Copa', 'Barra', 0, 'Preparación en copa escarchada con limón fresco y tajín.', 0, 0, 5, 1800, 6000],
            ['CV-01', 'Cerveza Club Colombia Dorada 330ml', 'Cervezas', 'Botella 330ml', 'Barra', 1, 'Cerveza premium nacional bien fría.', 120, 114, 24, 3400, 9000],
            ['CV-02', 'Cerveza Corona Extra 355ml', 'Cervezas', 'Botella 355ml', 'Barra', 1, 'Cerveza importada con rodaja de limón.', 96, 90, 24, 4800, 12000],
            ['CV-03', 'Cerveza Águila / Poker 330ml', 'Cervezas', 'Botella 330ml', 'Barra', 1, 'Cerveza tradicional nacional bien fría.', 120, 118, 24, 2900, 8000],
            ['CV-04', 'Balde x6 Cervezas Nacionales', 'Cervezas', 'Balde x6 uds', 'Barra', 1, '6 cervezas bien frías servidas en hielera.', 25, 24, 6, 19500, 48000],
            ['BE-01', 'Limonada de Coco Natural', 'Bebidas & Jugos', 'Vaso 14oz', 'Barra', 0, 'Zumo de limón fresco batido con crema de coco y hielo.', 0, 0, 5, 4200, 14000],
            ['BE-02', 'Jugo Natural en Agua o Leche', 'Bebidas & Jugos', 'Vaso 14oz', 'Barra', 0, 'Fruta de temporada: maracuyá, mango, lulo o fresa.', 0, 0, 5, 3200, 11000],
            ['BE-03', 'Gaseosa / Agua con Gas 400ml', 'Bebidas & Jugos', 'Botella 400ml', 'Barra', 1, 'Bebida refrescante helada.', 80, 76, 18, 2400, 6500],
            ['BE-04', 'Agua Purificada Sin Gas 600ml', 'Bebidas & Jugos', 'Botella 600ml', 'Barra', 1, 'Botella fría sellada.', 90, 88, 20, 1500, 5000],
            ['LI-01', 'Media Botella Ron Añejo 375ml', 'Licores & Botellas', 'Botella 375ml', 'Barra', 1, 'Incluye hielo y acompañamiento básico.', 18, 17, 4, 34000, 78000],
            ['LI-02', 'Botella Aguardiente Sin Azúcar 750ml', 'Licores & Botellas', 'Botella 750ml', 'Barra', 1, 'Botella sellada con servicio de copas.', 16, 15, 4, 48000, 110000],
            ['PO-01', 'Flan de Caramelo Casero', 'Postres & Adiciones', 'Porción', 'Cocina', 0, 'Postre artesanal horneado con salsa de caramelo.', 0, 0, 5, 4500, 14000],
            ['PO-02', 'Porción de Papas Rústicas / Arroz', 'Postres & Adiciones', 'Adición', 'Cocina', 0, 'Guarnición adicional caliente.', 0, 0, 5, 2500, 8000],
        ];
        foreach ($products as $p) {
            $pStmt->execute($p);
        }
    }

    $crCount = (int)$db->query("SELECT COUNT(*) FROM cash_registers")->fetchColumn();
    if ($crCount === 0) {
        $db->exec("
            INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
            VALUES (datetime('now', 'localtime', '-3 hours'), 'Carlos Mendoza (Caja)', 250000, 'ABIERTA', 'Turno inicial operativo');
        ");
        $crId = (int)$db->lastInsertId();

        $db->exec("
            INSERT INTO audit_logs (timestamp, user_id, username, user_fullname, user_role, action, module, details, ip_address, status, event_type, metadata_json)
            VALUES
            (datetime('now', 'localtime', '-3 hours'), 2, 'cajero', 'Carlos Mendoza (Caja)', 'vendedor', 'APERTURA_CAJA', 'Caja', 'Apertura Turno #{$crId} por Carlos Mendoza (Caja) • Base inicial: $250,000 COP', '127.0.0.1', 'EXITOSO', 'APERTURA', '{\"register_id\":{$crId},\"initial_cash\":250000}');
        ");
    }
}
