import json
import sys
import time
import urllib.error
import urllib.request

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
    print("[1/13] Verificando HTML principal y endpoint system-info...")
    code, html_bytes = request_json("GET", "/")
    assert code == 200 and b"PLAYA PAISA" in html_bytes, "Frontend index.html did not load"
    code, sysinfo = request_json("GET", "/api/system-info")
    assert code == 200 and sysinfo.get("port") == 8000 and sysinfo.get("wifi_url"), f"Bad system-info: {sysinfo}"
    print(f"   OK: wifi_url={sysinfo['wifi_url']}")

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

    print("\nALL 13 INTEGRATION & APPSEC TEST GROUPS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    try:
        run_suite()
    except AssertionError as e:
        print(f"\nASSERTION FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nUNEXPECTED ERROR: {e}", file=sys.stderr)
        sys.exit(1)
