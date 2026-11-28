<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}

function serializeProductRow(array $r, bool $isAdmin): array {
    $p = $r;
    $p['id'] = (int)$r['id'];
    $p['track_stock'] = (int)$r['track_stock'];
    $p['is_available'] = (int)($r['is_available'] ?? 1);
    $p['stock_initial'] = (int)$r['stock_initial'];
    $p['stock_current'] = (int)$r['stock_current'];
    $p['stock_min'] = (int)$r['stock_min'];
    $p['sale_price'] = (float)$r['sale_price'];
    $p['cost_price'] = (float)$r['cost_price'];
    $p['image_url'] = (string)($r['image_url'] ?? '');
    if ($isAdmin) {
        $profitUnit = $p['sale_price'] - $p['cost_price'];
        $p['profit_unit'] = $profitUnit;
        $p['margin_pct'] = $p['sale_price'] > 0 ? round(($profitUnit / $p['sale_price']) * 100, 1) : 0.0;
        $p['total_stock_value'] = $p['track_stock'] ? ($p['stock_current'] * $p['cost_price']) : 0.0;
    } else {
        $p['cost_price'] = 0.0;
        $p['profit_unit'] = 0.0;
        $p['margin_pct'] = 0.0;
        $p['total_stock_value'] = 0.0;
    }
    if (!$p['is_available']) $p['status'] = 'AGOTADO';
    elseif ($p['track_stock'] === 1) {
        if ($p['stock_current'] <= 0) $p['status'] = 'AGOTADO';
        elseif ($p['stock_current'] <= $p['stock_min']) $p['status'] = 'REORDENAR';
        else $p['status'] = 'DISPONIBLE';
    } else {
        $p['status'] = 'PREPARACION';
    }
    return $p;
}

