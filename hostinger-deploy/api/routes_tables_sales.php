<?php
if (!defined('POS_API_ENTRY')) {
    http_response_code(403);
    exit;
}


function extractBillingPayload(array $body): array {
    $type = strtolower(trim((string)($body['billing_type'] ?? 'consumidor')));
    if (!in_array($type, ['consumidor', 'natural', 'juridica'], true)) {
        $type = 'consumidor';
    }
    $name = mb_substr(trim((string)($body['billing_name'] ?? '')), 0, 140, 'UTF-8');
    $doc = mb_substr(trim((string)($body['billing_doc'] ?? '')), 0, 40, 'UTF-8');
    $addr = mb_substr(trim((string)($body['billing_address'] ?? '')), 0, 180, 'UTF-8');
    $email = trim((string)($body['customer_email'] ?? ''));
    if ($type !== 'consumidor') {
        if ($name === '') {
            sendError('Ingresa el nombre o razón social para la factura.', 400);
        }
        if ($doc === '') {
            sendError('Ingresa el NIT o cédula para la factura.', 400);
        }
        if ($email !== '' && !filter_var($email, FILTER_VALIDATE_EMAIL)) {
            sendError('El correo electrónico para la factura no es válido.', 400);
        }
    }
    return [
        'billing_type' => $type,
        'billing_name' => $name,
        'billing_doc' => $doc,
        'billing_address' => $addr,
        'customer_email' => $email,
    ];
}

function sendInvoiceEmailHtml(PDO $db, int $saleId, string $toEmail): bool {
    if ($toEmail === '' || !filter_var($toEmail, FILTER_VALIDATE_EMAIL)) return false;
    $sale = $db->query("SELECT * FROM sales WHERE id = {$saleId}")->fetch();
    if (!$sale) return false;
    $items = $db->query("SELECT * FROM sale_items WHERE sale_id = {$saleId} ORDER BY id ASC")->fetchAll();
    $biz = getBusinessSettings($db);
    $bizName = htmlspecialchars($biz['business_name'] ?? 'Fredy Burguer', ENT_QUOTES, 'UTF-8');
    $ticketNo = htmlspecialchars((string)$sale['ticket_no'], ENT_QUOTES, 'UTF-8');
    $saleDate = htmlspecialchars((string)$sale['sale_date'], ENT_QUOTES, 'UTF-8');

    $billingHtml = '';
    if (!empty($sale['billing_name']) || !empty($sale['billing_doc'])) {
        $bTypeLbl = ($sale['billing_type'] ?? '') === 'juridica' ? 'Persona Jurídica / Empresa' : 'Persona Natural';
        $billingHtml = '<div style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:10px;margin:12px 0;font-size:12px;">'
            . '<strong>FACTURADO A (' . htmlspecialchars($bTypeLbl, ENT_QUOTES, 'UTF-8') . '):</strong><br>'
            . (!empty($sale['billing_name']) ? 'Razón Social / Nombre: <strong>' . htmlspecialchars((string)$sale['billing_name'], ENT_QUOTES, 'UTF-8') . '</strong><br>' : '')
            . (!empty($sale['billing_doc']) ? 'NIT / C.C.: <strong>' . htmlspecialchars((string)$sale['billing_doc'], ENT_QUOTES, 'UTF-8') . '</strong><br>' : '')
            . (!empty($sale['billing_address']) ? 'Dirección: ' . htmlspecialchars((string)$sale['billing_address'], ENT_QUOTES, 'UTF-8') . '<br>' : '')
            . (!empty($sale['customer_phone']) ? 'Teléfono: ' . htmlspecialchars((string)$sale['customer_phone'], ENT_QUOTES, 'UTF-8') . '<br>' : '')
            . '</div>';
    }

    $rowsHtml = '';
    foreach ($items as $it) {
        $rowsHtml .= '<tr>'
            . '<td style="padding:6px 4px;border-bottom:1px solid #e2e8f0;">' . (int)$it['quantity'] . 'x ' . htmlspecialchars((string)$it['product_name'], ENT_QUOTES, 'UTF-8') . '</td>'
            . '<td style="padding:6px 4px;border-bottom:1px solid #e2e8f0;text-align:right;font-family:monospace;">$' . number_format((float)$it['subtotal_sale'], 0, ',', '.') . '</td>'
            . '</tr>';
    }

    $totFmt = '$' . number_format((float)$sale['total_sale'], 0, ',', '.');
    $subFmt = '$' . number_format((float)($sale['subtotal'] ?: $sale['total_sale']), 0, ',', '.');
    $html = '<!DOCTYPE html><html><body style="font-family:Arial,sans-serif;background:#f1f5f9;padding:20px;color:#0f172a;">'
        . '<div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:12px;padding:20px;border:1px solid #e2e8f0;">'
        . '<h2 style="margin:0;text-align:center;color:#ea580c;">' . $bizName . '</h2>'
        . '<p style="margin:4px 0 10px;text-align:center;font-size:12px;color:#64748b;">Factura / Ticket #' . $ticketNo . ' &bull; ' . $saleDate . '</p>'
        . $billingHtml
        . '<table style="width:100%;border-collapse:collapse;font-size:13px;margin-top:8px;">' . $rowsHtml . '</table>'
        . '<div style="margin-top:12px;font-size:13px;">'
        . '<div style="display:flex;justify-content:space-between;"><span>Subtotal:</span><strong>' . $subFmt . '</strong></div>'
        . '<div style="display:flex;justify-content:space-between;font-size:16px;margin-top:6px;padding-top:6px;border-top:2px solid #0f172a;"><strong>TOTAL PAGADO:</strong><strong>' . $totFmt . ' COP</strong></div>'
        . '<p style="font-size:12px;color:#475569;margin-top:6px;">Método de pago: ' . htmlspecialchars((string)$sale['payment_method'], ENT_QUOTES, 'UTF-8') . '</p>'
        . '</div>'
        . '<p style="text-align:center;font-size:11px;color:#64748b;margin-top:16px;">' . htmlspecialchars((string)($biz['business_footer'] ?? ''), ENT_QUOTES, 'UTF-8') . '</p>'
        . '</div></body></html>';

    $host = preg_replace('/[^a-zA-Z0-9.-]/', '', (string)($_SERVER['HTTP_HOST'] ?? 'fredyburguer.local'));
    if ($host === '') $host = 'fredyburguer.local';
    $subject = '=?UTF-8?B?' . base64_encode("Factura #{$sale['ticket_no']} - " . ($biz['business_name'] ?? 'Fredy Burguer')) . '?=';
    $headers = "MIME-Version: 1.0
"
        . "Content-type: text/html; charset=UTF-8
"
        . "From: {$bizName} <no-reply@{$host}>
";
    return @mail($toEmail, $subject, $html, $headers);
}

