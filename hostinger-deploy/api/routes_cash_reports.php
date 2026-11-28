<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}

function dispatchDataphoneWebhook(string $url, string $apiKey, array $payload): array {
    $cleanUrl = validateWebhookUrl($url);
    $body = json_encode($payload, JSON_UNESCAPED_UNICODE);
    $headers = [
        'Content-Type: application/json',
        'User-Agent: SimplePOS-DataphoneBridge/2.1',
    ];
    if ($apiKey !== '') {
        $headers[] = 'Authorization: Bearer ' . $apiKey;
        $headers[] = 'X-SimplePOS-Signature: ' . hash_hmac('sha256', (string)$body, $apiKey);
    }
    $ctx = stream_context_create([
        'http' => [
            'method' => 'POST',
            'header' => implode("\r\n", $headers) . "\r\n",
            'content' => $body,
            'timeout' => 5,
            'ignore_errors' => true,
        ],
    ]);
    $raw = @file_get_contents($cleanUrl, false, $ctx);
    $code = 0;
    if (!empty($http_response_header) && preg_match('#HTTP/\S+\s+(\d{3})#', $http_response_header[0], $m)) {
        $code = (int)$m[1];
    }
    if ($raw === false || $code === 0) {
        return [false, 0, '', [], 'Sin respuesta del webhook'];
    }
    $parsed = json_decode($raw, true);
    if (!is_array($parsed)) $parsed = ['raw' => substr($raw, 0, 500)];
    $ok = $code >= 200 && $code < 300;
    return [$ok, $code, substr($raw, 0, 2000), $parsed, $ok ? '' : "HTTP {$code}"];
}

