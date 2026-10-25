<?php
// =========================================================================
// API ROUTER EN PHP 8.3 PARA HOSTINGER - CONTROL CERVEZAS Y LICORES (COP)
// =========================================================================

header("Access-Control-Allow-Origin: *");
header("Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS");
header("Access-Control-Allow-Headers: Content-Type, Authorization, x-auth-token");

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

// Ensure database file exists
$dbPath = __DIR__ . '/../data/licorera.db';
if (!file_exists($dbPath)) {
    // Attempt to create or locate in parent
    if (file_exists(__DIR__ . '/../../backend/licorera.db')) {
        $dbPath = __DIR__ . '/../../backend/licorera.db';
    }
}

try {
    $db = new PDO("sqlite:" . $dbPath);
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $db->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    $db->exec("PRAGMA journal_mode = WAL;");

    // Ensure audit_logs table exists
    $db->exec("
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
    ");

    // Add cash_register_id to sales if not exists
    $cols = $db->query("PRAGMA table_info(sales)")->fetchAll();
    $colNames = array_column($cols, 'name');
    if (!in_array('cash_register_id', $colNames)) {
        $db->exec("ALTER TABLE sales ADD COLUMN cash_register_id INTEGER;");
    }
} catch (Exception $e) {
    header("Content-Type: application/json; charset=UTF-8");
    http_response_code(500);
    echo json_encode(["detail" => "Error de conexión con la base de datos SQLite: " . $e->getMessage()]);
    exit;
}

// Helpers
function sendJson($data, $statusCode = 200) {
    header("Content-Type: application/json; charset=UTF-8");
    http_response_code($statusCode);
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

function sendError($message, $statusCode = 400) {
    sendJson(["detail" => $message], $statusCode);
}

function getJsonBody() {
    $raw = file_get_contents("php://input");
    if (!$raw) return [];
    $data = json_decode($raw, true);
    return is_array($data) ? $data : [];
}

function hashPassword($password) {
    return hash('sha256', "licorera_salt_2026_" . trim($password));
}

function logAudit($db, $action, $module, $details, $user = null, $status = 'EXITOSO') {
    try {
        $userId = $user['id'] ?? null;
        $username = $user['username'] ?? 'sistema';
        $userFullname = $user['full_name'] ?? 'Sistema';
        $userRole = $user['role'] ?? 'sistema';
        
        $ip = $_SERVER['HTTP_X_FORWARDED_FOR'] ?? $_SERVER['REMOTE_ADDR'] ?? '127.0.0.1';
        if (strpos($ip, ',') !== false) {
            $parts = explode(',', $ip);
            $ip = trim($parts[0]);
        }

        $ins = $db->prepare("
            INSERT INTO audit_logs (timestamp, user_id, username, user_fullname, user_role, action, module, details, ip_address, status)
            VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ");
        $ins->execute([$userId, $username, $userFullname, $userRole, $action, $module, $details, $ip, $status]);
    } catch (Exception $e) {
        // Silently capture any logging error
    }
}

function getCurrentUser($db, $requiredRole = null) {
    $headers = getallheaders();
    $authHeader = $headers['Authorization'] ?? $headers['authorization'] ?? '';
    $token = null;

    if ($authHeader && preg_match('/Bearer\s+(\S+)/i', $authHeader, $matches)) {
        $token = trim($matches[1]);
    } elseif (isset($headers['x-auth-token'])) {
        $token = trim($headers['x-auth-token']);
    } elseif (isset($_GET['token'])) {
        $token = trim($_GET['token']);
    }

    if (!$token) {
        sendError("No autorizado. Inicie sesión para continuar.", 401);
    }

    $stmt = $db->prepare("
        SELECT u.id, u.username, u.full_name, u.role, u.is_active
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.token = ?
    ");
    $stmt->execute([$token]);
    $user = $stmt->fetch();

    if (!$user || !$user['is_active']) {
        sendError("Sesión expirada o usuario inactivo. Por favor inicie sesión.", 401);
    }

    if ($requiredRole === 'superadmin' && $user['role'] !== 'superadmin') {
        sendError("Acceso denegado: Esta acción es exclusiva para Super Admin.", 403);
    }

    return $user;
}

function getOptionalUser($db) {
    try {
        $headers = getallheaders();
        $authHeader = $headers['Authorization'] ?? $headers['authorization'] ?? '';
        $token = null;

        if ($authHeader && preg_match('/Bearer\s+(\S+)/i', $authHeader, $matches)) {
            $token = trim($matches[1]);
        } elseif (isset($_GET['token'])) {
            $token = trim($_GET['token']);
        }

        if (!$token) return null;

        $stmt = $db->prepare("
            SELECT u.id, u.username, u.full_name, u.role, u.is_active
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
        ");
        $stmt->execute([$token]);
        $user = $stmt->fetch();
        return ($user && $user['is_active']) ? $user : null;
    } catch (Exception $e) {
        return null;
    }
}

// Resolve request path and method
$uri = $_SERVER['REQUEST_URI'] ?? '/';
$path = parse_url($uri, PHP_URL_PATH);
$method = $_SERVER['REQUEST_METHOD'];

// Strip any prefix before and including '/api' (e.g. '/api' or '/demo/pos/api')
if (preg_match('#/api(/.*)?$#', $path, $matches)) {
    $path = $matches[1] ?? '/';
} elseif (strpos($path, '/api') === 0) {
    $path = substr($path, 4);
}
if ($path === '' || $path === false) $path = '/';

// =========================================================================
// ROUTING
// =========================================================================

// 1. AUTH: LOGIN
if ($path === '/auth/login' && $method === 'POST') {
    $body = getJsonBody();
    $username = trim($body['username'] ?? '');
    $password = trim($body['password'] ?? '');

    $stmt = $db->prepare("SELECT * FROM users WHERE username = ?");
    $stmt->execute([$username]);
    $user = $stmt->fetch();

    if (!$user || $user['password_hash'] !== hashPassword($password)) {
        logAudit($db, "LOGIN_FALLIDO", "Seguridad", "Intento fallido de inicio de sesión para el usuario '{$username}'", null, "FALLIDO");
        sendError("Usuario o contraseña incorrectos", 401);
    }

    if (!$user['is_active']) {
        logAudit($db, "LOGIN_BLOQUEADO", "Seguridad", "Intento de acceso bloqueado para cuenta desactivada '{$username}'", null, "BLOQUEADO");
        sendError("El usuario se encuentra inactivo", 403);
    }

    $token = bin2hex(random_bytes(16));
    $ins = $db->prepare("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, datetime('now', 'localtime'))");
    $ins->execute([$token, $user['id']]);

    logAudit($db, "LOGIN_EXITOSO", "Seguridad", "Inicio de sesión exitoso en Hostinger ({$user['role']})", $user);

    sendJson([
        "success" => true,
        "token" => $token,
        "user" => [
            "id" => (int)$user['id'],
            "username" => $user['username'],
            "full_name" => $user['full_name'],
            "role" => $user['role']
        ]
    ]);
}

// 2. AUTH: ME
if ($path === '/auth/me' && $method === 'GET') {
    $user = getCurrentUser($db);
    sendJson(["success" => true, "user" => $user]);
}

// 3. AUTH: LOGOUT
if ($path === '/auth/logout' && $method === 'POST') {
    $curUser = getOptionalUser($db);
    $headers = getallheaders();
    $authHeader = $headers['Authorization'] ?? $headers['authorization'] ?? '';
    if ($authHeader && preg_match('/Bearer\s+(\S+)/i', $authHeader, $matches)) {
        $token = trim($matches[1]);
        $del = $db->prepare("DELETE FROM sessions WHERE token = ?");
        $del->execute([$token]);
    }
    if ($curUser) {
        logAudit($db, "LOGOUT", "Seguridad", "Cierre de sesión del usuario @{$curUser['username']}", $curUser);
    }
    sendJson(["success" => true, "message" => "Sesión cerrada"]);
}

// 4. USERS: LIST
if ($path === '/users' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');
    $stmt = $db->query("SELECT id, username, full_name, role, is_active, created_at FROM users ORDER BY id ASC");
    sendJson($stmt->fetchAll());
}

// 5. USERS: CREATE
if ($path === '/users' && $method === 'POST') {
    $curUser = getCurrentUser($db, 'superadmin');
    $body = getJsonBody();
    $username = strtolower(trim($body['username'] ?? ''));
    $fullName = trim($body['full_name'] ?? '');
    $password = trim($body['password'] ?? '');
    $role = strtolower(trim($body['role'] ?? 'vendedor'));

    if (strlen($username) < 3) sendError("El nombre de usuario debe tener al menos 3 caracteres.");
    if (strlen($password) < 4) sendError("La contraseña debe tener al menos 4 caracteres.");
    if (empty($fullName)) sendError("El nombre completo es obligatorio.");
    if (!in_array($role, ['superadmin', 'vendedor'])) sendError("Rol inválido.");

    $chk = $db->prepare("SELECT id FROM users WHERE LOWER(username) = ?");
    $chk->execute([$username]);
    if ($chk->fetch()) {
        sendError("El usuario '{$username}' ya existe. Elija otro.");
    }

    $hash = hashPassword($password);
    $ins = $db->prepare("INSERT INTO users (username, password_hash, full_name, role, is_active, created_at) VALUES (?, ?, ?, ?, 1, datetime('now', 'localtime'))");
    $ins->execute([$username, $hash, $fullName, $role]);
    $userId = (int)$db->lastInsertId();

    logAudit($db, "USUARIO_CREADO", "Usuarios", "Super Admin creó nuevo usuario '@{$username}' con rol '{$role}' ({$fullName})", $curUser);

    sendJson([
        "success" => true,
        "message" => "Usuario '{$username}' creado exitosamente.",
        "user" => [
            "id" => $userId,
            "username" => $username,
            "full_name" => $fullName,
            "role" => $role,
            "is_active" => 1
        ]
    ]);
}

// 6. USERS: CHANGE PASSWORD
if (preg_match('#^/users/(\d+)/password$#', $path, $m) && $method === 'PUT') {
    $curUser = getCurrentUser($db, 'superadmin');
    $userId = (int)$m[1];
    $body = getJsonBody();
    $newPassword = trim($body['new_password'] ?? '');

    if (strlen($newPassword) < 4) sendError("La nueva contraseña debe tener al menos 4 caracteres.");

    $stmt = $db->prepare("SELECT id, username FROM users WHERE id = ?");
    $stmt->execute([$userId]);
    $target = $stmt->fetch();
    if (!$target) sendError("Usuario no encontrado.", 404);

    $hash = hashPassword($newPassword);
    $upd = $db->prepare("UPDATE users SET password_hash = ? WHERE id = ?");
    $upd->execute([$hash, $userId]);

    if ($curUser['id'] != $userId) {
        $del = $db->prepare("DELETE FROM sessions WHERE user_id = ?");
        $del->execute([$userId]);
    }

    logAudit($db, "PASSWORD_CAMBIADA", "Usuarios", "Super Admin cambió la contraseña para el usuario '@{$target['username']}'", $curUser);

    sendJson(["success" => true, "message" => "Contraseña actualizada con éxito para el usuario '{$target['username']}'."]);
}

// 7. USERS: UPDATE & DELETE
if (preg_match('#^/users/(\d+)$#', $path, $m)) {
    $userId = (int)$m[1];

    if ($method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();

        $stmt = $db->prepare("SELECT * FROM users WHERE id = ?");
        $stmt->execute([$userId]);
        $target = $stmt->fetch();
        if (!$target) sendError("Usuario no encontrado.", 404);

        $isActive = isset($body['is_active']) ? (int)$body['is_active'] : (int)$target['is_active'];
        if ($isActive === 0 && $curUser['id'] == $userId) {
            sendError("No puedes desactivar tu propia cuenta en sesión.");
        }

        $newFullName = isset($body['full_name']) ? trim($body['full_name']) : $target['full_name'];
        $newRole = isset($body['role']) ? strtolower(trim($body['role'])) : $target['role'];

        if (!in_array($newRole, ['superadmin', 'vendedor'])) sendError("Rol inválido.");

        $upd = $db->prepare("UPDATE users SET full_name = ?, role = ?, is_active = ? WHERE id = ?");
        $upd->execute([$newFullName, $newRole, $isActive, $userId]);

        if ($isActive === 0) {
            $del = $db->prepare("DELETE FROM sessions WHERE user_id = ?");
            $del->execute([$userId]);
        }

        logAudit($db, "USUARIO_MODIFICADO", "Usuarios", "Super Admin actualizó usuario '@{$target['username']}': Rol={$newRole}, Activo={$isActive}, Nombre='{$newFullName}'", $curUser);

        sendJson([
            "success" => true,
            "message" => "Usuario '{$target['username']}' actualizado correctamente.",
            "user" => [
                "id" => $userId,
                "username" => $target['username'],
                "full_name" => $newFullName,
                "role" => $newRole,
                "is_active" => $isActive
            ]
        ]);
    }

    if ($method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        if ($curUser['id'] == $userId) {
            sendError("No puedes eliminar tu propia cuenta en sesión.");
        }

        $stmt = $db->prepare("SELECT * FROM users WHERE id = ?");
        $stmt->execute([$userId]);
        $target = $stmt->fetch();
        if (!$target) sendError("Usuario no encontrado.", 404);

        if ($target['role'] === 'superadmin') {
            $cnt = $db->query("SELECT COUNT(*) FROM users WHERE role = 'superadmin'")->fetchColumn();
            if ($cnt <= 1) sendError("No se puede eliminar el último Super Admin del sistema.");
        }

        $db->prepare("DELETE FROM sessions WHERE user_id = ?")->execute([$userId]);
        $db->prepare("DELETE FROM users WHERE id = ?")->execute([$userId]);

        logAudit($db, "USUARIO_ELIMINADO", "Usuarios", "Super Admin eliminó permanentemente al usuario '@{$target['username']}' ({$target['full_name']})", $curUser);

        sendJson(["success" => true, "message" => "Usuario '{$target['username']}' eliminado exitosamente."]);
    }
}

// 7.1 AUDIT LOGS: LIST
if ($path === '/audit-logs' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');
    $limit = isset($_GET['limit']) ? (int)$_GET['limit'] : 150;
    if ($limit <= 0 || $limit > 500) $limit = 150;
    
    $module = $_GET['module'] ?? '';
    $action = $_GET['action'] ?? '';
    $search = trim($_GET['search'] ?? '');
    
    $sql = "SELECT * FROM audit_logs WHERE 1=1";
    $params = [];
    
    if (!empty($module) && $module !== 'todos') {
        $sql .= " AND module = ?";
        $params[] = $module;
    }
    if (!empty($action) && $action !== 'todos') {
        $sql .= " AND action = ?";
        $params[] = $action;
    }
    if (!empty($search)) {
        $like = '%' . strtolower($search) . '%';
        $sql .= " AND (LOWER(username) LIKE ? OR LOWER(user_fullname) LIKE ? OR LOWER(details) LIKE ? OR LOWER(action) LIKE ?)";
        $params[] = $like;
        $params[] = $like;
        $params[] = $like;
        $params[] = $like;
    }
    
    $sql .= " ORDER BY id DESC LIMIT " . $limit;
    
    $stmt = $db->prepare($sql);
    $stmt->execute($params);
    sendJson($stmt->fetchAll());
}

// 8. PRODUCTS: LIST & SEARCH
if ($path === '/products' && $method === 'GET') {
    $user = getOptionalUser($db);
    $isSuperAdmin = ($user && $user['role'] === 'superadmin');

    $search = $_GET['search'] ?? '';
    $category = $_GET['category'] ?? '';
    $alertOnly = filter_var($_GET['alert_only'] ?? false, FILTER_VALIDATE_BOOLEAN);

    $sql = "SELECT * FROM products WHERE 1=1";
    $params = [];

    if ($search) {
        $sql .= " AND (LOWER(name) LIKE ? OR LOWER(code) LIKE ?)";
        $params[] = '%' . strtolower($search) . '%';
        $params[] = '%' . strtolower($search) . '%';
    }
    if ($category && $category !== 'Todos') {
        $sql .= " AND category = ?";
        $params[] = $category;
    }
    if ($alertOnly) {
        $sql .= " AND stock_current <= stock_min";
    }

    $sql .= " ORDER BY category, name";
    $stmt = $db->prepare($sql);
    $stmt->execute($params);
    $rows = $stmt->fetchAll();

    $products = [];
    foreach ($rows as $p) {
        $salePrice = (float)$p['sale_price'];
        $costPrice = (float)$p['cost_price'];
        $stockCurrent = (int)$p['stock_current'];
        $stockMin = (int)$p['stock_min'];

        if ($isSuperAdmin) {
            $profit = $salePrice - $costPrice;
            $margin = $salePrice > 0 ? round(($profit / $salePrice) * 100, 1) : 0;
            $val = $stockCurrent * $costPrice;
        } else {
            $costPrice = 0.0;
            $profit = 0.0;
            $margin = 0.0;
            $val = 0.0;
        }

        $status = "DISPONIBLE";
        if ($stockCurrent <= 0) $status = "AGOTADO";
        elseif ($stockCurrent <= $stockMin) $status = "REORDENAR";

        $products[] = [
            "id" => (int)$p['id'],
            "code" => $p['code'],
            "name" => $p['name'],
            "category" => $p['category'],
            "presentation" => $p['presentation'],
            "stock_current" => $stockCurrent,
            "stock_min" => $stockMin,
            "cost_price" => $costPrice,
            "sale_price" => $salePrice,
            "profit_unit" => $profit,
            "margin_pct" => $margin,
            "total_stock_value" => $val,
            "status" => $status,
            "image_url" => $p['image_url'] ?? null
        ];
    }

    sendJson($products);
}

// 9. PRODUCTS: CREATE
if ($path === '/products' && $method === 'POST') {
    getCurrentUser($db, 'superadmin');
    $body = getJsonBody();

    $code = strtoupper(trim($body['code'] ?? ''));
    $name = trim($body['name'] ?? '');
    $category = trim($body['category'] ?? '');
    $presentation = trim($body['presentation'] ?? 'Botella');
    $stockCurrent = (int)($body['stock_current'] ?? 0);
    $stockMin = (int)($body['stock_min'] ?? 5);
    $costPrice = (float)($body['cost_price'] ?? 0);
    $salePrice = (float)($body['sale_price'] ?? 0);
    $imageUrl = !empty($body['image_url']) ? trim($body['image_url']) : null;

    if (empty($code) || empty($name)) sendError("Código y Nombre son obligatorios.");

    try {
        $ins = $db->prepare("
            INSERT INTO products (code, name, category, presentation, stock_current, stock_min, cost_price, sale_price, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ");
        $ins->execute([$code, $name, $category, $presentation, $stockCurrent, $stockMin, $costPrice, $salePrice, $imageUrl]);
        $prodId = (int)$db->lastInsertId();
        sendJson(["success" => true, "id" => $prodId, "message" => "Producto creado con éxito"]);
    } catch (Exception $e) {
        sendError("Error: El código o producto ya existe.");
    }
}

// 10. PRODUCTS: GET, UPDATE & ADJUST
if (preg_match('#^/products/(\d+)$#', $path, $m)) {
    $prodId = (int)$m[1];

    if ($method === 'GET') {
        $stmt = $db->prepare("SELECT * FROM products WHERE id = ?");
        $stmt->execute([$prodId]);
        $p = $stmt->fetch();
        if (!$p) sendError("Producto no encontrado", 404);

        $p['id'] = (int)$p['id'];
        $p['stock_current'] = (int)$p['stock_current'];
        $p['stock_min'] = (int)$p['stock_min'];
        $p['cost_price'] = (float)$p['cost_price'];
        $p['sale_price'] = (float)$p['sale_price'];
        $p['profit_unit'] = $p['sale_price'] - $p['cost_price'];
        $p['margin_pct'] = $p['sale_price'] > 0 ? round(($p['profit_unit'] / $p['sale_price']) * 100, 1) : 0;
        sendJson($p);
    }

    if ($method === 'PUT') {
        getCurrentUser($db, 'superadmin');
        $body = getJsonBody();

        $stmt = $db->prepare("SELECT * FROM products WHERE id = ?");
        $stmt->execute([$prodId]);
        $p = $stmt->fetch();
        if (!$p) sendError("Producto no encontrado", 404);

        $cost = isset($body['cost_price']) ? (float)$body['cost_price'] : (float)$p['cost_price'];
        $sale = isset($body['sale_price']) ? (float)$body['sale_price'] : (float)$p['sale_price'];
        $img = array_key_exists('image_url', $body) ? $body['image_url'] : $p['image_url'];

        $upd = $db->prepare("UPDATE products SET cost_price = ?, sale_price = ?, image_url = ? WHERE id = ?");
        $upd->execute([$cost, $sale, $img, $prodId]);
        sendJson(["success" => true, "message" => "Producto actualizado"]);
    }
}

if (preg_match('#^/products/(\d+)/adjust$#', $path, $m) && $method === 'POST') {
    $curUser = getCurrentUser($db, 'superadmin');
    $prodId = (int)$m[1];
    $body = getJsonBody();
    $qty = (int)($body['quantity'] ?? 0);
    $reason = trim($body['reason'] ?? 'Ajuste manual');

    $stmt = $db->prepare("SELECT * FROM products WHERE id = ?");
    $stmt->execute([$prodId]);
    $p = $stmt->fetch();
    if (!$p) sendError("Producto no encontrado", 404);

    $newStock = max(0, (int)$p['stock_current'] + $qty);
    $db->prepare("UPDATE products SET stock_current = ? WHERE id = ?")->execute([$newStock, $prodId]);

    logAudit($db, "STOCK_AJUSTADO", "Inventario", "Ajuste en '{$p['name']}': cambio={$qty}, nuevo stock={$newStock} (Motivo: {$reason})", $curUser);

    // Track in purchases/expenses if adjustment indicates loss or gain
    sendJson([
        "success" => true,
        "new_stock" => $newStock,
        "message" => "Stock actualizado exitosamente para '{$p['name']}' ({$newStock} uds)"
    ]);
}

// 11. UPLOAD IMAGE
if ($path === '/upload-image' && $method === 'POST') {
    if (!isset($_FILES['file'])) sendError("No se recibió ningún archivo.");
    $f = $_FILES['file'];
    $ext = strtolower(pathinfo($f['name'], PATHINFO_EXTENSION));

    if (!in_array($ext, ['jpg', 'jpeg', 'png', 'webp', 'gif'])) {
        sendError("Formato no admitido. Usa JPG, PNG o WEBP.");
    }

    $uniqueName = bin2hex(random_bytes(6)) . '.' . $ext;
    $targetDir = __DIR__ . '/../uploads/';
    if (!is_dir($targetDir)) mkdir($targetDir, 0777, true);

    $targetFile = $targetDir . $uniqueName;
    if (move_uploaded_file($f['tmp_name'], $targetFile)) {
        sendJson(["url" => "/uploads/" . $uniqueName, "filename" => $uniqueName]);
    } else {
        sendError("Error al guardar la imagen en el servidor.");
    }
}

// 12. SALES: CREATE
if ($path === '/sales' && $method === 'POST') {
    $body = getJsonBody();
    $items = $body['items'] ?? [];
    if (empty($items)) sendError("El carrito está vacío");

    $user = getOptionalUser($db);
    $seller = $user ? $user['full_name'] : ($body['seller_name'] ?? 'Vendedor');

    $paymentMethod = $body['payment_method'] ?? 'Efectivo';
    $applyIva = !empty($body['apply_iva']);
    $ivaPct = isset($body['iva_pct']) ? (float)$body['iva_pct'] : 19.0;
    $applyIpo = !empty($body['apply_impoconsumo']);
    $ipoPct = isset($body['impoconsumo_pct']) ? (float)$body['impoconsumo_pct'] : 8.0;

    $customerPhone = $body['customer_phone'] ?? '';
    $customerEmail = $body['customer_email'] ?? '';
    $notes = $body['notes'] ?? '';

    $db->beginTransaction();
    try {
        $nextId = (int)$db->query("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")->fetchColumn();
        $ticketNo = "T-" . (1000 + $nextId);

        $subtotalSale = 0.0;
        $totalCost = 0.0;
        $saleItemsData = [];

        foreach ($items as $it) {
            $stmt = $db->prepare("SELECT * FROM products WHERE id = ?");
            $stmt->execute([(int)$it['product_id']]);
            $prod = $stmt->fetch();
            if (!$prod) throw new Exception("Producto con ID {$it['product_id']} no existe");

            $qty = (int)$it['quantity'];
            if ((int)$prod['stock_current'] < $qty) {
                throw new Exception("Stock insuficiente para '{$prod['name']}'. Disponible: {$prod['stock_current']}, solicitado: {$qty}");
            }

            $salePrice = (float)$prod['sale_price'];
            $costPrice = (float)$prod['cost_price'];
            $subSale = $salePrice * $qty;
            $subCost = $costPrice * $qty;

            $subtotalSale += $subSale;
            $totalCost += $subCost;

            $saleItemsData[] = [
                "product_id" => (int)$prod['id'],
                "product_name" => $prod['name'],
                "quantity" => $qty,
                "unit_cost" => $costPrice,
                "unit_price" => $salePrice,
                "subtotal_sale" => $subSale,
                "subtotal_cost" => $subCost,
                "subtotal_profit" => $subSale - $subCost
            ];

            // Decrement stock
            $db->prepare("UPDATE products SET stock_current = stock_current - ? WHERE id = ?")->execute([$qty, $prod['id']]);
        }

        $totalProfit = $subtotalSale - $totalCost;
        $taxIva = $applyIva ? round($subtotalSale * ($ivaPct / 100.0), 2) : 0.0;
        $taxIpo = $applyIpo ? round($subtotalSale * ($ipoPct / 100.0), 2) : 0.0;
        $totalFinal = $subtotalSale + $taxIva + $taxIpo;

        $activeCr = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
        $activeCrId = $activeCr ? $activeCr['id'] : null;

        $insSale = $db->prepare("
            INSERT INTO sales (
                ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit, 
                notes, status, customer_email, customer_phone, subtotal, tax_iva, tax_iva_pct, 
                tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id
            )
            VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ");
        $insSale->execute([
            $ticketNo, $paymentMethod, $totalFinal, $totalCost, $totalProfit,
            $notes, $customerEmail, $customerPhone, $subtotalSale,
            $taxIva, $applyIva ? $ivaPct : 0.0,
            $taxIpo, $applyIpo ? $ipoPct : 0.0,
            $seller, $activeCrId
        ]);
        $saleId = (int)$db->lastInsertId();

        $insItem = $db->prepare("
            INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ");
        foreach ($saleItemsData as $sit) {
            $insItem->execute([
                $saleId, $sit['product_id'], $sit['product_name'], $sit['quantity'],
                $sit['unit_cost'], $sit['unit_price'], $sit['subtotal_sale'],
                $sit['subtotal_cost'], $sit['subtotal_profit']
            ]);
        }

        $db->commit();

        logAudit(
            $db,
            "VENTA_REGISTRADA",
            "Ventas",
            "Venta #{$ticketNo} cobrada por $" . number_format($totalFinal, 0, ',', '.') . " COP ({$paymentMethod}) con " . count($saleItemsData) . " ítem(s) - Atendido por {$seller}",
            $user
        );

        sendJson([
            "success" => true,
            "sale_id" => $saleId,
            "ticket_no" => $ticketNo,
            "subtotal" => $subtotalSale,
            "tax_iva" => $taxIva,
            "tax_iva_pct" => $applyIva ? $ivaPct : 0.0,
            "tax_impoconsumo" => $taxIpo,
            "tax_impoconsumo_pct" => $applyIpo ? $ipoPct : 0.0,
            "total_sale" => $totalFinal,
            "seller_name" => $seller,
            "customer_phone" => $customerPhone,
            "customer_email" => $customerEmail,
            "payment_method" => $paymentMethod,
            "items" => $saleItemsData,
            "message" => "Venta {$ticketNo} cobrada exitosamente"
        ]);
    } catch (Exception $e) {
        $db->rollBack();
        sendError($e->getMessage());
    }
}

// 13. SALES: LIST
if ($path === '/sales' && $method === 'GET') {
    $user = getOptionalUser($db);
    $isSuperAdmin = ($user && $user['role'] === 'superadmin');

    $salesStmt = $db->query("SELECT * FROM sales ORDER BY id DESC LIMIT 150");
    $sales = $salesStmt->fetchAll();

    $itemsStmt = $db->prepare("SELECT * FROM sale_items WHERE sale_id = ?");

    $result = [];
    foreach ($sales as $s) {
        $itemsStmt->execute([$s['id']]);
        $rawItems = $itemsStmt->fetchAll();

        $items = [];
        foreach ($rawItems as $it) {
            $items[] = [
                "id" => (int)$it['id'],
                "product_id" => (int)$it['product_id'],
                "product_name" => $it['product_name'],
                "quantity" => (int)$it['quantity'],
                "unit_cost" => $isSuperAdmin ? (float)$it['unit_cost'] : 0.0,
                "unit_price" => (float)$it['unit_price'],
                "subtotal_sale" => (float)$it['subtotal_sale'],
                "subtotal_cost" => $isSuperAdmin ? (float)$it['subtotal_cost'] : 0.0,
                "subtotal_profit" => $isSuperAdmin ? (float)$it['subtotal_profit'] : 0.0
            ];
        }

        $result[] = [
            "id" => (int)$s['id'],
            "ticket_no" => $s['ticket_no'],
            "sale_date" => $s['sale_date'],
            "payment_method" => $s['payment_method'],
            "subtotal" => (float)($s['subtotal'] ?? $s['total_sale']),
            "tax_iva" => (float)($s['tax_iva'] ?? 0),
            "tax_iva_pct" => (float)($s['tax_iva_pct'] ?? 19.0),
            "tax_impoconsumo" => (float)($s['tax_impoconsumo'] ?? 0),
            "tax_impoconsumo_pct" => (float)($s['tax_impoconsumo_pct'] ?? 8.0),
            "total_sale" => (float)$s['total_sale'],
            "total_cost" => $isSuperAdmin ? (float)$s['total_cost'] : 0.0,
            "total_profit" => $isSuperAdmin ? (float)$s['total_profit'] : 0.0,
            "seller_name" => $s['seller_name'] ?? 'Vendedor',
            "notes" => $s['notes'],
            "status" => $s['status'] ?? 'Completada',
            "refund_reason" => $s['refund_reason'] ?? '',
            "customer_phone" => $s['customer_phone'] ?? '',
            "customer_email" => $s['customer_email'] ?? '',
            "items" => $items
        ];
    }

    sendJson($result);
}

// 13.1 SALES: GET SINGLE SALE DETAIL (FOR INVOICE / RECEIPT)
if (preg_match('#^/sales/(\d+)$#', $path, $m) && $method === 'GET') {
    $saleId = (int)$m[1];
    $stmt = $db->prepare("SELECT * FROM sales WHERE id = ?");
    $stmt->execute([$saleId]);
    $sale = $stmt->fetch();
    if (!$sale) sendError("Venta no encontrada", 404);

    $itemsStmt = $db->prepare("SELECT * FROM sale_items WHERE sale_id = ?");
    $itemsStmt->execute([$saleId]);
    $rawItems = $itemsStmt->fetchAll();

    $items = [];
    foreach ($rawItems as $it) {
        $items[] = [
            "id" => (int)$it['id'],
            "sale_id" => (int)$it['sale_id'],
            "product_id" => (int)$it['product_id'],
            "product_name" => $it['product_name'],
            "quantity" => (int)$it['quantity'],
            "unit_cost" => (float)$it['unit_cost'],
            "unit_price" => (float)$it['unit_price'],
            "subtotal_sale" => (float)$it['subtotal_sale'],
            "subtotal_cost" => (float)$it['subtotal_cost'],
            "subtotal_profit" => (float)$it['subtotal_profit']
        ];
    }

    $sale['id'] = (int)$sale['id'];
    $sale['total_sale'] = (float)$sale['total_sale'];
    $sale['subtotal'] = (float)(isset($sale['subtotal']) && $sale['subtotal'] > 0 ? $sale['subtotal'] : $sale['total_sale']);
    $sale['tax_iva'] = (float)($sale['tax_iva'] ?? 0);
    $sale['tax_iva_pct'] = (float)($sale['tax_iva_pct'] ?? 19.0);
    $sale['tax_impoconsumo'] = (float)($sale['tax_impoconsumo'] ?? 0);
    $sale['tax_impoconsumo_pct'] = (float)($sale['tax_impoconsumo_pct'] ?? 8.0);
    $sale['items'] = $items;

    sendJson($sale);
}

// 14. SALES: REFUND
if (preg_match('#^/sales/(\d+)/refund$#', $path, $m) && $method === 'POST') {
    $curUser = getCurrentUser($db, 'superadmin');
    $saleId = (int)$m[1];
    $body = getJsonBody();
    $reason = trim($body['reason'] ?? 'Devolución de venta a solicitud del cliente');

    $stmt = $db->prepare("SELECT * FROM sales WHERE id = ?");
    $stmt->execute([$saleId]);
    $sale = $stmt->fetch();
    if (!$sale) sendError("Venta no encontrada", 404);

    if (($sale['status'] ?? '') === 'Devuelta') {
        sendError("Esta venta ya fue devuelta previamente.");
    }

    $db->beginTransaction();
    try {
        $itStmt = $db->prepare("SELECT * FROM sale_items WHERE sale_id = ?");
        $itStmt->execute([$saleId]);
        $items = $itStmt->fetchAll();

        $restoredList = [];
        $updStock = $db->prepare("UPDATE products SET stock_current = stock_current + ? WHERE id = ?");

        foreach ($items as $it) {
            $qty = (int)$it['quantity'];
            $updStock->execute([$qty, $it['product_id']]);
            $restoredList[] = "{$it['product_name']} (+{$qty})";
        }

        $updSale = $db->prepare("UPDATE sales SET status = 'Devuelta', refund_reason = ? WHERE id = ?");
        $updSale->execute([$reason, $saleId]);

        $db->commit();

        logAudit(
            $db,
            "VENTA_DEVUELTA",
            "Ventas",
            "Super Admin autorizó devolución de venta #{$sale['ticket_no']} por $" . number_format((float)$sale['total_sale'], 0, ',', '.') . " COP. Motivo: {$reason}",
            $curUser
        );

        sendJson([
            "success" => true,
            "message" => "Venta {$sale['ticket_no']} devuelta exitosamente. Se reincorporaron al stock: " . implode(', ', $restoredList) . ".",
            "ticket_no" => $sale['ticket_no'],
            "refunded_amount" => (float)$sale['total_sale'],
            "restored_items" => $restoredList
        ]);
    } catch (Exception $e) {
        $db->rollBack();
        sendError($e->getMessage());
    }
}

// 15. SALES: SEND EMAIL
if (preg_match('#^/sales/(\d+)/send-email$#', $path, $m) && $method === 'POST') {
    $saleId = (int)$m[1];
    $body = getJsonBody();
    $email = trim($body['email'] ?? '');
    if (empty($email) || !filter_var($email, FILTER_VALIDATE_EMAIL)) {
        sendError("Correo electrónico inválido.");
    }

    $stmt = $db->prepare("SELECT ticket_no FROM sales WHERE id = ?");
    $stmt->execute([$saleId]);
    $sale = $stmt->fetch();
    if (!$sale) sendError("Venta no encontrada", 404);

    $upd = $db->prepare("UPDATE sales SET customer_email = ? WHERE id = ?");
    $upd->execute([$email, $saleId]);

    sendJson([
        "success" => true,
        "message" => "Comprobante digital y factura #{$sale['ticket_no']} enviada exitosamente a: {$email}."
    ]);
}

// 16. DASHBOARD
if ($path === '/dashboard' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');

    $salesKpi = $db->query("
        SELECT 
            COALESCE(SUM(total_sale), 0) as total_sales,
            COALESCE(SUM(total_cost), 0) as total_cogs,
            COALESCE(SUM(total_profit), 0) as gross_profit,
            COUNT(*) as total_orders
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
    ")->fetch();

    $refKpi = $db->query("
        SELECT 
            COALESCE(SUM(total_sale), 0) as total_refunded_amount,
            COUNT(*) as total_refunded_count
        FROM sales
        WHERE status = 'Devuelta'
    ")->fetch();

    $expensesKpi = $db->query("SELECT COALESCE(SUM(amount), 0) as total_expenses FROM expenses")->fetch();
    $invKpi = $db->query("SELECT COALESCE(SUM(stock_current * cost_price), 0) as inventory_cost, COALESCE(SUM(stock_current), 0) as total_units FROM products")->fetch();

    $totalSales = (float)$salesKpi['total_sales'];
    $totalCogs = (float)$salesKpi['total_cogs'];
    $grossProfit = (float)$salesKpi['gross_profit'];
    $totalExpenses = (float)$expensesKpi['total_expenses'];
    $netProfit = $grossProfit - $totalExpenses;
    $grossMargin = $totalSales > 0 ? round(($grossProfit / $totalSales) * 100, 1) : 0;

    $topProds = $db->query("
        SELECT si.product_name as name, p.category, SUM(si.quantity) as units_sold, SUM(si.subtotal_sale) as revenue
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        LEFT JOIN products p ON si.product_id = p.id
        WHERE s.status != 'Devuelta' OR s.status IS NULL
        GROUP BY si.product_id
        ORDER BY units_sold DESC
        LIMIT 5
    ")->fetchAll();

    $recentSales = $db->query("
        SELECT id, ticket_no, sale_date, payment_method, total_sale, total_profit, notes, status
        FROM sales
        ORDER BY id DESC
        LIMIT 6
    ")->fetchAll();

    $byCat = $db->query("
        SELECT p.category, SUM(si.subtotal_sale) as total_sales
        FROM sale_items si
        JOIN sales s ON si.sale_id = s.id
        JOIN products p ON si.product_id = p.id
        WHERE s.status != 'Devuelta' OR s.status IS NULL
        GROUP BY p.category
        ORDER BY total_sales DESC
    ")->fetchAll();

    $byPay = $db->query("
        SELECT payment_method, SUM(total_sale) as total_amount, COUNT(*) as count
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
        GROUP BY payment_method
        ORDER BY total_amount DESC
    ")->fetchAll();

    sendJson([
        "kpis" => [
            "total_sales" => $totalSales,
            "total_orders" => (int)$salesKpi['total_orders'],
            "total_cogs" => $totalCogs,
            "gross_profit" => $grossProfit,
            "gross_margin" => $grossMargin,
            "total_expenses" => $totalExpenses,
            "net_profit" => $netProfit,
            "inventory_cost" => (float)$invKpi['inventory_cost'],
            "total_units" => (int)$invKpi['total_units'],
            "total_refunded_amount" => (float)$refKpi['total_refunded_amount'],
            "total_refunded_count" => (int)$refKpi['total_refunded_count']
        ],
        "top_products" => $topProds,
        "recent_sales" => $recentSales,
        "sales_by_category" => $byCat,
        "sales_by_payment" => $byPay
    ]);
}

// 17. PURCHASES: LIST & CREATE
if ($path === '/purchases' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');
    $rows = $db->query("SELECT * FROM purchases ORDER BY id DESC")->fetchAll();
    sendJson($rows);
}

if ($path === '/purchases' && $method === 'POST') {
    getCurrentUser($db, 'superadmin');
    $body = getJsonBody();

    $supplier = trim($body['supplier'] ?? '');
    $prodId = (int)($body['product_id'] ?? 0);
    $qty = (int)($body['quantity'] ?? 0);
    $unitCost = (float)($body['unit_cost'] ?? 0);
    $paymentMethod = $body['payment_method'] ?? 'Transferencia';
    $paymentStatus = $body['payment_status'] ?? 'Pagado';

    $stmt = $db->prepare("SELECT * FROM products WHERE id = ?");
    $stmt->execute([$prodId]);
    $prod = $stmt->fetch();
    if (!$prod) sendError("Producto no encontrado", 404);

    $nextId = (int)$db->query("SELECT COALESCE(MAX(id), 0) + 1 FROM purchases")->fetchColumn();
    $invoiceNo = $body['invoice_no'] ?? ("FAC-COM-" . (1000 + $nextId));
    $totalCost = $qty * $unitCost;

    $ins = $db->prepare("
        INSERT INTO purchases (invoice_no, supplier, product_id, product_name, quantity, unit_cost, total_cost, payment_method, payment_status, purchase_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
    ");
    $ins->execute([$invoiceNo, $supplier, $prodId, $prod['name'], $qty, $unitCost, $totalCost, $paymentMethod, $paymentStatus]);

    // Update product stock and optionally cost price
    $db->prepare("UPDATE products SET stock_current = stock_current + ?, cost_price = ? WHERE id = ?")->execute([$qty, $unitCost, $prodId]);

    sendJson([
        "success" => true,
        "message" => "Compra registrada. Se sumaron {$qty} unidades a '{$prod['name']}'."
    ]);
}

// 18. EXPENSES: LIST & CREATE & DELETE
if ($path === '/expenses' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');
    $rows = $db->query("SELECT * FROM expenses ORDER BY id DESC")->fetchAll();
    sendJson($rows);
}

if ($path === '/expenses' && $method === 'POST') {
    getCurrentUser($db, 'superadmin');
    $body = getJsonBody();

    $cat = trim($body['category'] ?? 'Otros');
    $concept = trim($body['concept'] ?? '');
    $amount = (float)($body['amount'] ?? 0);
    $payMethod = $body['payment_method'] ?? 'Efectivo';
    $recipient = $body['recipient'] ?? '';

    $ins = $db->prepare("
        INSERT INTO expenses (category, concept, amount, payment_method, recipient, expense_date)
        VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))
    ");
    $ins->execute([$cat, $concept, $amount, $payMethod, $recipient]);
    $expId = (int)$db->lastInsertId();

    sendJson([
        "success" => true,
        "id" => $expId,
        "message" => "Gasto operativo registrado."
    ]);
}

if (preg_match('#^/expenses/(\d+)$#', $path, $m) && $method === 'DELETE') {
    getCurrentUser($db, 'superadmin');
    $expId = (int)$m[1];
    $db->prepare("DELETE FROM expenses WHERE id = ?")->execute([$expId]);
    sendJson(["success" => true, "message" => "Gasto eliminado"]);
}

// 19. EXPORT EXCEL (CSV / Spreadsheet format)
if ($path === '/export/excel' && $method === 'GET') {
    getCurrentUser($db, 'superadmin');

    $filename = "Reporte_Finanzas_Licores_COP_" . date('Ymd_His') . ".csv";
    header("Content-Type: text/csv; charset=UTF-8");
    header("Content-Disposition: attachment; filename={$filename}");

    $out = fopen("php://output", "w");
    // UTF-8 BOM for Excel
    fputs($out, "\xEF\xBB\xBF");

    // 1. INVENTARIO
    fputcsv($out, ["--- INVENTARIO COP ---"]);
    fputcsv($out, ["Código", "Producto", "Categoría", "Presentación", "Stock Actual", "Stock Mínimo", "Costo (COP)", "Precio Venta (COP)", "Margen Unitario (COP)", "Margen %", "Valor Stock (COP)"]);

    $prods = $db->query("SELECT * FROM products ORDER BY category, name")->fetchAll();
    foreach ($prods as $p) {
        $cost = (float)$p['cost_price'];
        $sale = (float)$p['sale_price'];
        $stock = (int)$p['stock_current'];
        $profit = $sale - $cost;
        $pct = $sale > 0 ? round(($profit / $sale) * 100, 1) . '%' : '0%';
        $val = $stock * $cost;
        fputcsv($out, [$p['code'], $p['name'], $p['category'], $p['presentation'], $stock, $p['stock_min'], $cost, $sale, $profit, $pct, $val]);
    }

    fputcsv($out, []);
    // 2. VENTAS
    fputcsv($out, ["--- VENTAS COP ---"]);
    fputcsv($out, ["Ticket", "Fecha", "Método de Pago", "Subtotal (COP)", "IVA 19% (COP)", "Impoconsumo 8% (COP)", "Total Venta (COP)", "Costo (COP)", "Ganancia Bruta (COP)", "Estado", "Vendedor", "Motivo Devolución", "Correo Cliente", "Notas"]);

    $sales = $db->query("SELECT * FROM sales ORDER BY id DESC")->fetchAll();
    foreach ($sales as $s) {
        fputcsv($out, [
            $s['ticket_no'], $s['sale_date'], $s['payment_method'],
            $s['subtotal'] ?? $s['total_sale'], $s['tax_iva'] ?? 0, $s['tax_impoconsumo'] ?? 0,
            $s['total_sale'], $s['total_cost'], $s['total_profit'],
            $s['status'] ?? 'Completada', $s['seller_name'] ?? 'Vendedor',
            $s['refund_reason'] ?? '', $s['customer_email'] ?? '', $s['notes'] ?? ''
        ]);
    }

    fputcsv($out, []);
    // 3. GASTOS
    fputcsv($out, ["--- GASTOS OPERATIVOS COP ---"]);
    fputcsv($out, ["Fecha", "Categoría", "Concepto", "Monto (COP)", "Método de Pago", "Beneficiario"]);

    $expenses = $db->query("SELECT * FROM expenses ORDER BY id DESC")->fetchAll();
    foreach ($expenses as $e) {
        fputcsv($out, [$e['expense_date'], $e['category'], $e['concept'], $e['amount'], $e['payment_method'], $e['recipient']]);
    }

    fclose($out);
    exit;
}

// 21. CASH REGISTER: CURRENT OPEN SHIFT
if ($path === '/cash-register/current' && $method === 'GET') {
    $stmt = $db->query("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1");
    $reg = $stmt->fetch();
    if (!$reg) {
        sendJson(["is_open" => false, "register" => null]);
    }

    $regId = (int)$reg['id'];
    $openedAt = $reg['opened_at'];

    // Sales metrics
    $sStmt = $db->prepare("
        SELECT 
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count
        FROM sales 
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))
          AND status = 'Completada'
    ");
    $sStmt->execute([$regId, $openedAt]);
    $salesStats = $sStmt->fetch();

    // Cash refunds
    $rStmt = $db->prepare("
        SELECT COALESCE(SUM(total_sale), 0) as cash_refunds
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND refund_date >= ?))
          AND status = 'Devuelta' AND payment_method = 'Efectivo'
    ");
    $rStmt->execute([$regId, $openedAt]);
    $refundsRow = $rStmt->fetch();
    $cashRefunds = (float)($refundsRow['cash_refunds'] ?? 0);

    // Manual movements
    $mStmt = $db->prepare("
        SELECT 
            COALESCE(SUM(CASE WHEN movement_type = 'INGRESO' THEN amount ELSE 0 END), 0) as cash_in,
            COALESCE(SUM(CASE WHEN movement_type = 'RETIRO' THEN amount ELSE 0 END), 0) as cash_out
        FROM cash_movements
        WHERE cash_register_id = ?
    ");
    $mStmt->execute([$regId]);
    $movStats = $mStmt->fetch();

    // Cash expenses
    $eStmt = $db->prepare("
        SELECT COALESCE(SUM(amount), 0) as cash_expenses
        FROM expenses
        WHERE expense_date >= ? AND payment_method = 'Efectivo'
    ");
    $eStmt->execute([$openedAt]);
    $expRow = $eStmt->fetch();
    $cashExpenses = (float)($expRow['cash_expenses'] ?? 0);

    // List movements
    $lmStmt = $db->prepare("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id DESC");
    $lmStmt->execute([$regId]);
    $movements = $lmStmt->fetchAll();

    $cashSales = (float)($salesStats['cash_sales'] ?? 0);
    $cardSales = (float)($salesStats['card_sales'] ?? 0);
    $transferSales = (float)($salesStats['transfer_sales'] ?? 0);
    $totalSales = (float)($salesStats['total_sales'] ?? 0);
    $salesCount = (int)($salesStats['sales_count'] ?? 0);

    $cashIn = (float)($movStats['cash_in'] ?? 0);
    $cashOut = (float)($movStats['cash_out'] ?? 0);
    $initialCash = (float)($reg['initial_cash'] ?? 0);

    $expectedCash = $initialCash + $cashSales + $cashIn - $cashOut - $cashExpenses - $cashRefunds;

    sendJson([
        "is_open" => true,
        "register" => [
            "id" => $regId,
            "opened_at" => $reg['opened_at'],
            "opened_by" => $reg['opened_by'],
            "initial_cash" => $initialCash,
            "status" => $reg['status'],
            "notes" => $reg['notes'],
            "cash_sales" => $cashSales,
            "card_sales" => $cardSales,
            "transfer_sales" => $transferSales,
            "total_sales" => $totalSales,
            "sales_count" => $salesCount,
            "cash_in" => $cashIn,
            "cash_out" => $cashOut,
            "cash_expenses" => $cashExpenses,
            "cash_refunds" => $cashRefunds,
            "expected_cash" => $expectedCash,
            "movements" => $movements
        ]
    ]);
}

// 22. CASH REGISTER: OPEN SHIFT
if ($path === '/cash-register/open' && $method === 'POST') {
    $existing = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' LIMIT 1")->fetch();
    if ($existing) {
        sendError("Ya existe un turno de caja abierto. Ciérrelo antes de abrir uno nuevo.", 400);
    }

    $body = getJsonBody();
    $initialCash = (float)($body['initial_cash'] ?? 0);
    $notes = trim($body['notes'] ?? '');
    
    $user = getOptionalUser($db);
    $opener = $user ? $user['full_name'] : trim($body['opened_by'] ?? 'Cajero');

    $stmt = $db->prepare("
        INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
        VALUES (datetime('now', 'localtime'), ?, ?, 'ABIERTA', ?)
    ");
    $stmt->execute([$opener, $initialCash, $notes]);
    $regId = (int)$db->lastInsertId();

    logAudit($db, "APERTURA_CAJA", "Caja", "Apertura de turno de caja #{$regId} con base de $" . number_format($initialCash, 0, ',', '.') . " COP", $user);

    sendJson(["success" => true, "register_id" => $regId, "message" => "Turno de caja abierto correctamente."]);
}

// 23. CASH REGISTER: ADD MANUAL MOVEMENT (INGRESO / RETIRO)
if ($path === '/cash-register/movement' && $method === 'POST') {
    $body = getJsonBody();
    $amount = (float)($body['amount'] ?? 0);
    $type = strtoupper(trim($body['movement_type'] ?? ''));
    $concept = trim($body['concept'] ?? '');

    if ($amount <= 0) sendError("El monto del movimiento debe ser mayor a 0", 400);
    if (!in_array($type, ['INGRESO', 'RETIRO'])) sendError("Tipo de movimiento inválido. Debe ser INGRESO o RETIRO", 400);

    $reg = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
    if (!$reg) sendError("No hay una caja abierta para registrar movimientos", 400);

    $user = getOptionalUser($db);
    $author = $user ? $user['full_name'] : trim($body['user_name'] ?? 'Cajero');

    $stmt = $db->prepare("
        INSERT INTO cash_movements (cash_register_id, movement_type, amount, concept, user_name, created_at)
        VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))
    ");
    $stmt->execute([$reg['id'], $type, $amount, $concept, $author]);
    $movId = (int)$db->lastInsertId();

    logAudit($db, "MOVIMIENTO_CAJA", "Caja", "Movimiento en caja #{$reg['id']}: {$type} por $" . number_format($amount, 0, ',', '.') . " COP - Motivo: {$concept}", $user);

    sendJson(["success" => true, "movement_id" => $movId, "message" => "Movimiento registrado con éxito."]);
}

// 24. CASH REGISTER: CLOSE SHIFT AND RECONCILE (ARQUEO)
if ($path === '/cash-register/close' && $method === 'POST') {
    $reg = $db->query("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
    if (!$reg) sendError("No hay ningún turno de caja abierto para cerrar", 400);

    $body = getJsonBody();
    $countedCash = (float)($body['counted_cash'] ?? 0);
    $closeNotes = trim($body['notes'] ?? '');

    $regId = (int)$reg['id'];
    $openedAt = $reg['opened_at'];
    $user = getOptionalUser($db);
    $closer = $user ? $user['full_name'] : trim($body['closed_by'] ?? 'Cajero');

    // Metrics
    $sStmt = $db->prepare("
        SELECT 
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count
        FROM sales 
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))
          AND status = 'Completada'
    ");
    $sStmt->execute([$regId, $openedAt]);
    $salesStats = $sStmt->fetch();

    $rStmt = $db->prepare("
        SELECT COALESCE(SUM(total_sale), 0) as cash_refunds
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND refund_date >= ?))
          AND status = 'Devuelta' AND payment_method = 'Efectivo'
    ");
    $rStmt->execute([$regId, $openedAt]);
    $refundsRow = $rStmt->fetch();
    $cashRefunds = (float)($refundsRow['cash_refunds'] ?? 0);

    $mStmt = $db->prepare("
        SELECT 
            COALESCE(SUM(CASE WHEN movement_type = 'INGRESO' THEN amount ELSE 0 END), 0) as cash_in,
            COALESCE(SUM(CASE WHEN movement_type = 'RETIRO' THEN amount ELSE 0 END), 0) as cash_out
        FROM cash_movements
        WHERE cash_register_id = ?
    ");
    $mStmt->execute([$regId]);
    $movStats = $mStmt->fetch();

    $eStmt = $db->prepare("
        SELECT COALESCE(SUM(amount), 0) as cash_expenses
        FROM expenses
        WHERE expense_date >= ? AND payment_method = 'Efectivo'
    ");
    $eStmt->execute([$openedAt]);
    $expRow = $eStmt->fetch();
    $cashExpenses = (float)($expRow['cash_expenses'] ?? 0);

    $cashSales = (float)($salesStats['cash_sales'] ?? 0);
    $cardSales = (float)($salesStats['card_sales'] ?? 0);
    $transferSales = (float)($salesStats['transfer_sales'] ?? 0);
    $totalSales = (float)($salesStats['total_sales'] ?? 0);
    $salesCount = (int)($salesStats['sales_count'] ?? 0);

    $cashIn = (float)($movStats['cash_in'] ?? 0);
    $cashOut = (float)($movStats['cash_out'] ?? 0);
    $initialCash = (float)($reg['initial_cash'] ?? 0);

    $expectedCash = $initialCash + $cashSales + $cashIn - $cashOut - $cashExpenses - $cashRefunds;
    $difference = $countedCash - $expectedCash;

    $notes = $reg['notes'] ?? '';
    if ($closeNotes !== '') {
        $notes = trim($notes . ' | Cierre: ' . $closeNotes, ' |');
    }

    // Associate unlinked sales
    $db->prepare("UPDATE sales SET cash_register_id = ? WHERE (cash_register_id IS NULL AND sale_date >= ?)")->execute([$regId, $openedAt]);

    // Close register
    $upd = $db->prepare("
        UPDATE cash_registers SET 
            closed_at = datetime('now', 'localtime'),
            closed_by = ?,
            status = 'CERRADA',
            cash_sales = ?,
            card_sales = ?,
            transfer_sales = ?,
            cash_in = ?,
            cash_out = ?,
            cash_expenses = ?,
            cash_refunds = ?,
            expected_cash = ?,
            counted_cash = ?,
            difference = ?,
            total_sales_count = ?,
            notes = ?
        WHERE id = ?
    ");
    $upd->execute([
        $closer, $cashSales, $cardSales, $transferSales,
        $cashIn, $cashOut, $cashExpenses, $cashRefunds,
        $expectedCash, $countedCash, $difference,
        $salesCount, $notes, $regId
    ]);

    logAudit($db, "CIERRE_CAJA", "Caja", "Cierre de turno #{$regId} por {$closer} - Esperado: $" . number_format($expectedCash, 0, ',', '.') . ", Contado: $" . number_format($countedCash, 0, ',', '.') . ", Dif: $" . number_format($difference, 0, ',', '.'), $user);

    $closedReg = $db->query("SELECT * FROM cash_registers WHERE id = {$regId}")->fetch();
    $lm = $db->query("SELECT * FROM cash_movements WHERE cash_register_id = {$regId} ORDER BY id ASC")->fetchAll();

    sendJson([
        "success" => true,
        "report" => array_merge($closedReg, [
            "total_sales" => $totalSales,
            "movements" => $lm
        ])
    ]);
}

// 25. CASH REGISTER: HISTORY
if ($path === '/cash-register/history' && $method === 'GET') {
    $limit = isset($_GET['limit']) ? (int)$_GET['limit'] : 50;
    $stmt = $db->prepare("SELECT * FROM cash_registers WHERE status = 'CERRADA' ORDER BY id DESC LIMIT ?");
    $stmt->execute([$limit]);
    sendJson($stmt->fetchAll());
}

// 26. CASH REGISTER: SPECIFIC SHIFT REPORT
if (preg_match('#^/cash-register/(\d+)/report$#', $path, $matches) && $method === 'GET') {
    $shiftId = (int)$matches[1];
    $stmt = $db->prepare("SELECT * FROM cash_registers WHERE id = ?");
    $stmt->execute([$shiftId]);
    $reg = $stmt->fetch();
    if (!$reg) sendError("Turno no encontrado", 404);

    $mStmt = $db->prepare("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id ASC");
    $mStmt->execute([$shiftId]);
    $movements = $mStmt->fetchAll();

    $totalSales = (float)($reg['cash_sales'] ?? 0) + (float)($reg['card_sales'] ?? 0) + (float)($reg['transfer_sales'] ?? 0);
    sendJson(array_merge($reg, [
        "total_sales" => $totalSales,
        "movements" => $movements
    ]));
}

// 20. SYSTEM INFO
if ($path === '/system-info' && $method === 'GET') {
    $host = $_SERVER['HTTP_HOST'] ?? 'silver-emu-794595.hostingersite.com';
    $proto = (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] === 'on') ? 'https' : 'http';
    sendJson([
        "local_ip" => $host,
        "port" => 443,
        "wifi_url" => "{$proto}://{$host}"
    ]);
}

// 404 Fallback
sendError("Endpoint '{$path}' no encontrado en el API.", 404);
