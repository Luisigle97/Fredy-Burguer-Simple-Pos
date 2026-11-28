<?php
date_default_timezone_set('America/Bogota');
define('POS_API_ENTRY', true);

$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
$scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
$currentHost = $_SERVER['HTTP_HOST'] ?? '';
$allowedOrigins = [
    'http://localhost',
    'http://127.0.0.1',
];
if ($currentHost !== '' && preg_match('/^[a-z0-9.-]+(?::\d+)?$/i', $currentHost)) {
    $allowedOrigins[] = $scheme . '://' . $currentHost;
}
if ($origin !== '' && in_array(rtrim($origin, '/'), $allowedOrigins, true)) {
    header('Access-Control-Allow-Origin: ' . rtrim($origin, '/'));
    header('Vary: Origin');
}
header('Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization, x-auth-token, X-Secret-Key');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: SAMEORIGIN');
header('Referrer-Policy: strict-origin-when-cross-origin');
header('Cache-Control: private, no-store, no-cache, must-revalidate, max-age=0');
header('Pragma: no-cache');

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
    http_response_code(200);
    exit;
}

require_once __DIR__ . '/db.php';
require_once __DIR__ . '/helpers.php';
require_once __DIR__ . '/xlsx.php';
require_once __DIR__ . '/routes_auth_inv.php';
require_once __DIR__ . '/routes_tables_sales.php';
require_once __DIR__ . '/routes_cash_reports.php';

$uri = $_SERVER['REQUEST_URI'] ?? '/';
$path = parse_url($uri, PHP_URL_PATH) ?: '/';
$method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');

$posWriteLockFp = null;
if (in_array($method, ['POST', 'PUT', 'DELETE'], true)) {
    $lockDir = __DIR__ . '/../data';
    if (!is_dir($lockDir)) {
        @mkdir($lockDir, 0755, true);
    }
    $posWriteLockFp = @fopen($lockDir . '/pos_write.lock', 'c+');
    if ($posWriteLockFp) {
        @flock($posWriteLockFp, LOCK_EX);
        register_shutdown_function(static function () use ($posWriteLockFp): void {
            @flock($posWriteLockFp, LOCK_UN);
            @fclose($posWriteLockFp);
        });
    }
}

try {
    $db = getPosDb();
} catch (Throwable $e) {
    error_log('POS SQLite error: ' . $e->getMessage());
    header('Content-Type: application/json; charset=UTF-8');
    http_response_code(500);
    echo json_encode(['detail' => 'Error interno de conexión con la base de datos.']);
    exit;
}

if (preg_match('#/api(/.*)?$#', $path, $matches)) {
    $path = $matches[1] ?? '/';
} elseif (strpos($path, '/api') === 0) {
    $path = substr($path, 4);
}
if ($path === '' || $path === false) {
    $path = '/';
}

try {
    if ($path === '/health' && $method === 'GET') {
        sendJson(['status' => 'ok']);
    }
    if (handleAuthAndInventoryRoutes($db, $path, $method)) {
        exit;
    }
    if (handleTableAndSalesRoutes($db, $path, $method)) {
        exit;
    }
    if (handleCashAndReportRoutes($db, $path, $method)) {
        exit;
    }

    sendError("Endpoint '{$path}' no encontrado en el API.", 404);
} catch (Throwable $e) {
    error_log('POS API error on ' . $method . ' ' . $path . ': ' . $e->getMessage());
    sendError('Error interno procesando la solicitud.', 500);
}
