<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}

const VALID_BUSINESS_SECTORS = ['restaurante', 'bar', 'licorera', 'minimarket', 'tienda'];
const VALID_LANDING_TABS = ['tables', 'pos', 'inventory', 'sales', 'cash'];

function sendJson($data, int $statusCode = 200): void {
    header('Content-Type: application/json; charset=UTF-8');
    http_response_code($statusCode);
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

function sendError(string $message, int $statusCode = 400): void {
    sendJson(['detail' => $message], $statusCode);
}

function getJsonBody(): array {
    $raw = file_get_contents('php://input');
    if ($raw !== false && strlen($raw) > 2097152) {
        sendError('El cuerpo JSON excede el límite permitido (2 MB).', 413);
    }
    if (!$raw) return [];
    $data = json_decode($raw, true);
    return is_array($data) ? $data : [];
}

function csvSafeCell($value): string {
    if ($value === null) return '';
    $str = (string)$value;
    if ($str !== '' && preg_match('/^[=+\-@\t\r]/', $str)) {
        return "'" . $str;
    }
    return $str;
}

function bumpSyncVersion(PDO $db): void {
    $db->exec("UPDATE sync_meta SET version = version + 1, updated_at = datetime('now', '-5 hours') WHERE key = 'global'");
}

function calcElapsedMinutes(?string $ts): int {
    if (!$ts) return 0;
    $t = strtotime(substr($ts, 0, 19));
    if ($t === false) return 0;
    return max(0, (int)floor((time() - $t) / 60));
}

function deriveAuditEventType(string $action): string {
    $act = strtoupper(trim($action));
    if (in_array($act, ['APERTURA_CAJA', 'CAJA_ABIERTA'], true)) return 'APERTURA';
    if (in_array($act, ['CIERRE_CAJA', 'ARQUEO_CAJA'], true)) return 'CIERRE';
    if (in_array($act, ['MESA_CANCELADA', 'VENTA_DEVUELTA'], true)) return 'ANULACION';
    if (in_array($act, ['ITEM_CANCELADO', 'PRODUCTO_ELIMINADO', 'USUARIO_ELIMINADO', 'GASTO_ELIMINADO', 'MESA_ELIMINADA', 'IMAGEN_ELIMINADA'], true)) return 'ELIMINACION';
    if (in_array($act, ['DESCUENTO_MANUAL', 'DESCUENTO_APLICADO'], true)) return 'DESCUENTO';
    if ($act === 'CAMBIO_PRECIO') return 'PRECIO';
    if ($act === 'PROPINAS_LIQUIDADAS') return 'PROPINAS';
    if ($act === 'IMAGEN_SUBIDA') return 'IMAGEN';
    if (str_starts_with($act, 'CONFIG_')) return 'CONFIG';
    if (str_contains($act, 'VENTA') || $act === 'MESA_COBRADA') return 'VENTA';
    if (str_contains($act, 'LOGIN') || $act === 'LOGOUT') return 'SEGURIDAD';
    return 'OTRO';
}

function logAudit(
    PDO $db,
    string $action,
    string $module,
    string $details,
    ?array $user = null,
    string $status = 'EXITOSO',
    ?string $eventType = null,
    ?array $metadata = null
): void {
    try {
        $evType = strtoupper(trim((string)($eventType ?: deriveAuditEventType($action))));
        $metaJson = $metadata ? json_encode($metadata, JSON_UNESCAPED_UNICODE) : '';
        $rawIp = $_SERVER['REMOTE_ADDR'] ?? '127.0.0.1';
        $ip = filter_var($rawIp, FILTER_VALIDATE_IP) ? $rawIp : '127.0.0.1';
        $stmt = $db->prepare("
            INSERT INTO audit_logs (
                timestamp, user_id, username, user_fullname, user_role,
                action, module, details, ip_address, status, event_type, metadata_json
            ) VALUES (datetime('now', '-5 hours'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ");
        $stmt->execute([
            $user['id'] ?? null,
            $user['username'] ?? 'sistema',
            $user['full_name'] ?? 'Sistema',
            $user['role'] ?? 'sistema',
            $action,
            $module,
            $details,
            $ip,
            $status,
            $evType,
            $metaJson,
        ]);
    } catch (Throwable $e) {
    }
}

function extractBearerToken(): ?string {
    $headers = function_exists('getallheaders') ? getallheaders() : [];
    $auth = $headers['Authorization'] ?? $headers['authorization'] ?? ($_SERVER['HTTP_AUTHORIZATION'] ?? ($_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? ''));
    if ($auth && preg_match('/Bearer\s+(\S+)/i', $auth, $m)) {
        return trim($m[1]);
    }
    $xToken = $headers['x-auth-token'] ?? $headers['X-Auth-Token'] ?? ($_SERVER['HTTP_X_AUTH_TOKEN'] ?? '');
    if ($xToken !== '') {
        return trim((string)$xToken);
    }
    if (!empty($_GET['token'])) {
        return trim((string)$_GET['token']);
    }
    return null;
}


function verifyUserSecretKey(PDO $db, array $curUser, string $providedKey): void {
    $st = $db->prepare('SELECT secret_pin_hash FROM users WHERE id = ?');
    $st->execute([(int)$curUser['id']]);
    $hash = (string)($st->fetchColumn() ?: '');
    if ($hash === '') {
        sendError('Tu cuenta no tiene una clave secreta configurada. Solicita al Super Admin asignarla en Usuarios.', 403);
    }
    $key = trim($providedKey);
    if ($key === '') {
        sendError('Debes ingresar tu clave secreta de autorización.', 403);
    }
    if (!password_verify($key, $hash)) {
        sendError('Clave secreta incorrecta. Operación denegada.', 403);
    }
}

function getCurrentUser(PDO $db, ?string $requiredRole = null, ?array $allowedRoles = null): array {
    $token = extractBearerToken();
    if (!$token) {
        sendError('No autorizado. Inicie sesión para continuar.', 401);
    }
    $stmt = $db->prepare("
        SELECT u.id, u.username, u.full_name, u.role, u.is_active
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.token = ?
          AND s.created_at >= datetime('now', '-29 hours')
    ");
    $stmt->execute([$token]);
    $user = $stmt->fetch();
    if (!$user || !(int)$user['is_active']) {
        sendError('Sesión expirada o usuario inactivo. Por favor inicie sesión.', 401);
    }
    $user['id'] = (int)$user['id'];
    $user['is_active'] = (int)$user['is_active'];
    if ($requiredRole === 'superadmin' && $user['role'] !== 'superadmin') {
        sendError('Acceso denegado: Esta acción es exclusiva para Super Admin.', 403);
    }
    if ($allowedRoles !== null && !in_array($user['role'], $allowedRoles, true)) {
        sendError('Acceso denegado para su rol actual.', 403);
    }
    return $user;
}

function getOptionalUser(PDO $db): ?array {
    try {
        $token = extractBearerToken();
        if (!$token) return null;
        $stmt = $db->prepare("
            SELECT u.id, u.username, u.full_name, u.role, u.is_active
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
              AND s.created_at >= datetime('now', '-29 hours')
        ");
        $stmt->execute([$token]);
        $user = $stmt->fetch();
        if (!$user || !(int)$user['is_active']) return null;
        $user['id'] = (int)$user['id'];
        return $user;
    } catch (Throwable $e) {
        return null;
    }
}

function getBusinessSettings(PDO $db): array {
    $rows = $db->query("
        SELECT key, value FROM app_settings
        WHERE key LIKE 'business_%'
           OR key IN ('enable_tables', 'enable_kds', 'enable_waiters', 'default_landing_tab', 'ticket_prefix')
    ")->fetchAll();
    $raw = [];
    foreach ($rows as $r) {
        $raw[$r['key']] = (string)$r['value'];
    }
    $sector = strtolower(trim($raw['business_sector'] ?? 'restaurante'));
    if (!in_array($sector, VALID_BUSINESS_SECTORS, true)) {
        $sector = 'restaurante';
    }
    $enableTables = ($raw['enable_tables'] ?? '1') === '1';
    $landing = strtolower(trim($raw['default_landing_tab'] ?? ''));
    if (!in_array($landing, VALID_LANDING_TABS, true)) {
        $landing = $enableTables ? 'tables' : 'pos';
    }
    $prefix = substr(preg_replace('/[^A-Z0-9]/', '', strtoupper($raw['ticket_prefix'] ?? 'POS')), 0, 6);
    if (strlen($prefix) < 2) {
        $prefix = 'POS';
    }
    $name = trim($raw['business_name'] ?? '');
    $zones = null;
    if (array_key_exists('business_zones', $raw) && trim($raw['business_zones']) !== '') {
        $decodedZones = json_decode($raw['business_zones'], true);
        if (is_array($decodedZones)) {
            $zones = [];
            foreach ($decodedZones as $z) {
                if (!is_array($z)) continue;
                $zName = trim((string)($z['value'] ?? $z['label'] ?? ''));
                if ($zName === '') continue;
                $zEmoji = trim((string)($z['emoji'] ?? '📍')) ?: '📍';
                $zones[] = ['value' => $zName, 'label' => $zName, 'emoji' => $zEmoji];
            }
        }
    }
    return [
        'business_name' => $name !== '' ? $name : 'Mi Negocio POS',
        'business_subtitle' => trim($raw['business_subtitle'] ?? '') ?: 'Restaurante, Gastrobar & POS',
        'business_handle' => trim($raw['business_handle'] ?? '') ?: '@minegocio',
        'business_nit' => trim($raw['business_nit'] ?? ''),
        'business_address' => trim($raw['business_address'] ?? ''),
        'business_phone' => trim($raw['business_phone'] ?? ''),
        'business_footer' => trim($raw['business_footer'] ?? '') ?: '¡Gracias por tu preferencia! Vuelve pronto.',
        'business_logo_url' => trim($raw['business_logo_url'] ?? ''),
        'business_sector' => $sector,
        'business_zones' => $zones,
        'enable_tables' => $enableTables,
        'enable_kds' => ($raw['enable_kds'] ?? '1') === '1',
        'enable_waiters' => ($raw['enable_waiters'] ?? '1') === '1',
        'default_landing_tab' => $landing,
        'ticket_prefix' => $prefix,
    ];
}

function getDataphoneSettings(PDO $db): array {
    $rows = $db->query("SELECT key, value FROM app_settings WHERE key LIKE 'dataphone_%'")->fetchAll();
    $raw = [];
    foreach ($rows as $r) {
        $raw[$r['key']] = (string)$r['value'];
    }
    $prov = strtoupper(trim($raw['dataphone_provider'] ?? 'SIMULATOR'));
    if (!in_array($prov, ['SIMULATOR', 'WEBHOOK', 'ASSISTED'], true)) {
        $prov = 'SIMULATOR';
    }
    $comm = isset($raw['dataphone_commission_pct']) ? max(0.0, round((float)$raw['dataphone_commission_pct'], 4)) : 2.9;
    $ret = isset($raw['dataphone_retention_pct']) ? max(0.0, round((float)$raw['dataphone_retention_pct'], 4)) : 0.0;
    return [
        'dataphone_provider' => $prov,
        'dataphone_terminal_name' => ($raw['dataphone_terminal_name'] ?? '') !== '' ? $raw['dataphone_terminal_name'] : 'Datáfono Caja Principal',
        'dataphone_webhook_url' => $raw['dataphone_webhook_url'] ?? '',
        'dataphone_api_key' => $raw['dataphone_api_key'] ?? '',
        'dataphone_commission_pct' => $comm,
        'dataphone_retention_pct' => $ret,
        'dataphone_voucher_required' => ($raw['dataphone_voucher_required'] ?? '0') === '1',
        'dataphone_auto_send' => ($raw['dataphone_auto_send'] ?? '1') === '1',
    ];
}

function serializeDataphoneSettings(array $s, bool $isAdmin): array {
    $key = (string)($s['dataphone_api_key'] ?? '');
    $masked = $key !== '' ? (strlen($key) >= 4 ? '••••' . substr($key, -4) : '••••') : '';
    return [
        'dataphone_provider' => $s['dataphone_provider'],
        'dataphone_terminal_name' => $s['dataphone_terminal_name'],
        'dataphone_commission_pct' => $s['dataphone_commission_pct'],
        'dataphone_retention_pct' => $s['dataphone_retention_pct'],
        'dataphone_voucher_required' => $s['dataphone_voucher_required'],
        'dataphone_auto_send' => $s['dataphone_auto_send'],
        'has_api_key' => $key !== '',
        'api_key_masked' => $isAdmin ? $masked : ($key !== '' ? 'Configurada' : ''),
        'has_webhook_url' => !empty($s['dataphone_webhook_url']),
        'dataphone_webhook_url' => $isAdmin ? (string)($s['dataphone_webhook_url'] ?? '') : '',
    ];
}

function validateWebhookUrl(string $url): string {
    $clean = trim($url);
    if ($clean === '') return '';
    if (preg_match('/[\r\n\s]/', $clean)) {
        sendError('La URL del webhook contiene caracteres no permitidos.', 400);
    }
    $parts = parse_url($clean);
    if (!$parts || !in_array(strtolower($parts['scheme'] ?? ''), ['http', 'https'], true) || empty($parts['host'])) {
        sendError('La URL del webhook debe iniciar por http:// o https:// y tener un host válido.', 400);
    }
    return $clean;
}

function classifyPaymentBucket(string $methodName): string {
    $m = mb_strtolower(trim($methodName), 'UTF-8');
    if (str_contains($m, 'efectivo')) return 'cash';
    if (str_contains($m, 'tarjeta') || str_contains($m, 'datáfono') || str_contains($m, 'datafono') || str_contains($m, 'card')) return 'card';
    return 'transfer';
}

function resolvePaymentAllocation(PDO $db, array $input, float $totalFinalSale): array {
    $settings = getDataphoneSettings($db);
    $totalRounded = round($totalFinalSale, 2);
    $cashAmount = 0.0;
    $cardAmount = 0.0;
    $transferAmount = 0.0;
    $breakdown = [];
    $splits = $input['payment_splits'] ?? null;

    if (is_array($splits) && count($splits) > 0) {
        $labels = [];
        $splitSum = 0.0;
        foreach ($splits as $sp) {
            $mClean = trim((string)($sp['method'] ?? ''));
            $amt = round((float)($sp['amount'] ?? 0), 2);
            if ($mClean === '') sendError('Cada método en pago mixto debe tener nombre válido.', 400);
            if ($amt <= 0) sendError("El monto para '{$mClean}' en pago mixto debe ser mayor a 0.", 400);
            $splitSum += $amt;
            $bucket = classifyPaymentBucket($mClean);
            if ($bucket === 'cash') $cashAmount += $amt;
            elseif ($bucket === 'card') $cardAmount += $amt;
            else $transferAmount += $amt;
            if (!in_array($mClean, $labels, true)) $labels[] = $mClean;
            $breakdown[] = ['method' => $mClean, 'bucket' => $bucket, 'amount' => $amt];
        }
        if (abs($splitSum - $totalRounded) > 1.0) {
            sendError('La suma del pago mixto ($' . number_format($splitSum, 0, ',', '.') . ') no coincide con el total a cobrar ($' . number_format($totalRounded, 0, ',', '.') . ').', 400);
        }
        $canonicalMethod = count($labels) === 1 ? $labels[0] : 'Mixto (' . implode(' + ', $labels) . ')';
    } else {
        $pmClean = trim((string)($input['payment_method'] ?? ''));
        if ($pmClean === '') sendError('Debes seleccionar un método de pago.', 400);
        if (mb_strtolower($pmClean, 'UTF-8') === 'mixto') {
            sendError('Para pago mixto debes especificar los montos divididos.', 400);
        }
        $bucket = classifyPaymentBucket($pmClean);
        if ($bucket === 'cash') $cashAmount = $totalRounded;
        elseif ($bucket === 'card') $cardAmount = $totalRounded;
        else $transferAmount = $totalRounded;
        $canonicalMethod = $pmClean;
        $breakdown = [['method' => $canonicalMethod, 'bucket' => $bucket, 'amount' => $totalRounded]];
    }

    $cleanVoucher = substr(trim((string)($input['card_voucher'] ?? '')), 0, 48);
    $cleanBrand = substr(trim((string)($input['card_brand'] ?? '')), 0, 32);
    $cleanLast4 = substr(preg_replace('/\D/', '', (string)($input['card_last4'] ?? '')), -4);
    $cleanTxRef = substr(trim((string)($input['dataphone_tx_ref'] ?? '')), 0, 64);

    if ($cardAmount > 0) {
        if ($settings['dataphone_voucher_required'] && $cleanVoucher === '') {
            sendError('El N° de voucher / aprobación de datáfono es obligatorio según la configuración de Caja.', 400);
        }
        if ($cleanTxRef !== '') {
            $stmt = $db->prepare('SELECT status, approval_code, voucher_no, card_brand, card_last4 FROM dataphone_transactions WHERE tx_ref = ?');
            $stmt->execute([$cleanTxRef]);
            $tx = $stmt->fetch();
            if ($tx) {
                if (in_array($tx['status'], ['RECHAZADA', 'CANCELADA', 'ERROR'], true)) {
                    sendError("La transacción de datáfono {$cleanTxRef} figura como {$tx['status']}.", 400);
                }
                if ($cleanVoucher === '') $cleanVoucher = substr((string)($tx['voucher_no'] ?: $tx['approval_code']), 0, 48);
                if ($cleanBrand === '') $cleanBrand = substr((string)($tx['card_brand'] ?? ''), 0, 32);
                if ($cleanLast4 === '') $cleanLast4 = substr(preg_replace('/\D/', '', (string)($tx['card_last4'] ?? '')), -4);
            }
        }
    } else {
        $cleanVoucher = '';
        $cleanBrand = '';
        $cleanLast4 = '';
        $cleanTxRef = '';
    }

    return [
        'payment_method' => $canonicalMethod,
        'cash_amount' => round($cashAmount, 2),
        'card_amount' => round($cardAmount, 2),
        'transfer_amount' => round($transferAmount, 2),
        'payment_breakdown' => json_encode($breakdown, JSON_UNESCAPED_UNICODE),
        'breakdown_list' => $breakdown,
        'card_voucher' => $cleanVoucher,
        'card_brand' => $cleanBrand,
        'card_last4' => $cleanLast4,
        'dataphone_tx_ref' => $cleanTxRef,
    ];
}

function computeCashRegisterMetrics(PDO $db, array $reg, array $settings): array {
    $regId = (int)$reg['id'];
    $openedAt = $reg['opened_at'];

    $sStmt = $db->prepare("
        SELECT
            COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN cash_amount WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN card_amount WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN transfer_amount WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Datáfono%' AND payment_method NOT LIKE '%Datafono%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count,
            COALESCE(SUM(CASE WHEN COALESCE(card_amount,0) > 0 OR payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN 1 ELSE 0 END), 0) as card_tx_count
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?)) AND status = 'Completada'
    ");
    $sStmt->execute([$regId, $openedAt]);
    $salesStats = $sStmt->fetch() ?: [];

    $rStmt = $db->prepare("
        SELECT COALESCE(SUM(CASE WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN cash_amount WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_refunds
        FROM sales
        WHERE status = 'Devuelta'
          AND ((refund_cash_register_id = ? AND COALESCE(cash_register_id, -1) != ?) OR (refund_cash_register_id IS NULL AND refund_date >= ? AND NOT (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))))
    ");
    $rStmt->execute([$regId, $regId, $openedAt, $regId, $openedAt]);
    $cashRefunds = (float)($rStmt->fetch()['cash_refunds'] ?? 0);

    $mStmt = $db->prepare("SELECT COALESCE(SUM(CASE WHEN movement_type='INGRESO' THEN amount ELSE 0 END),0) as cash_in, COALESCE(SUM(CASE WHEN movement_type='RETIRO' THEN amount ELSE 0 END),0) as cash_out FROM cash_movements WHERE cash_register_id = ?");
    $mStmt->execute([$regId]);
    $movStats = $mStmt->fetch() ?: [];

    $eStmt = $db->prepare("SELECT COALESCE(SUM(amount), 0) as cash_expenses FROM expenses WHERE expense_date >= ? AND payment_method = 'Efectivo'");
    $eStmt->execute([$openedAt]);
    $cashExpenses = (float)($eStmt->fetch()['cash_expenses'] ?? 0);

    $cashSales = (float)($salesStats['cash_sales'] ?? 0);
    $cardSales = (float)($salesStats['card_sales'] ?? 0);
    $transferSales = (float)($salesStats['transfer_sales'] ?? 0);
    $totalSales = (float)($salesStats['total_sales'] ?? 0);
    $salesCount = (int)($salesStats['sales_count'] ?? 0);
    $cardTxCount = (int)($salesStats['card_tx_count'] ?? 0);
    $cashIn = (float)($movStats['cash_in'] ?? 0);
    $cashOut = (float)($movStats['cash_out'] ?? 0);
    $initialCash = (float)($reg['initial_cash'] ?? 0);
    $expectedCash = $initialCash + $cashSales + $cashIn - $cashOut - $cashExpenses - $cashRefunds;

    $commPct = (float)($settings['dataphone_commission_pct'] ?? 0);
    $retPct = (float)($settings['dataphone_retention_pct'] ?? 0);
    $estComm = round($cardSales * ($commPct / 100.0), 2);
    $estRet = round($cardSales * ($retPct / 100.0), 2);
    $estNet = max(0.0, round($cardSales - $estComm - $estRet, 2));

    return [
        'cash_sales' => $cashSales,
        'card_sales' => $cardSales,
        'transfer_sales' => $transferSales,
        'total_sales' => $totalSales,
        'sales_count' => $salesCount,
        'card_tx_count' => $cardTxCount,
        'cash_in' => $cashIn,
        'cash_out' => $cashOut,
        'cash_expenses' => $cashExpenses,
        'cash_refunds' => $cashRefunds,
        'initial_cash' => $initialCash,
        'expected_cash' => $expectedCash,
        'commission_pct' => $commPct,
        'retention_pct' => $retPct,
        'estimated_card_commission' => $estComm,
        'estimated_card_retention' => $estRet,
        'estimated_card_net' => $estNet,
    ];
}

function computeOrderFinancials(PDO $db, array $orderRow): array {
    $orderId = (int)$orderRow['id'];
    $stmt = $db->prepare('SELECT * FROM table_order_items WHERE table_order_id = ? ORDER BY round_no ASC, id ASC');
    $stmt->execute([$orderId]);
    $items = $stmt->fetchAll();

    $activeItems = [];
    foreach ($items as &$it) {
        $it['id'] = (int)$it['id'];
        $it['table_order_id'] = (int)$it['table_order_id'];
        $it['product_id'] = (int)$it['product_id'];
        $it['round_no'] = (int)$it['round_no'];
        $it['quantity'] = (int)$it['quantity'];
        $it['unit_cost'] = (float)$it['unit_cost'];
        $it['unit_price'] = (float)$it['unit_price'];
        $it['subtotal_sale'] = (float)$it['subtotal_sale'];
        $paidQty = max(0, (int)($it['paid_quantity'] ?? 0));
        $it['paid_quantity'] = $paidQty;
        $it['remaining_quantity'] = max(0, $it['quantity'] - $paidQty);
        if ($it['prep_status'] !== 'CANCELADO') {
            $activeItems[] = $it;
        }
    }
    unset($it);

    $grossSubtotal = 0.0;
    $totalOrderCost = 0.0;
    $itemPaidSubtotal = 0.0;
    $unpaidItemsSubtotal = 0.0;
    foreach ($activeItems as $ai) {
        $grossSubtotal += $ai['subtotal_sale'];
        $totalOrderCost += $ai['unit_cost'] * $ai['quantity'];
        $itemPaidSubtotal += $ai['unit_price'] * $ai['paid_quantity'];
        $unpaidItemsSubtotal += $ai['unit_price'] * $ai['remaining_quantity'];
    }
    $grossSubtotal = round($grossSubtotal, 2);
    $totalOrderCost = round($totalOrderCost, 2);
    $itemPaidSubtotal = round($itemPaidSubtotal, 2);
    $unallocatedPaid = max(0.0, round((float)($orderRow['unallocated_paid_amount'] ?? 0), 2));
    $paidAmount = round($itemPaidSubtotal + $unallocatedPaid, 2);
    $remainingSubtotal = max(0.0, round($unpaidItemsSubtotal - $unallocatedPaid, 2));
    $paidCost = min($totalOrderCost, max(0.0, round((float)($orderRow['paid_cost'] ?? 0), 2)));
    $remainingCost = max(0.0, round($totalOrderCost - $paidCost, 2));

    $pStmt = $db->prepare("
        SELECT id, ticket_no, sale_date, payment_method, subtotal, discount_amount, tip_amount,
               tax_iva, tax_impoconsumo, total_sale, payer_label, split_type,
               card_voucher, card_brand, card_last4, seller_name, status
        FROM sales WHERE table_order_id = ? AND status = 'Completada' ORDER BY id ASC
    ");
    $pStmt->execute([$orderId]);
    $payments = $pStmt->fetchAll();

    return [
        'items' => $items,
        'active_items' => $activeItems,
        'gross_subtotal' => $grossSubtotal,
        'total_order_cost' => $totalOrderCost,
        'item_paid_subtotal' => $itemPaidSubtotal,
        'unallocated_paid_amount' => $unallocatedPaid,
        'paid_amount' => $paidAmount,
        'remaining_subtotal' => $remainingSubtotal,
        'paid_cost' => $paidCost,
        'remaining_cost' => $remainingCost,
        'payments' => $payments,
    ];
}

function buildTableOrderDetail(PDO $db, ?array $orderRow): ?array {
    if (!$orderRow) return null;
    $fin = computeOrderFinancials($db, $orderRow);
    $order = $orderRow;
    $order['id'] = (int)$order['id'];
    $order['table_id'] = (int)$order['table_id'];
    $order['guests'] = (int)$order['guests'];
    $order['items'] = $fin['items'];
    $active = $fin['active_items'];
    $itemsCount = 0;
    $pending = 0;
    $prep = 0;
    $ready = 0;
    $deliv = 0;
    foreach ($active as $it) {
        $itemsCount += $it['quantity'];
        if ($it['prep_status'] === 'PENDIENTE') $pending++;
        elseif ($it['prep_status'] === 'EN_PREPARACION') $prep++;
        elseif ($it['prep_status'] === 'LISTO') $ready++;
        elseif ($it['prep_status'] === 'ENTREGADO') $deliv++;
    }
    $order['items_count'] = $itemsCount;
    $order['subtotal'] = $fin['gross_subtotal'];
    $order['gross_subtotal'] = $fin['gross_subtotal'];
    $order['paid_amount'] = $fin['paid_amount'];
    $order['unallocated_paid_amount'] = $fin['unallocated_paid_amount'];
    $order['remaining_subtotal'] = $fin['remaining_subtotal'];
    $order['suggested_tip_10'] = round($fin['remaining_subtotal'] * 0.10);
    $order['payments'] = $fin['payments'];
    $order['payments_count'] = count($fin['payments']);
    $order['elapsed_minutes'] = calcElapsedMinutes($order['opened_at'] ?? null);
    $order['pending_count'] = $pending;
    $order['preparing_count'] = $prep;
    $order['ready_count'] = $ready;
    $order['delivered_count'] = $deliv;
    return $order;
}

function aggregateTableSaleItems(array $pairs): array {
    $agg = [];
    foreach ($pairs as [$it, $qty]) {
        if ($qty <= 0) continue;
        $pid = (int)$it['product_id'];
        $subS = round((float)$it['unit_price'] * $qty, 2);
        $subC = round((float)$it['unit_cost'] * $qty, 2);
        if (!isset($agg[$pid])) {
            $agg[$pid] = [
                'product_id' => $pid,
                'product_name' => $it['product_name'],
                'quantity' => $qty,
                'unit_cost' => (float)$it['unit_cost'],
                'unit_price' => (float)$it['unit_price'],
                'subtotal_sale' => $subS,
                'subtotal_cost' => $subC,
                'subtotal_profit' => round($subS - $subC, 2),
            ];
        } else {
            $agg[$pid]['quantity'] += $qty;
            $agg[$pid]['subtotal_sale'] = round($agg[$pid]['subtotal_sale'] + $subS, 2);
            $agg[$pid]['subtotal_cost'] = round($agg[$pid]['subtotal_cost'] + $subC, 2);
            $agg[$pid]['subtotal_profit'] = round($agg[$pid]['subtotal_profit'] + ($subS - $subC), 2);
        }
    }
    return array_values($agg);
}

function resolveWaiterDateRange(?string $preset, ?string $dateFrom, ?string $dateTo): array {
    $today = date('Y-m-d');
    $p = strtolower(trim((string)($preset ?? 'today')));
    if ($p === 'week') {
        $dow = (int)date('N') - 1;
        $start = date('Y-m-d', strtotime("-{$dow} days"));
        $end = $today;
    } elseif ($p === 'month') {
        $start = date('Y-m-01');
        $end = $today;
    } elseif ($p === 'all') {
        $start = '2020-01-01';
        $end = $today;
    } elseif ($p === 'custom' && $dateFrom && $dateTo) {
        $start = substr($dateFrom, 0, 10);
        $end = substr($dateTo, 0, 10);
    } else {
        $p = 'today';
        $start = $today;
        $end = $today;
    }
    if ($start > $end) {
        [$start, $end] = [$end, $start];
    }
    return [$p, $start, $end];
}

function splitTipCashElectronic(array $sale): array {
    $tip = max(0.0, (float)($sale['tip_amount'] ?? 0));
    if ($tip <= 0) return [0.0, 0.0];
    $cAmt = (float)($sale['cash_amount'] ?? 0);
    $kAmt = (float)($sale['card_amount'] ?? 0);
    $tAmt = (float)($sale['transfer_amount'] ?? 0);
    $allocSum = $cAmt + $kAmt + $tAmt;
    if ($allocSum > 0) {
        $cashShare = round($tip * ($cAmt / $allocSum), 2);
        return [$cashShare, round($tip - $cashShare, 2)];
    }
    $pm = strtolower((string)($sale['payment_method'] ?? ''));
    if (str_contains($pm, 'efectivo')) {
        return [round($tip, 2), 0.0];
    }
    return [0.0, round($tip, 2)];
}

function buildWaitersReportData(PDO $db, string $preset, string $dFrom, string $dTo): array {
    $sStmt = $db->prepare("
        SELECT id, ticket_no, sale_date, waiter_name, table_order_id, total_sale, tip_amount,
               cash_amount, card_amount, transfer_amount, payment_method, tip_status, tip_settled_at, tip_settled_by
        FROM sales
        WHERE status = 'Completada'
          AND TRIM(COALESCE(waiter_name, '')) != ''
          AND substr(sale_date, 1, 10) >= ?
          AND substr(sale_date, 1, 10) <= ?
        ORDER BY id DESC
    ");
    $sStmt->execute([$dFrom, $dTo]);
    $salesRows = $sStmt->fetchAll();

    $uStmt = $db->query("SELECT full_name FROM users WHERE role = 'mesero' AND is_active = 1 ORDER BY id ASC");
    $stats = [];
    $initWaiter = static function (string $name): array {
        return [
            'waiter_name' => $name,
            'tickets_count' => 0,
            'order_keys' => [],
            'total_sales' => 0.0,
            'total_tips' => 0.0,
            'cash_tips' => 0.0,
            'electronic_tips' => 0.0,
            'pending_tips' => 0.0,
            'settled_tips' => 0.0,
            'last_sale_at' => '',
        ];
    };
    foreach ($uStmt->fetchAll() as $u) {
        $fn = trim((string)($u['full_name'] ?? ''));
        if ($fn !== '') $stats[$fn] = $initWaiter($fn);
    }

    foreach ($salesRows as $r) {
        $wName = trim((string)($r['waiter_name'] ?? ''));
        if ($wName === '') continue;
        if (!isset($stats[$wName])) $stats[$wName] = $initWaiter($wName);
        $d = &$stats[$wName];
        $d['tickets_count']++;
        $oKey = $r['table_order_id'] ? ('O_' . $r['table_order_id']) : ('S_' . $r['id']);
        $d['order_keys'][$oKey] = true;
        $d['total_sales'] = round($d['total_sales'] + (float)($r['total_sale'] ?? 0), 2);
        $tip = (float)($r['tip_amount'] ?? 0);
        if ($tip > 0) {
            [$ct, $et] = splitTipCashElectronic($r);
            $d['total_tips'] = round($d['total_tips'] + $tip, 2);
            $d['cash_tips'] = round($d['cash_tips'] + $ct, 2);
            $d['electronic_tips'] = round($d['electronic_tips'] + $et, 2);
            if (strtoupper((string)($r['tip_status'] ?? 'PENDIENTE')) === 'ENTREGADA') {
                $d['settled_tips'] = round($d['settled_tips'] + $tip, 2);
            } else {
                $d['pending_tips'] = round($d['pending_tips'] + $tip, 2);
            }
        }
        if ($d['last_sale_at'] === '' || (string)$r['sale_date'] > $d['last_sale_at']) {
            $d['last_sale_at'] = (string)($r['sale_date'] ?? '');
        }
        unset($d);
    }

    $waiterRows = [];
    foreach ($stats as $d) {
        $acc = count($d['order_keys']);
        $avg = $acc > 0 ? round($d['total_sales'] / $acc, 0) : 0.0;
        $tStatus = 'SIN PROPINAS';
        if ($d['total_tips'] > 0) {
            if ($d['pending_tips'] > 0.01 && $d['settled_tips'] > 0.01) $tStatus = 'PARCIAL';
            elseif ($d['pending_tips'] > 0.01) $tStatus = 'PENDIENTE';
            else $tStatus = 'ENTREGADA';
        }
        $waiterRows[] = [
            'waiter_name' => $d['waiter_name'],
            'accounts_count' => $acc,
            'tickets_count' => $d['tickets_count'],
            'total_sales' => $d['total_sales'],
            'avg_ticket' => $avg,
            'total_tips' => $d['total_tips'],
            'cash_tips' => $d['cash_tips'],
            'electronic_tips' => $d['electronic_tips'],
            'pending_tips' => $d['pending_tips'],
            'settled_tips' => $d['settled_tips'],
            'tip_status' => $tStatus,
            'last_sale_at' => $d['last_sale_at'],
        ];
    }

    usort($waiterRows, fn($a, $b) => [$b['total_sales'], $b['total_tips']] <=> [$a['total_sales'], $a['total_tips']]);
    $topBySales = $waiterRows;
    $topByAvg = $waiterRows;
    usort($topByAvg, fn($a, $b) => [$b['avg_ticket'], $b['total_sales']] <=> [$a['avg_ticket'], $a['total_sales']]);

    $settleSt = $db->query('SELECT * FROM tip_settlements ORDER BY id DESC LIMIT 30');
    $settlements = $settleSt ? $settleSt->fetchAll() : [];

    $totSalesAll = round(array_sum(array_column($waiterRows, 'total_sales')), 2);
    $totAccAll = array_sum(array_column($waiterRows, 'accounts_count'));
    $avgTicketAll = $totAccAll > 0 ? round($totSalesAll / $totAccAll, 0) : 0.0;

    return [
        'period' => ['preset' => $preset, 'date_from' => $dFrom, 'date_to' => $dTo],
        'summary' => [
            'total_sales' => $totSalesAll,
            'total_accounts' => $totAccAll,
            'avg_ticket' => $avgTicketAll,
            'total_tips' => round(array_sum(array_column($waiterRows, 'total_tips')), 2),
            'cash_tips' => round(array_sum(array_column($waiterRows, 'cash_tips')), 2),
            'electronic_tips' => round(array_sum(array_column($waiterRows, 'electronic_tips')), 2),
            'pending_tips' => round(array_sum(array_column($waiterRows, 'pending_tips')), 2),
            'settled_tips' => round(array_sum(array_column($waiterRows, 'settled_tips')), 2),
            'top_sales_waiter' => $topBySales[0]['waiter_name'] ?? '',
            'top_avg_ticket_waiter' => $topByAvg[0]['waiter_name'] ?? '',
        ],
        'waiters' => $waiterRows,
        'top_by_sales' => $topBySales,
        'top_by_avg_ticket' => $topByAvg,
        'recent_settlements' => $settlements,
    ];
}

function validateAndDetectImage(string $bytes): ?array {
    if (strlen($bytes) < 12) return null;
    if (str_starts_with($bytes, "\xFF\xD8\xFF")) return ['.jpg', 'image/jpeg'];
    if (str_starts_with($bytes, "\x89PNG\r\n\x1a\n")) return ['.png', 'image/png'];
    if (substr($bytes, 0, 4) === 'RIFF' && substr($bytes, 8, 4) === 'WEBP') return ['.webp', 'image/webp'];
    return null;
}

function safeDeleteUpload(PDO $db, ?string $url, ?int $excludeProductId = null): bool {
    $cleanUrl = trim((string)($url ?? ''));
    if (!str_starts_with($cleanUrl, '/uploads/')) return false;
    $rel = ltrim(substr($cleanUrl, strlen('/uploads/')), '/');
    if ($rel === '' || str_contains($rel, '/') || str_contains($rel, '\\') || str_contains($rel, '..')) return false;

    $uploadsDir = realpath(dirname(__DIR__) . '/uploads');
    if (!$uploadsDir) return false;
    $targetPath = realpath($uploadsDir . DIRECTORY_SEPARATOR . $rel);
    if (!$targetPath || !str_starts_with($targetPath, $uploadsDir . DIRECTORY_SEPARATOR)) return false;

    if ($excludeProductId !== null) {
        $st = $db->prepare('SELECT COUNT(*) FROM products WHERE image_url = ? AND id != ?');
        $st->execute([$cleanUrl, $excludeProductId]);
    } else {
        $st = $db->prepare('SELECT COUNT(*) FROM products WHERE image_url = ?');
        $st->execute([$cleanUrl]);
    }
    if ((int)$st->fetchColumn() > 0) return false;

    $logoSt = $db->prepare("SELECT COUNT(*) FROM app_settings WHERE key = 'business_logo_url' AND value = ?");
    $logoSt->execute([$cleanUrl]);
    if ((int)$logoSt->fetchColumn() > 0) return false;

    return is_file($targetPath) && @unlink($targetPath);
}