function handleAuthAndInventoryRoutes(PDO $db, string $path, string $method): bool {
    if ($path === '/settings/business' && $method === 'GET') {
        sendJson(getBusinessSettings($db));
    }

    if ($path === '/settings/business' && $method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $current = getBusinessSettings($db);
        $st = $db->prepare("INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', '-5 hours')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', '-5 hours')");

        if (array_key_exists('business_name', $body) && $body['business_name'] !== null) {
            $name = mb_substr(trim((string)$body['business_name']), 0, 80, 'UTF-8');
            if ($name === '') sendError('El nombre comercial del negocio es obligatorio.', 400);
            $st->execute(['business_name', $name]);
        }
        foreach (['business_subtitle' => 100, 'business_handle' => 60, 'business_nit' => 60, 'business_address' => 140, 'business_phone' => 50, 'business_footer' => 200] as $k => $maxLen) {
            if (array_key_exists($k, $body) && $body[$k] !== null) {
                $st->execute([$k, mb_substr(trim((string)$body[$k]), 0, $maxLen, 'UTF-8')]);
            }
        }
        if (array_key_exists('business_logo_url', $body) && $body['business_logo_url'] !== null) {
            $logo = substr(trim((string)$body['business_logo_url']), 0, 300);
            if ($logo !== '') {
                if (preg_match('/[\r\n\s]/', $logo)) sendError('La URL del logotipo contiene caracteres no permitidos.', 400);
                if (!str_starts_with($logo, '/uploads/') && !preg_match('#^https?://#i', $logo)) {
                    sendError('URL de logotipo inválida.', 400);
                }
            }
            $st->execute(['business_logo_url', $logo]);
        }

        $nextEnableTables = $current['enable_tables'];
        if (array_key_exists('business_sector', $body) && $body['business_sector'] !== null) {
            $sector = strtolower(trim((string)$body['business_sector']));
            if (!in_array($sector, VALID_BUSINESS_SECTORS, true)) {
                sendError('Sector inválido. Usa: restaurante, bar, licorera, minimarket o tienda.', 400);
            }
            $st->execute(['business_sector', $sector]);
        }
        if (array_key_exists('enable_tables', $body) && $body['enable_tables'] !== null) {
            $nextEnableTables = (bool)$body['enable_tables'];
            $st->execute(['enable_tables', $nextEnableTables ? '1' : '0']);
        }
        if (array_key_exists('enable_kds', $body) && $body['enable_kds'] !== null) {
            $st->execute(['enable_kds', !empty($body['enable_kds']) ? '1' : '0']);
        }
        if (array_key_exists('enable_waiters', $body) && $body['enable_waiters'] !== null) {
            $st->execute(['enable_waiters', !empty($body['enable_waiters']) ? '1' : '0']);
        }
        if (array_key_exists('default_landing_tab', $body) && $body['default_landing_tab'] !== null) {
            $landing = strtolower(trim((string)$body['default_landing_tab']));
            if (!in_array($landing, VALID_LANDING_TABS, true)) sendError('Vista de inicio inválida.', 400);
            if ($landing === 'tables' && !$nextEnableTables) $landing = 'pos';
            $st->execute(['default_landing_tab', $landing]);
        } elseif (!$nextEnableTables && ($current['default_landing_tab'] ?? 'tables') === 'tables') {
            $st->execute(['default_landing_tab', 'pos']);
        }
        if (array_key_exists('ticket_prefix', $body) && $body['ticket_prefix'] !== null) {
            $prefix = substr(preg_replace('/[^A-Z0-9]/', '', strtoupper((string)$body['ticket_prefix'])), 0, 6);
            if (strlen($prefix) < 2) $prefix = 'POS';
            $st->execute(['ticket_prefix', $prefix]);
        }
        if (array_key_exists('business_zones', $body)) {
            if ($body['business_zones'] === null) {
                $db->prepare("DELETE FROM app_settings WHERE key = 'business_zones'")->execute();
            } elseif (is_array($body['business_zones'])) {
                $cleanZones = [];
                $seenZones = [];
                foreach ($body['business_zones'] as $z) {
                    if (!is_array($z)) continue;
                    $zName = mb_substr(trim((string)($z['value'] ?? $z['label'] ?? '')), 0, 50, 'UTF-8');
                    if ($zName === '' || strtolower($zName) === 'todas') continue;
                    $zKey = mb_strtolower($zName, 'UTF-8');
                    if (isset($seenZones[$zKey])) continue;
                    $seenZones[$zKey] = true;
                    $zEmoji = mb_substr(trim((string)($z['emoji'] ?? '📍')), 0, 12, 'UTF-8') ?: '📍';
                    $cleanZones[] = ['value' => $zName, 'label' => $zName, 'emoji' => $zEmoji];
                }
                $st->execute(['business_zones', json_encode($cleanZones, JSON_UNESCAPED_UNICODE)]);
            }
        }

        bumpSyncVersion($db);
        $updated = getBusinessSettings($db);
        logAudit($db, 'CONFIG_MARCA', 'Configuración', "Actualizó negocio '{$updated['business_name']}' (Sector: {$updated['business_sector']})", $curUser, 'EXITOSO', 'CONFIG', [
            'business_name' => $updated['business_name'],
            'business_sector' => $updated['business_sector'],
            'enable_tables' => $updated['enable_tables'],
            'enable_kds' => $updated['enable_kds'],
            'enable_waiters' => $updated['enable_waiters'],
        ]);
        sendJson(['success' => true, 'settings' => $updated, 'message' => 'Configuración del negocio y sector actualizada.']);
    }

    if ($path === '/auth/login' && $method === 'POST') {
        $body = getJsonBody();
        $username = trim((string)($body['username'] ?? ''));
        $password = trim((string)($body['password'] ?? ''));
        $st = $db->prepare('SELECT * FROM users WHERE username = ?');
        $st->execute([$username]);
        $user = $st->fetch();
        $validPw = $user && password_verify($password, (string)$user['password_hash']);
        if (!$validPw) {
            logAudit($db, 'LOGIN_FALLIDO', 'Seguridad', "Intento fallido de inicio de sesión para '{$username}'", null, 'FALLIDO');
            sendError('Usuario o contraseña incorrectos', 401);
        }
        if (!(int)$user['is_active']) {
            logAudit($db, 'LOGIN_BLOQUEADO', 'Seguridad', "Intento bloqueado para cuenta desactivada '{$username}'", null, 'BLOQUEADO');
            sendError('El usuario se encuentra inactivo', 403);
        }
        $db->exec("DELETE FROM sessions WHERE created_at < datetime('now', '-29 hours')");
        $token = bin2hex(random_bytes(24));
        $db->prepare("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, datetime('now', '-5 hours'))")->execute([$token, $user['id']]);
        logAudit($db, 'LOGIN_EXITOSO', 'Seguridad', "Inicio de sesión exitoso ({$user['role']})", $user);
        sendJson(['success' => true, 'token' => $token, 'user' => ['id' => (int)$user['id'], 'username' => $user['username'], 'full_name' => $user['full_name'], 'role' => $user['role']]]);
    }

    if ($path === '/auth/me' && $method === 'GET') {
        sendJson(['success' => true, 'user' => getCurrentUser($db)]);
    }

    if ($path === '/auth/logout' && $method === 'POST') {
        $curUser = getOptionalUser($db);
        $token = extractBearerToken();
        if ($token) $db->prepare('DELETE FROM sessions WHERE token = ?')->execute([$token]);
        if ($curUser) logAudit($db, 'LOGOUT', 'Seguridad', "Cierre de sesión de @{$curUser['username']}", $curUser);
        sendJson(['success' => true, 'message' => 'Sesión cerrada']);
    }

    if ($path === '/users' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $rows = $db->query("SELECT id, username, full_name, role, is_active, (CASE WHEN COALESCE(secret_pin_hash,'') != '' THEN 1 ELSE 0 END) as has_secret_key, created_at FROM users ORDER BY id ASC")->fetchAll();
        foreach ($rows as &$r) {
            $r['id'] = (int)$r['id'];
            $r['is_active'] = (int)$r['is_active'];
            $r['has_secret_key'] = (int)$r['has_secret_key'] === 1;
        }
        unset($r);
        sendJson($rows);
    }

    if ($path === '/users' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $username = strtolower(trim((string)($body['username'] ?? '')));
        $fullName = trim((string)($body['full_name'] ?? ''));
        $password = trim((string)($body['password'] ?? ''));
        $role = strtolower(trim((string)($body['role'] ?? 'mesero')));
        if (strlen($username) < 3) sendError('El nombre de usuario debe tener al menos 3 caracteres.', 400);
        if (strlen($password) < 4) sendError('La contraseña debe tener al menos 4 caracteres.', 400);
        if ($fullName === '') sendError('El nombre completo es obligatorio.', 400);
        if (!in_array($role, ['superadmin', 'vendedor', 'cocinero', 'mesero'], true)) sendError('Rol inválido.', 400);
        $chk = $db->prepare('SELECT id FROM users WHERE LOWER(username) = ?');
        $chk->execute([$username]);
        if ($chk->fetch()) sendError("El usuario '{$username}' ya existe.", 400);
        $secretKey = trim((string)($body['secret_key'] ?? ''));
        $secretHash = '';
        if ($secretKey !== '') {
            if (!in_array($role, ['superadmin', 'vendedor'], true)) {
                sendError('La clave secreta solo aplica para cuentas Super Admin y Cajero (Vendedor).', 400);
            }
            if (strlen($secretKey) < 4) sendError('La clave secreta debe tener al menos 4 caracteres.', 400);
            $secretHash = password_hash($secretKey, PASSWORD_BCRYPT);
        }
        $pwHash = password_hash($password, PASSWORD_BCRYPT);
        $db->prepare('INSERT INTO users (username, password_hash, secret_pin_hash, full_name, role, is_active) VALUES (?, ?, ?, ?, ?, 1)')->execute([$username, $pwHash, $secretHash, $fullName, $role]);
        $uid = (int)$db->lastInsertId();
        logAudit($db, 'USUARIO_CREADO', 'Usuarios', "Super Admin creó usuario '@{$username}' ({$role})", $curUser);
        sendJson(['success' => true, 'message' => "Usuario '{$username}' creado exitosamente.", 'user' => ['id' => $uid, 'username' => $username, 'full_name' => $fullName, 'role' => $role, 'is_active' => 1]]);
    }

    if (preg_match('#^/users/(\d+)$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $uid = (int)$m[1];
        $target = $db->query("SELECT * FROM users WHERE id = {$uid}")->fetch();
        if (!$target) sendError('Usuario no encontrado.', 404);
        $isProtectedSupport = strtolower((string)$target['username']) === 'soportelonet';
        $body = getJsonBody();
        if (isset($body['is_active']) && $body['is_active'] === false && $curUser['id'] === $uid) sendError('No puedes desactivar tu propia cuenta en sesión.', 400);
        $newFull = array_key_exists('full_name', $body) && $body['full_name'] !== null ? trim((string)$body['full_name']) : $target['full_name'];
        $newRole = array_key_exists('role', $body) && $body['role'] !== null ? strtolower(trim((string)$body['role'])) : $target['role'];
        $newActive = array_key_exists('is_active', $body) && $body['is_active'] !== null ? ($body['is_active'] ? 1 : 0) : (int)$target['is_active'];
        if ($isProtectedSupport) {
            if ($newRole !== 'superadmin' || $newActive !== 1) {
                sendError('La cuenta de soporte técnico de LoNet Solutions está protegida: no puede desactivarse ni perder el rol Super Admin.', 403);
            }
            if ($curUser['id'] !== $uid) {
                sendError('La cuenta de soporte técnico de LoNet Solutions solo puede ser editada por ella misma.', 403);
            }
        }
        if (!in_array($newRole, ['superadmin', 'vendedor', 'cocinero', 'mesero'], true)) sendError('Rol inválido.', 400);
        if ($newRole !== 'superadmin' && $curUser['id'] === $uid) {
            if ((int)$db->query("SELECT COUNT(*) FROM users WHERE role = 'superadmin' AND is_active = 1")->fetchColumn() <= 1) {
                sendError('No puedes quitarte el rol Super Admin siendo el único administrador activo.', 400);
            }
        }
        $db->prepare('UPDATE users SET full_name = ?, role = ?, is_active = ? WHERE id = ?')->execute([$newFull, $newRole, $newActive, $uid]);
        if ($newActive === 0) $db->prepare('DELETE FROM sessions WHERE user_id = ?')->execute([$uid]);
        logAudit($db, 'USUARIO_MODIFICADO', 'Usuarios', "Actualizó '@{$target['username']}': Rol={$newRole}, Activo={$newActive}", $curUser);
        sendJson(['success' => true, 'message' => "Usuario '{$target['username']}' actualizado correctamente."]);
    }

    if (preg_match('#^/users/(\d+)/secret-key$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $uid = (int)$m[1];
        $body = getJsonBody();
        $sk = trim((string)($body['secret_key'] ?? ''));
        if (strlen($sk) < 4) sendError('La clave secreta debe tener al menos 4 caracteres.', 400);
        $target = $db->query("SELECT id, username, role FROM users WHERE id = {$uid}")->fetch();
        if (!$target) sendError('Usuario no encontrado.', 404);
        if (!in_array(strtolower((string)$target['role']), ['superadmin', 'vendedor'], true)) {
            sendError('La clave secreta solo puede asignarse a cuentas Super Admin o Cajero (Vendedor).', 400);
        }
        if (strtolower((string)$target['username']) === 'soportelonet' && $curUser['id'] !== $uid) {
            sendError('Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia clave secreta.', 403);
        }
        $db->prepare('UPDATE users SET secret_pin_hash = ? WHERE id = ?')->execute([password_hash($sk, PASSWORD_BCRYPT), $uid]);
        logAudit($db, 'CLAVE_SECRETA_ACTUALIZADA', 'Usuarios', "Actualizó clave secreta para '@{$target['username']}'", $curUser);
        sendJson(['success' => true, 'message' => "Clave secreta actualizada para '{$target['username']}'."]);
    }

    if (preg_match('#^/users/(\d+)/password$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $uid = (int)$m[1];
        $body = getJsonBody();
        $pw = trim((string)($body['new_password'] ?? ''));
        if (strlen($pw) < 4) sendError('La nueva contraseña debe tener al menos 4 caracteres.', 400);
        $target = $db->query("SELECT id, username FROM users WHERE id = {$uid}")->fetch();
        if (!$target) sendError('Usuario no encontrado.', 404);
        if (strtolower((string)$target['username']) === 'soportelonet' && $curUser['id'] !== $uid) {
            sendError('Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia contraseña.', 403);
        }
        $db->prepare('UPDATE users SET password_hash = ? WHERE id = ?')->execute([password_hash($pw, PASSWORD_BCRYPT), $uid]);
        if ($curUser['id'] !== $uid) $db->prepare('DELETE FROM sessions WHERE user_id = ?')->execute([$uid]);
        logAudit($db, 'PASSWORD_CAMBIADA', 'Usuarios', "Cambió contraseña para '@{$target['username']}'", $curUser);
        sendJson(['success' => true, 'message' => "Contraseña actualizada para '{$target['username']}'."]);
    }

    if (preg_match('#^/users/(\d+)$#', $path, $m) && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $uid = (int)$m[1];
        if ($curUser['id'] === $uid) sendError('No puedes eliminar tu propia cuenta en sesión.', 400);
        $target = $db->query("SELECT * FROM users WHERE id = {$uid}")->fetch();
        if (!$target) sendError('Usuario no encontrado.', 404);
        if (strtolower((string)$target['username']) === 'soportelonet') {
            sendError('La cuenta de soporte técnico de LoNet Solutions está protegida y no puede eliminarse.', 403);
        }
        if ($target['role'] === 'superadmin' && (int)$db->query("SELECT COUNT(*) FROM users WHERE role = 'superadmin'")->fetchColumn() <= 1) {
            sendError('No se puede eliminar el último Super Admin.', 400);
        }
        $db->prepare('DELETE FROM sessions WHERE user_id = ?')->execute([$uid]);
        $db->prepare('DELETE FROM users WHERE id = ?')->execute([$uid]);
        logAudit($db, 'USUARIO_ELIMINADO', 'Usuarios', "Eliminó a '@{$target['username']}'", $curUser, 'EXITOSO', 'ELIMINACION');
        sendJson(['success' => true, 'message' => "Usuario '{$target['username']}' eliminado exitosamente."]);
    }

    if ($path === '/audit-logs' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $limit = max(1, min(500, (int)($_GET['limit'] ?? 200)));
        $sql = 'SELECT * FROM audit_logs WHERE 1=1';
        $params = [];
        $module = trim((string)($_GET['module'] ?? ''));
        $action = trim((string)($_GET['action'] ?? ''));
        $evType = strtoupper(trim((string)($_GET['event_type'] ?? '')));
        $username = trim((string)($_GET['username'] ?? ''));
        $dFrom = substr(trim((string)($_GET['date_from'] ?? '')), 0, 10);
        $dTo = substr(trim((string)($_GET['date_to'] ?? '')), 0, 10);
        $search = trim((string)($_GET['search'] ?? ''));

        if ($module !== '' && $module !== 'todos') { $sql .= ' AND module = ?'; $params[] = $module; }
        if ($action !== '' && $action !== 'todos') { $sql .= ' AND action = ?'; $params[] = $action; }
        if ($evType !== '' && !in_array($evType, ['TODOS', 'ALL'], true)) {
            if ($evType === 'ANULACION') $sql .= " AND (UPPER(COALESCE(event_type,'')) = 'ANULACION' OR action IN ('MESA_CANCELADA','VENTA_DEVUELTA','ITEM_CANCELADO'))";
            elseif ($evType === 'ELIMINACION') $sql .= " AND (UPPER(COALESCE(event_type,'')) = 'ELIMINACION' OR action IN ('ITEM_CANCELADO','PRODUCTO_ELIMINADO','USUARIO_ELIMINADO','GASTO_ELIMINADO','MESA_ELIMINADA','IMAGEN_ELIMINADA'))";
            else { $sql .= " AND UPPER(COALESCE(event_type,'')) = ?"; $params[] = $evType; }
        }
        if ($username !== '' && !in_array(strtolower($username), ['todos', 'all'], true)) { $sql .= ' AND LOWER(username) = LOWER(?)'; $params[] = $username; }
        if ($dFrom !== '') { $sql .= ' AND substr(timestamp, 1, 10) >= ?'; $params[] = $dFrom; }
        if ($dTo !== '') { $sql .= ' AND substr(timestamp, 1, 10) <= ?'; $params[] = $dTo; }
        if ($search !== '') {
            $like = '%' . mb_strtolower($search, 'UTF-8') . '%';
            $sql .= " AND (LOWER(username) LIKE ? OR LOWER(user_fullname) LIKE ? OR LOWER(details) LIKE ? OR LOWER(action) LIKE ? OR LOWER(module) LIKE ? OR LOWER(COALESCE(metadata_json,'')) LIKE ?)";
            array_push($params, $like, $like, $like, $like, $like, $like);
        }
        $sql .= ' ORDER BY id DESC LIMIT ?';
        $params[] = $limit;
        $st = $db->prepare($sql);
        $st->execute($params);
        $logs = [];
        foreach ($st->fetchAll() as $r) {
            $r['id'] = (int)$r['id'];
            $r['metadata'] = !empty($r['metadata_json']) ? (json_decode($r['metadata_json'], true) ?: []) : [];
            if (empty($r['event_type'])) $r['event_type'] = deriveAuditEventType((string)$r['action']);
            $logs[] = $r;
        }
        sendJson($logs);
    }

    if ($path === '/audit-logs/meta' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $rows = $db->query("SELECT DISTINCT username, user_fullname FROM (SELECT username, user_fullname FROM audit_logs WHERE COALESCE(username,'') != '' UNION SELECT username, full_name FROM users WHERE COALESCE(username,'') != '') ORDER BY LOWER(username) ASC")->fetchAll();
        $userMap = [];
        foreach ($rows as $r) {
            $u = $r['username'];
            if (!isset($userMap[$u]) || ($r['user_fullname'] && $r['user_fullname'] !== 'Sistema')) {
                $userMap[$u] = $r['user_fullname'] ?: $u;
            }
        }
        $users = [];
        foreach ($userMap as $u => $fn) $users[] = ['username' => $u, 'full_name' => $fn];
        sendJson([
            'users' => $users,
            'event_types' => [
                ['value' => 'todos', 'label' => 'Todos los eventos'],
                ['value' => 'APERTURA', 'label' => 'Apertura de caja'],
                ['value' => 'CIERRE', 'label' => 'Cierre / Arqueo de caja'],
                ['value' => 'ANULACION', 'label' => 'Anulación de cuentas / ítems'],
                ['value' => 'ELIMINACION', 'label' => 'Eliminación de ítems / registros'],
                ['value' => 'DESCUENTO', 'label' => 'Descuentos manuales'],
                ['value' => 'PRECIO', 'label' => 'Cambios de precio'],
                ['value' => 'PROPINAS', 'label' => 'Liquidación de propinas'],
                ['value' => 'IMAGEN', 'label' => 'Gestión de imágenes'],
                ['value' => 'VENTA', 'label' => 'Ventas y cobros'],
                ['value' => 'CONFIG', 'label' => 'Configuración y marca'],
            ],
        ]);
    }

    if ($path === '/upload-image' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $upDir = dirname(__DIR__) . '/uploads';
        if (!is_dir($upDir)) @mkdir($upDir, 0755, true);
        if (empty($_FILES['file']) || $_FILES['file']['error'] !== UPLOAD_ERR_OK) sendError('Error recibiendo el archivo de imagen.', 400);
        $size = (int)$_FILES['file']['size'];
        if ($size === 0) sendError('El archivo está vacío.', 400);
        if ($size > 5 * 1024 * 1024) sendError('La imagen supera el tamaño máximo de 5 MB.', 400);
        $bytes = file_get_contents($_FILES['file']['tmp_name']);
        $det = $bytes !== false ? validateAndDetectImage($bytes) : null;
        if (!$det) sendError('Formato no permitido. Solo imágenes JPG, PNG o WEBP válidas.', 400);
        $filename = bin2hex(random_bytes(6)) . $det[0];
        if (file_put_contents($upDir . '/' . $filename, $bytes) === false) sendError('No se pudo guardar la imagen en el servidor.', 500);
        $url = '/uploads/' . $filename;
        logAudit($db, 'IMAGEN_SUBIDA', 'Carta & Stock', "Subió imagen '{$filename}'", $curUser, 'EXITOSO', 'IMAGEN', ['url' => $url]);
        sendJson(['success' => true, 'url' => $url, 'size' => $size, 'mime' => $det[1]]);
    }

    if ($path === '/upload-image' && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $url = trim((string)($_GET['url'] ?? ''));
        $deleted = safeDeleteUpload($db, $url);
        if ($deleted) logAudit($db, 'IMAGEN_ELIMINADA', 'Carta & Stock', "Eliminó imagen temporal {$url}", $curUser, 'EXITOSO', 'ELIMINACION');
        sendJson(['success' => true, 'deleted' => $deleted]);
    }

    if (preg_match('#^/products/(\d+)/image$#', $path, $m) && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $pid = (int)$m[1];
        $prod = $db->query("SELECT id, code, name, image_url FROM products WHERE id = {$pid}")->fetch();
        if (!$prod) sendError('Producto no encontrado', 404);
        $oldUrl = trim((string)($prod['image_url'] ?? ''));
        $db->prepare("UPDATE products SET image_url = '' WHERE id = ?")->execute([$pid]);
        bumpSyncVersion($db);
        $deleted = $oldUrl !== '' ? safeDeleteUpload($db, $oldUrl, $pid) : false;
        logAudit($db, 'IMAGEN_ELIMINADA', 'Carta & Stock', "Quitó imagen de '{$prod['name']}'", $curUser, 'EXITOSO', 'ELIMINACION');
        sendJson(['success' => true, 'file_deleted' => $deleted, 'message' => 'Imagen eliminada del producto']);
    }

    if ($path === '/system/reset-for-production' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        if (strtolower((string)$curUser['username']) !== 'soportelonet') {
            sendError('Solo Soporte LoNet Solutions puede ejecutar el reinicio limpio de producción.', 403);
        }
        $db->beginTransaction();
        try {
            foreach (['sale_items', 'sales', 'table_order_items', 'table_orders', 'cash_movements', 'cash_registers', 'purchases', 'expenses', 'dataphone_transactions', 'tip_settlements', 'audit_logs'] as $tblName) {
                $db->exec("DELETE FROM {$tblName}");
                $db->exec("DELETE FROM sqlite_sequence WHERE name = '{$tblName}'");
            }
            $db->exec("DELETE FROM sessions WHERE user_id != " . (int)$curUser['id']);
            $db->exec("DELETE FROM users WHERE LOWER(username) = 'mesero2'");
            $db->exec("DELETE FROM restaurant_tables");
            $db->exec("DELETE FROM sqlite_sequence WHERE name = 'restaurant_tables'");
            $tSt = $db->prepare("INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active) VALUES (?, ?, 'Terraza', 4, 'LIBRE', ?, 1)");
            $tSt->execute(['M1', 'Mesa 1', 1]);
            $tSt->execute(['M2', 'Mesa 2', 2]);
            $zonesJson = json_encode([['value' => 'Terraza', 'label' => 'Terraza', 'emoji' => "☀️"]], JSON_UNESCAPED_UNICODE);
            $db->prepare("INSERT INTO app_settings (key, value, updated_at) VALUES ('business_zones', ?, datetime('now', '-5 hours')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', '-5 hours')")->execute([$zonesJson]);
            bumpSyncVersion($db);
            $db->commit();
            sendJson(['success' => true, 'message' => 'Base de datos reiniciada a estado inicial limpio de producción.']);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if ($path === '/admin/reset-transactions' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        if (($body['confirm'] ?? '') !== 'RESET_CLEAN') {
            sendError('Confirmación requerida.', 400);
        }
        $db->beginTransaction();
        try {
            foreach (['sale_items', 'sales', 'table_order_items', 'table_orders', 'cash_movements', 'cash_registers', 'purchases', 'expenses', 'dataphone_transactions', 'tip_settlements', 'audit_logs'] as $tblName) {
                $db->exec("DELETE FROM {$tblName}");
                $db->exec("DELETE FROM sqlite_sequence WHERE name = '{$tblName}'");
            }
            $db->exec("DELETE FROM users WHERE LOWER(username) NOT IN ('admin', 'soportelonet', 'cajero', 'cocinero', 'mesero')");
            $db->exec("DELETE FROM restaurant_tables");
            $db->exec("DELETE FROM sqlite_sequence WHERE name = 'restaurant_tables'");
            $tIns = $db->prepare("INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active) VALUES (?, ?, 'Terraza', 4, 'LIBRE', ?, 1)");
            $tIns->execute(['M1', 'Mesa 1', 1]);
            $tIns->execute(['M2', 'Mesa 2', 2]);
            $zonesJson = json_encode([['value' => 'Terraza', 'label' => 'Terraza', 'emoji' => '☀️']], JSON_UNESCAPED_UNICODE);
            $db->prepare("INSERT INTO app_settings (key, value, updated_at) VALUES ('business_zones', ?, datetime('now', '-5 hours')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', '-5 hours')")->execute([$zonesJson]);
            bumpSyncVersion($db);
            $db->commit();
            sendJson(['success' => true, 'message' => 'Base de datos limpiada a estado inicial de producción (Terraza con Mesa 1 y Mesa 2, stock intacto).']);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if ($path === '/dashboard' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $monthFilter = trim((string)($_GET['month'] ?? ''));
        $hasMonth = preg_match('/^\d{4}-\d{2}$/', $monthFilter) === 1;
        $sWhere = $hasMonth ? " AND substr(sale_date, 1, 7) = " . $db->quote($monthFilter) : '';
        $sJoinWhere = $hasMonth ? " AND substr(s.sale_date, 1, 7) = " . $db->quote($monthFilter) : '';
        $eWhere = $hasMonth ? " WHERE substr(expense_date, 1, 7) = " . $db->quote($monthFilter) : '';

        $sKpi = $db->query("SELECT COALESCE(SUM(total_sale),0) as total_sales, COALESCE(SUM(total_cost),0) as total_cogs, COALESCE(SUM(total_profit),0) as gross_profit, COALESCE(SUM(tax_iva),0) as total_tax_iva, COALESCE(SUM(tax_impoconsumo),0) as total_tax_impoconsumo, COALESCE(SUM(tip_amount),0) as total_tips, COUNT(*) as total_orders FROM sales WHERE (status != 'Devuelta' OR status IS NULL){$sWhere}")->fetch();
        $rKpi = $db->query("SELECT COALESCE(SUM(total_sale),0) as total_refunded_amount, COUNT(*) as total_refunded_count FROM sales WHERE status = 'Devuelta'{$sWhere}")->fetch();
        $totExp = (float)$db->query("SELECT COALESCE(SUM(amount),0) FROM expenses{$eWhere}")->fetchColumn();
        $totSales = (float)$sKpi['total_sales']; $grossProfit = (float)$sKpi['gross_profit'];
        $invKpi = $db->query("SELECT COALESCE(SUM(CASE WHEN track_stock=1 THEN stock_current*cost_price ELSE 0 END),0) as inventory_cost, COALESCE(SUM(CASE WHEN track_stock=1 THEN stock_current*sale_price ELSE 0 END),0) as inventory_projected, COUNT(CASE WHEN (track_stock=1 AND stock_current<=0) OR is_available=0 THEN 1 END) as out_of_stock, COUNT(CASE WHEN track_stock=1 AND stock_current>0 AND stock_current<=stock_min THEN 1 END) as low_stock, COUNT(*) as total_products, COALESCE(SUM(CASE WHEN track_stock=1 THEN stock_current ELSE 0 END),0) as total_units FROM products")->fetch();
        $byCat = $db->query("SELECT p.category, COALESCE(SUM(si.subtotal_sale),0) as total_sales FROM sale_items si JOIN products p ON si.product_id=p.id JOIN sales s ON si.sale_id=s.id WHERE (s.status!='Devuelta' OR s.status IS NULL){$sJoinWhere} GROUP BY p.category ORDER BY total_sales DESC")->fetchAll();
        $byPay = $db->query("SELECT payment_method, COALESCE(SUM(total_sale),0) as total_amount, COUNT(*) as count FROM sales WHERE (status!='Devuelta' OR status IS NULL){$sWhere} GROUP BY payment_method ORDER BY total_amount DESC")->fetchAll();
        $byMonth = $db->query("SELECT substr(sale_date, 1, 7) as month, COALESCE(SUM(total_sale),0) as total_sales, COALESCE(SUM(total_profit),0) as gross_profit, COALESCE(SUM(tip_amount),0) as total_tips, COUNT(*) as total_orders FROM sales WHERE (status!='Devuelta' OR status IS NULL) AND length(sale_date) >= 7 GROUP BY substr(sale_date, 1, 7) ORDER BY month ASC")->fetchAll();
        $topProds = $db->query("SELECT p.name, p.category, SUM(si.quantity) as units_sold, SUM(si.subtotal_sale) as revenue FROM sale_items si JOIN products p ON si.product_id=p.id JOIN sales s ON si.sale_id=s.id WHERE (s.status!='Devuelta' OR s.status IS NULL){$sJoinWhere} GROUP BY si.product_id ORDER BY units_sold DESC LIMIT 6")->fetchAll();
        $recSales = $db->query("SELECT * FROM sales WHERE 1=1{$sWhere} ORDER BY id DESC LIMIT 10")->fetchAll();
        $buckets = $db->query("SELECT COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0))>0 THEN cash_amount WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END),0) as cash_total, COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0))>0 THEN card_amount WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END),0) as card_total, COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0))>0 THEN transfer_amount WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Datáfono%' AND payment_method NOT LIKE '%Datafono%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END),0) as transfer_total FROM sales WHERE (status!='Devuelta' OR status IS NULL){$sWhere}")->fetch();
        $dp = getDataphoneSettings($db);
        $cardTot = (float)($buckets['card_total'] ?? 0);
        $estComm = round($cardTot * ($dp['dataphone_commission_pct'] / 100.0), 2);
        $estRet = round($cardTot * ($dp['dataphone_retention_pct'] / 100.0), 2);
        $recExp = $db->query("SELECT * FROM expenses{$eWhere} ORDER BY id DESC LIMIT 5")->fetchAll();
        sendJson([
            'selected_month' => $hasMonth ? $monthFilter : '',
            'kpis' => [
                'total_sales' => $totSales, 'total_cogs' => (float)$sKpi['total_cogs'], 'gross_profit' => $grossProfit,
                'total_expenses' => $totExp, 'net_profit' => $grossProfit - $totExp, 'gross_margin' => $totSales > 0 ? round(($grossProfit / $totSales) * 100, 1) : 0.0,
                'total_orders' => (int)$sKpi['total_orders'], 'total_tips' => (float)$sKpi['total_tips'],
                'cash_sales_total' => (float)($buckets['cash_total'] ?? 0), 'card_sales_total' => $cardTot, 'transfer_sales_total' => (float)($buckets['transfer_total'] ?? 0),
                'estimated_card_commission' => $estComm, 'estimated_card_retention' => $estRet, 'estimated_card_net' => max(0.0, round($cardTot - $estComm - $estRet, 2)),
                'inventory_cost' => (float)$invKpi['inventory_cost'], 'inventory_projected' => (float)$invKpi['inventory_projected'],
                'out_of_stock' => (int)$invKpi['out_of_stock'], 'low_stock' => (int)$invKpi['low_stock'], 'total_products' => (int)$invKpi['total_products'], 'total_units' => (int)$invKpi['total_units'],
                'total_refunded_amount' => (float)$rKpi['total_refunded_amount'], 'total_refunded_count' => (int)$rKpi['total_refunded_count'],
            ],
            'sales_by_month' => $byMonth, 'sales_by_category' => $byCat, 'sales_by_payment' => $byPay, 'top_products' => $topProds, 'recent_sales' => $recSales, 'recent_expenses' => $recExp
        ]);
    }

    if ($path === '/products' && $method === 'GET') {
        $user = getOptionalUser($db);
        $isAdmin = $user && $user['role'] === 'superadmin';
        $sql = 'SELECT * FROM products WHERE 1=1'; $params = [];
        $cat = trim((string)($_GET['category'] ?? '')); $search = trim((string)($_GET['search'] ?? ''));
        $alert = ($_GET['alert_only'] ?? 'false') === 'true' || ($_GET['alert_only'] ?? '0') === '1';
        if ($cat !== '' && $cat !== 'Todos') { $sql .= ' AND category = ?'; $params[] = $cat; }
        if ($search !== '') { $sql .= ' AND (LOWER(code) LIKE ? OR LOWER(name) LIKE ? OR LOWER(description) LIKE ?)'; $t = '%' . mb_strtolower($search, 'UTF-8') . '%'; array_push($params, $t, $t, $t); }
        if ($alert) { $sql .= ' AND ((track_stock = 1 AND stock_current <= stock_min) OR is_available = 0)'; }
        $sql .= ' ORDER BY category ASC, name ASC';
        $st = $db->prepare($sql); $st->execute($params);
        $res = [];
        foreach ($st->fetchAll() as $r) $res[] = serializeProductRow($r, $isAdmin);
        sendJson($res);
    }

    if (preg_match('#^/products/(\d+)$#', $path, $m) && $method === 'GET') {
        $user = getOptionalUser($db);
        $row = $db->query('SELECT * FROM products WHERE id = ' . (int)$m[1])->fetch();
        if (!$row) sendError('Producto no encontrado', 404);
        sendJson(serializeProductRow($row, $user && $user['role'] === 'superadmin'));
    }

    if ($path === '/products' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $code = strtoupper(trim((string)($body['code'] ?? ''))); $name = trim((string)($body['name'] ?? ''));
        if ($code === '' || $name === '') sendError('Código y nombre del producto son obligatorios.', 400);
        try {
            $st = $db->prepare('INSERT INTO products (code, name, category, presentation, prep_station, track_stock, is_available, description, stock_initial, stock_current, stock_min, cost_price, sale_price, image_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)');
            $stk = max(0, (int)($body['stock_current'] ?? 0));
            $st->execute([$code, $name, trim((string)$body['category']), trim((string)$body['presentation']), trim((string)($body['prep_station'] ?? 'Cocina')) ?: 'Cocina', (int)($body['track_stock'] ?? 1), (int)($body['is_available'] ?? 1), trim((string)($body['description'] ?? '')), $stk, $stk, max(0, (int)($body['stock_min'] ?? 6)), max(0.0, (float)$body['cost_price']), max(0.0, (float)$body['sale_price']), trim((string)($body['image_url'] ?? ''))]);
            $newId = (int)$db->lastInsertId();
            bumpSyncVersion($db);
            logAudit($db, 'PRODUCTO_CREADO', 'Carta & Stock', "Creó '{$name}' ({$code})", $curUser);
            sendJson(['success' => true, 'id' => $newId, 'message' => 'Plato / producto agregado a la carta']);
        } catch (PDOException $e) {
            sendError('El código de producto ya existe.', 400);
        }
    }

    if (preg_match('#^/products/(\d+)$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db, 'superadmin');
        $pid = (int)$m[1];
        $existing = $db->query("SELECT * FROM products WHERE id = {$pid}")->fetch();
        if (!$existing) sendError('Producto no encontrado', 404);
        $body = getJsonBody();
        $fields = ['name', 'category', 'presentation', 'prep_station', 'track_stock', 'is_available', 'description', 'stock_current', 'stock_min', 'cost_price', 'sale_price', 'image_url'];
        $upd = []; $params = [];
        foreach ($fields as $f) {
            if (array_key_exists($f, $body) && $body[$f] !== null) {
                $upd[] = "{$f} = ?";
                $params[] = is_string($body[$f]) ? trim($body[$f]) : $body[$f];
            }
        }
        if ($upd) {
            $params[] = $pid;
            $db->prepare('UPDATE products SET ' . implode(', ', $upd) . ' WHERE id = ?')->execute($params);
            bumpSyncVersion($db);
        }
        if (array_key_exists('image_url', $body) && !empty($existing['image_url']) && $existing['image_url'] !== trim((string)$body['image_url'])) {
            safeDeleteUpload($db, $existing['image_url'], $pid);
        }
        $oldP = (float)$existing['sale_price']; $newP = isset($body['sale_price']) ? (float)$body['sale_price'] : $oldP;
        if (abs($newP - $oldP) > 0.01) {
            logAudit($db, 'CAMBIO_PRECIO', 'Carta & Stock', "Cambió precio de '{$existing['name']}': $" . number_format($oldP, 0, ',', '.') . ' -> $' . number_format($newP, 0, ',', '.'), $curUser, 'EXITOSO', 'PRECIO');
        }
        sendJson(['success' => true, 'message' => 'Producto actualizado']);
    }

    if (preg_match('#^/products/(\d+)/toggle-availability$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor', 'cocinero']);
        $pid = (int)$m[1];
        $prod = $db->query("SELECT id, name, is_available FROM products WHERE id = {$pid}")->fetch();
        if (!$prod) sendError('Producto no encontrado', 404);
        $newVal = (int)$prod['is_available'] ? 0 : 1;
        $db->prepare('UPDATE products SET is_available = ? WHERE id = ?')->execute([$newVal, $pid]);
        bumpSyncVersion($db);
        $lbl = $newVal ? 'Disponible' : 'Agotado / Suspendido';
        logAudit($db, 'DISPONIBILIDAD_CARTA', 'Carta & Stock', "Marcó '{$prod['name']}' como {$lbl}", $curUser);
        sendJson(['success' => true, 'is_available' => $newVal, 'message' => "'{$prod['name']}' marcado como {$lbl}"]);
    }

    if (preg_match('#^/products/(\d+)$#', $path, $m) && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $providedSecret = trim((string)($_SERVER['HTTP_X_SECRET_KEY'] ?? $body['secret_key'] ?? ''));
        verifyUserSecretKey($db, $curUser, $providedSecret);
        $pid = (int)$m[1];
        $prod = $db->query("SELECT id, code, name, image_url FROM products WHERE id = {$pid}")->fetch();
        if (!$prod) sendError('Producto no encontrado', 404);
        try {
            $db->prepare('DELETE FROM products WHERE id = ?')->execute([$pid]);
            bumpSyncVersion($db);
        } catch (PDOException $e) {
            sendError("Este producto ya tiene historial. Usa 'Pausar' para desactivarlo sin afectar reportes.", 400);
        }
        if (!empty($prod['image_url'])) safeDeleteUpload($db, $prod['image_url'], $pid);
        logAudit($db, 'PRODUCTO_ELIMINADO', 'Carta & Stock', "Eliminó '{$prod['name']}' ({$prod['code']})", $curUser, 'EXITOSO', 'ELIMINACION');
        sendJson(['success' => true, 'message' => 'Producto eliminado']);
    }

    if (preg_match('#^/products/(\d+)/adjust$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $pid = (int)$m[1];
        $body = getJsonBody();
        $qty = (int)($body['quantity'] ?? 0);
        $reason = trim((string)($body['reason'] ?? 'Ajuste manual'));
        if ($qty === 0) sendError('La cantidad de ajuste debe ser distinta de 0.', 400);
        $row = $db->query("SELECT id, name, stock_current FROM products WHERE id = {$pid}")->fetch();
        if (!$row) sendError('Producto no encontrado', 404);
        $newStock = (int)$row['stock_current'] + $qty;
        if ($newStock < 0) sendError('El inventario no puede quedar en negativo', 400);
        $db->prepare('UPDATE products SET stock_current = ? WHERE id = ?')->execute([$newStock, $pid]);
        bumpSyncVersion($db);
        logAudit($db, 'STOCK_AJUSTADO', 'Carta & Stock', "Ajuste en '{$row['name']}': {$qty}, nuevo stock={$newStock} ({$reason})", $curUser);
        sendJson(['success' => true, 'new_stock' => $newStock, 'message' => "Stock actualizado para '{$row['name']}': {$newStock} uds."]);
    }

    if ($path === '/purchases' && $method === 'POST') {
        getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $pid = (int)($body['product_id'] ?? 0); $qty = (int)($body['quantity'] ?? 0); $cost = (float)($body['unit_cost'] ?? -1); $sup = trim((string)($body['supplier'] ?? ''));
        if ($qty <= 0 || $cost < 0 || $sup === '') sendError('Proveedor válido, cantidad > 0 y costo >= 0 son obligatorios.', 400);
        $prod = $db->query("SELECT * FROM products WHERE id = {$pid}")->fetch();
        if (!$prod) sendError('Producto no encontrado', 404);
        $inv = trim((string)($body['invoice_no'] ?? '')) ?: ('FAC-' . date('mdHi'));
        $db->prepare("INSERT INTO purchases (invoice_no, purchase_date, supplier, product_id, product_name, quantity, unit_cost, total_cost, payment_method, payment_status) VALUES (?, datetime('now', '-5 hours'), ?, ?, ?, ?, ?, ?, ?, ?)")
            ->execute([$inv, $sup, $pid, $prod['name'], $qty, $cost, $qty * $cost, (string)($body['payment_method'] ?? 'Transferencia'), (string)($body['payment_status'] ?? 'Pagado')]);
        $db->prepare('UPDATE products SET stock_current = stock_current + ?, cost_price = ? WHERE id = ?')->execute([$qty, $cost, $pid]);
        bumpSyncVersion($db);
        sendJson(['success' => true, 'message' => "Compra registrada. Se sumaron {$qty} unidades a '{$prod['name']}'."]);
    }

    if ($path === '/purchases' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $limit = max(1, min(500, (int)($_GET['limit'] ?? 50)));
        sendJson($db->query("SELECT * FROM purchases ORDER BY id DESC LIMIT {$limit}")->fetchAll());
    }

    if ($path === '/expenses' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $limit = max(1, min(500, (int)($_GET['limit'] ?? 50)));
        sendJson($db->query("SELECT * FROM expenses ORDER BY id DESC LIMIT {$limit}")->fetchAll());
    }

    if ($path === '/expenses' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $concept = trim((string)($body['concept'] ?? '')); $amt = (float)($body['amount'] ?? 0);
        if ($amt <= 0 || $concept === '') sendError('Concepto obligatorio y monto mayor a 0.', 400);
        $cat = trim((string)($body['category'] ?? 'Otros'));
        $db->prepare("INSERT INTO expenses (expense_date, category, concept, amount, payment_method, recipient) VALUES (datetime('now', '-5 hours'), ?, ?, ?, ?, ?)")
            ->execute([$cat, $concept, $amt, (string)($body['payment_method'] ?? 'Efectivo'), trim((string)($body['recipient'] ?? ''))]);
        $id = (int)$db->lastInsertId();
        logAudit($db, 'GASTO_REGISTRADO', 'Gastos', "{$cat}: {$concept} por $" . number_format($amt, 0, ',', '.') . ' COP', $curUser);
        sendJson(['success' => true, 'id' => $id, 'message' => 'Gasto operativo registrado']);
    }

    if (preg_match('#^/expenses/(\d+)$#', $path, $m) && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $eid = (int)$m[1];
        $exp = $db->query("SELECT * FROM expenses WHERE id = {$eid}")->fetch();
        if (!$exp) sendError('Gasto no encontrado', 404);
        $db->exec("DELETE FROM expenses WHERE id = {$eid}");
        logAudit($db, 'GASTO_ELIMINADO', 'Gastos', "Eliminó gasto {$exp['category']}: {$exp['concept']}", $curUser, 'EXITOSO', 'ELIMINACION');
        sendJson(['success' => true, 'message' => 'Gasto eliminado']);
    }

    return false;
}