function handleCashAndReportRoutes(PDO $db, string $path, string $method): bool {
    if ($path === '/sync/version' && $method === 'GET') {
        getCurrentUser($db);
        $meta = $db->query("SELECT version, updated_at FROM sync_meta WHERE key = 'global'")->fetch() ?: ['version' => 1, 'updated_at' => ''];
        $kStats = $db->query("
            SELECT
                COALESCE(SUM(CASE WHEN toi.prep_station='Cocina' AND toi.prep_status IN ('PENDIENTE','EN_PREPARACION') THEN 1 ELSE 0 END),0) as pending_kitchen,
                COALESCE(SUM(CASE WHEN toi.prep_station='Barra' AND toi.prep_status IN ('PENDIENTE','EN_PREPARACION') THEN 1 ELSE 0 END),0) as pending_bar,
                COALESCE(SUM(CASE WHEN toi.prep_status='LISTO' THEN 1 ELSE 0 END),0) as ready_items
            FROM table_order_items toi JOIN table_orders to2 ON toi.table_order_id=to2.id
            WHERE to2.status IN ('ABIERTA','CUENTA_SOLICITADA')
        ")->fetch();
        $tStats = $db->query("SELECT COALESCE(SUM(CASE WHEN status='OCUPADA' THEN 1 ELSE 0 END),0) as tables_occupied, COALESCE(SUM(CASE WHEN status='CUENTA' THEN 1 ELSE 0 END),0) as tables_bill FROM restaurant_tables WHERE is_active = 1")->fetch();
        sendJson([
            'version' => (int)$meta['version'],
            'updated_at' => $meta['updated_at'],
            'pending_kitchen' => (int)($kStats['pending_kitchen'] ?? 0),
            'pending_bar' => (int)($kStats['pending_bar'] ?? 0),
            'ready_items' => (int)($kStats['ready_items'] ?? 0),
            'tables_occupied' => (int)($tStats['tables_occupied'] ?? 0),
            'tables_bill' => (int)($tStats['tables_bill'] ?? 0),
        ]);
    }

    if ($path === '/system-info' && $method === 'GET') {
        $rawHost = (string)($_SERVER['HTTP_HOST'] ?? $_SERVER['SERVER_NAME'] ?? 'localhost');
        $isHttps = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') || (isset($_SERVER['SERVER_PORT']) && (int)$_SERVER['SERVER_PORT'] === 443);
        $proto = $isHttps ? 'https' : 'http';
        $biz = getBusinessSettings($db);
        $handle = trim((string)($biz['business_handle'] ?? ''));
        sendJson([
            'local_ip' => $rawHost,
            'port' => $isHttps ? 443 : (int)($_SERVER['SERVER_PORT'] ?? 80),
            'wifi_url' => "{$proto}://{$rawHost}/",
            'restaurant' => $handle !== '' ? "{$biz['business_name']} ({$handle})" : $biz['business_name'],
            'business_name' => $biz['business_name'],
            'business_sector' => $biz['business_sector'],
        ]);
    }

    if ($path === '/export/excel' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        $biz = getBusinessSettings($db);
        $slug = trim((string)preg_replace('/[^a-zA-Z0-9_-]+/', '_', $biz['business_name']), '_') ?: 'Simple_POS';

        $prodRows = [];
        foreach ($db->query('SELECT * FROM products ORDER BY category, name')->fetchAll() as $r) {
            $cost = (float)$r['cost_price']; $sale = (float)$r['sale_price'];
            $profit = $sale - $cost;
            $pct = $sale > 0 ? ($profit / $sale) : 0.0;
            $prodRows[] = [
                $r['code'], $r['name'], $r['category'], $r['prep_station'] ?: 'Cocina',
                ((int)$r['track_stock'] ? 'Sí (Unidad)' : 'Al momento'),
                ((int)$r['track_stock'] ? (int)$r['stock_current'] : '-'),
                $cost, $sale, $profit, $pct
            ];
        }

        $saleRows = [];
        foreach ($db->query('SELECT * FROM sales ORDER BY id DESC')->fetchAll() as $r) {
            $saleRows[] = [
                $r['ticket_no'], $r['sale_date'], $r['order_type'] ?: 'Mostrador', $r['table_name'] ?: '-',
                $r['waiter_name'] ?: '-', $r['seller_name'] ?: 'Cajero', $r['payment_method'],
                (float)$r['subtotal'], (float)$r['discount_amount'], (float)$r['tip_amount'],
                (float)$r['total_sale'], (float)$r['total_cost'], (float)$r['total_profit'],
                $r['status'] ?: 'Completada', $r['notes'] ?: ''
            ];
        }

        $expRows = [];
        foreach ($db->query('SELECT * FROM expenses ORDER BY id DESC')->fetchAll() as $r) {
            $expRows[] = [$r['expense_date'], $r['category'], $r['concept'], (float)$r['amount'], $r['payment_method'], $r['recipient'] ?: ''];
        }

        $crRows = [];
        foreach ($db->query('SELECT * FROM cash_registers ORDER BY id DESC')->fetchAll() as $r) {
            $crRows[] = [
                (int)$r['id'], $r['opened_at'], $r['closed_at'] ?: '', $r['closed_by'] ?: $r['opened_by'], $r['status'],
                (float)$r['initial_cash'], (float)$r['cash_sales'], (float)$r['card_sales'], (float)$r['transfer_sales'],
                (float)$r['expected_cash'], (float)$r['counted_cash'], (float)$r['difference'],
                (float)($r['counted_card'] ?? 0), (float)($r['card_difference'] ?? 0),
                ((float)($r['commission_pct'] ?? 0)) / 100.0, (float)($r['estimated_card_commission'] ?? 0),
                (float)($r['estimated_card_retention'] ?? 0), (float)($r['estimated_card_net'] ?? 0), $r['notes'] ?: ''
            ];
        }

        $sheets = [
            ['title' => 'Carta e Inventario COP', 'headers' => ['Código', 'Plato / Producto', 'Categoría', 'Estación', 'Control Stock', 'Stock Actual', 'Costo (COP)', 'Precio Venta (COP)', 'Margen Unitario (COP)', 'Margen %'], 'rows' => $prodRows, 'moneyCols' => [7, 8, 9], 'pctCols' => [10]],
            ['title' => 'Ventas y Mesas COP', 'headers' => ['Ticket', 'Fecha', 'Tipo', 'Mesa', 'Mesero', 'Cajero', 'Método Pago', 'Subtotal', 'Descuento', 'Propina', 'Total Cobrado', 'Costo', 'Ganancia', 'Estado', 'Notas'], 'rows' => $saleRows, 'moneyCols' => [8, 9, 10, 11, 12, 13], 'pctCols' => []],
            ['title' => 'Gastos Operativos', 'headers' => ['Fecha', 'Categoría', 'Concepto', 'Monto (COP)', 'Método Pago', 'Beneficiario'], 'rows' => $expRows, 'moneyCols' => [4], 'pctCols' => []],
            ['title' => 'Arqueos y Cierres Z', 'headers' => ['Turno #', 'Apertura', 'Cierre', 'Cajero', 'Estado', 'Base Inicial', 'Ventas Efectivo', 'Ventas Datáfono', 'Nequi/Transfer', 'Efectivo Esperado', 'Efectivo Contado', 'Dif. Efectivo', 'Lote Datáfono', 'Dif. Datáfono', 'Comisión %', 'Comisión Est.', 'Retención Est.', 'Neto Banco Est.', 'Notas'], 'rows' => $crRows, 'moneyCols' => [6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18], 'pctCols' => [15]],
        ];
        streamWorkbookDownload($sheets, "Reporte_Finanzas_{$slug}_COP_" . date('Ymd_Hi'));
    }

    if ($path === '/reports/waiters' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        [$p, $df, $dt] = resolveWaiterDateRange($_GET['preset'] ?? 'today', $_GET['date_from'] ?? null, $_GET['date_to'] ?? null);
        sendJson(buildWaitersReportData($db, $p, $df, $dt));
    }

    if ($path === '/reports/waiters/settle-tips' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $wName = trim((string)($body['waiter_name'] ?? ''));
        if ($wName === '') sendError('Debes indicar el nombre del mesero.', 400);
        $df = substr(trim((string)($body['date_from'] ?? '')), 0, 10);
        $dt = substr(trim((string)($body['date_to'] ?? '')), 0, 10);
        $notes = trim((string)($body['notes'] ?? ''));

        $db->beginTransaction();
        try {
            $sql = "SELECT id, ticket_no, tip_amount, cash_amount, card_amount, transfer_amount, payment_method FROM sales WHERE status = 'Completada' AND LOWER(TRIM(COALESCE(waiter_name,''))) = LOWER(?) AND COALESCE(tip_amount,0) > 0 AND UPPER(COALESCE(tip_status,'PENDIENTE')) != 'ENTREGADA'";
            $params = [$wName];
            if ($df !== '') { $sql .= ' AND substr(sale_date,1,10) >= ?'; $params[] = $df; }
            if ($dt !== '') { $sql .= ' AND substr(sale_date,1,10) <= ?'; $params[] = $dt; }
            $st = $db->prepare($sql); $st->execute($params);
            $rows = $st->fetchAll();
            if (!$rows) sendError("{$wName} no tiene propinas pendientes por liquidar en el período seleccionado.", 400);

            $totTips = 0.0; $cashTips = 0.0; $elecTips = 0.0; $ids = [];
            foreach ($rows as $r) {
                [$ct, $et] = splitTipCashElectronic($r);
                $totTips = round($totTips + (float)$r['tip_amount'], 2);
                $cashTips = round($cashTips + $ct, 2);
                $elecTips = round($elecTips + $et, 2);
                $ids[] = (int)$r['id'];
            }
            $settler = $curUser['full_name'] ?: $curUser['username'];
            $db->prepare("INSERT INTO tip_settlements (waiter_name, date_from, date_to, total_tips, cash_tips, electronic_tips, sales_count, settled_by, notes, settled_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', '-5 hours'))")
                ->execute([$wName, $df, $dt, $totTips, $cashTips, $elecTips, count($ids), $settler, $notes]);
            $sid = (int)$db->lastInsertId();
            $ph = implode(',', array_fill(0, count($ids), '?'));
            $uParams = array_merge([$settler, $sid], $ids);
            $db->prepare("UPDATE sales SET tip_status = 'ENTREGADA', tip_settled_at = datetime('now', '-5 hours'), tip_settled_by = ?, tip_settlement_id = ? WHERE id IN ({$ph})")->execute($uParams);
            bumpSyncVersion($db);
            $db->commit();
            logAudit($db, 'PROPINAS_LIQUIDADAS', 'Meseros y Propinas', "Liquidó propinas a {$wName} por $" . number_format($totTips, 0, ',', '.') . ' COP', $curUser, 'EXITOSO', 'PROPINAS', ['settlement_id' => $sid, 'waiter_name' => $wName, 'total_tips' => $totTips]);
            sendJson(['success' => true, 'message' => "Propinas liquidadas a {$wName}: $" . number_format($totTips, 0, ',', '.') . ' COP', 'settlement' => ['id' => $sid, 'waiter_name' => $wName, 'total_tips' => $totTips, 'cash_tips' => $cashTips, 'electronic_tips' => $elecTips, 'sales_count' => count($ids), 'settled_by' => $settler]]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if ($path === '/reports/waiters/export' && $method === 'GET') {
        getCurrentUser($db, 'superadmin');
        [$p, $df, $dt] = resolveWaiterDateRange($_GET['preset'] ?? 'today', $_GET['date_from'] ?? null, $_GET['date_to'] ?? null);
        $rep = buildWaitersReportData($db, $p, $df, $dt);
        $periodLbl = "{$df} a {$dt}";
        $rows1 = [];
        foreach ($rep['waiters'] as $w) {
            $rows1[] = [$w['waiter_name'], $w['accounts_count'], $w['tickets_count'], $w['total_sales'], $w['avg_ticket'], $w['total_tips'], $w['cash_tips'], $w['electronic_tips'], $w['pending_tips'], $w['settled_tips'], $w['tip_status'], $periodLbl];
        }
        $rows2 = [];
        foreach ($rep['recent_settlements'] as $s) {
            $rows2[] = [(int)$s['id'], $s['settled_at'], $s['waiter_name'], $s['date_from'] ?: '-', $s['date_to'] ?: '-', (float)$s['total_tips'], (float)$s['cash_tips'], (float)$s['electronic_tips'], (int)$s['sales_count'], $s['settled_by'], $s['notes'] ?: ''];
        }
        $sheets = [
            ['title' => 'Rendimiento y Propinas', 'headers' => ['Mesero', 'Cuentas / Mesas', 'Tickets', 'Total Vendido (COP)', 'Ticket Promedio', 'Total Propinas', 'Propina Efectivo', 'Propina Electrónica', 'Pendiente Entregar', 'Liquidado', 'Estado', 'Período'], 'rows' => $rows1, 'moneyCols' => [4, 5, 6, 7, 8, 9, 10], 'pctCols' => []],
            ['title' => 'Historial Liquidaciones', 'headers' => ['ID', 'Fecha Liquidación', 'Mesero', 'Desde', 'Hasta', 'Total Liquidado', 'Efectivo', 'Electrónico', 'Tickets', 'Autorizado Por', 'Notas'], 'rows' => $rows2, 'moneyCols' => [6, 7, 8], 'pctCols' => []],
        ];
        streamWorkbookDownload($sheets, "Reporte_Meseros_Propinas_{$df}_{$dt}");
    }

    if ($path === '/cash-register/current' && $method === 'GET') {
        getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $settings = getDataphoneSettings($db);
        $reg = $db->query("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
        if (!$reg) sendJson(['is_open' => false, 'register' => null, 'dataphone_settings' => serializeDataphoneSettings($settings, false)]);
        $metrics = computeCashRegisterMetrics($db, $reg, $settings);
        $movs = $db->query("SELECT * FROM cash_movements WHERE cash_register_id = {$reg['id']} ORDER BY id DESC")->fetchAll();
        sendJson(['is_open' => true, 'register' => array_merge(['id' => (int)$reg['id'], 'opened_at' => $reg['opened_at'], 'opened_by' => $reg['opened_by'], 'status' => $reg['status'], 'notes' => $reg['notes']], $metrics, ['dataphone_provider' => $settings['dataphone_provider'], 'dataphone_terminal_name' => $settings['dataphone_terminal_name'], 'movements' => $movs])]);
    }

    if ($path === '/cash-register/open' && $method === 'POST') {
        $user = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $body = getJsonBody();
        $initCash = (float)($body['initial_cash'] ?? 0);
        if ($initCash < 0) sendError('La base inicial en efectivo no puede ser negativa.', 400);
        if ($db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' LIMIT 1")->fetch()) sendError('Ya existe un turno de caja abierto. Ciérrelo antes de abrir uno nuevo.', 400);
        $opener = $user['full_name']; $notes = trim((string)($body['notes'] ?? ''));
        $db->prepare("INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes) VALUES (datetime('now', '-5 hours'), ?, ?, 'ABIERTA', ?)")->execute([$opener, $initCash, $notes]);
        $regId = (int)$db->lastInsertId();
        logAudit($db, 'APERTURA_CAJA', 'Caja', "Apertura Turno #{$regId} por {$opener} • Base: $" . number_format($initCash, 0, ',', '.') . ' COP', $user, 'EXITOSO', 'APERTURA', ['register_id' => $regId, 'initial_cash' => $initCash]);
        sendJson(['success' => true, 'register_id' => $regId, 'message' => 'Turno de caja abierto correctamente.']);
    }

    if ($path === '/cash-register/movement' && $method === 'POST') {
        $user = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $body = getJsonBody();
        $amt = (float)($body['amount'] ?? 0); $type = strtoupper(trim((string)($body['movement_type'] ?? ''))); $concept = trim((string)($body['concept'] ?? ''));
        if ($amt <= 0) sendError('El monto del movimiento debe ser mayor a 0', 400);
        if (!in_array($type, ['INGRESO', 'RETIRO'], true) || $concept === '') sendError('Movimiento y concepto válidos requeridos.', 400);
        $reg = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
        if (!$reg) sendError('No hay una caja abierta para registrar movimientos', 400);
        $db->prepare("INSERT INTO cash_movements (cash_register_id, movement_type, amount, concept, user_name, created_at) VALUES (?, ?, ?, ?, ?, datetime('now', '-5 hours'))")->execute([$reg['id'], $type, $amt, $concept, $user['full_name']]);
        $movId = (int)$db->lastInsertId();
        logAudit($db, 'MOVIMIENTO_CAJA', 'Caja', "Movimiento #{$reg['id']}: {$type} $" . number_format($amt, 0, ',', '.') . " - {$concept}", $user);
        sendJson(['success' => true, 'movement_id' => $movId, 'message' => 'Movimiento registrado con éxito.']);
    }

    if ($path === '/cash-register/close' && $method === 'POST') {
        $user = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $body = getJsonBody();
        $countedCash = (float)($body['counted_cash'] ?? 0);
        $countedCard = isset($body['counted_card']) && $body['counted_card'] !== null ? (float)$body['counted_card'] : null;
        if ($countedCash < 0 || ($countedCard !== null && $countedCard < 0)) sendError('Los valores contados no pueden ser negativos.', 400);
        $reg = $db->query("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
        if (!$reg) sendError('No hay ningún turno de caja abierto para cerrar', 400);
        $regId = (int)$reg['id'];
        $settings = getDataphoneSettings($db);
        $m = computeCashRegisterMetrics($db, $reg, $settings);
        $diff = $countedCash - $m['expected_cash'];
        $cardCounted = $countedCard ?? $m['card_sales'];
        $cardDiff = $cardCounted - $m['card_sales'];
        $closeObs = trim((string)($body['notes'] ?? ''));
        $notes = trim(($reg['notes'] ?: '') . ($closeObs !== '' ? " | Cierre: {$closeObs}" : ''), ' |');
        $closer = $user['full_name'];
        $db->prepare('UPDATE sales SET cash_register_id = ? WHERE cash_register_id IS NULL AND sale_date >= ?')->execute([$regId, $reg['opened_at']]);
        $db->prepare("UPDATE cash_registers SET closed_at=datetime('now','-5 hours'), closed_by=?, status='CERRADA', cash_sales=?, card_sales=?, transfer_sales=?, cash_in=?, cash_out=?, cash_expenses=?, cash_refunds=?, expected_cash=?, counted_cash=?, difference=?, counted_card=?, card_difference=?, commission_pct=?, retention_pct=?, estimated_card_commission=?, estimated_card_retention=?, estimated_card_net=?, total_sales_count=?, notes=? WHERE id=?")
            ->execute([$closer, $m['cash_sales'], $m['card_sales'], $m['transfer_sales'], $m['cash_in'], $m['cash_out'], $m['cash_expenses'], $m['cash_refunds'], $m['expected_cash'], $countedCash, $diff, $cardCounted, $cardDiff, $m['commission_pct'], $m['retention_pct'], $m['estimated_card_commission'], $m['estimated_card_retention'], $m['estimated_card_net'], $m['sales_count'], $notes, $regId]);
        $closed = $db->query("SELECT * FROM cash_registers WHERE id = {$regId}")->fetch();
        $movs = $db->query("SELECT * FROM cash_movements WHERE cash_register_id = {$regId} ORDER BY id ASC")->fetchAll();
        logAudit($db, 'CIERRE_CAJA', 'Caja', "Cierre Turno #{$regId} por {$closer} • Esperado $" . number_format($m['expected_cash'], 0, ',', '.') . " vs Contado $" . number_format($countedCash, 0, ',', '.'), $user, 'EXITOSO', 'CIERRE', ['register_id' => $regId, 'expected_cash' => $m['expected_cash'], 'counted_cash' => $countedCash, 'difference' => $diff]);
        sendJson(['success' => true, 'report' => array_merge($closed, ['total_sales' => $m['total_sales'], 'card_tx_count' => $m['card_tx_count'], 'movements' => $movs])]);
    }

    if ($path === '/cash-register/history' && $method === 'GET') {
        getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $limit = max(1, min(200, (int)($_GET['limit'] ?? 50)));
        sendJson($db->query("SELECT * FROM cash_registers WHERE status = 'CERRADA' ORDER BY id DESC LIMIT {$limit}")->fetchAll());
    }

    if (preg_match('#^/cash-register/(\d+)/report$#', $path, $m) && $method === 'GET') {
        getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $id = (int)$m[1];
        $reg = $db->query("SELECT * FROM cash_registers WHERE id = {$id}")->fetch();
        if (!$reg) sendError('Turno no encontrado', 404);
        $movs = $db->query("SELECT * FROM cash_movements WHERE cash_register_id = {$id} ORDER BY id ASC")->fetchAll();
        sendJson(array_merge($reg, ['total_sales' => (float)$reg['cash_sales'] + (float)$reg['card_sales'] + (float)$reg['transfer_sales'], 'movements' => $movs]));
    }

    if ($path === '/settings/dataphone' && $method === 'GET') {
        $u = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        sendJson(serializeDataphoneSettings(getDataphoneSettings($db), $u['role'] === 'superadmin'));
    }

    if ($path === '/settings/dataphone' && $method === 'PUT') {
        $u = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $isAdmin = $u['role'] === 'superadmin';
        $body = getJsonBody();
        if (!$isAdmin && (isset($body['dataphone_provider']) || isset($body['dataphone_terminal_name']) || isset($body['dataphone_webhook_url']) || isset($body['dataphone_api_key']) || isset($body['dataphone_voucher_required']) || isset($body['dataphone_auto_send']))) {
            sendError('Solo el Super Admin puede modificar el proveedor, webhook o reglas de voucher del datáfono.', 403);
        }
        $st = $db->prepare("INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, datetime('now', '-5 hours')) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', '-5 hours')");
        if (isset($body['dataphone_commission_pct'])) $st->execute(['dataphone_commission_pct', (string)min(30, max(0, round((float)$body['dataphone_commission_pct'], 2)))]);
        if (isset($body['dataphone_retention_pct'])) $st->execute(['dataphone_retention_pct', (string)min(30, max(0, round((float)$body['dataphone_retention_pct'], 2)))]);
        if ($isAdmin) {
            if (isset($body['dataphone_provider'])) {
                $p = strtoupper(trim((string)$body['dataphone_provider']));
                if (!in_array($p, ['SIMULATOR', 'WEBHOOK', 'ASSISTED'], true)) sendError('Modo inválido.', 400);
                $st->execute(['dataphone_provider', $p]);
            }
            if (isset($body['dataphone_terminal_name'])) $st->execute(['dataphone_terminal_name', trim((string)$body['dataphone_terminal_name']) ?: 'Datáfono Principal']);
            if (isset($body['dataphone_webhook_url'])) $st->execute(['dataphone_webhook_url', validateWebhookUrl((string)$body['dataphone_webhook_url'])]);
            if (isset($body['dataphone_api_key']) && !str_starts_with((string)$body['dataphone_api_key'], '••••')) $st->execute(['dataphone_api_key', trim((string)$body['dataphone_api_key'])]);
            if (array_key_exists('dataphone_voucher_required', $body)) $st->execute(['dataphone_voucher_required', !empty($body['dataphone_voucher_required']) ? '1' : '0']);
            if (array_key_exists('dataphone_auto_send', $body)) $st->execute(['dataphone_auto_send', !empty($body['dataphone_auto_send']) ? '1' : '0']);
        }
        sendJson(['success' => true, 'settings' => serializeDataphoneSettings(getDataphoneSettings($db), $isAdmin), 'message' => 'Configuración de datáfono guardada.']);
    }

    if ($path === '/dataphone/test' && $method === 'POST') {
        $u = getCurrentUser($db, 'superadmin');
        $s = getDataphoneSettings($db);
        $p = $s['dataphone_provider'];
        if ($p === 'SIMULATOR') sendJson(['success' => true, 'provider' => $p, 'message' => "Terminal '{$s['dataphone_terminal_name']}' en modo Simulador Local listo."]);
        if ($p === 'ASSISTED') sendJson(['success' => true, 'provider' => $p, 'message' => "Terminal '{$s['dataphone_terminal_name']}' en modo Asistido activo."]);
        if (!$s['dataphone_webhook_url']) sendError('Configura primero la URL Webhook antes de probar.', 400);
        $biz = getBusinessSettings($db);
        $t0 = microtime(true);
        [$ok, $code, $raw, $parsed, $err] = dispatchDataphoneWebhook($s['dataphone_webhook_url'], $s['dataphone_api_key'], ['event' => 'ping', 'business' => $biz['business_name'], 'terminal' => $s['dataphone_terminal_name'], 'timestamp' => date('Y-m-d H:i:s')]);
        $lat = round((microtime(true) - $t0) * 1000, 1);
        logAudit($db, 'PRUEBA_DATAFONO', 'Caja', "Prueba Webhook -> ok=" . ($ok ? '1' : '0') . ", HTTP {$code}", $u);
        if (!$ok) sendError("Webhook no respondió ({$err}, {$lat} ms).", 502);
        sendJson(['success' => true, 'provider' => $p, 'http_status' => $code, 'latency_ms' => $lat, 'response' => $parsed, 'message' => "Conexión Webhook exitosa (HTTP {$code} en {$lat} ms)."]);
    }

    if ($path === '/dataphone/intents' && $method === 'POST') {
        $u = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $body = getJsonBody();
        $amt = round((float)($body['amount'] ?? 0), 2);
        if ($amt <= 0) sendError('El monto a cobrar en datáfono debe ser mayor a 0.', 400);
        $s = getDataphoneSettings($db);
        $biz = getBusinessSettings($db);
        $prov = $s['dataphone_provider'];
        if ($prov === 'WEBHOOK' && !$s['dataphone_webhook_url']) sendError('El modo WEBHOOK requiere configurar una URL Webhook en Caja.', 400);
        $txRef = 'TX-' . $biz['ticket_prefix'] . '-' . date('His') . '-' . strtoupper(bin2hex(random_bytes(3)));
        $status = 'PENDIENTE'; $app = ''; $vouch = ''; $brand = substr((string)($body['card_brand_hint'] ?? ''), 0, 32); $last4 = ''; $raw = ''; $err = '';
        $whUrl = $prov === 'WEBHOOK' ? $s['dataphone_webhook_url'] : '';
        if ($prov === 'WEBHOOK') {
            [$ok, $code, $raw, $parsed, $errMsg] = dispatchDataphoneWebhook($whUrl, $s['dataphone_api_key'], ['event' => 'payment_intent', 'tx_ref' => $txRef, 'amount' => $amt, 'currency' => 'COP', 'source_type' => $body['source_type'] ?? 'POS', 'table_id' => $body['table_id'] ?? null, 'terminal' => $s['dataphone_terminal_name'], 'cashier' => $u['full_name']]);
            if (!$ok) { $status = 'ERROR'; $err = $errMsg; }
            else {
                $rs = strtoupper(trim((string)($parsed['status'] ?? '')));
                if (in_array($rs, ['APROBADA', 'APPROVED', 'PAID', 'SUCCESS'], true)) {
                    $status = 'APROBADA'; $app = substr((string)($parsed['approval_code'] ?? ''), 0, 32); $vouch = substr((string)($parsed['voucher_no'] ?? $app), 0, 48); $brand = substr((string)($parsed['card_brand'] ?? $brand), 0, 32); $last4 = substr(preg_replace('/\D/', '', (string)($parsed['card_last4'] ?? '')), -4);
                } elseif (in_array($rs, ['RECHAZADA', 'DECLINED', 'FAILED', 'REJECTED'], true)) {
                    $status = 'RECHAZADA'; $err = substr((string)($parsed['error_message'] ?? 'Rechazada por pasarela'), 0, 200);
                } else $status = 'PROCESANDO';
            }
        }
        $db->prepare('INSERT INTO dataphone_transactions (tx_ref, provider, terminal_name, amount, currency, source_type, table_id, status, approval_code, voucher_no, card_brand, card_last4, webhook_url, response_payload, error_message, created_by) VALUES (?, ?, ?, ?, \'COP\', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)')
            ->execute([$txRef, $prov, $s['dataphone_terminal_name'], $amt, substr((string)($body['source_type'] ?? 'POS'), 0, 16), $body['table_id'] ?? null, $status, $app, $vouch, $brand, $last4, $whUrl, $raw, $err, $u['full_name']]);
        $txRow = $db->query("SELECT * FROM dataphone_transactions WHERE tx_ref = '{$txRef}'")->fetch();
        logAudit($db, 'DATAFONO_INTENT', 'Caja', "Cobro datáfono {$txRef} $" . number_format($amt, 0, ',', '.') . " ({$prov}) -> {$status}", $u);
        sendJson(['success' => $status !== 'ERROR', 'transaction' => $txRow]);
    }

    if (preg_match('#^/dataphone/intents/([A-Za-z0-9_-]+)/simulate$#', $path, $m) && $method === 'POST') {
        $u = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $txRef = $m[1];
        $st = $db->prepare('SELECT * FROM dataphone_transactions WHERE tx_ref = ?'); $st->execute([$txRef]); $tx = $st->fetch();
        if (!$tx) sendError('Transacción no encontrada.', 404);
        if ($tx['provider'] !== 'SIMULATOR') sendError('Solo disponible en modo SIMULATOR.', 400);
        $body = getJsonBody();
        $act = strtoupper(trim((string)($body['action'] ?? 'APPROVE')));
        if ($act === 'APPROVE') {
            $rnd = strtoupper(bin2hex(random_bytes(3)));
            $app = substr((string)($body['approval_code'] ?? "AP{$rnd}"), 0, 32);
            $vouch = substr((string)($body['voucher_no'] ?? "V-{$rnd}"), 0, 48);
            $brand = substr((string)($body['card_brand'] ?? 'Visa'), 0, 32);
            $last4 = substr(preg_replace('/\D/', '', (string)($body['card_last4'] ?? '4582')), -4) ?: '4582';
            $db->prepare("UPDATE dataphone_transactions SET status='APROBADA', approval_code=?, voucher_no=?, card_brand=?, card_last4=?, error_message='', updated_at=datetime('now','-5 hours') WHERE tx_ref=?")->execute([$app, $vouch, $brand, $last4, $txRef]);
        } elseif ($act === 'DECLINE') {
            $db->prepare("UPDATE dataphone_transactions SET status='RECHAZADA', error_message=?, updated_at=datetime('now','-5 hours') WHERE tx_ref=?")->execute([substr((string)($body['reason'] ?? 'Rechazada'), 0, 200), $txRef]);
        } else {
            $db->prepare("UPDATE dataphone_transactions SET status='CANCELADA', updated_at=datetime('now','-5 hours') WHERE tx_ref=?")->execute([$txRef]);
        }
        $st->execute([$txRef]);
        logAudit($db, 'DATAFONO_SIMULACION', 'Caja', "Simulación {$act} en {$txRef}", $u);
        sendJson(['success' => true, 'transaction' => $st->fetch()]);
    }

    if (preg_match('#^/dataphone/intents/([A-Za-z0-9_-]+)/cancel$#', $path, $m) && $method === 'POST') {
        $u = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $txRef = $m[1];
        $db->prepare("UPDATE dataphone_transactions SET status='CANCELADA', updated_at=datetime('now','-5 hours') WHERE tx_ref=?")->execute([$txRef]);
        $st = $db->prepare('SELECT * FROM dataphone_transactions WHERE tx_ref = ?'); $st->execute([$txRef]);
        $tx = $st->fetch();
        if (!$tx) sendError('Transacción no encontrada.', 404);
        sendJson(['success' => true, 'transaction' => $tx]);
    }

    if (preg_match('#^/dataphone/intents/([A-Za-z0-9_-]+)$#', $path, $m) && $method === 'GET') {
        getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $st = $db->prepare('SELECT * FROM dataphone_transactions WHERE tx_ref = ?'); $st->execute([$m[1]]);
        $tx = $st->fetch();
        if (!$tx) sendError('Transacción no encontrada.', 404);
        sendJson(['transaction' => $tx]);
    }

    if ($path === '/dataphone/transactions' && $method === 'GET') {
        getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $limit = max(1, min(100, (int)($_GET['limit'] ?? 30)));
        sendJson($db->query("SELECT * FROM dataphone_transactions ORDER BY id DESC LIMIT {$limit}")->fetchAll());
    }

    if ($path === '/dataphone/webhook/callback' && $method === 'POST') {
        $s = getDataphoneSettings($db);
        $expected = (string)($s['dataphone_api_key'] ?? '');
        $headers = function_exists('getallheaders') ? getallheaders() : [];
        $provided = trim((string)($headers['X-Webhook-Secret'] ?? $headers['x-webhook-secret'] ?? str_replace('Bearer ', '', (string)($headers['Authorization'] ?? ($_SERVER['HTTP_AUTHORIZATION'] ?? '')))));
        if ($expected === '' || $provided === '' || !hash_equals($expected, $provided)) sendError('Firma o secreto de webhook inválido.', 401);
        $body = getJsonBody();
        $txRef = trim((string)($body['tx_ref'] ?? ''));
        $st = $db->prepare('SELECT * FROM dataphone_transactions WHERE tx_ref = ?'); $st->execute([$txRef]);
        if (!$st->fetch()) sendError('Referencia tx_ref no encontrada.', 404);
        $ns = in_array(strtoupper((string)($body['status'] ?? '')), ['APROBADA', 'APPROVED', 'PAID', 'SUCCESS'], true) ? 'APROBADA' : 'RECHAZADA';
        $db->prepare("UPDATE dataphone_transactions SET status=?, approval_code=?, voucher_no=?, card_brand=?, card_last4=?, error_message=?, updated_at=datetime('now','-5 hours') WHERE tx_ref=?")
            ->execute([$ns, substr((string)($body['approval_code'] ?? ''), 0, 32), substr((string)($body['voucher_no'] ?? ''), 0, 48), substr((string)($body['card_brand'] ?? ''), 0, 32), substr(preg_replace('/\D/', '', (string)($body['card_last4'] ?? '')), -4), substr((string)($body['error_message'] ?? ''), 0, 200), $txRef]);
        $st->execute([$txRef]);
        sendJson(['success' => true, 'transaction' => $st->fetch()]);
    }

    return false;
}
