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
                ensureProtectedSupportUser($db);
                ensureColumnExists($db, 'users', 'secret_pin_hash', "TEXT NOT NULL DEFAULT ''");
    ensureColumnExists($db, 'sales', 'billing_type', "TEXT NOT NULL DEFAULT 'consumidor'");
    ensureColumnExists($db, 'sales', 'billing_name', "TEXT NOT NULL DEFAULT ''");
    ensureColumnExists($db, 'sales', 'billing_doc', "TEXT NOT NULL DEFAULT ''");
    ensureColumnExists($db, 'sales', 'billing_address', "TEXT NOT NULL DEFAULT ''");
                ensureColumnExists($db, 'sales', 'billing_type', "TEXT NOT NULL DEFAULT 'consumidor'");
                ensureColumnExists($db, 'sales', 'billing_name', "TEXT NOT NULL DEFAULT ''");
                ensureColumnExists($db, 'sales', 'billing_doc', "TEXT NOT NULL DEFAULT ''");
                ensureColumnExists($db, 'sales', 'billing_address', "TEXT NOT NULL DEFAULT ''");
                ensureDefaultCookUser($db);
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

    $db->exec("INSERT OR IGNORE INTO sync_meta (key, version, updated_at) VALUES ('global', 1, datetime('now', '-5 hours'));");
    seedDefaultPosSettings($db, false);
    seedInitialCatalogAndData($db);
    ensureProtectedSupportUser($db);
    ensureColumnExists($db, 'users', 'secret_pin_hash', "TEXT NOT NULL DEFAULT ''");
    ensureDefaultCookUser($db);
    $initialized = true;
}

function ensureDefaultCookUser(PDO $db): void {
    $chk = $db->prepare("SELECT id FROM users WHERE LOWER(username) = 'cocinero'");
    $chk->execute();
    if (!$chk->fetch()) {
        $st = $db->prepare("INSERT INTO users (username, password_hash, full_name, role, is_active) VALUES (?, ?, ?, 'cocinero', 1)");
        $st->execute(['cocinero', password_hash('cocinero123', PASSWORD_BCRYPT), 'Cocina Principal (KDS)']);
    }
}

function ensureProtectedSupportUser(PDO $db): void {
    $chk = $db->prepare("SELECT id FROM users WHERE LOWER(username) = 'soportelonet'");
    $chk->execute();
    if (!$chk->fetch()) {
        $st = $db->prepare("INSERT INTO users (username, password_hash, full_name, role, is_active) VALUES (?, ?, ?, 'superadmin', 1)");
        $st->execute(['soportelonet', password_hash('LoNet#Soporte2026', PASSWORD_BCRYPT), 'Soporte LoNet Solutions']);
    }
}