function handleTableAndSalesRoutes(PDO $db, string $path, string $method): bool {
    if ($path === '/tables' && $method === 'GET') {
        getCurrentUser($db);
        $zone = trim((string)($_GET['zone'] ?? ''));
        $sql = 'SELECT * FROM restaurant_tables WHERE is_active = 1';
        $params = [];
        if ($zone !== '' && $zone !== 'Todas') {
            $sql .= ' AND zone = ?';
            $params[] = $zone;
        }
        $sql .= ' ORDER BY sort_order ASC, id ASC';
        $stmt = $db->prepare($sql);
        $stmt->execute($params);
        $tables = $stmt->fetchAll();

        $ordStmt = $db->prepare("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1");
        foreach ($tables as &$t) {
            $t['id'] = (int)$t['id'];
            $t['capacity'] = (int)$t['capacity'];
            $t['sort_order'] = (int)$t['sort_order'];
            $t['is_active'] = (int)$t['is_active'];
            $ordStmt->execute([$t['id']]);
            $ordRow = $ordStmt->fetch();
            if ($ordRow) {
                $fin = computeOrderFinancials($db, $ordRow);
                $active = $fin['active_items'];
                $itemsCount = 0; $pending = 0; $prep = 0; $ready = 0; $deliv = 0;
                foreach ($active as $it) {
                    $itemsCount += $it['quantity'];
                    if ($it['prep_status'] === 'PENDIENTE') $pending++;
                    elseif ($it['prep_status'] === 'EN_PREPARACION') $prep++;
                    elseif ($it['prep_status'] === 'LISTO') $ready++;
                    elseif ($it['prep_status'] === 'ENTREGADO') $deliv++;
                }
                $t['active_order'] = [
                    'id' => (int)$ordRow['id'],
                    'order_no' => $ordRow['order_no'],
                    'waiter_name' => $ordRow['waiter_name'],
                    'customer_name' => $ordRow['customer_name'],
                    'guests' => (int)$ordRow['guests'],
                    'status' => $ordRow['status'],
                    'notes' => $ordRow['notes'],
                    'opened_at' => $ordRow['opened_at'],
                    'elapsed_minutes' => calcElapsedMinutes($ordRow['opened_at'] ?? null),
                    'current_total' => $fin['remaining_subtotal'],
                    'gross_total' => $fin['gross_subtotal'],
                    'paid_amount' => $fin['paid_amount'],
                    'payments_count' => count($fin['payments']),
                    'items_count' => $itemsCount,
                    'pending_count' => $pending,
                    'preparing_count' => $prep,
                    'ready_count' => $ready,
                    'delivered_count' => $deliv,
                ];
            } else {
                $t['active_order'] = null;
            }
        }
        unset($t);
        sendJson($tables);
    }

    if ($path === '/tables' && $method === 'POST') {
        $curUser = getCurrentUser($db, 'superadmin');
        $body = getJsonBody();
        $code = strtoupper(trim((string)($body['code'] ?? '')));
        $name = trim((string)($body['name'] ?? ''));
        $zone = trim((string)($body['zone'] ?? 'Terraza')) ?: 'Terraza';
        $capacity = max(1, (int)($body['capacity'] ?? 4));
        if ($code === '' || $name === '') sendError('Código y nombre de mesa son obligatorios.', 400);
        try {
            $nextSort = (int)$db->query('SELECT COALESCE(MAX(sort_order), 0) + 1 FROM restaurant_tables')->fetchColumn();
            $st = $db->prepare("INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active) VALUES (?, ?, ?, ?, 'LIBRE', ?, 1)");
            $st->execute([$code, $name, $zone, $capacity, $nextSort]);
            $tableId = (int)$db->lastInsertId();
            bumpSyncVersion($db);
            logAudit($db, 'MESA_CREADA', 'Mesas', "Creó mesa {$name} ({$code}) en {$zone}", $curUser);
            sendJson(['success' => true, 'id' => $tableId, 'message' => "Mesa '{$name}' creada correctamente."]);
        } catch (PDOException $e) {
            sendError("Ya existe una mesa con el código '{$code}'.", 400);
        }
    }

    if (preg_match('#^/tables/(\d+)$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor', 'mesero']);
        $tableId = (int)$m[1];
        $st = $db->prepare('SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1');
        $st->execute([$tableId]);
        if (!$st->fetch()) sendError('Mesa no encontrada', 404);
        $body = getJsonBody();
        $updates = [];
        $params = [];
        if (array_key_exists('name', $body) && $body['name'] !== null) {
            if ($curUser['role'] !== 'superadmin') sendError('Solo Super Admin puede renombrar mesas.', 403);
            $updates[] = 'name = ?';
            $params[] = trim((string)$body['name']);
        }
        if (array_key_exists('zone', $body) && $body['zone'] !== null) {
            if ($curUser['role'] !== 'superadmin') sendError('Solo Super Admin puede cambiar zona.', 403);
            $updates[] = 'zone = ?';
            $params[] = trim((string)$body['zone']);
        }
        if (array_key_exists('capacity', $body) && $body['capacity'] !== null) {
            $updates[] = 'capacity = ?';
            $params[] = max(1, (int)$body['capacity']);
        }
        if (array_key_exists('reservation_note', $body) && $body['reservation_note'] !== null) {
            $updates[] = 'reservation_note = ?';
            $params[] = trim((string)$body['reservation_note']);
        }
        if (array_key_exists('status', $body) && $body['status'] !== null) {
            $stVal = trim((string)$body['status']);
            if (!in_array($stVal, ['LIBRE', 'RESERVADA', 'OCUPADA', 'CUENTA'], true)) sendError('Estado de mesa inválido.', 400);
            if (in_array($stVal, ['LIBRE', 'RESERVADA'], true)) {
                $chk = $db->prepare("SELECT id FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')");
                $chk->execute([$tableId]);
                if ($chk->fetch()) sendError('La mesa tiene una cuenta abierta. Cóbrala o cancélala antes de liberarla.', 400);
            }
            $updates[] = 'status = ?';
            $params[] = $stVal;
        }
        if ($updates) {
            $params[] = $tableId;
            $db->prepare('UPDATE restaurant_tables SET ' . implode(', ', $updates) . ' WHERE id = ?')->execute($params);
            bumpSyncVersion($db);
        }
        sendJson(['success' => true, 'message' => 'Mesa actualizada']);
    }

    if (preg_match('#^/tables/(\d+)$#', $path, $m) && $method === 'DELETE') {
        $curUser = getCurrentUser($db, 'superadmin');
        $tableId = (int)$m[1];
        $st = $db->prepare('SELECT * FROM restaurant_tables WHERE id = ?');
        $st->execute([$tableId]);
        $tbl = $st->fetch();
        if (!$tbl) sendError('Mesa no encontrada', 404);
        $chk = $db->prepare("SELECT id FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')");
        $chk->execute([$tableId]);
        if ($chk->fetch()) sendError('No puedes eliminar una mesa con cuenta abierta.', 400);
        $db->prepare('UPDATE restaurant_tables SET is_active = 0 WHERE id = ?')->execute([$tableId]);
        bumpSyncVersion($db);
        logAudit($db, 'MESA_ELIMINADA', 'Mesas', "Desactivó mesa {$tbl['name']} ({$tbl['code']})", $curUser);
        sendJson(['success' => true, 'message' => 'Mesa desactivada']);
    }

    if (preg_match('#^/tables/(\d+)/order$#', $path, $m) && $method === 'GET') {
        getCurrentUser($db);
        $tableId = (int)$m[1];
        $st = $db->prepare('SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1');
        $st->execute([$tableId]);
        $tbl = $st->fetch();
        if (!$tbl) sendError('Mesa no encontrada', 404);
        $oSt = $db->prepare("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1");
        $oSt->execute([$tableId]);
        $ord = $oSt->fetch();
        sendJson(['table' => $tbl, 'order' => buildTableOrderDetail($db, $ord ?: null)]);
    }

    if (preg_match('#^/tables/(\d+)/open$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db);
        $tableId = (int)$m[1];
        $body = getJsonBody();
        $st = $db->prepare('SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1');
        $st->execute([$tableId]);
        $tbl = $st->fetch();
        if (!$tbl) sendError('Mesa no encontrada', 404);

        $oSt = $db->prepare("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1");
        $oSt->execute([$tableId]);
        if ($existing = $oSt->fetch()) {
            sendJson(['success' => true, 'table' => $tbl, 'order' => buildTableOrderDetail($db, $existing)]);
        }

        if (!$db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetchColumn()) {
            sendError('No hay caja abierta. Abre un turno en Caja antes de abrir mesas o enviar comandas.', 400);
        }

        $nextId = (int)$db->query('SELECT COALESCE(MAX(id), 0) + 1 FROM table_orders')->fetchColumn();
        $orderNo = 'ORD-' . (1000 + $nextId);
        $guests = max(1, (int)($body['guests'] ?? 2));
        $cust = trim((string)($body['customer_name'] ?? ''));
        $notes = trim((string)($body['notes'] ?? ''));
        $ins = $db->prepare("INSERT INTO table_orders (order_no, table_id, waiter_id, waiter_name, customer_name, guests, status, notes, opened_at) VALUES (?, ?, ?, ?, ?, ?, 'ABIERTA', ?, datetime('now', '-5 hours'))");
        $ins->execute([$orderNo, $tableId, $curUser['id'], $curUser['full_name'], $cust, $guests, $notes]);
        $newOrderId = (int)$db->lastInsertId();
        $db->prepare("UPDATE restaurant_tables SET status = 'OCUPADA', reservation_note = '' WHERE id = ?")->execute([$tableId]);
        bumpSyncVersion($db);

        $ord = $db->query("SELECT * FROM table_orders WHERE id = {$newOrderId}")->fetch();
        $updTbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId}")->fetch();
        logAudit($db, 'MESA_ABIERTA', 'Mesas', "Abrió {$updTbl['name']} ({$orderNo}) para {$guests} personas", $curUser);
        sendJson(['success' => true, 'table' => $updTbl, 'order' => buildTableOrderDetail($db, $ord)]);
    }

    if (preg_match('#^/tables/(\d+)/items$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db);
        $body = getJsonBody();
        $items = $body['items'] ?? [];
        if (!is_array($items) || count($items) === 0) sendError('Debe incluir al menos un plato o bebida.', 400);
        if (!$db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetchColumn()) {
            sendError('No hay caja abierta. Abre un turno en Caja antes de abrir mesas o enviar comandas.', 400);
        }
        $tableId = (int)$m[1];

        $db->beginTransaction();
        try {
            $st = $db->prepare('SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1');
            $st->execute([$tableId]);
            $tbl = $st->fetch();
            if (!$tbl) sendError('Mesa no encontrada', 404);

            $oSt = $db->prepare("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1");
            $oSt->execute([$tableId]);
            $order = $oSt->fetch();
            if (!$order) {
                $nextId = (int)$db->query('SELECT COALESCE(MAX(id), 0) + 1 FROM table_orders')->fetchColumn();
                $orderNo = 'ORD-' . (1000 + $nextId);
                $db->prepare("INSERT INTO table_orders (order_no, table_id, waiter_id, waiter_name, customer_name, guests, status, notes, opened_at) VALUES (?, ?, ?, ?, ?, ?, 'ABIERTA', ?, datetime('now', '-5 hours'))")
                    ->execute([$orderNo, $tableId, $curUser['id'], $curUser['full_name'], trim((string)($body['customer_name'] ?? '')), max(1, (int)($body['guests'] ?? 2)), trim((string)($body['order_notes'] ?? ''))]);
                $orderId = (int)$db->lastInsertId();
            } else {
                $orderId = (int)$order['id'];
                $orderNo = $order['order_no'];
                $updFields = [];
                $updParams = [];
                if (isset($body['guests']) && $body['guests'] !== null) {
                    $updFields[] = 'guests = ?';
                    $updParams[] = max(1, (int)$body['guests']);
                }
                if (!empty($body['customer_name'])) {
                    $updFields[] = 'customer_name = ?';
                    $updParams[] = trim((string)$body['customer_name']);
                }
                if ($order['status'] === 'CUENTA_SOLICITADA') {
                    $updFields[] = "status = 'ABIERTA'";
                }
                if ($updFields) {
                    $updParams[] = $orderId;
                    $db->prepare('UPDATE table_orders SET ' . implode(', ', $updFields) . ' WHERE id = ?')->execute($updParams);
                }
            }

            $db->prepare("UPDATE restaurant_tables SET status = 'OCUPADA', reservation_note = '' WHERE id = ?")->execute([$tableId]);
            $rSt = $db->prepare('SELECT COALESCE(MAX(round_no), 0) + 1 FROM table_order_items WHERE table_order_id = ?');
            $rSt->execute([$orderId]);
            $roundNo = (int)$rSt->fetchColumn();

            $addedSummary = [];
            $pFind = $db->prepare('SELECT * FROM products WHERE id = ?');
            $pDec = $db->prepare('UPDATE products SET stock_current = stock_current - ? WHERE id = ?');
            $iIns = $db->prepare("INSERT INTO table_order_items (table_order_id, product_id, product_name, prep_station, round_no, quantity, unit_cost, unit_price, subtotal_sale, item_notes, prep_status, added_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE', ?, datetime('now', '-5 hours'))");

            foreach ($items as $it) {
                $pid = (int)($it['product_id'] ?? 0);
                $qty = (int)($it['quantity'] ?? 0);
                if ($qty <= 0) sendError('La cantidad de cada ítem debe ser mayor a 0.', 400);
                $pFind->execute([$pid]);
                $prod = $pFind->fetch();
                if (!$prod) sendError("Producto ID {$pid} no existe", 404);
                if (!(int)$prod['is_available']) sendError("'{$prod['name']}' está marcado como agotado/suspendido en la carta.", 400);
                if ((int)$prod['track_stock'] === 1) {
                    if ((int)$prod['stock_current'] < $qty) sendError("Stock insuficiente para '{$prod['name']}'. Disponible: {$prod['stock_current']}, solicitado: {$qty}", 400);
                    $pDec->execute([$qty, $pid]);
                }
                $subSale = (float)$prod['sale_price'] * $qty;
                $iIns->execute([$orderId, $pid, $prod['name'], $prod['prep_station'] ?: 'Cocina', $roundNo, $qty, (float)$prod['cost_price'], (float)$prod['sale_price'], $subSale, trim((string)($it['item_notes'] ?? '')), $curUser['full_name']]);
                $addedSummary[] = "{$qty}x {$prod['name']}";
            }

            bumpSyncVersion($db);
            $db->commit();
            $ord = $db->query("SELECT * FROM table_orders WHERE id = {$orderId}")->fetch();
            $updTbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId}")->fetch();
            logAudit($db, 'COMANDA_ENVIADA', 'Mesas', "Ronda #{$roundNo} en {$updTbl['name']} ({$orderNo}): " . implode(', ', $addedSummary), $curUser);
            sendJson(['success' => true, 'round_no' => $roundNo, 'table' => $updTbl, 'order' => buildTableOrderDetail($db, $ord), 'message' => "Pedido Ronda #{$roundNo} enviado a Cocina/Barra para {$updTbl['name']}"]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if (preg_match('#^/table-items/(\d+)/status$#', $path, $m) && $method === 'PUT') {
        $curUser = getCurrentUser($db);
        $itemId = (int)$m[1];
        $body = getJsonBody();
        $newStatus = strtoupper(trim((string)($body['prep_status'] ?? '')));
        if (!in_array($newStatus, ['PENDIENTE', 'EN_PREPARACION', 'LISTO', 'ENTREGADO', 'CANCELADO'], true)) {
            sendError('Estado de preparación inválido.', 400);
        }
        if ($newStatus !== 'CANCELADO' && !in_array($curUser['role'], ['superadmin', 'vendedor', 'cocinero'], true)) {
            sendError('No tienes permisos para cambiar el estado de una comanda. Solo Cocina, Caja o Administración pueden hacerlo.', 403);
        }
        if ($newStatus === 'CANCELADO' && $curUser['role'] === 'cocinero') {
            sendError('El rol cocinero no puede anular ítems de mesa; solicita a Caja o Administración.', 403);
        }
        $db->beginTransaction();
        try {
            $st = $db->prepare("SELECT toi.*, p.track_stock, t.name as table_name FROM table_order_items toi JOIN products p ON toi.product_id = p.id JOIN table_orders to2 ON toi.table_order_id = to2.id JOIN restaurant_tables t ON to2.table_id = t.id WHERE toi.id = ?");
            $st->execute([$itemId]);
            $item = $st->fetch();
            if (!$item) sendError('Ítem de comanda no encontrado', 404);
            if ($item['prep_status'] === 'CANCELADO') sendError('Este ítem ya fue cancelado anteriormente.', 400);

            if ($newStatus === 'CANCELADO') {
                if (array_key_exists('reason', $body) && $body['reason'] !== null && trim((string)$body['reason']) === '') {
                    sendError('Debes indicar el motivo de anulación del ítem.', 400);
                }
                $reason = trim((string)($body['reason'] ?? '')) ?: 'Eliminación de ítem de comanda abierta';
                if ($curUser['role'] === 'mesero' && $item['prep_status'] !== 'PENDIENTE') {
                    sendError('El plato ya está en preparación. Solicita a Caja o Admin para anularlo.', 403);
                }
                if ((int)($item['paid_quantity'] ?? 0) > 0) {
                    sendError("Este ítem ya tiene {$item['paid_quantity']} unidad(es) cobrada(s). Anule primero el ticket de pago en Ventas & Facturas.", 400);
                }
                $oSt = $db->prepare('SELECT * FROM table_orders WHERE id = ?');
                $oSt->execute([$item['table_order_id']]);
                $ordRow = $oSt->fetch();
                if ($ordRow && (float)$ordRow['unallocated_paid_amount'] > 0.01) {
                    $fin = computeOrderFinancials($db, $ordRow);
                    if ($fin['remaining_subtotal'] + 0.01 < (float)$item['subtotal_sale']) {
                        sendError('No puede cancelar este plato porque existen abonos parciales que superan el saldo restante sin este ítem.', 400);
                    }
                }
                if ((int)$item['track_stock'] === 1) {
                    $db->prepare('UPDATE products SET stock_current = stock_current + ? WHERE id = ?')->execute([(int)$item['quantity'], (int)$item['product_id']]);
                }
                $ordNo = $ordRow ? $ordRow['order_no'] : ('#' . $item['table_order_id']);
                $cAmt = (float)($item['subtotal_sale'] ?? 0);
                logAudit($db, 'ITEM_CANCELADO', 'Cocina & Barra', "Eliminó {$item['quantity']}x {$item['product_name']} ($" . number_format($cAmt, 0, ',', '.') . " COP) de {$item['table_name']} (Cuenta {$ordNo}). Motivo: {$reason}", $curUser, 'EXITOSO', 'ELIMINACION', ['order_no' => $ordNo, 'table_name' => $item['table_name'], 'amount' => $cAmt, 'reason' => $reason]);
            }

            $readyClause = $newStatus === 'LISTO' ? ", ready_at = datetime('now', '-5 hours')" : '';
            $db->prepare("UPDATE table_order_items SET prep_status = ?{$readyClause} WHERE id = ?")->execute([$newStatus, $itemId]);
            bumpSyncVersion($db);
            $db->commit();
            sendJson(['success' => true, 'item_id' => $itemId, 'prep_status' => $newStatus]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if (preg_match('#^/tables/(\d+)/request-bill$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db);
        $tableId = (int)$m[1];
        $tbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId} AND is_active = 1")->fetch();
        if (!$tbl) sendError('Mesa no encontrada', 404);
        $ord = $db->query("SELECT * FROM table_orders WHERE table_id = {$tableId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1")->fetch();
        if (!$ord) sendError('Esta mesa no tiene una cuenta abierta.', 400);
        $db->prepare("UPDATE restaurant_tables SET status = 'CUENTA' WHERE id = ?")->execute([$tableId]);
        $db->prepare("UPDATE table_orders SET status = 'CUENTA_SOLICITADA' WHERE id = ?")->execute([$ord['id']]);
        bumpSyncVersion($db);
        logAudit($db, 'CUENTA_SOLICITADA', 'Mesas', "Mesero solicitó la cuenta para {$tbl['name']} ({$ord['order_no']})", $curUser);
        sendJson(['success' => true, 'message' => "Cuenta solicitada para {$tbl['name']}. Caja fue notificada."]);
    }

    if (preg_match('#^/tables/(\d+)/transfer$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db);
        $tableId = (int)$m[1];
        $body = getJsonBody();
        $targetId = (int)($body['target_table_id'] ?? 0);
        if ($tableId === $targetId || $targetId <= 0) sendError('Selecciona una mesa destino diferente.', 400);
        $src = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId} AND is_active = 1")->fetch();
        $dst = $db->query("SELECT * FROM restaurant_tables WHERE id = {$targetId} AND is_active = 1")->fetch();
        if (!$src || !$dst) sendError('Mesa origen o destino no encontrada', 404);
        $srcOrd = $db->query("SELECT * FROM table_orders WHERE table_id = {$tableId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1")->fetch();
        if (!$srcOrd) sendError('La mesa origen no tiene cuenta abierta.', 400);
        if ($db->query("SELECT id FROM table_orders WHERE table_id = {$targetId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')")->fetch()) {
            sendError("La mesa destino ({$dst['name']}) ya está ocupada.", 400);
        }
        $newStatus = $srcOrd['status'] === 'CUENTA_SOLICITADA' ? 'CUENTA' : 'OCUPADA';
        $db->prepare('UPDATE table_orders SET table_id = ? WHERE id = ?')->execute([$targetId, $srcOrd['id']]);
        $db->prepare("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?")->execute([$tableId]);
        $db->prepare("UPDATE restaurant_tables SET status = ?, reservation_note = '' WHERE id = ?")->execute([$newStatus, $targetId]);
        bumpSyncVersion($db);
        logAudit($db, 'MESA_TRASLADADA', 'Mesas', "Trasladó cuenta {$srcOrd['order_no']} de {$src['name']} a {$dst['name']}", $curUser);
        sendJson(['success' => true, 'message' => "Cuenta trasladada de {$src['name']} a {$dst['name']}"]);
    }

    if (preg_match('#^/tables/(\d+)/cancel-order$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $tableId = (int)$m[1];
        $body = getJsonBody();
        $reason = trim((string)($body['reason'] ?? ''));
        if ($reason === '') sendError('El motivo de anulación de la cuenta es obligatorio.', 400);

        $db->beginTransaction();
        try {
            $tbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId} AND is_active = 1")->fetch();
            if (!$tbl) sendError('Mesa no encontrada', 404);
            $ord = $db->query("SELECT * FROM table_orders WHERE table_id = {$tableId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1")->fetch();
            if (!$ord) sendError('No hay orden abierta en esta mesa.', 400);
            $paidCnt = (int)$db->query("SELECT COUNT(*) FROM sales WHERE table_order_id = {$ord['id']} AND status = 'Completada'")->fetchColumn();
            if ($paidCnt > 0) sendError('Esta mesa ya tiene pagos individuales completados. Anule primero esos tickets desde Ventas & Facturas.', 400);

            $items = $db->query("SELECT toi.*, p.track_stock FROM table_order_items toi JOIN products p ON toi.product_id = p.id WHERE toi.table_order_id = {$ord['id']} AND toi.prep_status != 'CANCELADO'")->fetchAll();
            $canceledAmt = 0.0;
            $sumList = [];
            foreach ($items as $it) {
                if ((int)$it['track_stock'] === 1) {
                    $db->prepare('UPDATE products SET stock_current = stock_current + ? WHERE id = ?')->execute([(int)$it['quantity'], (int)$it['product_id']]);
                }
                $canceledAmt += (float)$it['subtotal_sale'];
                $sumList[] = "{$it['quantity']}x {$it['product_name']}";
            }
            $db->exec("UPDATE table_order_items SET prep_status = 'CANCELADO' WHERE table_order_id = {$ord['id']} AND prep_status != 'CANCELADO'");
            $db->prepare("UPDATE table_orders SET status = 'CANCELADA', closed_at = datetime('now', '-5 hours'), notes = ? WHERE id = ?")->execute([$reason, $ord['id']]);
            $db->exec("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = {$tableId}");
            bumpSyncVersion($db);
            $db->commit();

            $itemsSummary = implode(', ', $sumList) ?: 'Sin ítems';
            logAudit($db, 'MESA_CANCELADA', 'Mesas', "Anuló cuenta {$ord['order_no']} de {$tbl['name']} por $" . number_format($canceledAmt, 0, ',', '.') . " COP ({$itemsSummary}). Motivo: {$reason}", $curUser, 'EXITOSO', 'ANULACION', ['order_no' => $ord['order_no'], 'table_name' => $tbl['name'], 'amount' => round($canceledAmt, 2), 'reason' => $reason]);
            sendJson(['success' => true, 'message' => "Cuenta de {$tbl['name']} anulada y mesa liberada."]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if (preg_match('#^/tables/(\d+)/release-paid$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $tableId = (int)$m[1];
        $tbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId} AND is_active = 1")->fetch();
        if (!$tbl) sendError('Mesa no encontrada', 404);
        $ord = $db->query("SELECT * FROM table_orders WHERE table_id = {$tableId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1")->fetch();
        if (!$ord) sendError('No hay orden abierta en esta mesa.', 400);
        $fin = computeOrderFinancials($db, $ord);
        if ($fin['remaining_subtotal'] > 0.01 || $fin['paid_amount'] <= 0) sendError('La mesa aún tiene saldo pendiente por cobrar.', 400);
        $db->exec("UPDATE table_order_items SET prep_status = CASE WHEN prep_status IN ('PENDIENTE','EN_PREPARACION','LISTO') THEN 'ENTREGADO' ELSE prep_status END, paid_quantity = quantity WHERE table_order_id = {$ord['id']} AND prep_status != 'CANCELADO'");
        $lastSaleId = $fin['payments'] ? end($fin['payments'])['id'] : $ord['sale_id'];
        $db->prepare("UPDATE table_orders SET status = 'COBRADA', sale_id = ?, closed_at = datetime('now', '-5 hours') WHERE id = ?")->execute([$lastSaleId, $ord['id']]);
        $db->exec("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = {$tableId}");
        bumpSyncVersion($db);
        logAudit($db, 'MESA_LIBERADA', 'Mesas', "Liberó {$tbl['name']} ({$ord['order_no']}) tras saldar pagos parciales", $curUser);
        sendJson(['success' => true, 'message' => "{$tbl['name']} saldada y liberada."]);
    }

    if (preg_match('#^/tables/(\d+)/checkout$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $tableId = (int)$m[1];
        $body = getJsonBody();
        $db->beginTransaction();
        try {
            $tbl = $db->query("SELECT * FROM restaurant_tables WHERE id = {$tableId} AND is_active = 1")->fetch();
            if (!$tbl) sendError('Mesa no encontrada', 404);
            $ord = $db->query("SELECT * FROM table_orders WHERE table_id = {$tableId} AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1")->fetch();
            if (!$ord) sendError('Esta mesa no tiene ninguna orden activa para cobrar.', 400);

            $fin = computeOrderFinancials($db, $ord);
            $activeItems = $fin['active_items'];
            if (!$activeItems) sendError('La mesa no tiene ítems activos para cobrar.', 400);
            $remainingSub = $fin['remaining_subtotal'];
            $remainingCost = $fin['remaining_cost'];
            $unallocPaid = $fin['unallocated_paid_amount'];
            if ($remainingSub <= 0.01) sendError('El consumo de esta mesa ya está saldado ($0 pendiente). Pulsa Liberar Mesa.', 400);

            $splitMode = strtolower(trim((string)($body['split_mode'] ?? 'full')));
            if (!in_array($splitMode, ['full', 'items', 'equal', 'amount'], true)) sendError('Modo de división inválido.', 400);

            $payerLabel = substr(trim((string)($body['payer_label'] ?? '')), 0, 64);
            $subtotalSale = 0.0; $totalCost = 0.0; $saleItemsData = []; $settledPayload = []; $updatesPaid = []; $addUnalloc = 0.0; $closesTable = false; $splitTypeFinal = $splitMode;

            if ($splitMode === 'items') {
                if ($unallocPaid > 0.01) sendError('Esta mesa ya tiene abonos por monto o partes iguales. Finaliza por Monto o Cuenta Restante.', 400);
                $splitItems = $body['split_items'] ?? [];
                if (!$splitItems) sendError('Selecciona al menos un plato o bebida para el cobro individual.', 400);
                $byId = [];
                foreach ($activeItems as $ai) $byId[$ai['id']] = $ai;
                $merged = [];
                foreach ($splitItems as $sel) {
                    $iid = (int)($sel['table_order_item_id'] ?? 0);
                    $qty = (int)($sel['quantity'] ?? 0);
                    if ($qty <= 0) continue;
                    if (!isset($byId[$iid])) sendError("Ítem #{$iid} no pertenece a esta orden activa.", 400);
                    $merged[$iid] = ($merged[$iid] ?? 0) + $qty;
                }
                if (!$merged) sendError('Las cantidades seleccionadas deben ser mayores a 0.', 400);
                $pairs = [];
                foreach ($merged as $iid => $reqQty) {
                    $it = $byId[$iid];
                    if ($reqQty > $it['remaining_quantity']) sendError("Cantidad solicitada ({$reqQty}) supera pendiente ({$it['remaining_quantity']}) para '{$it['product_name']}'.", 400);
                    $subS = round($it['unit_price'] * $reqQty, 2);
                    $subC = round($it['unit_cost'] * $reqQty, 2);
                    $subtotalSale = round($subtotalSale + $subS, 2);
                    $totalCost = round($totalCost + $subC, 2);
                    $updatesPaid[] = [$iid, $reqQty];
                    $settledPayload[] = ['table_order_item_id' => $iid, 'product_id' => $it['product_id'], 'product_name' => $it['product_name'], 'quantity' => $reqQty, 'subtotal' => $subS];
                    $pairs[] = [$it, $reqQty];
                }
                $saleItemsData = aggregateTableSaleItems($pairs);
                $closesTable = round($remainingSub - $subtotalSale, 2) <= 0.01;
                if ($closesTable) $totalCost = $remainingCost;
            } elseif ($splitMode === 'equal' || $splitMode === 'amount') {
                $rawAmt = round((float)($body['custom_subtotal'] ?? 0), 2);
                if ($rawAmt <= 0) sendError('El monto de consumo para esta persona debe ser mayor a $0.', 400);
                if ($rawAmt > $remainingSub + 1.0) sendError('El monto supera el saldo pendiente de la mesa.', 400);
                $subtotalSale = abs($rawAmt - $remainingSub) <= 1.0 ? $remainingSub : $rawAmt;
                $closesTable = round($remainingSub - $subtotalSale, 2) <= 0.01;
                if ($closesTable) {
                    $totalCost = $remainingCost;
                    $pairs = [];
                    foreach ($activeItems as $it) {
                        if ($it['remaining_quantity'] > 0) $pairs[] = [$it, $it['remaining_quantity']];
                    }
                    $saleItemsData = aggregateTableSaleItems($pairs);
                    $splitTypeFinal = $unallocPaid > 0.01 ? 'abono_final' : $splitMode;
                } else {
                    $totalCost = round($remainingCost * ($subtotalSale / $remainingSub), 2);
                    $addUnalloc = $subtotalSale;
                }
            } else {
                $subtotalSale = $remainingSub;
                $closesTable = true;
                $totalCost = $remainingCost;
                $pairs = [];
                foreach ($activeItems as $it) {
                    if ($it['remaining_quantity'] > 0) $pairs[] = [$it, $it['remaining_quantity']];
                }
                $saleItemsData = aggregateTableSaleItems($pairs);
                $splitTypeFinal = $unallocPaid > 0.01 ? 'abono_final' : 'full';
            }

            $discAmt = max(0.0, (float)($body['discount_amount'] ?? 0));
            $tipAmt = max(0.0, (float)($body['tip_amount'] ?? 0));
            $applyIva = !empty($body['apply_iva']);
            $ivaPct = max(0.0, (float)($body['iva_pct'] ?? 19.0));
            $applyImpo = !empty($body['apply_impoconsumo']);
            $impoPct = max(0.0, (float)($body['impoconsumo_pct'] ?? 8.0));

            $discAmt = min($subtotalSale, $discAmt);
            $netSub = max(0.0, $subtotalSale - $discAmt);
            $totalProfit = round($netSub - $totalCost, 2);
            $taxIva = $applyIva ? round($netSub * ($ivaPct / 100.0), 2) : 0.0;
            $taxImpo = $applyImpo ? round($netSub * ($impoPct / 100.0), 2) : 0.0;
            $totalFinal = $netSub + $taxIva + $taxImpo + $tipAmt;

            $biz = getBusinessSettings($db);
            $nextSaleId = (int)$db->query('SELECT COALESCE(MAX(id), 0) + 1 FROM sales')->fetchColumn();
            $ticketNo = $biz['ticket_prefix'] . '-' . (1000 + $nextSaleId);
            $activeCr = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
            $crId = $activeCr ? (int)$activeCr['id'] : null;

            $payAlloc = resolvePaymentAllocation($db, $body, $totalFinal);
            $sellerName = $curUser['full_name'];
            $waiterName = $ord['waiter_name'];
            $notesParts = [];
            if ($ord['customer_name']) $notesParts[] = $ord['customer_name'];
            if ($payerLabel !== '') $notesParts[] = "Pago: {$payerLabel}";
            if (trim((string)($body['notes'] ?? '')) !== '') $notesParts[] = trim((string)($body['notes']));
            $notesFinal = implode(' | ', $notesParts);

            $billing = extractBillingPayload($body);
            $sIns = $db->prepare("
                INSERT INTO sales (
                    ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit,
                    notes, status, customer_email, customer_phone, billing_type, billing_name, billing_doc, billing_address,
                    subtotal, tax_iva, tax_iva_pct,
                    tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id,
                    table_id, table_name, waiter_name, order_type, tip_amount, discount_amount,
                    cash_amount, card_amount, transfer_amount, payment_breakdown,
                    card_voucher, card_brand, card_last4, dataphone_tx_ref,
                    table_order_id, payer_label, split_type, settled_items_json
                ) VALUES (?, datetime('now', '-5 hours'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Mesa', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ");
            $sIns->execute([
                $ticketNo, $payAlloc['payment_method'], $totalFinal, $totalCost, $totalProfit,
                $notesFinal, $billing['customer_email'], (string)($body['customer_phone'] ?? ''),
                $billing['billing_type'], $billing['billing_name'], $billing['billing_doc'], $billing['billing_address'],
                $subtotalSale, $taxIva, $applyIva ? $ivaPct : 0.0, $taxImpo, $applyImpo ? $impoPct : 0.0,
                $sellerName, $crId, $tbl['id'], $tbl['name'], $waiterName, $tipAmt, $discAmt,
                $payAlloc['cash_amount'], $payAlloc['card_amount'], $payAlloc['transfer_amount'], $payAlloc['payment_breakdown'],
                $payAlloc['card_voucher'], $payAlloc['card_brand'], $payAlloc['card_last4'], $payAlloc['dataphone_tx_ref'],
                $ord['id'], $payerLabel, $splitTypeFinal, $settledPayload ? json_encode($settledPayload) : ''
            ]);
            $saleId = (int)$db->lastInsertId();

            if ($payAlloc['dataphone_tx_ref'] !== '') {
                $db->prepare("UPDATE dataphone_transactions SET sale_id = ?, updated_at = datetime('now', '-5 hours') WHERE tx_ref = ?")->execute([$saleId, $payAlloc['dataphone_tx_ref']]);
            }
            $siIns = $db->prepare('INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)');
            foreach ($saleItemsData as $sit) {
                $siIns->execute([$saleId, $sit['product_id'], $sit['product_name'], $sit['quantity'], $sit['unit_cost'], $sit['unit_price'], $sit['subtotal_sale'], $sit['subtotal_cost'], $sit['subtotal_profit']]);
            }
            foreach ($updatesPaid as [$iid, $rQty]) {
                $db->prepare('UPDATE table_order_items SET paid_quantity = paid_quantity + ? WHERE id = ?')->execute([$rQty, $iid]);
            }
            $newPaidAmt = round($fin['paid_amount'] + $subtotalSale, 2);
            $newUnalloc = round($unallocPaid + $addUnalloc, 2);
            $newPaidCost = round($fin['paid_cost'] + $totalCost, 2);
            $remAfter = $closesTable ? 0.0 : max(0.0, round($remainingSub - $subtotalSale, 2));

            if ($closesTable) {
                $db->exec("UPDATE table_order_items SET paid_quantity = quantity, prep_status = CASE WHEN prep_status IN ('PENDIENTE','EN_PREPARACION','LISTO') THEN 'ENTREGADO' ELSE prep_status END WHERE table_order_id = {$ord['id']} AND prep_status != 'CANCELADO'");
                $db->prepare("UPDATE table_orders SET status = 'COBRADA', sale_id = ?, closed_at = datetime('now', '-5 hours'), paid_amount = ?, unallocated_paid_amount = ?, paid_cost = ? WHERE id = ?")
                    ->execute([$saleId, $newPaidAmt, $newUnalloc, $newPaidCost, $ord['id']]);
                $db->exec("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = {$tableId}");
            } else {
                $db->prepare('UPDATE table_orders SET paid_amount = ?, unallocated_paid_amount = ?, paid_cost = ? WHERE id = ?')
                    ->execute([$newPaidAmt, $newUnalloc, $newPaidCost, $ord['id']]);
            }

            bumpSyncVersion($db);
            $db->commit();

            $updOrder = !$closesTable ? buildTableOrderDetail($db, $db->query("SELECT * FROM table_orders WHERE id = {$ord['id']}")->fetch()) : null;
            logAudit($db, 'VENTA_REGISTRADA', 'Ventas', "Cobró {$tbl['name']} (#{$ticketNo}) por $" . number_format($totalFinal, 0, ',', '.') . " COP ({$payAlloc['payment_method']}) • Mesero: {$waiterName}", $curUser, 'EXITOSO', 'VENTA', ['sale_id' => $saleId, 'ticket_no' => $ticketNo, 'table_name' => $tbl['name'], 'waiter_name' => $waiterName, 'amount' => $totalFinal, 'tip_amount' => $tipAmt]);
            if ($discAmt > 0) {
                logAudit($db, 'DESCUENTO_MANUAL', 'Mesas', "Aplicó descuento de $" . number_format($discAmt, 0, ',', '.') . " COP en {$tbl['name']} (#{$ticketNo})", $curUser, 'EXITOSO', 'DESCUENTO', ['sale_id' => $saleId, 'ticket_no' => $ticketNo, 'discount_amount' => $discAmt]);
            }

            sendJson([
                'success' => true, 'sale_id' => $saleId, 'ticket_no' => $ticketNo, 'table_id' => (int)$tbl['id'], 'table_name' => $tbl['name'],
                'table_order_id' => (int)$ord['id'], 'table_closed' => $closesTable, 'payer_label' => $payerLabel, 'split_type' => $splitTypeFinal,
                'table_gross_subtotal' => $fin['gross_subtotal'], 'table_paid_before' => $fin['paid_amount'], 'table_remaining_after' => $remAfter,
                'updated_order' => $updOrder, 'waiter_name' => $waiterName, 'order_type' => 'Mesa', 'subtotal' => $subtotalSale,
                'discount_amount' => $discAmt, 'tip_amount' => $tipAmt, 'tax_iva' => $taxIva, 'tax_iva_pct' => $applyIva ? $ivaPct : 0.0,
                'tax_impoconsumo' => $taxImpo, 'tax_impoconsumo_pct' => $applyImpo ? $impoPct : 0.0, 'total_sale' => $totalFinal, 'total_profit' => $totalProfit,
                'seller_name' => $sellerName, 'items_count' => count($saleItemsData), 'items' => $saleItemsData, 'notes' => $notesFinal,
                'sale_date' => date('Y-m-d H:i:s'), 'payment_method' => $payAlloc['payment_method'], 'cash_amount' => $payAlloc['cash_amount'],
                'card_amount' => $payAlloc['card_amount'], 'transfer_amount' => $payAlloc['transfer_amount'], 'payment_breakdown' => $payAlloc['breakdown_list'],
                'card_voucher' => $payAlloc['card_voucher'], 'card_brand' => $payAlloc['card_brand'], 'card_last4' => $payAlloc['card_last4'],
                'dataphone_tx_ref' => $payAlloc['dataphone_tx_ref'], 'customer_email' => $billing['customer_email'], 'customer_phone' => (string)($body['customer_phone'] ?? ''),
                'billing_type' => $billing['billing_type'], 'billing_name' => $billing['billing_name'], 'billing_doc' => $billing['billing_doc'], 'billing_address' => $billing['billing_address'],
                'email_sent' => ($billing['customer_email'] !== '' ? sendInvoiceEmailHtml($db, $saleId, $billing['customer_email']) : false),
                'message' => $closesTable ? "¡{$tbl['name']} cobrada y liberada! Ticket #{$ticketNo}" : "Pago individual #{$ticketNo} registrado. Saldo en {$tbl['name']}: $" . number_format($remAfter, 0, ',', '.')
            ]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if ($path === '/kitchen/orders' && $method === 'GET') {
        getCurrentUser($db);
        $station = trim((string)($_GET['station'] ?? 'Todos'));
        $includeReady = ($_GET['include_ready'] ?? 'true') !== 'false' && ($_GET['include_ready'] ?? '1') !== '0';
        $statuses = $includeReady ? "('PENDIENTE','EN_PREPARACION','LISTO')" : "('PENDIENTE','EN_PREPARACION')";
        $sql = "SELECT toi.*, to2.order_no, to2.table_id, to2.waiter_name, to2.customer_name, to2.guests, t.name as table_name, t.code as table_code, t.zone as table_zone FROM table_order_items toi JOIN table_orders to2 ON toi.table_order_id = to2.id JOIN restaurant_tables t ON to2.table_id = t.id WHERE to2.status IN ('ABIERTA','CUENTA_SOLICITADA') AND toi.prep_status IN {$statuses}";
        $params = [];
        if ($station !== '' && $station !== 'Todos') {
            $sql .= ' AND toi.prep_station = ?';
            $params[] = $station;
        }
        $sql .= ' ORDER BY toi.created_at ASC, toi.id ASC';
        $st = $db->prepare($sql);
        $st->execute($params);
        $map = [];
        foreach ($st->fetchAll() as $r) {
            $k = $r['table_order_id'] . '_R' . $r['round_no'];
            if (!isset($map[$k])) {
                $map[$k] = [
                    'ticket_key' => $k, 'table_order_id' => (int)$r['table_order_id'], 'order_no' => $r['order_no'],
                    'round_no' => (int)$r['round_no'], 'table_id' => (int)$r['table_id'], 'table_name' => $r['table_name'],
                    'table_code' => $r['table_code'], 'table_zone' => $r['table_zone'], 'waiter_name' => $r['waiter_name'],
                    'customer_name' => $r['customer_name'], 'guests' => (int)$r['guests'], 'created_at' => $r['created_at'],
                    'elapsed_minutes' => calcElapsedMinutes($r['created_at']), 'items' => []
                ];
            }
            $map[$k]['items'][] = [
                'id' => (int)$r['id'], 'product_id' => (int)$r['product_id'], 'product_name' => $r['product_name'],
                'prep_station' => $r['prep_station'], 'quantity' => (int)$r['quantity'], 'item_notes' => $r['item_notes'],
                'prep_status' => $r['prep_status'], 'added_by' => $r['added_by'], 'created_at' => $r['created_at']
            ];
        }
        sendJson(array_values($map));
    }

    if ($path === '/sales' && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $body = getJsonBody();
        $items = $body['items'] ?? [];
        if (!$items || !is_array($items)) sendError('El carrito no tiene productos', 400);

        $db->beginTransaction();
        try {
            $biz = getBusinessSettings($db);
            $nextId = (int)$db->query('SELECT COALESCE(MAX(id), 0) + 1 FROM sales')->fetchColumn();
            $ticketNo = $biz['ticket_prefix'] . '-' . (1000 + $nextId);
            $subtotalSale = 0.0; $totalCost = 0.0; $saleItemsData = [];
            $pSt = $db->prepare('SELECT * FROM products WHERE id = ?');
            $pDec = $db->prepare('UPDATE products SET stock_current = stock_current - ? WHERE id = ?');

            foreach ($items as $it) {
                $pid = (int)($it['product_id'] ?? 0);
                $qty = (int)($it['quantity'] ?? 0);
                if ($qty <= 0) sendError('La cantidad de cada producto debe ser mayor a 0.', 400);
                $pSt->execute([$pid]);
                $prod = $pSt->fetch();
                if (!$prod) sendError("Producto con ID {$pid} no existe", 404);
                if (!(int)$prod['is_available']) sendError("'{$prod['name']}' está marcado como no disponible hoy.", 400);
                if ((int)$prod['track_stock'] === 1) {
                    if ((int)$prod['stock_current'] < $qty) sendError("Stock insuficiente para '{$prod['name']}'. Disponible: {$prod['stock_current']}", 400);
                    $pDec->execute([$qty, $pid]);
                }
                $subS = (float)$prod['sale_price'] * $qty;
                $subC = (float)$prod['cost_price'] * $qty;
                $subtotalSale += $subS;
                $totalCost += $subC;
                $saleItemsData[] = ['product_id' => $pid, 'product_name' => $prod['name'], 'quantity' => $qty, 'unit_cost' => (float)$prod['cost_price'], 'unit_price' => (float)$prod['sale_price'], 'subtotal_sale' => $subS, 'subtotal_cost' => $subC, 'subtotal_profit' => $subS - $subC];
            }

            $discAmt = min($subtotalSale, max(0.0, (float)($body['discount_amount'] ?? 0)));
            $tipAmt = max(0.0, (float)($body['tip_amount'] ?? 0));
            $applyIva = !empty($body['apply_iva']); $ivaPct = max(0.0, (float)($body['iva_pct'] ?? 19.0));
            $applyImpo = !empty($body['apply_impoconsumo']); $impoPct = max(0.0, (float)($body['impoconsumo_pct'] ?? 8.0));
            $netSub = max(0.0, $subtotalSale - $discAmt);
            $totalProfit = $netSub - $totalCost;
            $taxIva = $applyIva ? round($netSub * ($ivaPct / 100.0), 2) : 0.0;
            $taxImpo = $applyImpo ? round($netSub * ($impoPct / 100.0), 2) : 0.0;
            $totalFinal = $netSub + $taxIva + $taxImpo + $tipAmt;
            $seller = $curUser['full_name'];
            $orderType = trim((string)($body['order_type'] ?? 'Mostrador')) ?: 'Mostrador';
            $cr = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
            $crId = $cr ? (int)$cr['id'] : null;
            $payAlloc = resolvePaymentAllocation($db, $body, $totalFinal);

            $billing = extractBillingPayload($body);
            $ins = $db->prepare("INSERT INTO sales (ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit, notes, status, customer_email, customer_phone, billing_type, billing_name, billing_doc, billing_address, subtotal, tax_iva, tax_iva_pct, tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id, table_name, waiter_name, order_type, tip_amount, discount_amount, cash_amount, card_amount, transfer_amount, payment_breakdown, card_voucher, card_brand, card_last4, dataphone_tx_ref) VALUES (?, datetime('now', '-5 hours'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)");
            $ins->execute([$ticketNo, $payAlloc['payment_method'], $totalFinal, $totalCost, $totalProfit, (string)($body['notes'] ?? ''), $billing['customer_email'], (string)($body['customer_phone'] ?? ''), $billing['billing_type'], $billing['billing_name'], $billing['billing_doc'], $billing['billing_address'], $subtotalSale, $taxIva, $applyIva ? $ivaPct : 0.0, $taxImpo, $applyImpo ? $impoPct : 0.0, $seller, $crId, $orderType, $tipAmt, $discAmt, $payAlloc['cash_amount'], $payAlloc['card_amount'], $payAlloc['transfer_amount'], $payAlloc['payment_breakdown'], $payAlloc['card_voucher'], $payAlloc['card_brand'], $payAlloc['card_last4'], $payAlloc['dataphone_tx_ref']]);
            $saleId = (int)$db->lastInsertId();
            if ($payAlloc['dataphone_tx_ref'] !== '') {
                $db->prepare("UPDATE dataphone_transactions SET sale_id = ?, updated_at = datetime('now', '-5 hours') WHERE tx_ref = ?")->execute([$saleId, $payAlloc['dataphone_tx_ref']]);
            }
            $siIns = $db->prepare('INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)');
            foreach ($saleItemsData as $sit) {
                $siIns->execute([$saleId, $sit['product_id'], $sit['product_name'], $sit['quantity'], $sit['unit_cost'], $sit['unit_price'], $sit['subtotal_sale'], $sit['subtotal_cost'], $sit['subtotal_profit']]);
            }
            bumpSyncVersion($db);
            $db->commit();
            logAudit($db, 'VENTA_REGISTRADA', 'Ventas', "Venta #{$ticketNo} ({$orderType}) por $" . number_format($totalFinal, 0, ',', '.') . " COP ({$payAlloc['payment_method']})", $curUser, 'EXITOSO', 'VENTA', ['sale_id' => $saleId, 'ticket_no' => $ticketNo, 'order_type' => $orderType, 'amount' => $totalFinal]);
            sendJson(['success' => true, 'sale_id' => $saleId, 'ticket_no' => $ticketNo, 'table_name' => '', 'waiter_name' => '', 'order_type' => $orderType, 'subtotal' => $subtotalSale, 'discount_amount' => $discAmt, 'tip_amount' => $tipAmt, 'tax_iva' => $taxIva, 'tax_iva_pct' => $applyIva ? $ivaPct : 0.0, 'tax_impoconsumo' => $taxImpo, 'tax_impoconsumo_pct' => $applyImpo ? $impoPct : 0.0, 'total_sale' => $totalFinal, 'total_profit' => $totalProfit, 'seller_name' => $seller, 'items_count' => count($saleItemsData), 'items' => $saleItemsData, 'sale_date' => date('Y-m-d H:i:s'), 'payment_method' => $payAlloc['payment_method'], 'cash_amount' => $payAlloc['cash_amount'], 'card_amount' => $payAlloc['card_amount'], 'transfer_amount' => $payAlloc['transfer_amount'], 'payment_breakdown' => $payAlloc['breakdown_list'], 'card_voucher' => $payAlloc['card_voucher'], 'card_brand' => $payAlloc['card_brand'], 'card_last4' => $payAlloc['card_last4'], 'dataphone_tx_ref' => $payAlloc['dataphone_tx_ref'], 'customer_email' => $billing['customer_email'], 'customer_phone' => (string)($body['customer_phone'] ?? ''), 'billing_type' => $billing['billing_type'], 'billing_name' => $billing['billing_name'], 'billing_doc' => $billing['billing_doc'], 'billing_address' => $billing['billing_address'], 'email_sent' => ($billing['customer_email'] !== '' ? sendInvoiceEmailHtml($db, $saleId, $billing['customer_email']) : false), 'message' => "¡Venta registrada con éxito! Ticket #{$ticketNo}"]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if ($path === '/sales' && $method === 'GET') {
        $user = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $isAdmin = $user['role'] === 'superadmin';
        $limit = max(1, min(500, (int)($_GET['limit'] ?? 100)));
        $sales = $db->query("SELECT * FROM sales ORDER BY id DESC LIMIT {$limit}")->fetchAll();
        $siSt = $db->prepare('SELECT * FROM sale_items WHERE sale_id = ?');
        foreach ($sales as &$s) {
            $s['id'] = (int)$s['id'];
            $s['subtotal'] = (float)$s['subtotal'];
            $s['total_sale'] = (float)$s['total_sale'];
            $s['tip_amount'] = (float)$s['tip_amount'];
            $s['discount_amount'] = (float)$s['discount_amount'];
            $s['tax_iva'] = (float)$s['tax_iva'];
            $s['tax_impoconsumo'] = (float)$s['tax_impoconsumo'];
            $s['payment_breakdown'] = json_decode($s['payment_breakdown'] ?: '[]', true) ?: [];
            $siSt->execute([$s['id']]);
            $s['items'] = $siSt->fetchAll();
            if (!$isAdmin) {
                $s['total_cost'] = 0.0;
                $s['total_profit'] = 0.0;
                foreach ($s['items'] as &$it) {
                    $it['unit_cost'] = 0.0; $it['subtotal_cost'] = 0.0; $it['subtotal_profit'] = 0.0;
                }
                unset($it);
            }
        }
        unset($s);
        sendJson($sales);
    }

    if (preg_match('#^/sales/(\d+)$#', $path, $m) && $method === 'GET') {
        $user = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $isAdmin = $user['role'] === 'superadmin';
        $saleId = (int)$m[1];
        $s = $db->query("SELECT * FROM sales WHERE id = {$saleId}")->fetch();
        if (!$s) sendError('Venta no encontrada', 404);
        $s['id'] = (int)$s['id'];
        $s['total_sale'] = (float)$s['total_sale'];
        $s['subtotal'] = (float)$s['subtotal'] ?: (float)$s['total_sale'];
        $s['payment_breakdown'] = json_decode($s['payment_breakdown'] ?: '[]', true) ?: [];
        $s['items'] = $db->query("SELECT * FROM sale_items WHERE sale_id = {$saleId}")->fetchAll();
        if (!$isAdmin) {
            $s['total_cost'] = 0.0; $s['total_profit'] = 0.0;
            foreach ($s['items'] as &$it) {
                $it['unit_cost'] = 0.0; $it['subtotal_cost'] = 0.0; $it['subtotal_profit'] = 0.0;
            }
            unset($it);
        }
        sendJson($s);
    }

    if (preg_match('#^/sales/(\d+)/refund$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $saleId = (int)$m[1];
        $body = getJsonBody();
        $providedSecret = trim((string)($_SERVER['HTTP_X_SECRET_KEY'] ?? $body['secret_key'] ?? ''));
        verifyUserSecretKey($db, $curUser, $providedSecret);
        $reason = trim((string)($body['reason'] ?? ''));
        if ($reason === '') sendError('El motivo de anulación o devolución de la venta es obligatorio.', 400);

        $db->beginTransaction();
        try {
            $sale = $db->query("SELECT * FROM sales WHERE id = {$saleId}")->fetch();
            if (!$sale) sendError('La venta no existe', 404);
            if ($sale['status'] === 'Devuelta') sendError('Esta venta ya fue devuelta / anulada anteriormente', 400);
            $saleItems = $db->query("SELECT si.*, p.track_stock FROM sale_items si LEFT JOIN products p ON si.product_id = p.id WHERE si.sale_id = {$saleId}")->fetchAll();
            $openOrd = null;
            if (!empty($sale['table_order_id'])) {
                $ordRow = $db->query("SELECT * FROM table_orders WHERE id = " . (int)$sale['table_order_id'])->fetch();
                if ($ordRow && in_array($ordRow['status'], ['ABIERTA', 'CUENTA_SOLICITADA'], true)) $openOrd = $ordRow;
            }
            $restored = [];
            if ($openOrd) {
                if (($sale['split_type'] ?? '') === 'items' && !empty($sale['settled_items_json'])) {
                    $settled = json_decode($sale['settled_items_json'], true) ?: [];
                    foreach ($settled as $sit) {
                        $db->prepare('UPDATE table_order_items SET paid_quantity = MAX(0, paid_quantity - ?) WHERE id = ? AND table_order_id = ?')
                            ->execute([(int)($sit['quantity'] ?? 0), (int)($sit['table_order_item_id'] ?? 0), $openOrd['id']]);
                    }
                } else {
                    $db->prepare('UPDATE table_orders SET unallocated_paid_amount = MAX(0, unallocated_paid_amount - ?) WHERE id = ?')
                        ->execute([(float)($sale['subtotal'] ?? 0), $openOrd['id']]);
                }
                $db->prepare('UPDATE table_orders SET paid_cost = MAX(0, paid_cost - ?) WHERE id = ?')->execute([(float)($sale['total_cost'] ?? 0), $openOrd['id']]);
                $finAfter = computeOrderFinancials($db, $db->query("SELECT * FROM table_orders WHERE id = {$openOrd['id']}")->fetch());
                $db->prepare('UPDATE table_orders SET paid_amount = ? WHERE id = ?')->execute([$finAfter['paid_amount'], $openOrd['id']]);
            } else {
                foreach ($saleItems as $it) {
                    if ((int)($it['track_stock'] ?? 0) === 1) {
                        $db->prepare('UPDATE products SET stock_current = stock_current + ? WHERE id = ?')->execute([(int)$it['quantity'], (int)$it['product_id']]);
                        $restored[] = "{$it['product_name']} (+{$it['quantity']})";
                    }
                }
            }
            $activeCr = $db->query("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")->fetch();
            $db->prepare("UPDATE sales SET status = 'Devuelta', refund_date = datetime('now', '-5 hours'), refund_reason = ?, refund_cash_register_id = ? WHERE id = ?")
                ->execute([$reason, $activeCr ? $activeCr['id'] : null, $saleId]);
            bumpSyncVersion($db);
            $db->commit();
            $tblLabel = $sale['table_name'] ?: ($sale['order_type'] ?: 'Mostrador');
            logAudit($db, 'VENTA_DEVUELTA', 'Ventas', "Anuló ticket #{$sale['ticket_no']} ({$tblLabel}) por $" . number_format((float)$sale['total_sale'], 0, ',', '.') . " COP. Motivo: {$reason}", $curUser, 'EXITOSO', 'ANULACION', ['sale_id' => $saleId, 'ticket_no' => $sale['ticket_no'], 'amount' => (float)$sale['total_sale'], 'reason' => $reason]);
            $extra = $openOrd ? ' El saldo volvió a quedar pendiente en la mesa abierta.' : ($restored ? ' Stock restaurado: ' . implode(', ', $restored) . '.' : '');
            sendJson(['success' => true, 'message' => "Venta {$sale['ticket_no']} anulada exitosamente.{$extra}", 'refunded_amount' => (float)$sale['total_sale'], 'ticket_no' => $sale['ticket_no']]);
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            sendError($e->getMessage(), 500);
        }
    }

    if (preg_match('#^/sales/(\d+)/send-email$#', $path, $m) && $method === 'POST') {
        $curUser = getCurrentUser($db, null, ['superadmin', 'vendedor']);
        $saleId = (int)$m[1];
        $body = getJsonBody();
        $email = trim((string)($body['email'] ?? ''));
        if ($email === '' || strlen($email) > 254 || !filter_var($email, FILTER_VALIDATE_EMAIL)) sendError('Dirección de correo electrónico inválida', 400);
        $sale = $db->query("SELECT ticket_no FROM sales WHERE id = {$saleId}")->fetch();
        if (!$sale) sendError('Venta no encontrada', 404);
        $db->prepare('UPDATE sales SET customer_email = ? WHERE id = ?')->execute([$email, $saleId]);
        $sent = sendInvoiceEmailHtml($db, $saleId, $email);
        logAudit($db, 'FACTURA_CORREO', 'Ventas', "Registró correo '{$email}' en ticket #{$sale['ticket_no']}", $curUser);
        sendJson(['success' => true, 'email' => $email, 'message' => "Comprobante digital y factura #{$sale['ticket_no']} enviada a: {$email}"]);
    }

    return false;
}
