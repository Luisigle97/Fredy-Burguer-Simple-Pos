import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000"


def request_multipart(path, field_name, filename, content_bytes, content_type="image/png", token=None):
    boundary = "----PlayaPaisaQABoundary789"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8") + content_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(f"{BASE_URL}{path}", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"detail": raw}


def request_json(method, path, payload=None, token=None):
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                return resp.status, json.loads(raw.decode("utf-8"))
            return resp.status, raw
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"detail": body}
        return exc.code, parsed


def login(username, password):
    code, res = request_json("POST", "/api/auth/login", {"username": username, "password": password})
    assert code == 200 and res.get("success") and res.get("token"), f"Login failed for {username}: {code} {res}"
    return res["token"], res["user"]


def run_suite():
    print("[1/18] Verificando HTML principal, Tema Claro por defecto y endpoint system-info...")
    code, html_bytes = request_json("GET", "/")
    assert code == 200 and b"Simple POS Multisector" in html_bytes, "Frontend index.html did not load"
    assert b"modal-business-brand" in html_bytes and b'class="dark"' not in html_bytes.split(b"<head>")[0], "Light Mode default or Business Brand modal missing"
    code, sysinfo = request_json("GET", "/api/system-info")
    assert code == 200 and sysinfo.get("port") == 8000 and sysinfo.get("wifi_url"), f"Bad system-info: {sysinfo}"
    print(f"   OK: wifi_url={sysinfo['wifi_url']}, restaurant={sysinfo.get('restaurant')}")

    print("[2/13] Probando autenticacion multi-rol (admin, cajero, mesero) y RBAC...")
    admin_token, admin_user = login("admin", "admin123")
    cajero_token, cajero_user = login("cajero", "cajero123")
    mesero_token, mesero_user = login("mesero", "mesero123")
    assert admin_user["role"] == "superadmin"
    assert cajero_user["role"] == "vendedor"
    assert mesero_user["role"] == "mesero"

    # RBAC checks: mesero must NOT access /api/dashboard, /api/users, /api/cash-register/current
    for protected in ["/api/dashboard", "/api/users", "/api/cash-register/current"]:
        c, _ = request_json("GET", protected, token=mesero_token)
        assert c == 403, f"RBAC breach: mesero accessed {protected} with {c}"
    print("   OK: Autenticacion y permisos RBAC estrictos verificados")

    print("[3/13] Listando carta y mesas iniciales...")
    code, products = request_json("GET", "/api/products", token=mesero_token)
    assert code == 200 and len(products) >= 40, f"Unexpected product count: {len(products)}"
    # Verify mesero does not receive cost_price
    assert all(p["cost_price"] == 0 for p in products), "Cost price leaked to mesero!"

    # Pick one kitchen dish (track_stock=0) and one tracked bar drink (track_stock=1)
    kitchen_dish = next(p for p in products if p["prep_station"] == "Cocina" and p["track_stock"] == 0)
    bar_drink = next(p for p in products if p["prep_station"] == "Barra" and p["track_stock"] == 1 and p["stock_current"] >= 5)
    initial_drink_stock = bar_drink["stock_current"]

    code, tables = request_json("GET", "/api/tables", token=mesero_token)
    assert code == 200 and len(tables) >= 14
    t_p1 = next(t for t in tables if t["code"] == "P1" and t["status"] == "LIBRE")
    t_p2 = next(t for t in tables if t["code"] == "P2" and t["status"] == "LIBRE")
    print(f"   OK: {len(products)} productos, {len(tables)} mesas. Usando P1(id={t_p1['id']}) y P2(id={t_p2['id']})")

    print("[4/13] Flujo Mesero: Ronda #1 con nota + Ronda #2 + descuento de stock en Barra...")
    code, r1 = request_json("POST", f"/api/tables/{t_p1['id']}/items", {
        "items": [
            {"product_id": kitchen_dish["id"], "quantity": 2, "item_notes": "Sin cebolla, bien tostado"},
            {"product_id": bar_drink["id"], "quantity": 2, "item_notes": "Bien frias"}
        ],
        "guests": 4,
        "customer_name": "Mesa Prueba QA"
    }, token=mesero_token)
    assert code == 200 and r1["round_no"] == 1 and r1["table"]["status"] == "OCUPADA"
    assert len(r1["order"]["items"]) == 2

    # Verify stock decremented for tracked drink
    code, bar_after = request_json("GET", f"/api/products/{bar_drink['id']}", token=admin_token)
    assert code == 200 and bar_after["stock_current"] == initial_drink_stock - 2

    # Round 2
    code, r2 = request_json("POST", f"/api/tables/{t_p1['id']}/items", {
        "items": [{"product_id": kitchen_dish["id"], "quantity": 1, "item_notes": "Termino medio"}]
    }, token=mesero_token)
    assert code == 200 and r2["round_no"] == 2 and len(r2["order"]["items"]) == 3
    print("   OK: Rondas 1 y 2 creadas y stock descontado atomica y correctamente")

    print("[5/13] Monitor KDS Cocina & Barra + progresion de estados...")
    code, kds_all = request_json("GET", "/api/kitchen/orders?station=Todos&include_ready=true", token=mesero_token)
    assert code == 200 and any(t["table_id"] == t_p1["id"] for t in kds_all)
    code, kds_bar = request_json("GET", "/api/kitchen/orders?station=Barra&include_ready=true", token=cajero_token)
    assert code == 200 and any(i["product_id"] == bar_drink["id"] for t in kds_bar for i in t["items"])

    # Advance first kitchen item PENDIENTE -> EN_PREPARACION -> LISTO -> ENTREGADO
    first_item = r1["order"]["items"][0]
    for st in ["EN_PREPARACION", "LISTO", "ENTREGADO"]:
        c, res_st = request_json("PUT", f"/api/table-items/{first_item['id']}/status", {"prep_status": st}, token=cajero_token)
        assert c == 200 and res_st["prep_status"] == st

    # Check sync version heartbeat
    code, sync = request_json("GET", "/api/sync/version", token=mesero_token)
    assert code == 200 and sync["version"] >= 1
    print("   OK: KDS filtro por estacion, estados de preparacion y sync version OK")

    print("[6/13] Cambio de mesa P1 -> P2 y solicitud de cuenta...")
    code, tr = request_json("POST", f"/api/tables/{t_p1['id']}/transfer", {"target_table_id": t_p2["id"]}, token=mesero_token)
    assert code == 200 and tr["success"]

    # Mesero requests bill on P2
    code, rb = request_json("POST", f"/api/tables/{t_p2['id']}/request-bill", {}, token=mesero_token)
    assert code == 200 and rb["success"]

    # Mesero must NOT be allowed to checkout a table
    code, forbid_co = request_json("POST", f"/api/tables/{t_p2['id']}/checkout", {"payment_method": "Efectivo"}, token=mesero_token)
    assert code == 403, f"RBAC breach: mesero checked out table ({code})"
    print("   OK: Cambio de mesa, solicitud de cuenta titilante y bloqueo de cobro para mesero OK")

    print("[7/13] Apertura de Caja, Cobro de Mesa P2 c/ Propina y validacion de liberacion...")
    code, cur_cash = request_json("GET", "/api/cash-register/current", token=cajero_token)
    opened_for_test = False
    if not cur_cash.get("is_open"):
        c, open_res = request_json("POST", "/api/cash-register/open", {"initial_cash": 100000, "notes": "Apertura QA"}, token=cajero_token)
        assert c == 200 and open_res["success"]
        opened_for_test = True

    code, ord_p2 = request_json("GET", f"/api/tables/{t_p2['id']}/order", token=cajero_token)
    expected_sub = ord_p2["order"]["subtotal"]
    tip = round(expected_sub * 0.10)
    code, co = request_json("POST", f"/api/tables/{t_p2['id']}/checkout", {
        "payment_method": "Nequi / Daviplata",
        "tip_amount": tip,
        "discount_amount": 0,
        "apply_iva": False,
        "apply_impoconsumo": True,
        "impoconsumo_pct": 8
    }, token=cajero_token)
    assert code == 200 and co["success"] and co["table_name"] == t_p2["name"]
    assert co["tip_amount"] == tip and co["tax_impoconsumo"] > 0

    # Verify P2 is LIBRE again
    code, ord_p2_after = request_json("GET", f"/api/tables/{t_p2['id']}/order", token=cajero_token)
    assert code == 200 and ord_p2_after["table"]["status"] == "LIBRE" and ord_p2_after["order"] is None
    print(f"   OK: Mesa P2 cobrada (Ticket #{co['ticket_no']}, Total {co['total_sale']:,.0f} COP) y liberada")

    print("[8/13] POS Directo Mostrador + Anulacion / Reembolso y restauracion de stock...")
    code, pos_sale = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 1}],
        "payment_method": "Efectivo",
        "order_type": "Para Llevar",
        "notes": "Cliente POS QA"
    }, token=cajero_token)
    assert code == 200 and pos_sale["success"]
    code, bar_after_pos = request_json("GET", f"/api/products/{bar_drink['id']}", token=admin_token)
    assert bar_after_pos["stock_current"] == initial_drink_stock - 3

    # Admin refund restores stock
    code, ref = request_json("POST", f"/api/sales/{pos_sale['sale_id']}/refund", {"reason": "Prueba QA"}, token=admin_token)
    assert code == 200 and ref["success"]
    code, bar_after_refund = request_json("GET", f"/api/products/{bar_drink['id']}", token=admin_token)
    assert bar_after_refund["stock_current"] == initial_drink_stock - 2
    print("   OK: POS Mostrador y devolucion admin con restauracion de inventario OK")

    print("[9/13] Dashboard Financiero Admin, Excel Export y Cierre de Caja Z...")
    code, dash = request_json("GET", "/api/dashboard", token=admin_token)
    assert code == 200 and dash["kpis"]["total_sales"] > 0 and dash["kpis"]["total_tips"] >= tip

    code, _ = request_json("GET", "/api/export/excel", token=cajero_token)
    assert code == 403, f"Expected 403 for cajero on Excel export, got {code}"
    code, xlsx_bytes = request_json("GET", "/api/export/excel", token=admin_token)
    assert code == 200 and xlsx_bytes[:2] == b"PK", f"Invalid Excel XLSX signature: {code}"

    # Verify cashier shift report Z
    c, cur_cash2 = request_json("GET", "/api/cash-register/current", token=cajero_token)
    if cur_cash2.get("is_open"):
        exp_cash = cur_cash2["register"]["expected_cash"]
        c, close_res = request_json("POST", "/api/cash-register/close", {"counted_cash": exp_cash, "notes": "Cierre QA exacto"}, token=cajero_token)
        assert c == 200 and close_res["report"]["difference"] == 0

    print("[10/13] AppSec: Bloqueo sin autenticacion (401) y matriz RBAC...")
    unauth_endpoints = [
        ("GET", "/api/sales", None),
        ("GET", f"/api/sales/{pos_sale['sale_id']}", None),
        ("POST", f"/api/sales/{pos_sale['sale_id']}/send-email", {"email": "qa@playapaisa.co"}),
        ("GET", "/api/users", None),
        ("GET", "/api/audit-logs", None),
        ("GET", "/api/dashboard", None),
        ("GET", "/api/purchases", None),
        ("GET", "/api/expenses", None),
        ("GET", "/api/export/excel", None),
        ("GET", "/api/cash-register/current", None),
        ("GET", "/api/sync/version", None),
    ]
    for meth, ep, payload_body in unauth_endpoints:
        c, _ = request_json(meth, ep, payload_body)
        assert c == 401, f"Security breach: unauthenticated {meth} {ep} returned {c} instead of 401"
        c_bad, _ = request_json(meth, ep, payload_body, token="token_invalido_123")
        assert c_bad == 401, f"Security breach: invalid token {meth} {ep} returned {c_bad}"

    # Unauthenticated & non-admin upload checks
    c_up_unauth, _ = request_multipart("/api/upload-image", "file", "test.png", b"\x89PNG\r\n\x1a\n")
    assert c_up_unauth == 401, f"Unauthenticated upload returned {c_up_unauth}"
    c_up_caj, _ = request_multipart("/api/upload-image", "file", "test.png", b"\x89PNG\r\n\x1a\n", token=cajero_token)
    assert c_up_caj == 403, f"Cajero upload returned {c_up_caj}"

    # Role boundary checks
    c, _ = request_json("GET", f"/api/sales/{pos_sale['sale_id']}", token=mesero_token)
    assert c == 403, f"Mesero read sale detail returned {c}"
    c, _ = request_json("GET", "/api/sales", token=mesero_token)
    assert c == 403, f"Mesero list sales returned {c}"
    c, _ = request_json("POST", f"/api/sales/{pos_sale['sale_id']}/send-email", {"email": "hack@x.co"}, token=mesero_token)
    assert c == 403, f"Mesero send email returned {c}"
    c, _ = request_json("POST", f"/api/products/{bar_drink['id']}/toggle-availability", {}, token=mesero_token)
    assert c == 403, f"Mesero toggled availability returned {c}"
    c, _ = request_json("POST", f"/api/products/{bar_drink['id']}/toggle-availability", {}, token=cajero_token)
    assert c == 200
    c, _ = request_json("POST", f"/api/products/{bar_drink['id']}/toggle-availability", {}, token=cajero_token)
    assert c == 200
    print("   OK: Endpoints protegidos 401 sin token y 403 por rol verificados")

    print("[11/13] Validacion negativa, anti-manipulacion y upload seguro...")
    # Negative / zero quantities on POS & Tables
    for bad_qty in [0, -5]:
        c, _ = request_json("POST", "/api/sales", {
            "items": [{"product_id": bar_drink["id"], "quantity": bad_qty}],
            "payment_method": "Efectivo"
        }, token=cajero_token)
        assert c == 400, f"POS allowed qty={bad_qty}: {c}"
        c, _ = request_json("POST", f"/api/tables/{t_p1['id']}/items", {
            "items": [{"product_id": bar_drink["id"], "quantity": bad_qty}]
        }, token=mesero_token)
        assert c == 400, f"Table items allowed qty={bad_qty}: {c}"

    # Negative prices, cash, expenses, purchases
    c, r = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 1}],
        "payment_method": "Efectivo", "tip_amount": -1000
    }, token=cajero_token)
    assert c == 400, f"Negative tip returned {c}: {r}"
    c, r = request_json("POST", "/api/products", {
        "code": "NEG-1", "name": "Bad", "category": "Cervezas", "presentation": "Botella", "cost_price": -10, "sale_price": 5000
    }, token=admin_token)
    assert c == 400, f"Negative product price returned {c}: {r}"
    c, r = request_json("POST", "/api/expenses", {"category": "Otros", "concept": "Bad", "amount": -500, "payment_method": "Efectivo"}, token=admin_token)
    assert c == 400, f"Negative expense returned {c}: {r}"
    c, r = request_json("POST", "/api/purchases", {"supplier": "X", "product_id": bar_drink["id"], "quantity": -2, "unit_cost": 1000, "payment_method": "Efectivo"}, token=admin_token)
    assert c == 400, f"Negative purchase returned {c}: {r}"
    c, r = request_json("POST", "/api/cash-register/open", {"initial_cash": -100}, token=cajero_token)
    assert c == 400, f"Negative cash open returned {c}: {r}"

    # Upload invalid ext vs valid png
    c_bad_ext, _ = request_multipart("/api/upload-image", "file", "shell.php", b"<?php echo 1; ?>", token=admin_token)
    assert c_bad_ext == 400, f"Allowed invalid upload extension: {c_bad_ext}"
    c_good_up, up_res = request_multipart("/api/upload-image", "file", "plato.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", token=admin_token)
    assert c_good_up == 200 and up_res["url"].startswith("/uploads/"), f"Valid upload failed: {c_good_up} {up_res}"
    # Check SQLi search safety
    c_sqli, logs_sqli = request_json("GET", "/api/audit-logs?search=%27%20OR%201%3D1--", token=admin_token)
    assert c_sqli == 200 and isinstance(logs_sqli, list)
    print("   OK: Rechazo de cantidades negativas, uploads maliciosos y payload SQLi verificado")

    print("[12/13] CRUD Carta, Compras, Gastos, Cancelacion de Comandas y Movimientos Caja...")
    # Create -> Adjust -> Update -> Purchase -> Delete temp product
    c, new_p = request_json("POST", "/api/products", {
        "code": "QA-TEMP-01", "name": "Coctel QA", "category": "Cócteles & Micheladas",
        "presentation": "Copa", "prep_station": "Barra", "track_stock": 1,
        "is_available": 1, "stock_current": 10, "stock_min": 2, "cost_price": 8000, "sale_price": 25000,
        "image_url": up_res["url"]
    }, token=admin_token)
    assert c == 200 and new_p["id"]
    pid_tmp = new_p["id"]

    c, adj_res = request_json("POST", f"/api/products/{pid_tmp}/adjust", {"quantity": 5, "reason": "Ingreso QA"}, token=admin_token)
    assert c == 200 and adj_res["new_stock"] == 15 and "message" in adj_res, f"Unexpected adjust response: {adj_res}"

    c, pur_res = request_json("POST", "/api/purchases", {
        "supplier": "Licorera QA", "product_id": pid_tmp, "quantity": 5, "unit_cost": 8500
    }, token=admin_token)
    assert c == 200
    c, p_chk = request_json("GET", f"/api/products/{pid_tmp}", token=admin_token)
    assert p_chk["stock_current"] == 20 and p_chk["cost_price"] == 8500

    # Expenses create + delete
    c, exp_res = request_json("POST", "/api/expenses", {"category": "Hielo & Gas", "concept": "Hielo QA", "amount": 18000, "payment_method": "Efectivo"}, token=admin_token)
    assert c == 200 and exp_res["id"]
    c, _ = request_json("DELETE", f"/api/expenses/{exp_res['id']}", token=admin_token)
    assert c == 200

    # Waiter sends order to P1, advances item, verifies waiter cannot cancel EN_PREPARACION, cancels PENDIENTE & order cleanly
    c, o_tmp = request_json("POST", f"/api/tables/{t_p1['id']}/items", {
        "items": [
            {"product_id": pid_tmp, "quantity": 2, "item_notes": "<script>alert(1)</script>"},
            {"product_id": kitchen_dish["id"], "quantity": 1, "item_notes": "Sin cilantro"}
        ]
    }, token=mesero_token)
    assert c == 200
    it_bar = o_tmp["order"]["items"][0]["id"]
    it_kit = o_tmp["order"]["items"][1]["id"]
    request_json("PUT", f"/api/table-items/{it_bar}/status", {"prep_status": "EN_PREPARACION"}, token=cajero_token)
    c_forbid_cancel, _ = request_json("PUT", f"/api/table-items/{it_bar}/status", {"prep_status": "CANCELADO"}, token=mesero_token)
    assert c_forbid_cancel == 403, f"Mesero canceled in-prep item: {c_forbid_cancel}"
    c_ok_cancel, _ = request_json("PUT", f"/api/table-items/{it_kit}/status", {"prep_status": "CANCELADO"}, token=mesero_token)
    assert c_ok_cancel == 200
    c_cancel_ord, _ = request_json("POST", f"/api/tables/{t_p1['id']}/cancel-order", {"reason": "QA cancel"}, token=cajero_token)
    assert c_cancel_ord == 200
    c, p_chk2 = request_json("GET", f"/api/products/{pid_tmp}", token=admin_token)
    assert p_chk2["stock_current"] == 20, f"Stock not restored on cancel-order: {p_chk2['stock_current']}"

    # Deleting a product with historical purchases/orders must return clean 400 (never 500)
    c_del_hist, _ = request_json("DELETE", f"/api/products/{pid_tmp}", token=admin_token)
    assert c_del_hist == 400, f"Expected 400 deleting product with history, got {c_del_hist}"

    # Creating and deleting a fresh product with no history must succeed (200)
    c, new_p2 = request_json("POST", "/api/products", {
        "code": "QA-DEL-02", "name": "Borrado Limpio QA", "category": "Cervezas",
        "presentation": "Botella", "prep_station": "Barra", "track_stock": 1,
        "is_available": 1, "stock_current": 5, "stock_min": 1, "cost_price": 3000, "sale_price": 8000
    }, token=admin_token)
    assert c == 200 and new_p2["id"]
    c_del_clean, _ = request_json("DELETE", f"/api/products/{new_p2['id']}", token=admin_token)
    assert c_del_clean == 200, f"Clean product delete failed: {c_del_clean}"

    # Open register, movement, close
    c, _ = request_json("POST", "/api/cash-register/open", {"initial_cash": 50000, "notes": "Turno QA Mov"}, token=cajero_token)
    assert c == 200
    c, _ = request_json("POST", "/api/cash-register/movement", {"movement_type": "INGRESO", "amount": 20000, "concept": "Sencillo"}, token=cajero_token)
    assert c == 200
    c, _ = request_json("POST", "/api/cash-register/movement", {"movement_type": "RETIRO", "amount": 10000, "concept": "Domicilio hielo"}, token=cajero_token)
    assert c == 200
    c, cr_now = request_json("GET", "/api/cash-register/current", token=cajero_token)
    assert c == 200 and cr_now["register"]["expected_cash"] == 60000
    c, _ = request_json("POST", "/api/cash-register/close", {"counted_cash": 60000, "notes": "Cierre OK"}, token=cajero_token)
    assert c == 200
    print("   OK: Carta CRUD, Compras, Gastos, Cancelacion con retorno de stock y Movimientos de Caja OK")

    print("[13/13] Usuarios CRUD, Bitacora timestamp y SLA de latencia...")
    c, usr_res = request_json("POST", "/api/users", {
        "username": "meseroqa", "full_name": "Mesero QA Temp", "password": "clave123", "role": "mesero"
    }, token=admin_token)
    assert c == 200 and usr_res["user"]["id"]
    uid_tmp = usr_res["user"]["id"]
    c, _ = request_json("PUT", f"/api/users/{uid_tmp}", {"full_name": "Mesero QA Editado", "role": "vendedor"}, token=admin_token)
    assert c == 200
    c, _ = request_json("PUT", f"/api/users/{uid_tmp}/password", {"new_password": "nueva456"}, token=admin_token)
    assert c == 200
    tmp_tok, _ = login("meseroqa", "nueva456")
    request_json("POST", "/api/auth/logout", {}, token=tmp_tok)
    c, _ = request_json("DELETE", f"/api/users/{uid_tmp}", token=admin_token)
    assert c == 200

    # Verify audit logs have valid 'timestamp'
    c, logs = request_json("GET", "/api/audit-logs?limit=10", token=admin_token)
    assert c == 200 and len(logs) > 0 and logs[0].get("timestamp"), f"Audit timestamp missing: {logs[:1]}"

    # Latency SLA (< 500ms per local GET)
    t0 = time.perf_counter()
    for ep in ["/api/tables", "/api/products", "/api/kitchen/orders", "/api/dashboard"]:
        request_json("GET", ep, token=admin_token)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 2000.0, f"API read latency too high: {elapsed_ms:.1f}ms"
    print(f"   OK: Usuarios CRUD, Audit timestamps y SLA ({elapsed_ms:.1f}ms total 4 endpoints) OK")

    print("[14/15] Datáfono (Voucher, Simulador, Webhook HMAC) y RBAC de Configuración...")
    # RBAC checks on new Dataphone endpoints
    for mth, pth, body in [
        ("GET", "/api/settings/dataphone", None),
        ("PUT", "/api/settings/dataphone", {"dataphone_commission_pct": 3.5}),
        ("POST", "/api/dataphone/intents", {"amount": 20000}),
        ("GET", "/api/dataphone/transactions", None),
        ("POST", "/api/dataphone/test", {}),
    ]:
        c401, _ = request_json(mth, pth, body)
        assert c401 == 401, f"Unauth {mth} {pth} returned {c401}"
        c403, _ = request_json(mth, pth, body, token=mesero_token)
        assert c403 == 403, f"Mesero {mth} {pth} returned {c403}"

    # Cajero (vendedor) must be blocked from altering webhook/provider/secret
    c_ven_blk, _ = request_json("PUT", "/api/settings/dataphone", {"dataphone_provider": "WEBHOOK", "dataphone_webhook_url": "http://127.0.0.1:9999/hook"}, token=cajero_token)
    assert c_ven_blk == 403, f"Vendedor altered webhook/provider: {c_ven_blk}"
    c_ven_test, _ = request_json("POST", "/api/dataphone/test", {}, token=cajero_token)
    assert c_ven_test == 403, f"Vendedor called test endpoint: {c_ven_test}"

    # Cajero CAN update commission & retention %
    c_ven_ok, cfg_res = request_json("PUT", "/api/settings/dataphone", {"dataphone_commission_pct": 3.0, "dataphone_retention_pct": 1.5}, token=cajero_token)
    assert c_ven_ok == 200 and cfg_res["settings"]["dataphone_commission_pct"] == 3.0 and cfg_res["settings"]["dataphone_retention_pct"] == 1.5

    # Ensure simulator mode active and test voucher optional vs mandatory
    c_adm_cfg, _ = request_json("PUT", "/api/settings/dataphone", {
        "dataphone_provider": "SIMULATOR",
        "dataphone_voucher_required": True
    }, token=admin_token)
    assert c_adm_cfg == 200

    # Datáfono sale without voucher must return 400 when required=True
    c_vreq, _ = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 1}],
        "payment_method": "Datáfono"
    }, token=cajero_token)
    assert c_vreq == 400, f"Voucher required allowed missing voucher: {c_vreq}"

    # Turn back voucher optional (user default) and test Simulator DECLINE vs APPROVE
    request_json("PUT", "/api/settings/dataphone", {"dataphone_voucher_required": False}, token=admin_token)
    c_dec, dec_tx = request_json("POST", "/api/dataphone/intents", {"amount": bar_drink["sale_price"], "source_type": "POS"}, token=cajero_token)
    assert c_dec == 200 and dec_tx["transaction"]["tx_ref"]
    dec_ref = dec_tx["transaction"]["tx_ref"]
    c_dec_sim, _ = request_json("POST", f"/api/dataphone/intents/{dec_ref}/simulate", {"action": "DECLINE"}, token=cajero_token)
    assert c_dec_sim == 200
    c_use_dec, _ = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 1}],
        "payment_method": "Datáfono",
        "dataphone_tx_ref": dec_ref
    }, token=cajero_token)
    assert c_use_dec == 400, f"Allowed checkout with declined tx_ref: {c_use_dec}"

    # Test callback endpoint rejects invalid secret (401)
    c_cb_bad, _ = request_json("POST", "/api/dataphone/webhook/callback", {"tx_ref": dec_ref, "status": "APROBADA"})
    assert c_cb_bad == 401, f"Callback without secret returned {c_cb_bad}"

    # Simulator APPROVE + Webhook local mock roundtrip
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    received_hooks = []

    class MockHookHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            received_hooks.append((dict(self.headers), json.loads(raw.decode("utf-8"))))
            payload = received_hooks[-1][1]
            resp = {"status": "APROBADA", "approval_code": "WH9901", "voucher_no": "V-WH9901", "card_brand": "Mastercard", "card_last4": "8899"}
            if payload.get("event") == "ping":
                resp = {"ok": True, "terminal": "MockOnline"}
            out = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, format, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), MockHookHandler)
    hook_port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        secret_key = "pp_qa_secret_2026"
        request_json("PUT", "/api/settings/dataphone", {
            "dataphone_provider": "WEBHOOK",
            "dataphone_webhook_url": f"http://127.0.0.1:{hook_port}/charge",
            "dataphone_api_key": secret_key
        }, token=admin_token)
        c_t, res_t = request_json("POST", "/api/dataphone/test", {}, token=admin_token)
        assert c_t == 200 and res_t["success"] and len(received_hooks) >= 1

        c_wh, wh_tx = request_json("POST", "/api/dataphone/intents", {"amount": bar_drink["sale_price"], "source_type": "POS"}, token=cajero_token)
        assert c_wh == 200 and wh_tx["transaction"]["status"] == "APROBADA" and wh_tx["transaction"]["voucher_no"] == "V-WH9901"
        assert any(k.lower() == "x-simplepos-signature" and v for h in received_hooks for k, v in h[0].items()), f"Missing HMAC signature header on webhook: {received_hooks}"
    finally:
        srv.shutdown()
        srv.server_close()

    # Restore clean Simulator mode for remaining QA
    request_json("PUT", "/api/settings/dataphone", {
        "dataphone_provider": "SIMULATOR",
        "dataphone_webhook_url": "",
        "dataphone_api_key": ""
    }, token=admin_token)
    print("   OK: Datáfono Simulator, Webhook HMAC, Voucher opcional/obligatorio y RBAC OK")

    print("[15/15] Pago Mixto (Efectivo + Datáfono), Arqueo Cierre de Lote Z y Devolución Mixta...")
    c, _ = request_json("POST", "/api/cash-register/open", {"initial_cash": 100000, "notes": "Turno QA Mixto/Lote"}, token=cajero_token)
    assert c == 200

    # Simulator approve tx for POS mixed sale
    mixed_price = bar_drink["sale_price"] * 2
    cash_part = round(mixed_price * 0.4)
    card_part = mixed_price - cash_part

    # Mismatched splits must fail with 400
    c_bad_split, _ = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 2}],
        "payment_method": "Mixto",
        "payment_splits": [{"method": "Efectivo", "amount": 100}, {"method": "Datáfono", "amount": 100}]
    }, token=cajero_token)
    assert c_bad_split == 400, f"Mismatched payment splits returned {c_bad_split}"

    # Valid simulator approval linked to mixed sale
    _, sim_tx = request_json("POST", "/api/dataphone/intents", {"amount": card_part, "source_type": "POS"}, token=cajero_token)
    sim_ref = sim_tx["transaction"]["tx_ref"]
    _, sim_app = request_json("POST", f"/api/dataphone/intents/{sim_ref}/simulate", {
        "action": "APPROVE", "card_brand": "Visa", "card_last4": "4582"
    }, token=cajero_token)
    assert sim_app["transaction"]["status"] == "APROBADA"

    c_mix, mix_sale = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 2}],
        "payment_method": "Mixto",
        "payment_splits": [
            {"method": "Efectivo", "amount": cash_part},
            {"method": "Datáfono", "amount": card_part}
        ],
        "dataphone_tx_ref": sim_ref
    }, token=cajero_token)
    assert c_mix == 200 and mix_sale["cash_amount"] == cash_part and mix_sale["card_amount"] == card_part
    assert mix_sale["card_voucher"] == sim_app["transaction"]["voucher_no"]

    # Verify dataphone transaction is now linked to sale_id
    _, tx_chk = request_json("GET", f"/api/dataphone/intents/{sim_ref}", token=cajero_token)
    assert tx_chk["transaction"]["sale_id"] == mix_sale["sale_id"]

    # Also test Table checkout in Datáfono mode
    request_json("POST", f"/api/tables/{t_p1['id']}/items", {
        "items": [{"product_id": kitchen_dish["id"], "quantity": 1}]
    }, token=mesero_token)
    table_card_amt = kitchen_dish["sale_price"]
    c_tc, tc_sale = request_json("POST", f"/api/tables/{t_p1['id']}/checkout", {
        "payment_method": "Datáfono",
        "card_voucher": "V-MESA-777",
        "card_brand": "Mastercard",
        "card_last4": "1122"
    }, token=cajero_token)
    assert c_tc == 200 and tc_sale["card_amount"] == table_card_amt and tc_sale["card_voucher"] == "V-MESA-777"

    # Check live Caja metrics (commission 3.0% + retention 1.5%)
    _, cr_live = request_json("GET", "/api/cash-register/current", token=cajero_token)
    reg_live = cr_live["register"]
    expected_card_sales = card_part + table_card_amt
    assert reg_live["cash_sales"] == cash_part
    assert reg_live["card_sales"] == expected_card_sales
    assert reg_live["expected_cash"] == 100000 + cash_part
    assert abs(reg_live["estimated_card_commission"] - round(expected_card_sales * 0.03, 2)) <= 1.0

    # Same-shift refund of the mixed sale -> net cash_sales drops to 0 without double-subtracting (expected_cash == 100000)
    c_ref_mix, _ = request_json("POST", f"/api/sales/{mix_sale['sale_id']}/refund", {"reason": "Devolución mixta QA"}, token=admin_token)
    assert c_ref_mix == 200
    _, cr_after_ref = request_json("GET", "/api/cash-register/current", token=cajero_token)
    reg_after = cr_after_ref["register"]
    assert reg_after["cash_refunds"] == 0, f"Double-counted same-shift cash refund: {reg_after['cash_refunds']}"
    assert reg_after["cash_sales"] == 0
    assert reg_after["card_sales"] == table_card_amt
    assert reg_after["expected_cash"] == 100000, f"Expected 100000, got {reg_after['expected_cash']}"

    # Record a completed mixed sale to test cross-shift mixed refund in the next shift
    c_mix2, mix_sale2 = request_json("POST", "/api/sales", {
        "items": [{"product_id": bar_drink["id"], "quantity": 2}],
        "payment_method": "Mixto",
        "payment_splits": [
            {"method": "Efectivo", "amount": cash_part},
            {"method": "Datáfono", "amount": card_part}
        ]
    }, token=cajero_token)
    assert c_mix2 == 200

    # Close shift with counted_card difference check (-1000 diff on lote)
    c_close_z, close_z = request_json("POST", "/api/cash-register/close", {
        "counted_cash": 100000 + cash_part,
        "counted_card": (table_card_amt + card_part) - 1000,
        "notes": "Cierre Lote QA"
    }, token=cajero_token)
    assert c_close_z == 200
    rep = close_z["report"]
    assert rep["card_difference"] == -1000
    assert rep["commission_pct"] == 3.0 and rep["retention_pct"] == 1.5
    assert rep["estimated_card_net"] < rep["card_sales"]

    # Cross-shift refund: open next shift and refund mix_sale2 -> ONLY cash_part reduces expected_cash via cash_refunds
    time.sleep(1.1)  # ensure new shift opened_at > closed sale_date (SQLite second resolution)
    c_op2, _ = request_json("POST", "/api/cash-register/open", {"initial_cash": 50000, "notes": "Turno Cross-Refund"}, token=cajero_token)
    assert c_op2 == 200
    c_xref, _ = request_json("POST", f"/api/sales/{mix_sale2['sale_id']}/refund", {"reason": "Devolución turno anterior"}, token=admin_token)
    assert c_xref == 200
    _, cr_x = request_json("GET", "/api/cash-register/current", token=cajero_token)
    assert cr_x["register"]["cash_refunds"] == cash_part, f"Expected cross-shift cash_refunds={cash_part}, got {cr_x['register']['cash_refunds']}"
    assert cr_x["register"]["expected_cash"] == 50000 - cash_part
    c_close2, _ = request_json("POST", "/api/cash-register/close", {"counted_cash": 50000 - cash_part, "counted_card": 0}, token=cajero_token)
    assert c_close2 == 200

    # Excel export still valid with 4 sheets
    c_x4, xlsx4 = request_json("GET", "/api/export/excel", token=admin_token)
    assert c_x4 == 200 and xlsx4[:2] == b"PK"

    # Restore default settings cleanly (2.9% / 0.0%)
    request_json("PUT", "/api/settings/dataphone", {"dataphone_commission_pct": 2.9, "dataphone_retention_pct": 0.0}, token=admin_token)
    print("   OK: Pago Mixto, Cierre de Lote Datáfono, Comisiones Z, Devolución Mixta y Excel 4 hojas OK")

    # =========================================================================
    # 16. SPLIT BILL / PAGO INDIVIDUAL POR PERSONA EN MESA
    # =========================================================================
    print("[16/16] Pago Individual en Mesa (Por Ítems, Partes Iguales, Reversa sin doble stock y Guardas)...")
    c_op3, _ = request_json("POST", "/api/cash-register/open", {"initial_cash": 80000, "notes": "Turno Split Mesa"}, token=cajero_token)
    assert c_op3 == 200

    p3 = next(t for t in tables if t["id"] == 3)
    p4 = next(t for t in tables if t["id"] == 4)

    # Stock baseline for bar_drink before P3 order
    _, prods_before_split = request_json("GET", "/api/products", token=admin_token)
    drink_stock_0 = next(p["stock_current"] for p in prods_before_split if p["id"] == bar_drink["id"])

    # Waiter opens P3 with 2x kitchen_dish + 4x bar_drink
    c_p3_add, p3_add = request_json("POST", f"/api/tables/{p3['id']}/items", {
        "guests": 2,
        "items": [
            {"product_id": kitchen_dish["id"], "quantity": 2},
            {"product_id": bar_drink["id"], "quantity": 4},
        ]
    }, token=mesero_token)
    assert c_p3_add == 200
    p3_items = p3_add["order"]["items"]
    food_item = next(it for it in p3_items if it["product_id"] == kitchen_dish["id"])
    drink_item = next(it for it in p3_items if it["product_id"] == bar_drink["id"])
    expected_gross = round(2 * kitchen_dish["sale_price"] + 4 * bar_drink["sale_price"], 2)
    assert abs(p3_add["order"]["remaining_subtotal"] - expected_gross) <= 1

    # Mesero blocked from executing split checkout
    c_mes_sp, _ = request_json("POST", f"/api/tables/{p3['id']}/checkout", {
        "split_mode": "items",
        "split_items": [{"table_order_item_id": food_item["id"], "quantity": 1}],
        "payment_method": "Efectivo"
    }, token=mesero_token)
    assert c_mes_sp == 403

    # Persona 1 pays 1x kitchen_dish + 2x bar_drink via Efectivo
    c_p1, p1_res = request_json("POST", f"/api/tables/{p3['id']}/checkout", {
        "split_mode": "items",
        "split_items": [
            {"table_order_item_id": food_item["id"], "quantity": 1},
            {"table_order_item_id": drink_item["id"], "quantity": 2}
        ],
        "payer_label": "Persona 1 - Ana",
        "payment_method": "Efectivo",
        "tip_amount": 3000
    }, token=cajero_token)
    assert c_p1 == 200, f"Persona 1 checkout failed: {p1_res}"
    assert p1_res["table_closed"] is False
    assert p1_res["payer_label"] == "Persona 1 - Ana"
    p1_sub = round(kitchen_dish["sale_price"] + 2 * bar_drink["sale_price"], 2)
    assert abs(p1_res["subtotal"] - p1_sub) <= 1
    assert abs(p1_res["table_remaining_after"] - (expected_gross - p1_sub)) <= 1
    assert p1_res["updated_order"]["payments_count"] == 1

    # Guard: cannot overpay drink_item (only 2 remain)
    c_over, _ = request_json("POST", f"/api/tables/{p3['id']}/checkout", {
        "split_mode": "items",
        "split_items": [{"table_order_item_id": drink_item["id"], "quantity": 3}],
        "payment_method": "Efectivo"
    }, token=cajero_token)
    assert c_over == 400

    # Guard: cannot cancel partially paid item or full table order while completed payments exist
    c_can_it, _ = request_json("PUT", f"/api/table-items/{drink_item['id']}/status", {"prep_status": "CANCELADO"}, token=admin_token)
    assert c_can_it == 400
    c_can_ord, _ = request_json("POST", f"/api/tables/{p3['id']}/cancel-order", {"reason": "No allowed"}, token=admin_token)
    assert c_can_ord == 400

    # Refund Persona 1's partial ticket while table is STILL open -> reverts balance without inflating physical stock!
    c_rev, _ = request_json("POST", f"/api/sales/{p1_res['sale_id']}/refund", {"reason": "Cambiar a Datáfono"}, token=admin_token)
    assert c_rev == 200
    _, prods_after_rev = request_json("GET", "/api/products", token=admin_token)
    drink_stock_after_rev = next(p["stock_current"] for p in prods_after_rev if p["id"] == bar_drink["id"])
    assert drink_stock_after_rev == drink_stock_0 - 4, f"Stock inflated on open-table partial refund! {drink_stock_after_rev} != {drink_stock_0 - 4}"
    _, p3_ord_rev = request_json("GET", f"/api/tables/{p3['id']}/order", token=cajero_token)
    assert abs(p3_ord_rev["order"]["remaining_subtotal"] - expected_gross) <= 1

    # Persona 1 re-pays via Datáfono + Voucher
    c_p1b, p1b_res = request_json("POST", f"/api/tables/{p3['id']}/checkout", {
        "split_mode": "items",
        "split_items": [
            {"table_order_item_id": food_item["id"], "quantity": 1},
            {"table_order_item_id": drink_item["id"], "quantity": 2}
        ],
        "payer_label": "Persona 1 - Ana",
        "payment_method": "Datáfono",
        "card_voucher": "V-SPLIT-1",
        "card_brand": "Visa",
        "card_last4": "4242"
    }, token=cajero_token)
    assert c_p1b == 200 and p1b_res["table_closed"] is False

    # Persona 2 pays remaining items via Nequi -> closes and frees P3
    c_p2, p2_res = request_json("POST", f"/api/tables/{p3['id']}/checkout", {
        "split_mode": "items",
        "split_items": [
            {"table_order_item_id": food_item["id"], "quantity": 1},
            {"table_order_item_id": drink_item["id"], "quantity": 2}
        ],
        "payer_label": "Persona 2 - Luis",
        "payment_method": "Nequi / Daviplata"
    }, token=cajero_token)
    assert c_p2 == 200 and p2_res["table_closed"] is True
    _, tbls_after_p3 = request_json("GET", "/api/tables", token=admin_token)
    assert next(t for t in tbls_after_p3 if t["id"] == p3["id"])["status"] == "LIBRE"

    # Partes Iguales / Monto on P4 (2x kitchen_dish split in 2)
    c_p4_add, p4_add = request_json("POST", f"/api/tables/{p4['id']}/items", {
        "guests": 2,
        "items": [{"product_id": kitchen_dish["id"], "quantity": 2}]
    }, token=mesero_token)
    assert c_p4_add == 200
    p4_sub = p4_add["order"]["remaining_subtotal"]
    half_sub = round(p4_sub / 2.0, 2)

    c_eq1, eq1_res = request_json("POST", f"/api/tables/{p4['id']}/checkout", {
        "split_mode": "equal",
        "custom_subtotal": half_sub,
        "split_parts": 2,
        "payer_label": "Parte 1/2",
        "payment_method": "Efectivo"
    }, token=cajero_token)
    assert c_eq1 == 200 and eq1_res["table_closed"] is False

    # Guard: cannot use Por Ítems once an unallocated amount abono exists, nor overpay remaining balance
    p4_food_it = p4_add["order"]["items"][0]
    c_blk_it, _ = request_json("POST", f"/api/tables/{p4['id']}/checkout", {
        "split_mode": "items",
        "split_items": [{"table_order_item_id": p4_food_it["id"], "quantity": 1}],
        "payment_method": "Efectivo"
    }, token=cajero_token)
    assert c_blk_it == 400
    c_blk_over, _ = request_json("POST", f"/api/tables/{p4['id']}/checkout", {
        "split_mode": "equal",
        "custom_subtotal": p4_sub,
        "payment_method": "Efectivo"
    }, token=cajero_token)
    assert c_blk_over == 400

    # Parte 2/2 closes P4 cleanly via Datáfono
    rem_p4 = eq1_res["table_remaining_after"]
    c_eq2, eq2_res = request_json("POST", f"/api/tables/{p4['id']}/checkout", {
        "split_mode": "equal",
        "custom_subtotal": rem_p4,
        "split_parts": 2,
        "payer_label": "Parte 2/2",
        "payment_method": "Datáfono",
        "card_voucher": "V-EQ-2"
    }, token=cajero_token)
    assert c_eq2 == 200 and eq2_res["table_closed"] is True and eq2_res["split_type"] == "abono_final"

    _, tbls_after_p4 = request_json("GET", "/api/tables", token=admin_token)
    assert next(t for t in tbls_after_p4 if t["id"] == p4["id"])["status"] == "LIBRE"

    request_json("POST", "/api/cash-register/close", {
        "counted_cash": 80000 + half_sub,
        "counted_card": p1_sub + rem_p4
    }, token=cajero_token)
    print("   OK: Pago Individual Por Ítems, Partes Iguales, Reversa sin doble stock y Guardas OK")

    print("[17/17] Auditoría Trazabilidad, Rendimiento de Meseros/Propinas y Gestión de Imágenes...")
    # 17a. RBAC checks for new admin endpoints
    c_meta_caj, _ = request_json("GET", "/api/audit-logs/meta", token=cajero_token)
    assert c_meta_caj == 403, f"Cajero accessed audit meta: {c_meta_caj}"
    c_wait_mes, _ = request_json("GET", "/api/reports/waiters", token=mesero_token)
    assert c_wait_mes == 403, f"Mesero accessed waiter report: {c_wait_mes}"

    # 17b. Audit meta & price change logging
    c_meta_adm, audit_meta = request_json("GET", "/api/audit-logs/meta", token=admin_token)
    assert c_meta_adm == 200 and len(audit_meta["users"]) >= 3 and len(audit_meta["event_types"]) >= 6

    orig_price = float(kitchen_dish["sale_price"])
    c_price_up, _ = request_json("PUT", f"/api/products/{kitchen_dish['id']}", {"sale_price": orig_price + 2000}, token=admin_token)
    assert c_price_up == 200
    request_json("PUT", f"/api/products/{kitchen_dish['id']}", {"sale_price": orig_price}, token=admin_token)
    c_p_logs, p_logs = request_json("GET", "/api/audit-logs?event_type=PRECIO&limit=10", token=admin_token)
    assert c_p_logs == 200 and any(l.get("action") == "CAMBIO_PRECIO" and l.get("metadata", {}).get("new_price") == orig_price + 2000 for l in p_logs), f"Missing price audit: {p_logs[:2]}"

    # 17c. Mandatory reason on cancel-order, item cancel & refund + open/close/discount audit
    request_json("POST", "/api/cash-register/open", {"initial_cash": 60000, "notes": "Turno 17 Audit"}, token=cajero_token)
    c_op_it, ord_17 = request_json("POST", f"/api/tables/{p3['id']}/items", {
        "guests": 2,
        "items": [{"product_id": kitchen_dish["id"], "quantity": 1}]
    }, token=mesero_token)
    assert c_op_it == 200
    it17_id = ord_17["order"]["items"][0]["id"]

    # Reject explicit blank reasons
    c_blank_it, _ = request_json("PUT", f"/api/table-items/{it17_id}/status", {"prep_status": "CANCELADO", "reason": "  "}, token=admin_token)
    assert c_blank_it == 400, f"Blank item cancel reason allowed: {c_blank_it}"
    c_blank_ord, _ = request_json("POST", f"/api/tables/{p3['id']}/cancel-order", {"reason": "   "}, token=admin_token)
    assert c_blank_ord == 400, f"Blank order cancel reason allowed: {c_blank_ord}"

    # Cancel item with mandatory reason
    c_good_it_can, _ = request_json("PUT", f"/api/table-items/{it17_id}/status", {"prep_status": "CANCELADO", "reason": "Plato equivocado QA"}, token=admin_token)
    assert c_good_it_can == 200
    c_el_logs, el_logs = request_json("GET", "/api/audit-logs?event_type=ELIMINACION&limit=10", token=admin_token)
    assert c_el_logs == 200 and any(l.get("action") == "ITEM_CANCELADO" and l.get("metadata", {}).get("reason") == "Plato equivocado QA" for l in el_logs)

    # Cancel remaining open table order with item inside
    request_json("POST", f"/api/tables/{p3['id']}/items", {
        "guests": 2,
        "items": [{"product_id": kitchen_dish["id"], "quantity": 1}]
    }, token=mesero_token)
    c_ord_can, _ = request_json("POST", f"/api/tables/{p3['id']}/cancel-order", {"reason": "Mesa retirada por lluvia"}, token=cajero_token)
    assert c_ord_can == 200

    # Discount logging + Waiter Tips cash/electronic split & settlement
    request_json("POST", f"/api/tables/{p4['id']}/items", {
        "guests": 3,
        "items": [{"product_id": kitchen_dish["id"], "quantity": 2}]
    }, token=mesero_token)
    _, tbl_p4_ord = request_json("GET", f"/api/tables/{p4['id']}/order", token=cajero_token)
    sub_w = float(tbl_p4_ord["order"]["remaining_subtotal"])
    disc_w = 5000.0
    tip_w = 10000.0
    total_w = sub_w - disc_w + tip_w
    cash_half = round(total_w / 2.0, 2)
    card_half = round(total_w - cash_half, 2)
    c_w_chk, w_sale = request_json("POST", f"/api/tables/{p4['id']}/checkout", {
        "payment_method": "Mixto",
        "discount_amount": disc_w,
        "tip_amount": tip_w,
        "payment_splits": [{"method": "Efectivo", "amount": cash_half}, {"method": "Datáfono", "amount": card_half}],
        "card_voucher": "V-TIP-1"
    }, token=cajero_token)
    assert c_w_chk == 200 and w_sale["tip_amount"] == tip_w and w_sale["discount_amount"] == disc_w

    # Close shift and verify audit filter combinations (date range + username + event_type)
    request_json("POST", "/api/cash-register/close", {"counted_cash": 60000 + cash_half, "counted_card": card_half, "notes": "Arqueo QA 17"}, token=cajero_token)
    today_str = datetime.now().strftime("%Y-%m-%d")
    c_d_logs, d_logs = request_json("GET", f"/api/audit-logs?event_type=DESCUENTO&date_from={today_str}&date_to={today_str}&username=cajero", token=admin_token)
    assert c_d_logs == 200 and any(l.get("action") == "DESCUENTO_MANUAL" and l.get("metadata", {}).get("discount_amount") == disc_w for l in d_logs)
    c_ap_logs, ap_logs = request_json("GET", f"/api/audit-logs?event_type=APERTURA&username=cajero", token=admin_token)
    c_ci_logs, ci_logs = request_json("GET", f"/api/audit-logs?event_type=CIERRE&username=cajero", token=admin_token)
    assert c_ap_logs == 200 and len(ap_logs) >= 1 and c_ci_logs == 200 and any(l.get("metadata", {}).get("notes") == "Arqueo QA 17" for l in ci_logs)

    # Waiter report, tip breakdown, settlement, and XLSX export
    c_wr, wr = request_json("GET", f"/api/reports/waiters?preset=today", token=admin_token)
    assert c_wr == 200 and len(wr["top_by_sales"]) >= 1
    carlos_row = next((w for w in wr["waiters"] if w["waiter_name"] == "Carlos Mesero"), None)
    assert carlos_row and carlos_row["pending_tips"] >= tip_w and carlos_row["cash_tips"] > 0 and carlos_row["electronic_tips"] > 0, f"Bad waiter tip metrics: {carlos_row}"

    c_settle, settle_res = request_json("POST", "/api/reports/waiters/settle-tips", {
        "waiter_name": "Carlos Mesero",
        "date_from": today_str,
        "date_to": today_str,
        "notes": "Liquidación QA 17"
    }, token=admin_token)
    assert c_settle == 200 and settle_res["settlement"]["total_tips"] >= tip_w
    c_wr2, wr2 = request_json("GET", "/api/reports/waiters?preset=today", token=admin_token)
    carlos_after = next(w for w in wr2["waiters"] if w["waiter_name"] == "Carlos Mesero")
    assert carlos_after["pending_tips"] == 0 and carlos_after["tip_status"] == "ENTREGADA"
    c_settle_dup, _ = request_json("POST", "/api/reports/waiters/settle-tips", {"waiter_name": "Carlos Mesero", "date_from": today_str, "date_to": today_str}, token=admin_token)
    assert c_settle_dup == 400
    c_wexp, wexp_bytes = request_json("GET", "/api/reports/waiters/export?preset=today", token=admin_token)
    assert c_wexp == 200 and isinstance(wexp_bytes, (bytes, bytearray)) and wexp_bytes[:2] == b"PK", f"Invalid Excel export header: {c_wexp}"

    # 17d. Product image upload (JPG/PNG/WEBP), magic validation, replace cleanup & DELETE /image
    c_bad_magic, _ = request_multipart("/api/upload-image", "file", "fake.png", b"NOT_A_REAL_PNG", token=admin_token)
    assert c_bad_magic == 400, f"Accepted invalid PNG magic bytes: {c_bad_magic}"

    webp_bytes = b"RIFF\x18\x00\x00\x00WEBP" + b"\x00" * 16
    c_up_webp, up_webp = request_multipart("/api/upload-image", "file", "plato.webp", webp_bytes, content_type="image/webp", token=admin_token)
    assert c_up_webp == 200 and up_webp["url"].endswith(".webp")
    uploads_dir = os.path.join(os.path.dirname(__file__), "uploads")
    webp_disk = os.path.join(uploads_dir, os.path.basename(up_webp["url"]))
    assert os.path.isfile(webp_disk), f"Uploaded WEBP not found on disk: {webp_disk}"

    c_np_img, np_img = request_json("POST", "/api/products", {
        "code": "IMG-QA17",
        "name": "Ceviche Imagen QA",
        "category": "Pescados & Mariscos",
        "presentation": "Copa",
        "prep_station": "Cocina",
        "track_stock": 0,
        "stock_current": 10,
        "stock_min": 2,
        "cost_price": 12000,
        "sale_price": 32000,
        "image_url": up_webp["url"]
    }, token=admin_token)
    assert c_np_img == 200
    img_prod_id = np_img["id"]

    # Replace image -> previous physical WEBP is deleted
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    c_up_png2, up_png2 = request_multipart("/api/upload-image", "file", "nuevo.png", png_bytes, content_type="image/png", token=admin_token)
    assert c_up_png2 == 200
    png2_disk = os.path.join(uploads_dir, os.path.basename(up_png2["url"]))
    c_rep, _ = request_json("PUT", f"/api/products/{img_prod_id}", {"image_url": up_png2["url"]}, token=admin_token)
    assert c_rep == 200
    assert not os.path.exists(webp_disk), "Old replaced image file was not deleted from disk"
    assert os.path.isfile(png2_disk), "Replacement PNG file missing on disk"

    # Delete product image endpoint clears DB + deletes file on disk
    c_del_img, del_img_res = request_json("DELETE", f"/api/products/{img_prod_id}/image", token=admin_token)
    assert c_del_img == 200 and del_img_res["deleted_file"] is True
    assert not os.path.exists(png2_disk), "Deleted product image file still remains on disk"
    _, img_prod_after = request_json("GET", f"/api/products/{img_prod_id}", token=admin_token)
    assert (img_prod_after["image_url"] or "") == ""

    # Delete temp orphan upload endpoint + cleanup test product
    c_up_tmp, up_tmp = request_multipart("/api/upload-image", "file", "tmp.png", png_bytes, content_type="image/png", token=admin_token)
    tmp_disk = os.path.join(uploads_dir, os.path.basename(up_tmp["url"]))
    assert c_up_tmp == 200 and os.path.isfile(tmp_disk)
    c_del_tmp, del_tmp_res = request_json("DELETE", f"/api/upload-image?url={up_tmp['url']}", token=admin_token)
    assert c_del_tmp == 200 and del_tmp_res["deleted_file"] is True and not os.path.exists(tmp_disk)
    request_json("DELETE", f"/api/products/{img_prod_id}", token=admin_token)
    print("   OK: Auditoría multi-filtro/trazabilidad, Meseros/Propinas/Liquidación y Gestión de Imágenes OK")

    print("[18/18] Probando Configuración de Negocio, Marca y Adaptabilidad Multisector...")
    c_biz_get, biz_init = request_json("GET", "/api/settings/business")
    assert c_biz_get == 200 and biz_init.get("business_name") and biz_init.get("business_sector") == "restaurante"

    # RBAC checks: unauthenticated -> 401; vendedor/mesero -> 403
    c_unauth, _ = request_json("PUT", "/api/settings/business", {"business_name": "Intruso"})
    assert c_unauth == 401, f"Expected 401 for unauthenticated business settings update, got {c_unauth}"
    for low_tok in (cajero_token, mesero_token):
        c_low, _ = request_json("PUT", "/api/settings/business", {"business_name": "NoAdmin"}, token=low_tok)
        assert c_low == 403, f"RBAC breach on PUT /api/settings/business: got {c_low}"

    # Invalid sector -> 400
    c_bad_sec, _ = request_json("PUT", "/api/settings/business", {"business_sector": "aerolinea"}, token=admin_token)
    assert c_bad_sec == 400, f"Expected 400 for invalid business_sector, got {c_bad_sec}"

    # Switch to minimarket + custom ticket_prefix -> check sale ticket & system-info & CONFIG audit
    c_upd, upd_res = request_json("PUT", "/api/settings/business", {
        "business_name": "Minimarket El Faro QA",
        "business_subtitle": "Minimarket 24 Horas",
        "business_handle": "@elfaro.qa",
        "business_nit": "901.555.222-1",
        "business_address": "Av. Pedro de Heredia #40",
        "business_phone": "3005551234",
        "business_footer": "Gracias por comprar en El Faro",
        "business_sector": "minimarket",
        "enable_tables": 0,
        "enable_kds": 0,
        "enable_waiters": 0,
        "default_landing_tab": "pos",
        "ticket_prefix": "MKT"
    }, token=admin_token)
    assert c_upd == 200 and upd_res["settings"]["ticket_prefix"] == "MKT"
    assert upd_res["settings"]["enable_tables"] == 0 and upd_res["settings"]["default_landing_tab"] == "pos"

    c_sys2, sysinfo2 = request_json("GET", "/api/system-info")
    assert c_sys2 == 200 and sysinfo2["business_name"] == "Minimarket El Faro QA" and sysinfo2["business_sector"] == "minimarket"

    # Re-open register if needed, create POS sale and verify MKT- ticket prefix
    request_json("POST", "/api/cash-register/open", {"initial_cash": 50000, "notes": "Caja QA 18"}, token=cajero_token)
    c_mkt_sale, mkt_sale = request_json("POST", "/api/sales", {
        "items": [{"product_id": products[0]["id"], "quantity": 1}],
        "payment_method": "Efectivo",
        "cash_received": products[0]["sale_price"]
    }, token=cajero_token)
    assert c_mkt_sale == 200 and str(mkt_sale["ticket_no"]).startswith("MKT-"), f"Expected MKT- prefix, got {mkt_sale}"

    c_cfg_logs, cfg_logs = request_json("GET", "/api/audit-logs?event_type=CONFIG", token=admin_token)
    assert c_cfg_logs == 200 and any(l.get("action") == "CONFIG_MARCA" for l in cfg_logs), "Missing CONFIG_MARCA audit log"

    # Restore factory Restaurante defaults
    c_rest, rest_res = request_json("PUT", "/api/settings/business", {
        "business_name": biz_init["business_name"],
        "business_subtitle": biz_init["business_subtitle"],
        "business_handle": biz_init["business_handle"],
        "business_nit": biz_init.get("business_nit", ""),
        "business_address": biz_init.get("business_address", ""),
        "business_phone": biz_init.get("business_phone", ""),
        "business_footer": biz_init.get("business_footer", ""),
        "business_sector": "restaurante",
        "enable_tables": 1,
        "enable_kds": 1,
        "enable_waiters": 1,
        "default_landing_tab": "tables",
        "ticket_prefix": "POS"
    }, token=admin_token)
    assert c_rest == 200 and rest_res["settings"]["business_sector"] == "restaurante"
    print("   OK: Configuración de Negocio, Branding dinámico, Prefijo de Ticket y Multisector verificados")

    print("\nALL 18 INTEGRATION & APPSEC TEST GROUPS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    try:
        run_suite()
    except AssertionError as e:
        print(f"\nASSERTION FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nUNEXPECTED ERROR: {e}", file=sys.stderr)
        sys.exit(1)