function seedDefaultPosSettings(PDO $db, bool $overwrite = false): void {
    $defaultSettings = [
        'business_name' => 'Fredy Burguer',
        'business_subtitle' => 'Lo Más Exótico del Sabor a Cada Mordida',
        'business_handle' => '@fredyburguer',
        'business_nit' => '',
        'business_address' => 'Servicio en Mesa & Domicilios • Colombia',
        'business_phone' => '311 796 2520 / 323 418 6668',
        'business_footer' => '¡Gracias por tu compra! Fredy Burguer — Siempre con la mejor energía.',
        'business_logo_url' => '',
        'business_sector' => 'restaurante',
        'enable_tables' => '1',
        'enable_kds' => '1',
        'enable_waiters' => '1',
        'default_landing_tab' => 'tables',
        'ticket_prefix' => 'FB',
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
        ? "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', '-5 hours')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', '-5 hours')"
        : "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', '-5 hours'))";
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
            // Hamburguesas
            ['HAM-01', 'Hamburguesa Sencilla', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, carne, jamón, tocineta, salsa, verdura, cebolla caramelizada, pepinillos, ripio y queso.', 0, 0, 5, 6500, 16000],
            ['HAM-02', 'Hamburguesa Sencilla de Pollo', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, pechuga, jamón, tocineta, salsa, verdura, cebolla caramelizada, pepinillos, ripio y queso.', 0, 0, 5, 7200, 18000],
            ['HAM-03', 'Hamburguesa Doble Carne', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, doble carne, jamón, tocineta, verdura, pepinillos, ripio, mozzarella y queso cheddar.', 0, 0, 5, 9000, 22000],
            ['HAM-04', 'Hamburguesa Triple Carne', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, triple carne, jamón, tocineta, verdura, pepinillos, ripio, mozzarella y queso cheddar.', 0, 0, 5, 10500, 25000],
            ['HAM-05', 'Hamburguesa Mixta', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, carne, pechuga, jamón, tocineta, verdura, cebolla caramelizada, pepinillos, ripio y queso.', 0, 0, 5, 11000, 27000],
            ['HAM-06', 'Hamburguesa Tóxica', 'Hamburguesas', 'Unidad', 'Cocina', 0, 'Pan, carne, pechuga, cerdo, embutido, jamón, tocineta, verdura, cebolla caramelizada, pepinillos, ripio y queso.', 0, 0, 5, 14500, 35000],

            // Perros Calientes
            ['PER-01', 'Perro Sencillo', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente sencillo.', 0, 0, 5, 3200, 8000],
            ['PER-02', 'Perro Súper', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente súper.', 0, 0, 5, 4000, 10000],
            ['PER-03', 'Perro Americano', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente estilo americano.', 0, 0, 5, 6000, 15000],
            ['PER-04', 'Choriperro', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente con chorizo.', 0, 0, 5, 6000, 15000],
            ['PER-05', 'Perro Suizo', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente con salchicha suiza.', 0, 0, 5, 6000, 15000],
            ['PER-06', 'Perro Ranchero', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Perro caliente con salchicha ranchera.', 0, 0, 5, 6000, 15000],
            ['PER-07', 'Choriperro Mega Especial', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Pan, chorizo, pollo, verdura, ripio, queso y tocineta.', 0, 0, 5, 8000, 20000],
            ['PER-08', 'Choricarne', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Pan, chorizo, carne, verdura, ripio, queso y tocineta.', 0, 0, 5, 8000, 20000],
            ['PER-09', 'Perro Salvaje', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Embutido, carne, pollo, cebolla caramelizada, verdura, ripio, queso y tocineta.', 0, 0, 5, 10000, 25000],
            ['PER-10', 'Perro Lobo', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta.', 0, 0, 5, 14000, 35000],
            ['PER-11', 'Perro King Kong', 'Perros Calientes', 'Unidad', 'Cocina', 0, 'Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cerdo, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta.', 0, 0, 5, 20000, 50000],
            ['PER-12', 'Perro Transcaribe', 'Perros Calientes', 'Unidad Familiar', 'Cocina', 0, '¡El más grande! Pan, salchicha ranchera, suiza, embutidos, pollo, carne, cebolla caramelizada, pepinillos agridulces, mozzarella y tocineta.', 0, 0, 5, 26000, 65000],

            // Salchipapas
            ['SAL-01', 'Salchipapa Sencilla', 'Salchipapas', 'Porción', 'Cocina', 0, 'Salchipapa sencilla.', 0, 0, 5, 4000, 10000],
            ['SAL-02', 'Salchipapa Choributi', 'Salchipapas', 'Porción', 'Cocina', 0, 'Salchipapa con chorizo y butifarra.', 0, 0, 5, 6500, 16000],
            ['SAL-03', 'Salchipapa Mega Full', 'Salchipapas', 'Porción', 'Cocina', 0, 'Salchipapa Mega Full.', 0, 0, 5, 8000, 20000],
            ['SAL-04', 'Salchipapa Ranchera', 'Salchipapas', 'Porción', 'Cocina', 0, 'Salchipapa con salchicha ranchera.', 0, 0, 5, 8000, 20000],
            ['SAL-05', 'Salchipapa Suiza', 'Salchipapas', 'Porción', 'Cocina', 0, 'Salchipapa con salchicha suiza.', 0, 0, 5, 8000, 20000],
            ['SAL-06', 'Salchipapa Fredyburger', 'Salchipapas', 'Porción Especial', 'Cocina', 0, 'Salchipapa especial de la casa Fredyburger.', 0, 0, 5, 12000, 30000],

            // Desgranados
            ['DES-01', 'Desgranado Sencillo', 'Desgranados', 'Porción', 'Cocina', 0, 'Desgranado sencillo.', 0, 0, 5, 6000, 15000],
            ['DES-02', 'Desgranado Florida (Carne o Pollo)', 'Desgranados', 'Porción', 'Cocina', 0, 'Desgranado Florida con carne o pollo.', 0, 0, 5, 10000, 25000],
            ['DES-03', 'Desgranado Manhattan (Mixto)', 'Desgranados', 'Porción', 'Cocina', 0, 'Desgranado Manhattan mixto.', 0, 0, 5, 12000, 30000],
            ['DES-04', 'Desgranado Exótico (Con Papa Francesa)', 'Desgranados', 'Porción Especial', 'Cocina', 0, 'Desgranado Exótico acompañado con papa francesa.', 0, 0, 5, 16000, 40000],
            ['DES-05', 'Desgranado Fredyburger (Trifásico + Papa Francesa)', 'Desgranados', 'Porción Familiar', 'Cocina', 0, 'Desgranado Fredyburger trifásico con papa francesa.', 0, 0, 5, 20000, 50000],

            // Patacones
            ['PAT-01', 'Patacón Sencillo', 'Patacones', 'Porción', 'Cocina', 0, 'Patacón sencillo.', 0, 0, 5, 4000, 10000],
            ['PAT-02', 'Patacón Burger', 'Patacones', 'Porción', 'Cocina', 0, 'Patacón Burger.', 0, 0, 5, 4800, 12000],
            ['PAT-03', 'Patacón con Todo', 'Patacones', 'Porción', 'Cocina', 0, 'Patacón con todo.', 0, 0, 5, 6800, 17000],
            ['PAT-04', 'Patacón Salvaje', 'Patacones', 'Porción', 'Cocina', 0, 'Patacón Salvaje.', 0, 0, 5, 10000, 25000],
            ['PAT-05', 'Patacón Burger Extraordinario', 'Patacones', 'Porción', 'Cocina', 0, 'Patacón Burger Extraordinario.', 0, 0, 5, 10000, 25000],
            ['PAT-06', 'Patacón con Morro', 'Patacones', 'Porción Especial', 'Cocina', 0, 'Patacón con Morro.', 0, 0, 5, 14000, 35000],
            ['PAT-07', 'Patacón Fredyburger', 'Patacones', 'Porción Especial', 'Cocina', 0, 'Patacón, carne burger, cerdo, pollo, carne desmechada, lechuga, cebolla, pepinillos, ripio, mozzarella y cheddar.', 0, 0, 5, 14000, 35000],

            // Arepas
            ['ARE-01', 'Arepa Sencilla', 'Arepas', 'Unidad', 'Cocina', 0, 'Arepa sencilla.', 0, 0, 5, 4800, 12000],
            ['ARE-02', 'Arepa Combinada Plus con Morro', 'Arepas', 'Unidad', 'Cocina', 0, 'Arepa combinada Plus con Morro.', 0, 0, 5, 6800, 17000],
            ['ARE-03', 'Arepa Marciano', 'Arepas', 'Unidad', 'Cocina', 0, 'Arepa Marciano.', 0, 0, 5, 8800, 22000],
            ['ARE-04', 'Arepa Fredyburger Burladísimo', 'Arepas', 'Unidad Especial', 'Cocina', 0, 'Arepa especial Fredyburger Burladísimo.', 0, 0, 5, 11200, 28000],

            // Picadas
            ['PIC-01', 'Picada Sencilla Personal (Pollo o Carne)', 'Picadas', 'Personal', 'Cocina', 0, 'Picada sencilla personal de pollo o carne.', 0, 0, 5, 7200, 18000],
            ['PIC-02', 'Picada Fredyburger Especial', 'Picadas', 'Especial', 'Cocina', 0, 'Picada Fredyburger Especial.', 0, 0, 5, 8800, 22000],
            ['PIC-03', 'Picada Mixta', 'Picadas', 'Para Compartir', 'Cocina', 0, 'Picada Mixta.', 0, 0, 5, 12000, 30000],
            ['PIC-04', 'Picada Salvaje', 'Picadas', 'Para Compartir', 'Cocina', 0, 'Picada Salvaje.', 0, 0, 5, 16000, 40000],
            ['PIC-05', 'Picada Fredyburger Familiar', 'Picadas', 'Familiar', 'Cocina', 0, 'Picada Fredyburger Familiar.', 0, 0, 5, 20000, 50000],
            ['PIC-06', 'Picada Plus con Morro', 'Picadas', 'Familiar Plus', 'Cocina', 0, 'Papa francesa, chorizo, butifarra, pollo, carne, cerdo, verdura, ripio, mozzarella, cebolla caramelizada, pepinillos y tocineta.', 0, 0, 5, 32000, 80000],

            // Asados
            ['ASA-01', 'Asado de Cerdo', 'Asados', 'Plato', 'Cocina', 0, 'Asado de cerdo.', 0, 0, 5, 8000, 20000],
            ['ASA-02', 'Carne Asada', 'Asados', 'Plato', 'Cocina', 0, 'Carne asada.', 0, 0, 5, 10000, 25000],
            ['ASA-03', 'Asado Mixto', 'Asados', 'Plato', 'Cocina', 0, 'Asado mixto.', 0, 0, 5, 11200, 28000],
            ['ASA-04', 'Asado Trifásico "Lindo Lindo"', 'Asados', 'Plato Especial', 'Cocina', 0, 'Asado trifásico Lindo Lindo.', 0, 0, 5, 14000, 35000],

            // Jugos & Bebidas (Jugos Plus con Morro + Milo)
            ['JUG-01', 'Jugo de Mora (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de mora en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-02', 'Jugo de Platanito (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de platanito en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-03', 'Jugo de Maracuyá (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de maracuyá en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-04', 'Jugo de Lulo (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de lulo en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-05', 'Jugo de Tomate de Árbol (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de tomate de árbol en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-06', 'Jugo de Piña (En Agua)', 'Jugos & Bebidas', 'Vaso en Agua', 'Barra', 0, 'Jugo natural Plus con Morro de piña en agua.', 0, 0, 5, 1800, 5000],
            ['JUG-07', 'Jugo de Mora (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de mora en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-08', 'Jugo de Platanito (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de platanito en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-09', 'Jugo de Maracuyá (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de maracuyá en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-10', 'Jugo de Lulo (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de lulo en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-11', 'Jugo de Tomate de Árbol (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de tomate de árbol en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-12', 'Jugo de Piña (En Leche)', 'Jugos & Bebidas', 'Vaso en Leche', 'Barra', 0, 'Jugo natural Plus con Morro de piña en leche.', 0, 0, 5, 2600, 7000],
            ['JUG-13', 'Jugo de Milo', 'Jugos & Bebidas', 'Vaso Frío', 'Barra', 0, 'Jugo frío de Milo Nestlé.', 0, 0, 5, 2000, 5000],
        ];
        foreach ($products as $p) {
            $pStmt->execute($p);
        }
    }

    $crCount = (int)$db->query("SELECT COUNT(*) FROM cash_registers")->fetchColumn();
    if ($crCount === 0) {
        $db->exec("
            INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
            VALUES (datetime('now', '-8 hours'), 'Carlos Mendoza (Caja)', 250000, 'ABIERTA', 'Turno inicial operativo');
        ");
        $crId = (int)$db->lastInsertId();

        $db->exec("
            INSERT INTO audit_logs (timestamp, user_id, username, user_fullname, user_role, action, module, details, ip_address, status, event_type, metadata_json)
            VALUES
            (datetime('now', '-8 hours'), 2, 'cajero', 'Carlos Mendoza (Caja)', 'vendedor', 'APERTURA_CAJA', 'Caja', 'Apertura Turno #{$crId} por Carlos Mendoza (Caja) • Base inicial: $250,000 COP', '127.0.0.1', 'EXITOSO', 'APERTURA', '{\"register_id\":{$crId},\"initial_cash\":250000}');
        ");
    }
}
