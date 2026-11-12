import os
import sqlite3
import io
import uuid
import socket
import json
import hmac
import hashlib
import re
import time
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import openpyxl
from openpyxl.styles import Font, PatternFill

from init_db import DB_PATH, init_database, hash_password

app = FastAPI(title="Playa Paisa Restaurante - POS, Control de Mesas & Comandas")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def bump_sync_version(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = get_db()
    try:
        conn.execute(
            "UPDATE sync_meta SET version = version + 1, updated_at = datetime('now', 'localtime') WHERE key = 'global'"
        )
        if own_conn:
            conn.commit()
    finally:
        if own_conn:
            conn.close()


init_database()


# ----------------- PYDANTIC SCHEMAS -----------------
class ProductCreate(BaseModel):
    code: str
    name: str
    category: str
    presentation: str
    prep_station: str = "Cocina"
    track_stock: int = 1
    is_available: int = 1
    description: Optional[str] = ""
    stock_current: int = 0
    stock_min: int = 6
    cost_price: float
    sale_price: float
    image_url: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    presentation: Optional[str] = None
    prep_station: Optional[str] = None
    track_stock: Optional[int] = None
    is_available: Optional[int] = None
    description: Optional[str] = None
    stock_current: Optional[int] = None
    stock_min: Optional[int] = None
    cost_price: Optional[float] = None
    sale_price: Optional[float] = None
    image_url: Optional[str] = None


class StockAdjust(BaseModel):
    quantity: int
    reason: str


class CartItem(BaseModel):
    product_id: int
    quantity: int


class PaymentSplitItem(BaseModel):
    method: str
    amount: float


class BaseCheckoutPayload(BaseModel):
    payment_method: str
    payment_splits: Optional[List[PaymentSplitItem]] = None
    card_voucher: Optional[str] = ""
    card_brand: Optional[str] = ""
    card_last4: Optional[str] = ""
    dataphone_tx_ref: Optional[str] = ""
    notes: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    apply_iva: bool = False
    iva_pct: float = 19.0
    apply_impoconsumo: bool = False
    impoconsumo_pct: float = 8.0
    tip_amount: float = 0.0
    discount_amount: float = 0.0


class SaleCreate(BaseCheckoutPayload):
    items: List[CartItem]
    order_type: Optional[str] = "Mostrador"
    seller_name: Optional[str] = None


class TableCreate(BaseModel):
    code: str
    name: str
    zone: str = "Zona Playa"
    capacity: int = 4


class TableUpdate(BaseModel):
    name: Optional[str] = None
    zone: Optional[str] = None
    capacity: Optional[int] = None
    status: Optional[str] = None
    reservation_note: Optional[str] = None


class TableOpenRequest(BaseModel):
    guests: int = 2
    customer_name: Optional[str] = ""
    notes: Optional[str] = ""


class TableOrderItemInput(BaseModel):
    product_id: int
    quantity: int = 1
    item_notes: Optional[str] = ""


class TableAddItemsRequest(BaseModel):
    items: List[TableOrderItemInput]
    guests: Optional[int] = None
    customer_name: Optional[str] = None
    order_notes: Optional[str] = None


class TableItemStatusUpdate(BaseModel):
    prep_status: str  # PENDIENTE, EN_PREPARACION, LISTO, ENTREGADO, CANCELADO
    reason: Optional[str] = None


class TableTransferRequest(BaseModel):
    target_table_id: int


class TableCancelRequest(BaseModel):
    reason: Optional[str] = "Orden cancelada en mesa"


class WaiterTipSettleRequest(BaseModel):
    waiter_id: Optional[int] = None
    waiter_name: str
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    payout_method: Optional[str] = "Efectivo / Caja"
    notes: Optional[str] = ""


class TableSplitItemSelection(BaseModel):
    table_order_item_id: int
    quantity: int


class TableCheckoutRequest(BaseCheckoutPayload):
    split_mode: str = "full"  # full, items, equal, amount
    split_items: Optional[List[TableSplitItemSelection]] = None
    custom_subtotal: Optional[float] = None
    split_parts: Optional[int] = None
    payer_label: Optional[str] = ""


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    password: str
    full_name: str
    role: str = "mesero"


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class ChangePasswordRequest(BaseModel):
    new_password: str


class SaleRefund(BaseModel):
    reason: Optional[str] = "Devolución de venta a solicitud del cliente"


class EmailInvoiceRequest(BaseModel):
    email: str


class PurchaseCreate(BaseModel):
    invoice_no: Optional[str] = None
    supplier: str
    product_id: int
    quantity: int
    unit_cost: float
    payment_method: Optional[str] = "Transferencia"
    payment_status: Optional[str] = "Pagado"


class ExpenseCreate(BaseModel):
    category: str
    concept: str
    amount: float
    payment_method: str
    recipient: Optional[str] = None


class CashRegisterOpen(BaseModel):
    initial_cash: float = 0.0
    notes: Optional[str] = None
    opened_by: Optional[str] = None


class CashMovementCreate(BaseModel):
    movement_type: str
    amount: float
    concept: str
    user_name: Optional[str] = None


class CashRegisterClose(BaseModel):
    counted_cash: float = 0.0
    counted_card: Optional[float] = None
    notes: Optional[str] = None
    closed_by: Optional[str] = None


class DataphoneSettingsUpdate(BaseModel):
    dataphone_provider: Optional[str] = None
    dataphone_terminal_name: Optional[str] = None
    dataphone_webhook_url: Optional[str] = None
    dataphone_api_key: Optional[str] = None
    dataphone_commission_pct: Optional[float] = None
    dataphone_retention_pct: Optional[float] = None
    dataphone_voucher_required: Optional[bool] = None
    dataphone_auto_send: Optional[bool] = None


class DataphoneIntentCreate(BaseModel):
    amount: float
    source_type: str = "POS"
    table_id: Optional[int] = None
    card_brand_hint: Optional[str] = ""


class DataphoneSimulateRequest(BaseModel):
    action: str = "APPROVE"
    card_brand: Optional[str] = "Visa"
    card_last4: Optional[str] = "4582"
    approval_code: Optional[str] = None
    voucher_no: Optional[str] = None
    reason: Optional[str] = "Transacción declinada por el banco emisor"


class DataphoneWebhookCallback(BaseModel):
    tx_ref: str
    status: str
    approval_code: Optional[str] = ""
    voucher_no: Optional[str] = ""
    card_brand: Optional[str] = ""
    card_last4: Optional[str] = ""
    error_message: Optional[str] = ""


# ----------------- AUTHENTICATION HELPERS -----------------
def get_current_user(request: Request, required_role: Optional[str] = None, allowed_roles: Optional[List[str]] = None):
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1].strip()
    elif "x-auth-token" in request.headers:
        token = request.headers.get("x-auth-token").strip()
    elif "token" in request.query_params:
        token = request.query_params.get("token").strip()

    if not token:
        raise HTTPException(status_code=401, detail="No autorizado. Inicie sesión para continuar.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT u.id, u.username, u.full_name, u.role, u.is_active
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.token = ?
    """, (token,))
    user = cursor.fetchone()
    conn.close()

    if not user or not user["is_active"]:
        raise HTTPException(status_code=401, detail="Sesión expirada o usuario inactivo. Por favor inicie sesión.")

    u_dict = dict(user)
    if required_role == "superadmin" and u_dict["role"] != "superadmin":
        raise HTTPException(status_code=403, detail="Acceso denegado: Esta acción es exclusiva para Super Admin.")
    if allowed_roles and u_dict["role"] not in allowed_roles:
        raise HTTPException(status_code=403, detail="Acceso denegado para su rol actual.")

    return u_dict


def get_optional_user(request: Request):
    try:
        return get_current_user(request)
    except HTTPException:
        return None


def calc_elapsed_minutes(ts_str: Optional[str]) -> int:
    if not ts_str:
        return 0
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(ts_str[:19], fmt)
            diff = (datetime.now() - dt).total_seconds() / 60.0
            return max(0, int(diff))
        except Exception:
            continue
    return 0


# ----------------- AUDIT LOGGING, MEDIA & WAITERS HELPERS -----------------
ACTION_CATEGORY_MAP = {
    "APERTURA_CAJA": "APERTURA",
    "CIERRE_CAJA": "CIERRE",
    "MESA_CANCELADA": "ANULACION",
    "VENTA_DEVUELTA": "ANULACION",
    "DATAFONO_CANCELADA": "ANULACION",
    "ITEM_CANCELADO": "ELIMINACION",
    "PRODUCTO_ELIMINADO": "ELIMINACION",
    "USUARIO_ELIMINADO": "ELIMINACION",
    "IMAGEN_ELIMINADA": "ELIMINACION",
    "DESCUENTO_MANUAL": "DESCUENTO",
    "CAMBIO_PRECIO": "PRECIO",
    "MOVIMIENTO_CAJA": "CAJA",
    "LIQUIDACION_PROPINAS": "PROPINAS",
    "STOCK_AJUSTADO": "INVENTARIO",
    "LOGIN_FALLIDO": "SEGURIDAD",
    "LOGIN_BLOQUEADO": "SEGURIDAD",
    "LOGIN_EXITOSO": "SEGURIDAD",
    "LOGOUT": "SEGURIDAD",
    "USUARIO_CREADO": "SEGURIDAD",
    "USUARIO_MODIFICADO": "SEGURIDAD",
    "PASSWORD_CAMBIADA": "SEGURIDAD",
}


def infer_audit_category(action: str, stored_category: Optional[str] = None) -> str:
    clean = (stored_category or "").strip().upper()
    if clean and clean != "OPERACION":
        return clean
    return ACTION_CATEGORY_MAP.get((action or "").strip().upper(), "OPERACION")


def log_audit(
    action: str,
    module: str,
    details: str,
    user: Optional[dict] = None,
    request: Optional[Request] = None,
    status: str = "EXITOSO",
    event_category: Optional[str] = None,
    target_ref: str = "",
    amount: float = 0.0,
    reason: str = "",
    metadata: Optional[dict] = None,
):
    try:
        conn = get_db()
        cursor = conn.cursor()

        user_id = user.get("id") if user else None
        username = user.get("username", "sistema") if user else "sistema"
        user_fullname = user.get("full_name", "Sistema") if user else "Sistema"
        user_role = user.get("role", "sistema") if user else "sistema"

        ip = "127.0.0.1"
        if request:
            client_host = request.client.host if request.client else "127.0.0.1"
            forwarded = request.headers.get("x-forwarded-for")
            ip = forwarded.split(",")[0].strip() if forwarded else client_host

        cat = (event_category or ACTION_CATEGORY_MAP.get((action or "").strip().upper(), "OPERACION")).upper()
        meta_json = json.dumps(metadata or {}, ensure_ascii=False)
        cursor.execute("""
            INSERT INTO audit_logs (
                timestamp, user_id, username, user_fullname, user_role,
                action, module, details, ip_address, status,
                event_category, target_ref, amount, reason, metadata_json
            )
            VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, username, user_fullname, user_role,
            action, module, details, ip, status,
            cat, (target_ref or "").strip(), round(float(amount or 0.0), 2), (reason or "").strip(), meta_json
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[AUDIT LOG ERROR] {e}")


def is_valid_image_bytes(ext: str, content: bytes) -> bool:
    ext = (ext or "").lower()
    if ext in (".jpg", ".jpeg"):
        return len(content) >= 3 and content[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return len(content) >= 8 and content[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return False


def delete_uploaded_file_if_unused(image_url: Optional[str], cursor, exclude_product_id: Optional[int] = None) -> bool:
    clean = (image_url or "").strip()
    if not clean.startswith("/uploads/"):
        return False
    basename = clean[len("/uploads/"):].strip()
    if not basename or "/" in basename or "\\" in basename or ".." in basename:
        return False
    uploads_real = os.path.realpath(UPLOADS_DIR)
    resolved = os.path.realpath(os.path.join(uploads_real, basename))
    if os.path.dirname(resolved) != uploads_real:
        return False
    if exclude_product_id is not None:
        cursor.execute("SELECT COUNT(*) FROM products WHERE image_url = ? AND id != ?", (clean, exclude_product_id))
    else:
        cursor.execute("SELECT COUNT(*) FROM products WHERE image_url = ?", (clean,))
    if (cursor.fetchone()[0] or 0) > 0:
        return False
    if os.path.isfile(resolved):
        os.remove(resolved)
        return True
    return False


def resolve_waiter_date_range(preset: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> tuple:
    today = datetime.now().date()
    p = (preset or "hoy").strip().lower()
    if p == "hoy":
        d_str = today.strftime("%Y-%m-%d")
        return d_str, d_str
    if p == "semana":
        start = today - timedelta(days=today.weekday())
        return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")
    if p == "mes":
        return today.replace(day=1).strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")
    if p == "todo":
        return "", ""
    return (date_from or "").strip()[:10], (date_to or "").strip()[:10]


def compute_sale_tip_split(sale_row) -> tuple:
    tip = max(0.0, float(sale_row["tip_amount"] or 0.0))
    if tip <= 0.001:
        return 0.0, 0.0
    cash = max(0.0, float(sale_row["cash_amount"] or 0.0))
    elec = max(0.0, float(sale_row["card_amount"] or 0.0) + float(sale_row["transfer_amount"] or 0.0))
    if cash > 0.01 and elec <= 0.01:
        return round(tip, 2), 0.0
    if elec > 0.01 and cash <= 0.01:
        return 0.0, round(tip, 2)
    if (cash + elec) > 0.01:
        tip_cash = round(tip * (cash / (cash + elec)), 2)
        tip_elec = round(tip - tip_cash, 2)
        return tip_cash, tip_elec
    bucket = classify_payment_bucket(sale_row["payment_method"] or "")
    return (round(tip, 2), 0.0) if bucket == "cash" else (0.0, round(tip, 2))


def query_waiter_performance(cursor, date_from: str = "", date_to: str = "") -> dict:
    # Active/registered waiters roster
    cursor.execute("SELECT id, username, full_name, role, is_active FROM users WHERE role = 'mesero' ORDER BY full_name ASC")
    waiters_map = {}
    name_to_key = {}

    def _ensure_waiter(wid, wname, username="", role="mesero", is_active=1):
        clean_name = (wname or "").strip()
        if wid is not None:
            key = f"id:{wid}"
        else:
            key = f"name:{clean_name.lower()}"
        if key not in waiters_map:
            waiters_map[key] = {
                "waiter_id": wid,
                "waiter_name": clean_name or "Mesero",
                "username": username or "",
                "role": role or "mesero",
                "is_active": int(is_active or 0),
                "total_sales": 0.0,
                "total_billed": 0.0,
                "tickets_count": 0,
                "_order_keys": set(),
                "tables_served": 0,
                "avg_ticket": 0.0,
                "tips_total": 0.0,
                "tips_cash": 0.0,
                "tips_electronic": 0.0,
                "tips_pending": 0.0,
                "tips_pending_cash": 0.0,
                "tips_pending_electronic": 0.0,
                "tips_delivered": 0.0,
                "tip_status_summary": "SIN_PROPINAS",
            }
        if clean_name:
            name_to_key[clean_name.lower()] = key
        return key

    for u in cursor.fetchall():
        _ensure_waiter(u["id"], u["full_name"], u["username"], u["role"], u["is_active"])

    cursor.execute("SELECT id, username, full_name, role, is_active FROM users")
    all_users_by_name = {r["full_name"].strip().lower(): r for r in cursor.fetchall() if r["full_name"]}

    query = """
        SELECT s.*, COALESCE(s.waiter_id, to2.waiter_id) as resolved_waiter_id,
               COALESCE(NULLIF(TRIM(s.waiter_name), ''), to2.waiter_name, '') as resolved_waiter_name
        FROM sales s
        LEFT JOIN table_orders to2 ON s.table_order_id = to2.id
        WHERE (s.status != 'Devuelta' OR s.status IS NULL)
          AND (TRIM(COALESCE(s.waiter_name, '')) != '' OR s.table_order_id IS NOT NULL)
    """
    params = []
    if date_from:
        query += " AND substr(s.sale_date, 1, 10) >= ?"
        params.append(date_from)
    if date_to:
        query += " AND substr(s.sale_date, 1, 10) <= ?"
        params.append(date_to)
    query += " ORDER BY s.id DESC"

    cursor.execute(query, tuple(params))
    sales_rows = cursor.fetchall()

    for r in sales_rows:
        wname = (r["resolved_waiter_name"] or "").strip()
        wid = r["resolved_waiter_id"]
        if not wname and wid is None:
            continue
        if wid is None and wname.lower() in name_to_key:
            key = name_to_key[wname.lower()]
        else:
            u_match = all_users_by_name.get(wname.lower()) if wname else None
            if wid is None and u_match:
                wid = u_match["id"]
            key = _ensure_waiter(
                wid,
                wname or (u_match["full_name"] if u_match else "Mesero"),
                u_match["username"] if u_match else "",
                u_match["role"] if u_match else "mesero",
                u_match["is_active"] if u_match else 1,
            )

        entry = waiters_map[key]
        tip_amt = max(0.0, float(r["tip_amount"] or 0.0))
        total_billed = max(0.0, float(r["total_sale"] or 0.0))
        net_consumption = max(0.0, round(total_billed - tip_amt, 2))
        tip_cash, tip_elec = compute_sale_tip_split(r)
        is_delivered = (r["tip_status"] or "PENDIENTE").upper() == "ENTREGADA"

        entry["total_sales"] = round(entry["total_sales"] + net_consumption, 2)
        entry["total_billed"] = round(entry["total_billed"] + total_billed, 2)
        entry["tickets_count"] += 1
        order_ref = f"ord-{r['table_order_id']}" if r["table_order_id"] else f"sale-{r['id']}"
        entry["_order_keys"].add(order_ref)
        entry["tips_total"] = round(entry["tips_total"] + tip_amt, 2)
        entry["tips_cash"] = round(entry["tips_cash"] + tip_cash, 2)
        entry["tips_electronic"] = round(entry["tips_electronic"] + tip_elec, 2)
        if is_delivered:
            entry["tips_delivered"] = round(entry["tips_delivered"] + tip_amt, 2)
        else:
            entry["tips_pending"] = round(entry["tips_pending"] + tip_amt, 2)
            entry["tips_pending_cash"] = round(entry["tips_pending_cash"] + tip_cash, 2)
            entry["tips_pending_electronic"] = round(entry["tips_pending_electronic"] + tip_elec, 2)

    waiters = []
    for entry in waiters_map.values():
        entry["tables_served"] = len(entry.pop("_order_keys"))
        denom = entry["tables_served"] or entry["tickets_count"]
        entry["avg_ticket"] = round(entry["total_sales"] / denom, 2) if denom > 0 else 0.0
        if entry["tips_total"] <= 0.01:
            entry["tip_status_summary"] = "SIN_PROPINAS"
        elif entry["tips_pending"] > 0.01 and entry["tips_delivered"] > 0.01:
            entry["tip_status_summary"] = "PARCIAL"
        elif entry["tips_pending"] > 0.01:
            entry["tip_status_summary"] = "PENDIENTE"
        else:
            entry["tip_status_summary"] = "ENTREGADA"
        waiters.append(entry)

    waiters.sort(key=lambda w: (-w["total_sales"], -w["tips_total"], w["waiter_name"]))

    with_activity = [w for w in waiters if w["tables_served"] > 0 or w["tips_total"] > 0 or w["total_sales"] > 0]
    top_sales_list = sorted(with_activity, key=lambda w: (-w["total_sales"], -w["tables_served"]))[:3]
    top_avg = max(with_activity, key=lambda w: (w["avg_ticket"], w["total_sales"]), default=None)
    top_tips = max(with_activity, key=lambda w: (w["tips_total"], w["total_sales"]), default=None)

    summary = {
        "total_sales": round(sum(w["total_sales"] for w in waiters), 2),
        "total_billed": round(sum(w["total_billed"] for w in waiters), 2),
        "total_tables_served": sum(w["tables_served"] for w in waiters),
        "total_tickets": sum(w["tickets_count"] for w in waiters),
        "total_tips": round(sum(w["tips_total"] for w in waiters), 2),
        "tips_cash": round(sum(w["tips_cash"] for w in waiters), 2),
        "tips_electronic": round(sum(w["tips_electronic"] for w in waiters), 2),
        "tips_pending": round(sum(w["tips_pending"] for w in waiters), 2),
        "tips_delivered": round(sum(w["tips_delivered"] for w in waiters), 2),
        "active_waiters_count": len(waiters),
    }

    return {
        "summary": summary,
        "leaders": {
            "top_sales": top_sales_list[0] if top_sales_list else None,
            "top_avg_ticket": top_avg,
            "top_tips": top_tips,
            "podium": top_sales_list,
        },
        "waiters": waiters,
    }


# ----------------- PAYMENT SPLIT, DATAPHONE & CAJA HELPERS -----------------
def validate_webhook_url(url: str) -> str:
    clean = (url or "").strip()
    if not clean:
        return ""
    parsed = urllib.parse.urlparse(clean)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(status_code=400, detail="La URL del webhook debe iniciar por http:// o https:// y tener un host válido.")
    if any(ch in clean for ch in ("\r", "\n", " ")):
        raise HTTPException(status_code=400, detail="La URL del webhook contiene caracteres no permitidos.")
    return clean


def get_dataphone_settings(cursor) -> dict:
    cursor.execute("SELECT key, value FROM app_settings WHERE key LIKE 'dataphone_%'")
    raw = {row["key"]: row["value"] for row in cursor.fetchall()}

    def _flt(k: str, default: float) -> float:
        try:
            return round(max(0.0, float(raw.get(k, default))), 4)
        except Exception:
            return default

    provider = (raw.get("dataphone_provider") or "SIMULATOR").upper()
    if provider not in ("SIMULATOR", "WEBHOOK", "ASSISTED"):
        provider = "SIMULATOR"

    return {
        "dataphone_provider": provider,
        "dataphone_terminal_name": raw.get("dataphone_terminal_name") or "Datáfono Caja Principal",
        "dataphone_webhook_url": raw.get("dataphone_webhook_url") or "",
        "dataphone_api_key": raw.get("dataphone_api_key") or "",
        "dataphone_commission_pct": _flt("dataphone_commission_pct", 2.9),
        "dataphone_retention_pct": _flt("dataphone_retention_pct", 0.0),
        "dataphone_voucher_required": raw.get("dataphone_voucher_required", "0") == "1",
        "dataphone_auto_send": raw.get("dataphone_auto_send", "1") == "1",
    }


def serialize_dataphone_settings(settings: dict, is_admin: bool) -> dict:
    key = settings.get("dataphone_api_key", "") or ""
    masked = ""
    if key:
        masked = ("••••" + key[-4:]) if len(key) >= 4 else "••••"
    return {
        "dataphone_provider": settings["dataphone_provider"],
        "dataphone_terminal_name": settings["dataphone_terminal_name"],
        "dataphone_commission_pct": settings["dataphone_commission_pct"],
        "dataphone_retention_pct": settings["dataphone_retention_pct"],
        "dataphone_voucher_required": settings["dataphone_voucher_required"],
        "dataphone_auto_send": settings["dataphone_auto_send"],
        "has_api_key": bool(key),
        "api_key_masked": masked if is_admin else ("Configurada" if key else ""),
        "has_webhook_url": bool(settings.get("dataphone_webhook_url")),
        "dataphone_webhook_url": settings.get("dataphone_webhook_url", "") if is_admin else "",
    }


def classify_payment_bucket(method_name: str) -> str:
    m = (method_name or "").strip().lower()
    if "efectivo" in m:
        return "cash"
    if any(k in m for k in ("tarjeta", "datáfono", "datafono", "card")):
        return "card"
    return "transfer"


def resolve_payment_allocation(
    cursor,
    payment_method: str,
    total_final_sale: float,
    payment_splits: Optional[List[PaymentSplitItem]],
    card_voucher: Optional[str],
    card_brand: Optional[str],
    card_last4: Optional[str],
    dataphone_tx_ref: Optional[str],
) -> dict:
    settings = get_dataphone_settings(cursor)
    total_rounded = round(float(total_final_sale), 2)
    cash_amount = 0.0
    card_amount = 0.0
    transfer_amount = 0.0
    breakdown = []

    if payment_splits:
        labels = []
        split_sum = 0.0
        for sp in payment_splits:
            m_clean = (sp.method or "").strip()
            amt = round(float(sp.amount), 2)
            if not m_clean:
                raise HTTPException(status_code=400, detail="Cada método en pago mixto debe tener nombre válido.")
            if amt <= 0:
                raise HTTPException(status_code=400, detail=f"El monto para '{m_clean}' en pago mixto debe ser mayor a 0.")
            split_sum += amt
            bucket = classify_payment_bucket(m_clean)
            if bucket == "cash":
                cash_amount += amt
            elif bucket == "card":
                card_amount += amt
            else:
                transfer_amount += amt
            if m_clean not in labels:
                labels.append(m_clean)
            breakdown.append({"method": m_clean, "bucket": bucket, "amount": amt})

        if abs(split_sum - total_rounded) > 1.0:
            raise HTTPException(
                status_code=400,
                detail=f"La suma del pago mixto (${split_sum:,.0f}) no coincide con el total a cobrar (${total_rounded:,.0f})."
            )
        canonical_method = labels[0] if len(labels) == 1 else f"Mixto ({' + '.join(labels)})"
    else:
        pm_clean = (payment_method or "").strip()
        if not pm_clean:
            raise HTTPException(status_code=400, detail="Debes seleccionar un método de pago.")
        if pm_clean.lower() == "mixto":
            raise HTTPException(status_code=400, detail="Para pago mixto debes especificar los montos divididos.")
        bucket = classify_payment_bucket(pm_clean)
        if bucket == "cash":
            cash_amount = total_rounded
        elif bucket == "card":
            card_amount = total_rounded
        else:
            transfer_amount = total_rounded
        canonical_method = pm_clean
        breakdown = [{"method": canonical_method, "bucket": bucket, "amount": total_rounded}]

    clean_voucher = (card_voucher or "").strip()[:48]
    clean_brand = (card_brand or "").strip()[:32]
    clean_last4 = re.sub(r"\D", "", (card_last4 or ""))[-4:]
    clean_tx_ref = (dataphone_tx_ref or "").strip()[:64]

    if card_amount > 0:
        if settings["dataphone_voucher_required"] and not clean_voucher:
            raise HTTPException(
                status_code=400,
                detail="El N° de voucher / aprobación de datáfono es obligatorio según la configuración de Caja."
            )
        if clean_tx_ref:
            cursor.execute("SELECT status, approval_code, voucher_no, card_brand, card_last4 FROM dataphone_transactions WHERE tx_ref = ?", (clean_tx_ref,))
            tx_row = cursor.fetchone()
            if tx_row:
                if tx_row["status"] in ("RECHAZADA", "CANCELADA", "ERROR"):
                    raise HTTPException(
                        status_code=400,
                        detail=f"La transacción de datáfono {clean_tx_ref} figura como {tx_row['status']}."
                    )
                if not clean_voucher:
                    clean_voucher = (tx_row["voucher_no"] or tx_row["approval_code"] or "")[:48]
                if not clean_brand:
                    clean_brand = (tx_row["card_brand"] or "")[:32]
                if not clean_last4:
                    clean_last4 = re.sub(r"\D", "", (tx_row["card_last4"] or ""))[-4:]
    else:
        clean_voucher = ""
        clean_brand = ""
        clean_last4 = ""
        clean_tx_ref = ""

    return {
        "payment_method": canonical_method,
        "cash_amount": round(cash_amount, 2),
        "card_amount": round(card_amount, 2),
        "transfer_amount": round(transfer_amount, 2),
        "payment_breakdown": json.dumps(breakdown, ensure_ascii=False),
        "breakdown_list": breakdown,
        "card_voucher": clean_voucher,
        "card_brand": clean_brand,
        "card_last4": clean_last4,
        "dataphone_tx_ref": clean_tx_ref,
    }


def compute_cash_register_metrics(cursor, reg_row, settings: dict) -> dict:
    reg_id = reg_row["id"]
    opened_at = reg_row["opened_at"]

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount, 0) + COALESCE(card_amount, 0) + COALESCE(transfer_amount, 0)) > 0 THEN cash_amount
                WHEN payment_method LIKE '%Efectivo%' THEN total_sale
                ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount, 0) + COALESCE(card_amount, 0) + COALESCE(transfer_amount, 0)) > 0 THEN card_amount
                WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN total_sale
                ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount, 0) + COALESCE(card_amount, 0) + COALESCE(transfer_amount, 0)) > 0 THEN transfer_amount
                WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Datáfono%' AND payment_method NOT LIKE '%Datafono%' AND payment_method NOT LIKE '%Card%' THEN total_sale
                ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count,
            COALESCE(SUM(CASE
                WHEN COALESCE(card_amount, 0) > 0 OR payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN 1
                ELSE 0 END), 0) as card_tx_count
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))
          AND status = 'Completada'
    """, (reg_id, opened_at))
    sales_stats = cursor.fetchone()

    cursor.execute("""
        SELECT COALESCE(SUM(CASE
            WHEN (COALESCE(cash_amount, 0) + COALESCE(card_amount, 0) + COALESCE(transfer_amount, 0)) > 0 THEN cash_amount
            WHEN payment_method LIKE '%Efectivo%' THEN total_sale
            ELSE 0 END), 0) as cash_refunds
        FROM sales
        WHERE status = 'Devuelta'
          AND (
              (refund_cash_register_id = ? AND COALESCE(cash_register_id, -1) != ?)
              OR (refund_cash_register_id IS NULL AND refund_date >= ? AND NOT (
                  cash_register_id = ?
                  OR (cash_register_id IS NULL AND sale_date >= ?)
              ))
          )
    """, (reg_id, reg_id, opened_at, reg_id, opened_at))
    refunds_row = cursor.fetchone()
    cash_refunds = float(refunds_row["cash_refunds"] or 0.0) if refunds_row else 0.0

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN movement_type = 'INGRESO' THEN amount ELSE 0 END), 0) as cash_in,
            COALESCE(SUM(CASE WHEN movement_type = 'RETIRO' THEN amount ELSE 0 END), 0) as cash_out
        FROM cash_movements
        WHERE cash_register_id = ?
    """, (reg_id,))
    mov_stats = cursor.fetchone()

    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0) as cash_expenses
        FROM expenses
        WHERE expense_date >= ? AND payment_method = 'Efectivo'
    """, (opened_at,))
    exp_row = cursor.fetchone()
    cash_expenses = float(exp_row["cash_expenses"] or 0.0) if exp_row else 0.0

    cash_sales = float(sales_stats["cash_sales"] or 0.0)
    card_sales = float(sales_stats["card_sales"] or 0.0)
    transfer_sales = float(sales_stats["transfer_sales"] or 0.0)
    total_sales = float(sales_stats["total_sales"] or 0.0)
    sales_count = int(sales_stats["sales_count"] or 0)
    card_tx_count = int(sales_stats["card_tx_count"] or 0)
    cash_in = float(mov_stats["cash_in"] or 0.0)
    cash_out = float(mov_stats["cash_out"] or 0.0)
    initial_cash = float(reg_row["initial_cash"] or 0.0)
    expected_cash = initial_cash + cash_sales + cash_in - cash_out - cash_expenses - cash_refunds

    commission_pct = float(settings.get("dataphone_commission_pct", 0.0))
    retention_pct = float(settings.get("dataphone_retention_pct", 0.0))
    est_commission = round(card_sales * (commission_pct / 100.0), 2)
    est_retention = round(card_sales * (retention_pct / 100.0), 2)
    est_card_net = max(0.0, round(card_sales - est_commission - est_retention, 2))

    return {
        "cash_sales": cash_sales,
        "card_sales": card_sales,
        "transfer_sales": transfer_sales,
        "total_sales": total_sales,
        "sales_count": sales_count,
        "card_tx_count": card_tx_count,
        "cash_in": cash_in,
        "cash_out": cash_out,
        "cash_expenses": cash_expenses,
        "cash_refunds": cash_refunds,
        "initial_cash": initial_cash,
        "expected_cash": expected_cash,
        "commission_pct": commission_pct,
        "retention_pct": retention_pct,
        "estimated_card_commission": est_commission,
        "estimated_card_retention": est_retention,
        "estimated_card_net": est_card_net,
    }


def dispatch_dataphone_webhook(webhook_url: str, api_key: str, payload: dict):
    url = validate_webhook_url(webhook_url)
    body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "PlayaPaisa-POS-DataphoneBridge/2.1",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        sig = hmac.new(api_key.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        headers["X-PlayaPaisa-Signature"] = sig

    req = urllib.request.Request(url, data=body_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw_text = resp.read(65536).decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw_text) if raw_text else {}
            except Exception:
                parsed = {"raw": raw_text[:500]}
            return True, int(resp.status), raw_text[:2000], parsed, ""
    except urllib.error.HTTPError as exc:
        err_body = exc.read(65536).decode("utf-8", errors="replace")
        try:
            parsed = json.loads(err_body) if err_body else {}
        except Exception:
            parsed = {"raw": err_body[:500]}
        return False, int(exc.code), err_body[:2000], parsed, f"HTTP {exc.code}"
    except Exception as exc:
        return False, 0, "", {}, str(exc)[:300]


# ----------------- SYNC VERSION ENDPOINT -----------------
@app.get("/api/sync/version")
def get_sync_version(request: Request):
    get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT version, updated_at FROM sync_meta WHERE key = 'global'")
    meta = cursor.fetchone()

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN toi.prep_station = 'Cocina' AND toi.prep_status IN ('PENDIENTE', 'EN_PREPARACION') THEN 1 ELSE 0 END), 0) as pending_kitchen,
            COALESCE(SUM(CASE WHEN toi.prep_station = 'Barra' AND toi.prep_status IN ('PENDIENTE', 'EN_PREPARACION') THEN 1 ELSE 0 END), 0) as pending_bar,
            COALESCE(SUM(CASE WHEN toi.prep_status = 'LISTO' THEN 1 ELSE 0 END), 0) as ready_items
        FROM table_order_items toi
        JOIN table_orders to2 ON toi.table_order_id = to2.id
        WHERE to2.status IN ('ABIERTA', 'CUENTA_SOLICITADA')
    """)
    k_stats = dict(cursor.fetchone())

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN status = 'OCUPADA' THEN 1 ELSE 0 END), 0) as tables_occupied,
            COALESCE(SUM(CASE WHEN status = 'CUENTA' THEN 1 ELSE 0 END), 0) as tables_bill
        FROM restaurant_tables
        WHERE is_active = 1
    """)
    t_stats = dict(cursor.fetchone())
    conn.close()

    return {
        "version": meta["version"] if meta else 1,
        "updated_at": meta["updated_at"] if meta else "",
        **k_stats,
        **t_stats
    }


# ----------------- AUTH ENDPOINTS -----------------
@app.post("/api/auth/login")
def login(req: LoginRequest, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (req.username.strip(),))
    user = cursor.fetchone()

    if not user or user["password_hash"] != hash_password(req.password.strip()):
        conn.close()
        log_audit("LOGIN_FALLIDO", "Seguridad", f"Intento fallido de inicio de sesión para el usuario '{req.username.strip()}'", status="FALLIDO", request=request)
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    if not user["is_active"]:
        conn.close()
        log_audit("LOGIN_BLOQUEADO", "Seguridad", f"Intento de acceso bloqueado para cuenta desactivada '{req.username.strip()}'", status="BLOQUEADO", request=request)
        raise HTTPException(status_code=403, detail="El usuario se encuentra inactivo")

    token = uuid.uuid4().hex
    cursor.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user["id"]))
    conn.commit()
    conn.close()

    u_dict = dict(user)
    log_audit("LOGIN_EXITOSO", "Seguridad", f"Inicio de sesión exitoso ({user['role']})", user=u_dict, request=request)

    return {
        "success": True,
        "token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"]
        }
    }


@app.get("/api/auth/me")
def get_me(request: Request):
    user = get_current_user(request)
    return {"success": True, "user": user}


@app.post("/api/auth/logout")
def logout(request: Request):
    cur_user = get_optional_user(request)
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1].strip()
    elif "x-auth-token" in request.headers:
        token = request.headers.get("x-auth-token").strip()

    if token:
        conn = get_db()
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
    if cur_user:
        log_audit("LOGOUT", "Seguridad", f"Cierre de sesión del usuario @{cur_user['username']}", user=cur_user, request=request)
    return {"success": True, "message": "Sesión cerrada"}


@app.get("/api/users")
def list_users(request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, full_name, role, is_active, created_at FROM users ORDER BY id ASC")
    users = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return users


@app.post("/api/users")
def create_user(req: UserCreate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    username = req.username.strip().lower()
    full_name = req.full_name.strip()
    password = req.password.strip()
    role = req.role.strip().lower()

    if not username or len(username) < 3:
        raise HTTPException(status_code=400, detail="El nombre de usuario debe tener al menos 3 caracteres.")
    if not password or len(password) < 4:
        raise HTTPException(status_code=400, detail="La contraseña debe tener al menos 4 caracteres.")
    if not full_name:
        raise HTTPException(status_code=400, detail="El nombre completo es obligatorio.")
    if role not in ["superadmin", "vendedor", "mesero"]:
        raise HTTPException(status_code=400, detail="Rol inválido. Debe ser 'superadmin', 'vendedor' (Cajero) o 'mesero'.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE LOWER(username) = ?", (username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"El usuario '{username}' ya existe. Elija otro.")

    pw_hash = hash_password(password)
    cursor.execute("""
        INSERT INTO users (username, password_hash, full_name, role, is_active)
        VALUES (?, ?, ?, ?, 1)
    """, (username, pw_hash, full_name, role))
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()

    log_audit("USUARIO_CREADO", "Usuarios", f"Super Admin creó usuario '@{username}' con rol '{role}' ({full_name})", user=cur_user, request=request)

    return {
        "success": True,
        "message": f"Usuario '{username}' creado exitosamente.",
        "user": {"id": user_id, "username": username, "full_name": full_name, "role": role, "is_active": 1}
    }


@app.put("/api/users/{user_id}")
def update_user(user_id: int, req: UserUpdate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    target_user = cursor.fetchone()
    if not target_user:
        conn.close()
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    if req.is_active is False and cur_user["id"] == user_id:
        conn.close()
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta en sesión.")

    if req.role and req.role != "superadmin" and cur_user["id"] == user_id:
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'superadmin' AND is_active = 1")
        if cursor.fetchone()["count"] <= 1:
            conn.close()
            raise HTTPException(status_code=400, detail="No puedes quitarte el rol de Super Admin porque eres el único administrador activo.")

    new_full_name = req.full_name.strip() if req.full_name is not None else target_user["full_name"]
    new_role = req.role.strip().lower() if req.role is not None else target_user["role"]
    new_is_active = int(req.is_active) if req.is_active is not None else target_user["is_active"]

    if new_role not in ["superadmin", "vendedor", "mesero"]:
        conn.close()
        raise HTTPException(status_code=400, detail="Rol inválido.")

    cursor.execute("""
        UPDATE users SET full_name = ?, role = ?, is_active = ? WHERE id = ?
    """, (new_full_name, new_role, new_is_active, user_id))

    if new_is_active == 0:
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()

    log_audit("USUARIO_MODIFICADO", "Usuarios", f"Super Admin actualizó '@{target_user['username']}': Rol={new_role}, Activo={new_is_active}", user=cur_user, request=request)

    return {
        "success": True,
        "message": f"Usuario '{target_user['username']}' actualizado correctamente.",
        "user": {"id": user_id, "username": target_user["username"], "full_name": new_full_name, "role": new_role, "is_active": new_is_active}
    }


@app.put("/api/users/{user_id}/password")
def change_user_password(user_id: int, req: ChangePasswordRequest, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    new_password = req.new_password.strip()
    if not new_password or len(new_password) < 4:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe tener al menos 4 caracteres.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username FROM users WHERE id = ?", (user_id,))
    target_user = cursor.fetchone()
    if not target_user:
        conn.close()
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    pw_hash = hash_password(new_password)
    cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (pw_hash, user_id))
    if cur_user["id"] != user_id:
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()

    log_audit("PASSWORD_CAMBIADA", "Usuarios", f"Super Admin cambió la contraseña para '@{target_user['username']}'", user=cur_user, request=request)
    return {"success": True, "message": f"Contraseña actualizada con éxito para '{target_user['username']}'."}


@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if cur_user["id"] == user_id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta en sesión.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    target_user = cursor.fetchone()
    if not target_user:
        conn.close()
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")

    if target_user["role"] == "superadmin":
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'superadmin'")
        if cursor.fetchone()["count"] <= 1:
            conn.close()
            raise HTTPException(status_code=400, detail="No se puede eliminar el último Super Admin del sistema.")

    cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

    log_audit("USUARIO_ELIMINADO", "Usuarios", f"Super Admin eliminó a '@{target_user['username']}' ({target_user['full_name']})", user=cur_user, request=request)
    return {"success": True, "message": f"Usuario '{target_user['username']}' eliminado exitosamente."}


# ----------------- AUDIT LOGS ENDPOINTS -----------------
def _query_filtered_audit_logs(
    cursor,
    limit: int = 200,
    module: Optional[str] = None,
    action: Optional[str] = None,
    event_type: Optional[str] = None,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
) -> list:
    query = "SELECT * FROM audit_logs WHERE 1=1"
    params = []

    if module and module != "todos":
        query += " AND module = ?"
        params.append(module)
    if action and action != "todos":
        query += " AND action = ?"
        params.append(action)
    if event_type and event_type.lower() != "todos":
        et = event_type.strip().upper()
        matched_actions = [k for k, v in ACTION_CATEGORY_MAP.items() if v == et]
        if matched_actions:
            placeholders = ",".join("?" for _ in matched_actions)
            query += f" AND (UPPER(COALESCE(event_category, '')) = ? OR UPPER(action) = ? OR UPPER(action) IN ({placeholders}))"
            params.extend([et, et, *matched_actions])
        else:
            query += " AND (UPPER(COALESCE(event_category, '')) = ? OR UPPER(action) = ?)"
            params.extend([et, et])
    if user_id is not None and user_id > 0:
        query += " AND user_id = ?"
        params.append(user_id)
    if username and username.lower() != "todos":
        query += " AND LOWER(COALESCE(username, '')) = LOWER(?)"
        params.append(username.strip())
    if date_from:
        query += " AND substr(timestamp, 1, 10) >= ?"
        params.append(date_from.strip()[:10])
    if date_to:
        query += " AND substr(timestamp, 1, 10) <= ?"
        params.append(date_to.strip()[:10])
    if search and search.strip():
        search_like = f"%{search.strip().lower()}%"
        query += """ AND (
            LOWER(COALESCE(username, '')) LIKE ?
            OR LOWER(COALESCE(user_fullname, '')) LIKE ?
            OR LOWER(COALESCE(details, '')) LIKE ?
            OR LOWER(COALESCE(action, '')) LIKE ?
            OR LOWER(COALESCE(target_ref, '')) LIKE ?
            OR LOWER(COALESCE(reason, '')) LIKE ?
            OR LOWER(COALESCE(metadata_json, '')) LIKE ?
        )"""
        params.extend([search_like] * 7)

    query += " ORDER BY id DESC LIMIT ?"
    params.append(max(1, min(int(limit or 200), 1000)))

    cursor.execute(query, tuple(params))
    logs = []
    for row in cursor.fetchall():
        d = dict(row)
        d["event_category"] = infer_audit_category(d.get("action", ""), d.get("event_category"))
        try:
            d["metadata"] = json.loads(d.get("metadata_json") or "{}")
        except Exception:
            d["metadata"] = {}
        logs.append(d)
    return logs


@app.get("/api/audit-logs")
def list_audit_logs(
    request: Request,
    limit: int = 200,
    module: Optional[str] = None,
    action: Optional[str] = None,
    event_type: Optional[str] = None,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    logs = _query_filtered_audit_logs(
        cursor,
        limit=limit,
        module=module,
        action=action,
        event_type=event_type,
        user_id=user_id,
        username=username,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    conn.close()
    return logs


@app.get("/api/audit-logs/export")
def export_audit_logs(
    request: Request,
    event_type: Optional[str] = None,
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    logs = _query_filtered_audit_logs(
        cursor,
        limit=1000,
        event_type=event_type,
        user_id=user_id,
        username=username,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    conn.close()

    import csv
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(["ID", "Fecha/Hora", "Categoría", "Acción", "Usuario", "Nombre", "Rol", "Módulo", "Referencia", "Monto (COP)", "Motivo / Observaciones", "Detalle", "Estado", "IP"])
    for l in logs:
        writer.writerow([
            l.get("id", ""),
            l.get("timestamp", ""),
            l.get("event_category", ""),
            l.get("action", ""),
            l.get("username", ""),
            l.get("user_fullname", ""),
            l.get("user_role", ""),
            l.get("module", ""),
            l.get("target_ref", ""),
            l.get("amount", 0),
            l.get("reason", ""),
            l.get("details", ""),
            l.get("status", ""),
            l.get("ip_address", ""),
        ])
    fname = f"Auditoria_Playa_Paisa_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


# ----------------- IMAGE UPLOAD & CLEANUP ENDPOINTS -----------------
@app.post("/api/upload-image")
async def upload_image(request: Request, file: UploadFile = File(...)):
    cur_user = get_current_user(request, required_role="superadmin")
    filename = (file.filename or "").strip()
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise HTTPException(status_code=400, detail="Formato no admitido. Usa imágenes JPG, PNG o WEBP.")

    content = await file.read()
    max_bytes = 5 * 1024 * 1024
    if not content:
        raise HTTPException(status_code=400, detail="El archivo de imagen está vacío.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="La imagen supera el tamaño máximo permitido de 5 MB.")
    if not is_valid_image_bytes(ext, content):
        raise HTTPException(status_code=400, detail="El archivo no corresponde a una imagen válida JPG, PNG o WEBP.")

    unique_name = f"{uuid.uuid4().hex[:12]}{ext}"
    save_path = os.path.join(UPLOADS_DIR, unique_name)
    with open(save_path, "wb") as buffer:
        buffer.write(content)

    log_audit("IMAGEN_SUBIDA", "Carta & Stock", f"Subió imagen '{unique_name}' ({len(content)} bytes)", user=cur_user, request=request, target_ref=unique_name)
    return {"url": f"/uploads/{unique_name}", "filename": unique_name, "size_bytes": len(content)}


@app.delete("/api/upload-image")
def delete_temp_uploaded_image(request: Request, url: str = ""):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    deleted = delete_uploaded_file_if_unused(url, cursor)
    conn.close()
    return {"success": True, "deleted_file": deleted}


# ----------------- ENDPOINTS: WAITER PERFORMANCE & TIPS -----------------
@app.get("/api/waiters/performance")
def get_waiters_performance(
    request: Request,
    preset: Optional[str] = "hoy",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    get_current_user(request, required_role="superadmin")
    resolved_from, resolved_to = resolve_waiter_date_range(preset, date_from, date_to)
    conn = get_db()
    cursor = conn.cursor()
    perf = query_waiter_performance(cursor, resolved_from, resolved_to)
    cursor.execute("SELECT * FROM waiter_tip_settlements ORDER BY id DESC LIMIT 30")
    settlements = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return {
        "preset": (preset or "hoy").lower(),
        "date_from": resolved_from,
        "date_to": resolved_to,
        **perf,
        "settlements": settlements,
    }


@app.post("/api/waiters/tips/settle")
def settle_waiter_tips(req: WaiterTipSettleRequest, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    wname = (req.waiter_name or "").strip()
    if not wname and req.waiter_id is None:
        raise HTTPException(status_code=400, detail="Debes especificar el mesero a liquidar.")

    conn = get_db()
    cursor = conn.cursor()
    try:
        query = """
            SELECT s.*, COALESCE(s.waiter_id, to2.waiter_id) as resolved_waiter_id,
                   COALESCE(NULLIF(TRIM(s.waiter_name), ''), to2.waiter_name, '') as resolved_waiter_name
            FROM sales s
            LEFT JOIN table_orders to2 ON s.table_order_id = to2.id
            WHERE (s.status != 'Devuelta' OR s.status IS NULL)
              AND COALESCE(s.tip_amount, 0) > 0
              AND COALESCE(s.tip_status, 'PENDIENTE') != 'ENTREGADA'
        """
        params = []
        if req.waiter_id is not None:
            query += " AND (COALESCE(s.waiter_id, to2.waiter_id) = ? OR LOWER(TRIM(COALESCE(NULLIF(TRIM(s.waiter_name), ''), to2.waiter_name, ''))) = LOWER(?))"
            params.extend([req.waiter_id, wname])
        else:
            query += " AND LOWER(TRIM(COALESCE(NULLIF(TRIM(s.waiter_name), ''), to2.waiter_name, ''))) = LOWER(?)"
            params.append(wname)

        d_from = (req.date_from or "").strip()[:10]
        d_to = (req.date_to or "").strip()[:10]
        if d_from:
            query += " AND substr(s.sale_date, 1, 10) >= ?"
            params.append(d_from)
        if d_to:
            query += " AND substr(s.sale_date, 1, 10) <= ?"
            params.append(d_to)

        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        if not rows:
            raise HTTPException(status_code=400, detail=f"'{wname}' no tiene propinas pendientes por liquidar en el rango seleccionado.")

        total_tips = 0.0
        tips_cash = 0.0
        tips_elec = 0.0
        sale_ids = []
        resolved_name = wname or rows[0]["resolved_waiter_name"]
        resolved_wid = req.waiter_id if req.waiter_id is not None else rows[0]["resolved_waiter_id"]
        for r in rows:
            tc, te = compute_sale_tip_split(r)
            total_tips = round(total_tips + float(r["tip_amount"] or 0), 2)
            tips_cash = round(tips_cash + tc, 2)
            tips_elec = round(tips_elec + te, 2)
            sale_ids.append(r["id"])

        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM waiter_tip_settlements")
        next_sid = cursor.fetchone()[0]
        settlement_no = f"LIQ-{1000 + next_sid}"
        payout_method = (req.payout_method or "Efectivo / Caja").strip()
        notes = (req.notes or "").strip()

        cursor.execute("""
            INSERT INTO waiter_tip_settlements (
                settlement_no, waiter_id, waiter_name, date_from, date_to,
                sales_count, total_tips, tips_cash, tips_electronic,
                payout_method, notes, settled_by_id, settled_by_name, settled_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
        """, (
            settlement_no, resolved_wid, resolved_name, d_from, d_to,
            len(sale_ids), total_tips, tips_cash, tips_elec,
            payout_method, notes, cur_user["id"], cur_user["full_name"]
        ))
        settlement_id = cursor.lastrowid

        placeholders = ",".join("?" for _ in sale_ids)
        cursor.execute(f"""
            UPDATE sales
            SET tip_status = 'ENTREGADA', tip_settlement_id = ?, tip_settled_at = datetime('now', 'localtime')
            WHERE id IN ({placeholders})
        """, (settlement_id, *sale_ids))

        bump_sync_version(conn)
        conn.commit()
        cursor.execute("SELECT * FROM waiter_tip_settlements WHERE id = ?", (settlement_id,))
        settlement = dict(cursor.fetchone())
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()

    log_audit(
        "LIQUIDACION_PROPINAS",
        "Meseros & Propinas",
        f"Liquidó propinas #{settlement_no} para {resolved_name} por ${total_tips:,.0f} COP (Efectivo: ${tips_cash:,.0f} / Electrónico: ${tips_elec:,.0f}) • {len(sale_ids)} ticket(s)",
        user=cur_user,
        request=request,
        target_ref=f"{resolved_name} (#{settlement_no})",
        amount=total_tips,
        reason=notes or payout_method,
        metadata={
            "settlement_no": settlement_no,
            "waiter_name": resolved_name,
            "tips_cash": tips_cash,
            "tips_electronic": tips_elec,
            "sales_count": len(sale_ids),
            "payout_method": payout_method,
        },
    )
    return {"success": True, "settlement": settlement, "message": f"Propinas liquidadas (#{settlement_no}) para {resolved_name}: ${total_tips:,.0f} COP"}


@app.get("/api/waiters/tips/export")
def export_waiter_tips_report(
    request: Request,
    preset: Optional[str] = "hoy",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    waiter_name: Optional[str] = None,
):
    get_current_user(request, required_role="superadmin")
    resolved_from, resolved_to = resolve_waiter_date_range(preset, date_from, date_to)
    conn = get_db()
    cursor = conn.cursor()
    perf = query_waiter_performance(cursor, resolved_from, resolved_to)
    conn.close()

    rows = perf["waiters"]
    if waiter_name and waiter_name.strip():
        target = waiter_name.strip().lower()
        rows = [w for w in rows if w["waiter_name"].lower() == target]

    import csv
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow([
        "Mesero", "Usuario", "Mesas / Órdenes", "Tickets",
        "Ventas Netas (COP)", "Facturado Total (COP)", "Ticket Promedio (COP)",
        "Propinas Total (COP)", "Propina Efectivo (COP)", "Propina Electrónica (COP)",
        "Propinas Pendientes (COP)", "Propinas Entregadas (COP)", "Estado Propinas"
    ])
    for w in rows:
        writer.writerow([
            w["waiter_name"], w["username"], w["tables_served"], w["tickets_count"],
            w["total_sales"], w["total_billed"], w["avg_ticket"],
            w["tips_total"], w["tips_cash"], w["tips_electronic"],
            w["tips_pending"], w["tips_delivered"], w["tip_status_summary"]
        ])
    fname = f"Reporte_Meseros_Propinas_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={fname}"},
    )


# ----------------- ENDPOINTS: DASHBOARD -----------------
@app.get("/api/dashboard")
def get_dashboard(request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COALESCE(SUM(total_sale), 0) as total_sales,
            COALESCE(SUM(total_cost), 0) as total_cogs,
            COALESCE(SUM(total_profit), 0) as gross_profit,
            COALESCE(SUM(tax_iva), 0) as total_tax_iva,
            COALESCE(SUM(tax_impoconsumo), 0) as total_tax_impoconsumo,
            COALESCE(SUM(tip_amount), 0) as total_tips,
            COUNT(*) as total_orders
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
    """)
    sales_kpi = dict(cursor.fetchone())

    cursor.execute("""
        SELECT COALESCE(SUM(total_sale), 0) as total_refunded_amount, COUNT(*) as total_refunded_count
        FROM sales WHERE status = 'Devuelta'
    """)
    refund_kpi = dict(cursor.fetchone())

    cursor.execute("SELECT COALESCE(SUM(amount), 0) as total_expenses FROM expenses")
    total_expenses = cursor.fetchone()["total_expenses"]

    net_profit = sales_kpi["gross_profit"] - total_expenses
    gross_margin = (sales_kpi["gross_profit"] / sales_kpi["total_sales"] * 100) if sales_kpi["total_sales"] > 0 else 0

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN track_stock = 1 THEN stock_current * cost_price ELSE 0 END), 0) as inventory_cost,
            COALESCE(SUM(CASE WHEN track_stock = 1 THEN stock_current * sale_price ELSE 0 END), 0) as inventory_projected,
            COUNT(CASE WHEN (track_stock = 1 AND stock_current <= 0) OR is_available = 0 THEN 1 END) as out_of_stock,
            COUNT(CASE WHEN track_stock = 1 AND stock_current > 0 AND stock_current <= stock_min THEN 1 END) as low_stock,
            COUNT(*) as total_products,
            COALESCE(SUM(CASE WHEN track_stock = 1 THEN stock_current ELSE 0 END), 0) as total_units
        FROM products
    """)
    inv_kpi = dict(cursor.fetchone())

    cursor.execute("""
        SELECT p.category, COALESCE(SUM(si.subtotal_sale), 0) as total_sales
        FROM sale_items si
        JOIN products p ON si.product_id = p.id
        JOIN sales s ON si.sale_id = s.id
        WHERE s.status != 'Devuelta' OR s.status IS NULL
        GROUP BY p.category
        ORDER BY total_sales DESC
    """)
    sales_by_category = [dict(row) for row in cursor.fetchall()]

    cursor.execute("""
        SELECT payment_method, COALESCE(SUM(total_sale), 0) as total_amount, COUNT(*) as count
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
        GROUP BY payment_method
        ORDER BY total_amount DESC
    """)
    sales_by_payment = [dict(row) for row in cursor.fetchall()]

    cursor.execute("""
        SELECT p.name, p.category, SUM(si.quantity) as units_sold, SUM(si.subtotal_sale) as revenue
        FROM sale_items si
        JOIN products p ON si.product_id = p.id
        JOIN sales s ON si.sale_id = s.id
        WHERE s.status != 'Devuelta' OR s.status IS NULL
        GROUP BY si.product_id
        ORDER BY units_sold DESC
        LIMIT 6
    """)
    top_products = [dict(row) for row in cursor.fetchall()]

    cursor.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 10")
    recent_sales = [dict(row) for row in cursor.fetchall()]
    for s in recent_sales:
        cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (s["id"],))
        s["items"] = [dict(it) for it in cursor.fetchall()]

    cursor.execute("""
        SELECT
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN cash_amount
                WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_total,
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN card_amount
                WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Datáfono%' OR payment_method LIKE '%Datafono%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_total,
            COALESCE(SUM(CASE
                WHEN (COALESCE(cash_amount,0)+COALESCE(card_amount,0)+COALESCE(transfer_amount,0)) > 0 THEN transfer_amount
                WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Datáfono%' AND payment_method NOT LIKE '%Datafono%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_total
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
    """)
    bucket_totals = dict(cursor.fetchone())
    dp_settings = get_dataphone_settings(cursor)
    card_total = float(bucket_totals.get("card_total") or 0.0)
    est_comm = round(card_total * (dp_settings["dataphone_commission_pct"] / 100.0), 2)
    est_ret = round(card_total * (dp_settings["dataphone_retention_pct"] / 100.0), 2)
    est_card_net = max(0.0, round(card_total - est_comm - est_ret, 2))

    cursor.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT 5")
    recent_expenses = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "kpis": {
            "total_sales": sales_kpi["total_sales"],
            "total_cogs": sales_kpi["total_cogs"],
            "gross_profit": sales_kpi["gross_profit"],
            "total_expenses": total_expenses,
            "net_profit": net_profit,
            "gross_margin": round(gross_margin, 1),
            "total_orders": sales_kpi["total_orders"],
            "total_tips": sales_kpi["total_tips"],
            "cash_sales_total": float(bucket_totals.get("cash_total") or 0.0),
            "card_sales_total": card_total,
            "transfer_sales_total": float(bucket_totals.get("transfer_total") or 0.0),
            "estimated_card_commission": est_comm,
            "estimated_card_retention": est_ret,
            "estimated_card_net": est_card_net,
            "inventory_cost": inv_kpi["inventory_cost"],
            "inventory_projected": inv_kpi["inventory_projected"],
            "out_of_stock": inv_kpi["out_of_stock"],
            "low_stock": inv_kpi["low_stock"],
            "total_products": inv_kpi["total_products"],
            "total_units": inv_kpi["total_units"],
            "total_refunded_amount": refund_kpi["total_refunded_amount"],
            "total_refunded_count": refund_kpi["total_refunded_count"]
        },
        "sales_by_category": sales_by_category,
        "sales_by_payment": sales_by_payment,
        "top_products": top_products,
        "recent_sales": recent_sales,
        "recent_expenses": recent_expenses
    }


# ----------------- ENDPOINTS: PRODUCTS / MENU -----------------
@app.get("/api/products")
def list_products(request: Request, category: Optional[str] = None, search: Optional[str] = None, alert_only: bool = False):
    user = get_optional_user(request)
    is_admin = bool(user and user.get("role") == "superadmin")

    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if category and category != "Todos":
        query += " AND category = ?"
        params.append(category)
    if search:
        query += " AND (LOWER(code) LIKE ? OR LOWER(name) LIKE ? OR LOWER(description) LIKE ?)"
        term = f"%{search.strip().lower()}%"
        params.extend([term, term, term])
    if alert_only:
        query += " AND ((track_stock = 1 AND stock_current <= stock_min) OR is_available = 0)"

    query += " ORDER BY category ASC, name ASC"

    cursor.execute(query, params)
    rows = cursor.fetchall()

    products = []
    for r in rows:
        p = dict(r)
        if is_admin:
            p["profit_unit"] = p["sale_price"] - p["cost_price"]
            p["margin_pct"] = round((p["profit_unit"] / p["sale_price"] * 100) if p["sale_price"] > 0 else 0, 1)
            p["total_stock_value"] = p["stock_current"] * p["cost_price"] if p["track_stock"] else 0.0
        else:
            p["cost_price"] = 0.0
            p["profit_unit"] = 0.0
            p["margin_pct"] = 0.0
            p["total_stock_value"] = 0.0

        if not p.get("is_available", 1):
            p["status"] = "AGOTADO"
        elif p.get("track_stock", 1) == 1:
            if p["stock_current"] <= 0:
                p["status"] = "AGOTADO"
            elif p["stock_current"] <= p["stock_min"]:
                p["status"] = "REORDENAR"
            else:
                p["status"] = "DISPONIBLE"
        else:
            p["status"] = "PREPARACION"

        products.append(p)

    conn.close()
    return products


@app.get("/api/products/{product_id}")
def get_product(product_id: int, request: Request):
    user = get_optional_user(request)
    is_admin = bool(user and user.get("role") == "superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    p = dict(row)
    if is_admin:
        p["profit_unit"] = p["sale_price"] - p["cost_price"]
        p["margin_pct"] = round((p["profit_unit"] / p["sale_price"] * 100) if p["sale_price"] > 0 else 0, 1)
    else:
        p["cost_price"] = 0.0
        p["profit_unit"] = 0.0
        p["margin_pct"] = 0.0
    return p


@app.post("/api/products")
def create_product(product: ProductCreate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if not product.code.strip() or not product.name.strip():
        raise HTTPException(status_code=400, detail="Código y nombre del producto son obligatorios.")
    if product.sale_price < 0 or product.cost_price < 0 or product.stock_current < 0 or product.stock_min < 0:
        raise HTTPException(status_code=400, detail="Precios y existencias no pueden ser negativos.")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO products (
                code, name, category, presentation, prep_station, track_stock,
                is_available, description, stock_initial, stock_current, stock_min,
                cost_price, sale_price, image_url
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            product.code.strip().upper(),
            product.name.strip(),
            product.category,
            product.presentation,
            product.prep_station or "Cocina",
            int(product.track_stock),
            int(product.is_available),
            (product.description or "").strip(),
            product.stock_current,
            product.stock_current,
            product.stock_min,
            product.cost_price,
            product.sale_price,
            product.image_url or ""
        ))
        new_id = cursor.lastrowid
        bump_sync_version(conn)
        conn.commit()
        conn.close()
        log_audit("PRODUCTO_CREADO", "Carta & Stock", f"Creó plato/producto '{product.name}' ({product.code.upper()})", user=cur_user, request=request)
        return {"success": True, "id": new_id, "message": "Plato / producto agregado a la carta"}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="El código de producto ya existe.")


@app.put("/api/products/{product_id}")
def update_product(product_id: int, product: ProductUpdate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if (
        (product.sale_price is not None and product.sale_price < 0)
        or (product.cost_price is not None and product.cost_price < 0)
        or (product.stock_current is not None and product.stock_current < 0)
        or (product.stock_min is not None and product.stock_min < 0)
    ):
        raise HTTPException(status_code=400, detail="Precios y existencias no pueden ser negativos.")
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    old_sale = float(existing["sale_price"] or 0.0)
    old_cost = float(existing["cost_price"] or 0.0)
    old_image = (existing["image_url"] or "").strip()

    updates = []
    params = []
    fields = {
        "name": product.name.strip() if product.name is not None else None,
        "category": product.category,
        "presentation": product.presentation,
        "prep_station": product.prep_station,
        "track_stock": product.track_stock,
        "is_available": product.is_available,
        "description": product.description,
        "stock_current": product.stock_current,
        "stock_min": product.stock_min,
        "cost_price": product.cost_price,
        "sale_price": product.sale_price,
        "image_url": product.image_url,
    }
    for k, v in fields.items():
        if v is not None:
            updates.append(f"{k} = ?")
            params.append(v)

    deleted_old_file = False
    if updates:
        params.append(product_id)
        cursor.execute(f"UPDATE products SET {', '.join(updates)} WHERE id = ?", params)
        bump_sync_version(conn)
        conn.commit()
        if product.image_url is not None and old_image and product.image_url.strip() != old_image:
            deleted_old_file = delete_uploaded_file_if_unused(old_image, cursor, exclude_product_id=None)

    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    updated_prod = cursor.fetchone()
    conn.close()

    target_name = f"{existing['code']} — {updated_prod['name'] if updated_prod else existing['name']}"
    new_sale = float(updated_prod["sale_price"] or 0.0) if updated_prod else old_sale
    new_cost = float(updated_prod["cost_price"] or 0.0) if updated_prod else old_cost
    price_changed = (abs(new_sale - old_sale) > 0.01) or (abs(new_cost - old_cost) > 0.01)

    if price_changed:
        parts = []
        if abs(new_sale - old_sale) > 0.01:
            parts.append(f"Venta ${old_sale:,.0f} → ${new_sale:,.0f}")
        if abs(new_cost - old_cost) > 0.01:
            parts.append(f"Costo ${old_cost:,.0f} → ${new_cost:,.0f}")
        log_audit(
            "CAMBIO_PRECIO",
            "Carta & Stock",
            f"Cambio de precio en '{target_name}': {', '.join(parts)}",
            user=cur_user,
            request=request,
            event_category="PRECIO",
            target_ref=target_name,
            amount=new_sale,
            metadata={
                "old_sale_price": old_sale,
                "new_sale_price": new_sale,
                "old_cost_price": old_cost,
                "new_cost_price": new_cost,
            },
        )
    elif updates:
        log_audit(
            "PRODUCTO_MODIFICADO",
            "Carta & Stock",
            f"Actualizó ficha de producto '{target_name}'",
            user=cur_user,
            request=request,
            target_ref=target_name,
        )

    if product.image_url is not None and old_image and product.image_url.strip() == "":
        log_audit(
            "IMAGEN_ELIMINADA",
            "Carta & Stock",
            f"Eliminó foto del producto '{target_name}' (archivo físico eliminado={deleted_old_file})",
            user=cur_user,
            request=request,
            event_category="ELIMINACION",
            target_ref=target_name,
        )

    return {"success": True, "message": "Producto actualizado"}


@app.delete("/api/products/{product_id}/image")
def delete_product_image(product_id: int, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, code, name, image_url FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    old_url = (prod["image_url"] or "").strip()
    cursor.execute("UPDATE products SET image_url = '' WHERE id = ?", (product_id,))
    bump_sync_version(conn)
    conn.commit()
    deleted_file = delete_uploaded_file_if_unused(old_url, cursor, exclude_product_id=None)
    conn.close()

    target_name = f"{prod['code']} — {prod['name']}"
    log_audit(
        "IMAGEN_ELIMINADA",
        "Carta & Stock",
        f"Eliminó imagen del producto '{target_name}' (archivo físico eliminado={deleted_file})",
        user=cur_user,
        request=request,
        event_category="ELIMINACION",
        target_ref=target_name,
        metadata={"previous_url": old_url, "deleted_file": deleted_file},
    )
    return {"success": True, "deleted_file": deleted_file, "message": "Imagen eliminada correctamente del producto"}


@app.post("/api/products/{product_id}/toggle-availability")
def toggle_product_availability(product_id: int, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, is_available FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    new_val = 0 if prod["is_available"] else 1
    cursor.execute("UPDATE products SET is_available = ? WHERE id = ?", (new_val, product_id))
    bump_sync_version(conn)
    conn.commit()
    conn.close()
    state_label = "Disponible" if new_val == 1 else "Agotado / Suspendido"
    log_audit("DISPONIBILIDAD_CARTA", "Carta & Stock", f"Marcó '{prod['name']}' como {state_label}", user=cur_user, request=request)
    return {"success": True, "is_available": new_val, "message": f"'{prod['name']}' marcado como {state_label}"}


@app.delete("/api/products/{product_id}")
def delete_product(product_id: int, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, code, name, image_url FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    try:
        cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
        bump_sync_version(conn)
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Este producto ya tiene historial en ventas, comandas o compras. Usa 'Pausar' para desactivarlo sin afectar reportes."
        )
    if prod["image_url"]:
        delete_uploaded_file_if_unused(prod["image_url"], cursor, exclude_product_id=None)
    conn.close()
    target_ref = f"{prod['code']} — {prod['name']}"
    log_audit("PRODUCTO_ELIMINADO", "Carta & Stock", f"Eliminó producto '{target_ref}'", user=cur_user, request=request, event_category="ELIMINACION", target_ref=target_ref)
    return {"success": True, "message": "Producto eliminado"}


@app.post("/api/products/{product_id}/adjust")
def adjust_stock(product_id: int, adj: StockAdjust, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if adj.quantity == 0:
        raise HTTPException(status_code=400, detail="La cantidad de ajuste debe ser distinta de 0.")
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT name, stock_current FROM products WHERE id = ?", (product_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    new_stock = row["stock_current"] + adj.quantity
    if new_stock < 0:
        conn.close()
        raise HTTPException(status_code=400, detail="El inventario no puede quedar en negativo")

    cursor.execute("UPDATE products SET stock_current = ? WHERE id = ?", (new_stock, product_id))
    bump_sync_version(conn)
    conn.commit()
    conn.close()

    log_audit("STOCK_AJUSTADO", "Carta & Stock", f"Ajuste en '{row['name']}': cambio={adj.quantity:+d}, nuevo stock={new_stock} (Motivo: {adj.reason})", user=cur_user, request=request)
    return {
        "success": True,
        "new_stock": new_stock,
        "message": f"Stock actualizado para '{row['name']}': {new_stock} uds."
    }


# ----------------- ENDPOINTS: RESTAURANT TABLES & WAITER ORDERS -----------------
def compute_order_financials(cursor, order_row):
    """Compute item quantities, paid vs pending amounts, and partial payment ledger for a table order."""
    order_id = order_row["id"]
    cursor.execute("""
        SELECT * FROM table_order_items
        WHERE table_order_id = ?
        ORDER BY round_no ASC, id ASC
    """, (order_id,))
    items = [dict(r) for r in cursor.fetchall()]

    active_items = []
    for it in items:
        paid_qty = max(0, int(it.get("paid_quantity") or 0))
        qty = int(it["quantity"])
        rem_qty = max(0, qty - paid_qty)
        it["paid_quantity"] = paid_qty
        it["remaining_quantity"] = rem_qty
        if it["prep_status"] != "CANCELADO":
            active_items.append(it)

    gross_subtotal = round(sum(float(it["subtotal_sale"]) for it in active_items), 2)
    total_order_cost = round(sum(float(it["unit_cost"]) * int(it["quantity"]) for it in active_items), 2)
    item_paid_subtotal = round(sum(float(it["unit_price"]) * int(it["paid_quantity"]) for it in active_items), 2)
    unallocated_paid = max(0.0, round(float(order_row["unallocated_paid_amount"] or 0.0), 2))
    paid_amount = round(item_paid_subtotal + unallocated_paid, 2)
    unpaid_items_subtotal = round(sum(float(it["unit_price"]) * int(it["remaining_quantity"]) for it in active_items), 2)
    remaining_subtotal = max(0.0, round(unpaid_items_subtotal - unallocated_paid, 2))
    paid_cost = min(total_order_cost, max(0.0, round(float(order_row["paid_cost"] or 0.0), 2)))
    remaining_cost = max(0.0, round(total_order_cost - paid_cost, 2))

    cursor.execute("""
        SELECT id, ticket_no, sale_date, payment_method, subtotal, discount_amount, tip_amount,
               tax_iva, tax_impoconsumo, total_sale, payer_label, split_type,
               card_voucher, card_brand, card_last4, seller_name, status
        FROM sales
        WHERE table_order_id = ? AND status = 'Completada'
        ORDER BY id ASC
    """, (order_id,))
    payments = [dict(r) for r in cursor.fetchall()]

    return {
        "items": items,
        "active_items": active_items,
        "gross_subtotal": gross_subtotal,
        "total_order_cost": total_order_cost,
        "item_paid_subtotal": item_paid_subtotal,
        "unallocated_paid_amount": unallocated_paid,
        "paid_amount": paid_amount,
        "remaining_subtotal": remaining_subtotal,
        "paid_cost": paid_cost,
        "remaining_cost": remaining_cost,
        "payments": payments,
    }


def build_table_order_detail(cursor, table_order_row):
    if not table_order_row:
        return None
    order = dict(table_order_row)
    fin = compute_order_financials(cursor, table_order_row)
    items = fin["items"]
    active_items = fin["active_items"]
    order["items"] = items
    order["items_count"] = sum(it["quantity"] for it in active_items)
    order["subtotal"] = fin["gross_subtotal"]
    order["gross_subtotal"] = fin["gross_subtotal"]
    order["paid_amount"] = fin["paid_amount"]
    order["unallocated_paid_amount"] = fin["unallocated_paid_amount"]
    order["remaining_subtotal"] = fin["remaining_subtotal"]
    order["suggested_tip_10"] = round(fin["remaining_subtotal"] * 0.10)
    order["payments"] = fin["payments"]
    order["payments_count"] = len(fin["payments"])
    order["elapsed_minutes"] = calc_elapsed_minutes(order.get("opened_at"))
    order["pending_count"] = sum(1 for it in active_items if it["prep_status"] == "PENDIENTE")
    order["preparing_count"] = sum(1 for it in active_items if it["prep_status"] == "EN_PREPARACION")
    order["ready_count"] = sum(1 for it in active_items if it["prep_status"] == "LISTO")
    order["delivered_count"] = sum(1 for it in active_items if it["prep_status"] == "ENTREGADO")
    return order


@app.get("/api/tables")
def list_tables(request: Request, zone: Optional[str] = None):
    get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()

    q = "SELECT * FROM restaurant_tables WHERE is_active = 1"
    params = []
    if zone and zone != "Todas":
        q += " AND zone = ?"
        params.append(zone)
    q += " ORDER BY sort_order ASC, id ASC"

    cursor.execute(q, params)
    tables = [dict(r) for r in cursor.fetchall()]

    for t in tables:
        cursor.execute("""
            SELECT * FROM table_orders
            WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')
            ORDER BY id DESC LIMIT 1
        """, (t["id"],))
        ord_row = cursor.fetchone()
        if ord_row:
            fin = compute_order_financials(cursor, ord_row)
            active_items = fin["active_items"]
            t["active_order"] = {
                "id": ord_row["id"],
                "order_no": ord_row["order_no"],
                "waiter_name": ord_row["waiter_name"],
                "customer_name": ord_row["customer_name"],
                "guests": ord_row["guests"],
                "status": ord_row["status"],
                "notes": ord_row["notes"],
                "opened_at": ord_row["opened_at"],
                "elapsed_minutes": calc_elapsed_minutes(ord_row["opened_at"]),
                "current_total": fin["remaining_subtotal"],
                "gross_total": fin["gross_subtotal"],
                "paid_amount": fin["paid_amount"],
                "payments_count": len(fin["payments"]),
                "items_count": sum(int(it["quantity"]) for it in active_items),
                "pending_count": sum(1 for it in active_items if it["prep_status"] == "PENDIENTE"),
                "preparing_count": sum(1 for it in active_items if it["prep_status"] == "EN_PREPARACION"),
                "ready_count": sum(1 for it in active_items if it["prep_status"] == "LISTO"),
                "delivered_count": sum(1 for it in active_items if it["prep_status"] == "ENTREGADO"),
            }
        else:
            t["active_order"] = None

    conn.close()
    return tables


@app.post("/api/tables")
def create_table(req: TableCreate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM restaurant_tables")
        next_sort = cursor.fetchone()[0]
        cursor.execute("""
            INSERT INTO restaurant_tables (code, name, zone, capacity, status, sort_order, is_active)
            VALUES (?, ?, ?, ?, 'LIBRE', ?, 1)
        """, (req.code.strip().upper(), req.name.strip(), req.zone.strip(), max(1, req.capacity), next_sort))
        table_id = cursor.lastrowid
        bump_sync_version(conn)
        conn.commit()
        conn.close()
        log_audit("MESA_CREADA", "Mesas", f"Creó mesa {req.name} ({req.code.upper()}) en {req.zone}", user=cur_user, request=request)
        return {"success": True, "id": table_id, "message": f"Mesa '{req.name}' creada correctamente."}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Ya existe una mesa con el código '{req.code.upper()}'.")


@app.put("/api/tables/{table_id}")
def update_table(table_id: int, req: TableUpdate, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor", "mesero"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
    table = cursor.fetchone()
    if not table:
        conn.close()
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    updates = []
    params = []
    if req.name is not None:
        if cur_user["role"] != "superadmin":
            conn.close()
            raise HTTPException(status_code=403, detail="Solo Super Admin puede renombrar mesas.")
        updates.append("name = ?")
        params.append(req.name.strip())
    if req.zone is not None:
        if cur_user["role"] != "superadmin":
            conn.close()
            raise HTTPException(status_code=403, detail="Solo Super Admin puede cambiar zona.")
        updates.append("zone = ?")
        params.append(req.zone.strip())
    if req.capacity is not None:
        updates.append("capacity = ?")
        params.append(max(1, req.capacity))
    if req.reservation_note is not None:
        updates.append("reservation_note = ?")
        params.append(req.reservation_note.strip())
    if req.status is not None:
        if req.status not in ["LIBRE", "RESERVADA", "OCUPADA", "CUENTA"]:
            conn.close()
            raise HTTPException(status_code=400, detail="Estado de mesa inválido.")
        # Prevent setting LIBRE if there is an active unpaid order
        if req.status in ["LIBRE", "RESERVADA"]:
            cursor.execute("SELECT id FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')", (table_id,))
            if cursor.fetchone():
                conn.close()
                raise HTTPException(status_code=400, detail="La mesa tiene una cuenta abierta. Cóbrala o cancélala antes de liberarla.")
        updates.append("status = ?")
        params.append(req.status)

    if updates:
        params.append(table_id)
        cursor.execute(f"UPDATE restaurant_tables SET {', '.join(updates)} WHERE id = ?", params)
        bump_sync_version(conn)
        conn.commit()
    conn.close()
    return {"success": True, "message": "Mesa actualizada"}


@app.delete("/api/tables/{table_id}")
def delete_table(table_id: int, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ?", (table_id,))
    table = cursor.fetchone()
    if not table:
        conn.close()
        raise HTTPException(status_code=404, detail="Mesa no encontrada")
    cursor.execute("SELECT id FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')", (table_id,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="No puedes eliminar una mesa con cuenta abierta.")

    cursor.execute("UPDATE restaurant_tables SET is_active = 0 WHERE id = ?", (table_id,))
    bump_sync_version(conn)
    conn.commit()
    conn.close()
    return {"success": True, "message": "Mesa desactivada"}


@app.get("/api/tables/{table_id}/order")
def get_table_order(table_id: int, request: Request):
    get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
    table = cursor.fetchone()
    if not table:
        conn.close()
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    cursor.execute("""
        SELECT * FROM table_orders
        WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')
        ORDER BY id DESC LIMIT 1
    """, (table_id,))
    ord_row = cursor.fetchone()
    order_detail = build_table_order_detail(cursor, ord_row)
    conn.close()
    return {"table": dict(table), "order": order_detail}


@app.post("/api/tables/{table_id}/open")
def open_table(table_id: int, req: TableOpenRequest, request: Request):
    cur_user = get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
    table = cursor.fetchone()
    if not table:
        conn.close()
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    cursor.execute("""
        SELECT * FROM table_orders
        WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')
        ORDER BY id DESC LIMIT 1
    """, (table_id,))
    existing = cursor.fetchone()
    if existing:
        order_detail = build_table_order_detail(cursor, existing)
        conn.close()
        return {"success": True, "table": dict(table), "order": order_detail}

    cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM table_orders")
    next_id = cursor.fetchone()[0]
    order_no = f"ORD-{1000 + next_id}"

    cursor.execute("""
        INSERT INTO table_orders (order_no, table_id, waiter_id, waiter_name, customer_name, guests, status, notes, opened_at)
        VALUES (?, ?, ?, ?, ?, ?, 'ABIERTA', ?, datetime('now', 'localtime'))
    """, (
        order_no,
        table_id,
        cur_user["id"],
        cur_user["full_name"],
        (req.customer_name or "").strip(),
        max(1, req.guests),
        (req.notes or "").strip()
    ))
    new_order_id = cursor.lastrowid
    cursor.execute("UPDATE restaurant_tables SET status = 'OCUPADA', reservation_note = '' WHERE id = ?", (table_id,))
    bump_sync_version(conn)
    conn.commit()

    cursor.execute("SELECT * FROM table_orders WHERE id = ?", (new_order_id,))
    order_detail = build_table_order_detail(cursor, cursor.fetchone())
    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ?", (table_id,))
    updated_table = dict(cursor.fetchone())
    conn.close()

    log_audit("MESA_ABIERTA", "Mesas", f"Abrió {updated_table['name']} ({order_no}) para {req.guests} personas", user=cur_user, request=request)
    return {"success": True, "table": updated_table, "order": order_detail}


@app.post("/api/tables/{table_id}/items")
def add_items_to_table(table_id: int, req: TableAddItemsRequest, request: Request):
    cur_user = get_current_user(request)
    if not req.items:
        raise HTTPException(status_code=400, detail="Debe incluir al menos un plato o bebida.")

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
        table = cursor.fetchone()
        if not table:
            raise HTTPException(status_code=404, detail="Mesa no encontrada")

        cursor.execute("""
            SELECT * FROM table_orders
            WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')
            ORDER BY id DESC LIMIT 1
        """, (table_id,))
        order = cursor.fetchone()

        if not order:
            cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM table_orders")
            next_id = cursor.fetchone()[0]
            order_no = f"ORD-{1000 + next_id}"
            cursor.execute("""
                INSERT INTO table_orders (order_no, table_id, waiter_id, waiter_name, customer_name, guests, status, notes, opened_at)
                VALUES (?, ?, ?, ?, ?, ?, 'ABIERTA', ?, datetime('now', 'localtime'))
            """, (
                order_no,
                table_id,
                cur_user["id"],
                cur_user["full_name"],
                (req.customer_name or "").strip(),
                max(1, req.guests or 2),
                (req.order_notes or "").strip()
            ))
            order_id = cursor.lastrowid
        else:
            order_id = order["id"]
            order_no = order["order_no"]
            # Update metadata if provided
            upd_fields = []
            upd_params = []
            if req.guests is not None:
                upd_fields.append("guests = ?")
                upd_params.append(max(1, req.guests))
            if req.customer_name is not None and req.customer_name.strip():
                upd_fields.append("customer_name = ?")
                upd_params.append(req.customer_name.strip())
            if order["status"] == "CUENTA_SOLICITADA":
                upd_fields.append("status = 'ABIERTA'")
            if upd_fields:
                upd_params.append(order_id)
                cursor.execute(f"UPDATE table_orders SET {', '.join(upd_fields)} WHERE id = ?", upd_params)

        cursor.execute("UPDATE restaurant_tables SET status = 'OCUPADA', reservation_note = '' WHERE id = ?", (table_id,))

        cursor.execute("SELECT COALESCE(MAX(round_no), 0) + 1 FROM table_order_items WHERE table_order_id = ?", (order_id,))
        round_no = cursor.fetchone()[0]

        added_summary = []
        for it in req.items:
            if it.quantity <= 0:
                raise HTTPException(status_code=400, detail="La cantidad de cada ítem debe ser mayor a 0.")
            cursor.execute("SELECT * FROM products WHERE id = ?", (it.product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto ID {it.product_id} no existe")
            if not prod["is_available"]:
                raise HTTPException(status_code=400, detail=f"'{prod['name']}' está marcado como agotado/suspendido en la carta.")
            if prod["track_stock"] == 1:
                if prod["stock_current"] < it.quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Stock insuficiente para '{prod['name']}'. Disponible: {prod['stock_current']}, solicitado: {it.quantity}"
                    )
                cursor.execute("UPDATE products SET stock_current = stock_current - ? WHERE id = ?", (it.quantity, prod["id"]))

            sub_sale = prod["sale_price"] * it.quantity
            cursor.execute("""
                INSERT INTO table_order_items (
                    table_order_id, product_id, product_name, prep_station, round_no,
                    quantity, unit_cost, unit_price, subtotal_sale, item_notes,
                    prep_status, added_by, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE', ?, datetime('now', 'localtime'))
            """, (
                order_id,
                prod["id"],
                prod["name"],
                prod["prep_station"] or "Cocina",
                round_no,
                it.quantity,
                prod["cost_price"],
                prod["sale_price"],
                sub_sale,
                (it.item_notes or "").strip(),
                cur_user["full_name"]
            ))
            added_summary.append(f"{it.quantity}x {prod['name']}")

        if not added_summary:
            raise HTTPException(status_code=400, detail="No hay cantidades válidas para agregar.")

        bump_sync_version(conn)
        conn.commit()

        cursor.execute("SELECT * FROM table_orders WHERE id = ?", (order_id,))
        order_detail = build_table_order_detail(cursor, cursor.fetchone())
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ?", (table_id,))
        updated_table = dict(cursor.fetchone())

        log_audit(
            "COMANDA_ENVIADA",
            "Mesas",
            f"Ronda #{round_no} en {updated_table['name']} ({order_no}): {', '.join(added_summary)}",
            user=cur_user,
            request=request
        )

        return {
            "success": True,
            "round_no": round_no,
            "table": updated_table,
            "order": order_detail,
            "message": f"Pedido Ronda #{round_no} enviado a Cocina/Barra para {updated_table['name']}"
        }
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.put("/api/table-items/{item_id}/status")
def update_table_item_status(item_id: int, req: TableItemStatusUpdate, request: Request):
    cur_user = get_current_user(request)
    new_status = req.prep_status.strip().upper()
    if new_status not in ["PENDIENTE", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO"]:
        raise HTTPException(status_code=400, detail="Estado de preparación inválido.")

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT toi.*, p.track_stock, t.name as table_name
            FROM table_order_items toi
            JOIN products p ON toi.product_id = p.id
            JOIN table_orders to2 ON toi.table_order_id = to2.id
            JOIN restaurant_tables t ON to2.table_id = t.id
            WHERE toi.id = ?
        """, (item_id,))
        item = cursor.fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Ítem de comanda no encontrado")

        if item["prep_status"] == "CANCELADO":
            raise HTTPException(status_code=400, detail="Este ítem ya fue cancelado anteriormente.")

        if new_status == "CANCELADO":
            if req.reason is not None and not req.reason.strip():
                raise HTTPException(status_code=400, detail="Debes indicar el motivo de anulación del producto.")
            # Waiter can cancel only while PENDIENTE; admin/cajero anytime before checkout
            if cur_user["role"] == "mesero" and item["prep_status"] != "PENDIENTE":
                raise HTTPException(status_code=403, detail="El plato ya está en preparación. Solicita a Caja o Admin para anularlo.")
            if int(item["paid_quantity"] or 0) > 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Este ítem ya tiene {item['paid_quantity']} unidad(es) cobrada(s). Anule primero el ticket de pago en Ventas & Facturas."
                )
            cursor.execute("SELECT * FROM table_orders WHERE id = ?", (item["table_order_id"],))
            ord_row = cursor.fetchone()
            if ord_row and float(ord_row["unallocated_paid_amount"] or 0.0) > 0.01:
                fin = compute_order_financials(cursor, ord_row)
                if fin["remaining_subtotal"] + 0.01 < float(item["subtotal_sale"]):
                    raise HTTPException(
                        status_code=400,
                        detail="No puede cancelar este plato porque existen abonos parciales que superan el saldo restante sin este ítem. Anule primero los abonos en Ventas."
                    )
            if item["track_stock"] == 1:
                cursor.execute("UPDATE products SET stock_current = stock_current + ? WHERE id = ?", (item["quantity"], item["product_id"]))
            item_reason = (req.reason or "").strip() or "Eliminado/anulado de comanda abierta"
            ord_no = ord_row["order_no"] if ord_row else ""
            target_ref = f"{item['table_name']} ({ord_no})" if ord_no else item["table_name"]
            affected_str = f"{item['quantity']}x {item['product_name']}"
            item_amount = round(float(item["subtotal_sale"] or 0.0), 2)
            log_audit(
                "ITEM_CANCELADO",
                "Cocina & Barra",
                f"Eliminó/anuló {affected_str} de {target_ref} por ${item_amount:,.0f} COP. Motivo: {item_reason}",
                user=cur_user,
                request=request,
                event_category="ELIMINACION",
                target_ref=target_ref,
                amount=item_amount,
                reason=item_reason,
                metadata={
                    "table_name": item["table_name"],
                    "order_no": ord_no,
                    "affected_items": affected_str,
                    "quantity": item["quantity"],
                    "unit_price": float(item["unit_price"] or 0.0),
                },
            )

        ready_clause = ", ready_at = datetime('now', 'localtime')" if new_status == "LISTO" else ""
        cursor.execute(f"UPDATE table_order_items SET prep_status = ?{ready_clause} WHERE id = ?", (new_status, item_id))
        bump_sync_version(conn)
        conn.commit()
        return {"success": True, "item_id": item_id, "prep_status": new_status}
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.post("/api/tables/{table_id}/request-bill")
def request_table_bill(table_id: int, request: Request):
    cur_user = get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
    table = cursor.fetchone()
    if not table:
        conn.close()
        raise HTTPException(status_code=404, detail="Mesa no encontrada")

    cursor.execute("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1", (table_id,))
    order = cursor.fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=400, detail="Esta mesa no tiene una cuenta abierta.")

    cursor.execute("UPDATE restaurant_tables SET status = 'CUENTA' WHERE id = ?", (table_id,))
    cursor.execute("UPDATE table_orders SET status = 'CUENTA_SOLICITADA' WHERE id = ?", (order["id"],))
    bump_sync_version(conn)
    conn.commit()
    conn.close()

    log_audit("CUENTA_SOLICITADA", "Mesas", f"Mesero solicitó la cuenta para {table['name']} ({order['order_no']})", user=cur_user, request=request)
    return {"success": True, "message": f"Cuenta solicitada para {table['name']}. Caja fue notificada."}


@app.post("/api/tables/{table_id}/transfer")
def transfer_table(table_id: int, req: TableTransferRequest, request: Request):
    cur_user = get_current_user(request)
    if table_id == req.target_table_id:
        raise HTTPException(status_code=400, detail="Selecciona una mesa destino diferente.")

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
        src_table = cursor.fetchone()
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (req.target_table_id,))
        dst_table = cursor.fetchone()
        if not src_table or not dst_table:
            raise HTTPException(status_code=404, detail="Mesa origen o destino no encontrada")

        cursor.execute("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1", (table_id,))
        src_order = cursor.fetchone()
        if not src_order:
            raise HTTPException(status_code=400, detail="La mesa origen no tiene cuenta abierta.")

        cursor.execute("SELECT id FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA')", (req.target_table_id,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail=f"La mesa destino ({dst_table['name']}) ya está ocupada.")

        new_table_status = "CUENTA" if src_order["status"] == "CUENTA_SOLICITADA" else "OCUPADA"
        cursor.execute("UPDATE table_orders SET table_id = ? WHERE id = ?", (req.target_table_id, src_order["id"]))
        cursor.execute("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?", (table_id,))
        cursor.execute("UPDATE restaurant_tables SET status = ?, reservation_note = '' WHERE id = ?", (new_table_status, req.target_table_id))
        bump_sync_version(conn)
        conn.commit()

        log_audit("MESA_TRASLADADA", "Mesas", f"Trasladó cuenta {src_order['order_no']} de {src_table['name']} a {dst_table['name']}", user=cur_user, request=request)
        return {"success": True, "message": f"Cuenta trasladada de {src_table['name']} a {dst_table['name']}"}
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.post("/api/tables/{table_id}/cancel-order")
def cancel_table_order(table_id: int, req: TableCancelRequest, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    clean_reason = (req.reason or "").strip()
    if not clean_reason:
        raise HTTPException(status_code=400, detail="El motivo de anulación de la cuenta es obligatorio.")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
        table = cursor.fetchone()
        if not table:
            raise HTTPException(status_code=404, detail="Mesa no encontrada")

        cursor.execute("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1", (table_id,))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=400, detail="No hay orden abierta en esta mesa.")

        cursor.execute("SELECT COUNT(*) as cnt FROM sales WHERE table_order_id = ? AND status = 'Completada'", (order["id"],))
        if (cursor.fetchone()["cnt"] or 0) > 0:
            raise HTTPException(
                status_code=400,
                detail="Esta mesa ya tiene pagos individuales completados. Anule primero esos tickets desde Ventas & Facturas antes de anular la orden completa."
            )

        cursor.execute("""
            SELECT toi.*, p.track_stock
            FROM table_order_items toi
            JOIN products p ON toi.product_id = p.id
            WHERE toi.table_order_id = ? AND toi.prep_status != 'CANCELADO'
        """, (order["id"],))
        items = cursor.fetchall()
        void_amount = round(sum(float(it["subtotal_sale"] or 0.0) for it in items), 2)
        affected_items = ", ".join(f"{it['quantity']}x {it['product_name']}" for it in items)
        for it in items:
            if it["track_stock"] == 1:
                cursor.execute("UPDATE products SET stock_current = stock_current + ? WHERE id = ?", (it["quantity"], it["product_id"]))

        cursor.execute("UPDATE table_order_items SET prep_status = 'CANCELADO' WHERE table_order_id = ? AND prep_status != 'CANCELADO'", (order["id"],))
        cursor.execute("UPDATE table_orders SET status = 'CANCELADA', closed_at = datetime('now', 'localtime'), notes = ? WHERE id = ?", (clean_reason, order["id"]))
        cursor.execute("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?", (table_id,))
        bump_sync_version(conn)
        conn.commit()

        target_ref = f"{table['name']} ({order['order_no']})"
        log_audit(
            "MESA_CANCELADA",
            "Mesas",
            f"Anuló cuenta abierta {target_ref} por ${void_amount:,.0f} COP ({affected_items or 'Sin ítems'}). Motivo: {clean_reason}",
            user=cur_user,
            request=request,
            event_category="ANULACION",
            target_ref=target_ref,
            amount=void_amount,
            reason=clean_reason,
            metadata={
                "table_name": table["name"],
                "order_no": order["order_no"],
                "affected_items": affected_items,
                "items_count": len(items),
            },
        )
        return {"success": True, "message": f"Cuenta de {table['name']} anulada y mesa liberada."}
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _aggregate_table_sale_items(items_with_qty):
    """Aggregate (item_row, qty_to_bill) pairs by product_id for sale_items persistence."""
    agg = {}
    for it, qty in items_with_qty:
        if qty <= 0:
            continue
        pid = it["product_id"]
        sub_s = round(float(it["unit_price"]) * qty, 2)
        sub_c = round(float(it["unit_cost"]) * qty, 2)
        if pid not in agg:
            agg[pid] = {
                "product_id": pid,
                "product_name": it["product_name"],
                "quantity": qty,
                "unit_cost": float(it["unit_cost"]),
                "unit_price": float(it["unit_price"]),
                "subtotal_sale": sub_s,
                "subtotal_cost": sub_c,
                "subtotal_profit": round(sub_s - sub_c, 2),
            }
        else:
            agg[pid]["quantity"] += qty
            agg[pid]["subtotal_sale"] = round(agg[pid]["subtotal_sale"] + sub_s, 2)
            agg[pid]["subtotal_cost"] = round(agg[pid]["subtotal_cost"] + sub_c, 2)
            agg[pid]["subtotal_profit"] = round(agg[pid]["subtotal_profit"] + (sub_s - sub_c), 2)
    return list(agg.values())


@app.post("/api/tables/{table_id}/release-paid")
def release_paid_table(table_id: int, request: Request):
    """Release a table once all active consumption has been paid across partial tickets."""
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
        table = cursor.fetchone()
        if not table:
            raise HTTPException(status_code=404, detail="Mesa no encontrada")

        cursor.execute("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1", (table_id,))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=400, detail="No hay orden abierta en esta mesa.")

        fin = compute_order_financials(cursor, order)
        if fin["remaining_subtotal"] > 0.01 or fin["paid_amount"] <= 0:
            raise HTTPException(status_code=400, detail="La mesa aún tiene saldo pendiente por cobrar.")

        cursor.execute("""
            UPDATE table_order_items
            SET prep_status = 'ENTREGADO', paid_quantity = quantity
            WHERE table_order_id = ? AND prep_status != 'CANCELADO' AND prep_status IN ('PENDIENTE', 'EN_PREPARACION', 'LISTO')
        """, (order["id"],))
        cursor.execute("""
            UPDATE table_order_items
            SET paid_quantity = quantity
            WHERE table_order_id = ? AND prep_status != 'CANCELADO'
        """, (order["id"],))
        last_sale_id = fin["payments"][-1]["id"] if fin["payments"] else order["sale_id"]
        cursor.execute("""
            UPDATE table_orders
            SET status = 'COBRADA', sale_id = ?, closed_at = datetime('now', 'localtime')
            WHERE id = ?
        """, (last_sale_id, order["id"]))
        cursor.execute("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?", (table_id,))
        bump_sync_version(conn)
        conn.commit()
        log_audit("MESA_LIBERADA", "Mesas", f"Liberó {table['name']} ({order['order_no']}) tras saldar todos los pagos parciales", user=cur_user, request=request)
        return {"success": True, "message": f"{table['name']} saldada y liberada."}
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.post("/api/tables/{table_id}/checkout")
def checkout_table(table_id: int, req: TableCheckoutRequest, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM restaurant_tables WHERE id = ? AND is_active = 1", (table_id,))
        table = cursor.fetchone()
        if not table:
            raise HTTPException(status_code=404, detail="Mesa no encontrada")

        cursor.execute("SELECT * FROM table_orders WHERE table_id = ? AND status IN ('ABIERTA', 'CUENTA_SOLICITADA') ORDER BY id DESC LIMIT 1", (table_id,))
        order = cursor.fetchone()
        if not order:
            raise HTTPException(status_code=400, detail="Esta mesa no tiene ninguna orden activa para cobrar.")

        fin = compute_order_financials(cursor, order)
        active_items = fin["active_items"]
        if not active_items:
            raise HTTPException(status_code=400, detail="La mesa no tiene ítems activos para cobrar (solo ítems cancelados o cuenta vacía).")

        remaining_subtotal = fin["remaining_subtotal"]
        remaining_cost = fin["remaining_cost"]
        unallocated_paid = fin["unallocated_paid_amount"]
        if remaining_subtotal <= 0.01:
            raise HTTPException(status_code=400, detail="El consumo de esta mesa ya está saldado ($0 pendiente). Pulsa Liberar Mesa.")

        split_mode = (req.split_mode or "full").strip().lower()
        if split_mode not in ("full", "items", "equal", "amount"):
            raise HTTPException(status_code=400, detail="Modo de división inválido. Usa: full, items, equal o amount.")

        payer_label = (req.payer_label or "").strip()[:64]
        subtotal_sale = 0.0
        total_cost = 0.0
        sale_items_data = []
        settled_items_payload = []
        updates_item_paid = []
        add_unallocated_paid = 0.0
        closes_table = False
        split_type_final = split_mode

        if split_mode == "items":
            if unallocated_paid > 0.01:
                raise HTTPException(
                    status_code=400,
                    detail="Esta mesa ya tiene abonos por monto o partes iguales. Finaliza los cobros por Monto o Cuenta Restante."
                )
            if not req.split_items:
                raise HTTPException(status_code=400, detail="Selecciona al menos un plato o bebida para el cobro individual.")

            by_item_id = {it["id"]: it for it in active_items}
            merged_qty = {}
            for sel in req.split_items:
                if sel.quantity <= 0:
                    continue
                if sel.table_order_item_id not in by_item_id:
                    raise HTTPException(status_code=400, detail=f"Ítem #{sel.table_order_item_id} no pertenece a esta orden activa.")
                merged_qty[sel.table_order_item_id] = merged_qty.get(sel.table_order_item_id, 0) + int(sel.quantity)

            if not merged_qty:
                raise HTTPException(status_code=400, detail="Las cantidades seleccionadas deben ser mayores a 0.")

            picked_pairs = []
            for item_id, req_qty in merged_qty.items():
                it = by_item_id[item_id]
                avail_qty = int(it["remaining_quantity"])
                if req_qty > avail_qty:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Cantidad solicitada ({req_qty}) supera pendiente ({avail_qty}) para '{it['product_name']}'."
                    )
                sub_s = round(float(it["unit_price"]) * req_qty, 2)
                sub_c = round(float(it["unit_cost"]) * req_qty, 2)
                subtotal_sale = round(subtotal_sale + sub_s, 2)
                total_cost = round(total_cost + sub_c, 2)
                updates_item_paid.append((item_id, req_qty))
                settled_items_payload.append({
                    "table_order_item_id": item_id,
                    "product_id": it["product_id"],
                    "product_name": it["product_name"],
                    "quantity": req_qty,
                    "subtotal": sub_s,
                })
                picked_pairs.append((it, req_qty))

            sale_items_data = _aggregate_table_sale_items(picked_pairs)
            closes_table = (round(remaining_subtotal - subtotal_sale, 2) <= 0.01)
            if closes_table:
                total_cost = remaining_cost

        elif split_mode in ("equal", "amount"):
            raw_amt = round(float(req.custom_subtotal or 0.0), 2)
            if raw_amt <= 0:
                raise HTTPException(status_code=400, detail="El monto de consumo para esta persona debe ser mayor a $0.")
            if raw_amt > remaining_subtotal + 1.0:
                raise HTTPException(
                    status_code=400,
                    detail=f"El monto (${raw_amt:,.0f}) supera el saldo pendiente de la mesa (${remaining_subtotal:,.0f})."
                )
            subtotal_sale = remaining_subtotal if abs(raw_amt - remaining_subtotal) <= 1.0 else raw_amt
            closes_table = (round(remaining_subtotal - subtotal_sale, 2) <= 0.01)
            if closes_table:
                total_cost = remaining_cost
                unpaid_pairs = [(it, int(it["remaining_quantity"])) for it in active_items if int(it["remaining_quantity"]) > 0]
                sale_items_data = _aggregate_table_sale_items(unpaid_pairs)
                split_type_final = "abono_final" if unallocated_paid > 0.01 else split_mode
            else:
                ratio = subtotal_sale / remaining_subtotal
                total_cost = round(remaining_cost * ratio, 2)
                add_unallocated_paid = subtotal_sale
                sale_items_data = []

        else:  # split_mode == "full"
            subtotal_sale = remaining_subtotal
            closes_table = True
            total_cost = remaining_cost
            unpaid_pairs = [(it, int(it["remaining_quantity"])) for it in active_items if int(it["remaining_quantity"]) > 0]
            sale_items_data = _aggregate_table_sale_items(unpaid_pairs)
            split_type_final = "abono_final" if unallocated_paid > 0.01 else "full"

        if (req.discount_amount or 0.0) < 0 or (req.tip_amount or 0.0) < 0 or req.iva_pct < 0 or req.impoconsumo_pct < 0:
            raise HTTPException(status_code=400, detail="Propinas, descuentos e impuestos no pueden ser negativos.")
        discount_amt = min(subtotal_sale, float(req.discount_amount or 0.0))
        net_subtotal = max(0.0, subtotal_sale - discount_amt)
        total_profit = round(net_subtotal - total_cost, 2)

        tax_iva = round(net_subtotal * (req.iva_pct / 100.0), 2) if req.apply_iva else 0.0
        tax_impoconsumo = round(net_subtotal * (req.impoconsumo_pct / 100.0), 2) if req.apply_impoconsumo else 0.0
        tip_amt = float(req.tip_amount or 0.0)
        total_final_sale = net_subtotal + tax_iva + tax_impoconsumo + tip_amt

        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")
        next_sale_id = cursor.fetchone()[0]
        ticket_no = f"PP-{1000 + next_sale_id}"

        cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
        active_cr = cursor.fetchone()
        active_cr_id = active_cr["id"] if active_cr else None

        pay_alloc = resolve_payment_allocation(
            cursor=cursor,
            payment_method=req.payment_method,
            total_final_sale=total_final_sale,
            payment_splits=req.payment_splits,
            card_voucher=req.card_voucher,
            card_brand=req.card_brand,
            card_last4=req.card_last4,
            dataphone_tx_ref=req.dataphone_tx_ref,
        )

        seller_name = cur_user["full_name"]
        waiter_name = order["waiter_name"]
        notes_parts = []
        if order["customer_name"]:
            notes_parts.append(order["customer_name"])
        if payer_label:
            notes_parts.append(f"Pago: {payer_label}")
        if split_type_final == "abono_final":
            notes_parts.append(f"Cierre saldo mesa (Total ${fin['gross_subtotal']:,.0f} • Abonos previos ${fin['paid_amount']:,.0f})")
        elif split_mode in ("equal", "amount") and not closes_table:
            notes_parts.append(f"Pago parcial mesa (Total mesa ${fin['gross_subtotal']:,.0f})")
        if (req.notes or "").strip():
            notes_parts.append((req.notes or "").strip())
        notes_final = " | ".join(notes_parts)

        cursor.execute("""
            INSERT INTO sales (
                ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit,
                notes, status, customer_email, customer_phone, subtotal, tax_iva, tax_iva_pct,
                tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id,
                table_id, table_name, waiter_id, waiter_name, order_type, tip_amount, tip_status, discount_amount,
                cash_amount, card_amount, transfer_amount, payment_breakdown,
                card_voucher, card_brand, card_last4, dataphone_tx_ref,
                table_order_id, payer_label, split_type, settled_items_json
            )
            VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Mesa', ?, 'PENDIENTE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticket_no,
            pay_alloc["payment_method"],
            total_final_sale,
            total_cost,
            total_profit,
            notes_final,
            req.customer_email or "",
            req.customer_phone or "",
            subtotal_sale,
            tax_iva,
            req.iva_pct if req.apply_iva else 0.0,
            tax_impoconsumo,
            req.impoconsumo_pct if req.apply_impoconsumo else 0.0,
            seller_name,
            active_cr_id,
            table["id"],
            table["name"],
            order["waiter_id"],
            waiter_name,
            tip_amt,
            discount_amt,
            pay_alloc["cash_amount"],
            pay_alloc["card_amount"],
            pay_alloc["transfer_amount"],
            pay_alloc["payment_breakdown"],
            pay_alloc["card_voucher"],
            pay_alloc["card_brand"],
            pay_alloc["card_last4"],
            pay_alloc["dataphone_tx_ref"],
            order["id"],
            payer_label,
            split_type_final,
            json.dumps(settled_items_payload) if settled_items_payload else "",
        ))
        sale_id = cursor.lastrowid

        if pay_alloc["dataphone_tx_ref"]:
            cursor.execute("""
                UPDATE dataphone_transactions
                SET sale_id = ?, updated_at = datetime('now', 'localtime')
                WHERE tx_ref = ?
            """, (sale_id, pay_alloc["dataphone_tx_ref"]))

        for sit in sale_items_data:
            cursor.execute("""
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sale_id, sit["product_id"], sit["product_name"], sit["quantity"],
                sit["unit_cost"], sit["unit_price"], sit["subtotal_sale"],
                sit["subtotal_cost"], sit["subtotal_profit"]
            ))

        for item_id, add_qty in updates_item_paid:
            cursor.execute("""
                UPDATE table_order_items
                SET paid_quantity = paid_quantity + ?
                WHERE id = ?
            """, (add_qty, item_id))

        new_paid_amount = round(fin["paid_amount"] + subtotal_sale, 2)
        new_unallocated_paid = round(unallocated_paid + add_unallocated_paid, 2)
        new_paid_cost = round(fin["paid_cost"] + total_cost, 2)
        remaining_after = 0.0 if closes_table else max(0.0, round(remaining_subtotal - subtotal_sale, 2))

        if closes_table:
            cursor.execute("""
                UPDATE table_order_items
                SET paid_quantity = quantity,
                    prep_status = CASE
                        WHEN prep_status IN ('PENDIENTE', 'EN_PREPARACION', 'LISTO') THEN 'ENTREGADO'
                        ELSE prep_status
                    END
                WHERE table_order_id = ? AND prep_status != 'CANCELADO'
            """, (order["id"],))
            cursor.execute("""
                UPDATE table_orders
                SET status = 'COBRADA', sale_id = ?, closed_at = datetime('now', 'localtime'),
                    paid_amount = ?, unallocated_paid_amount = ?, paid_cost = ?
                WHERE id = ?
            """, (sale_id, new_paid_amount, new_unallocated_paid, new_paid_cost, order["id"]))
            cursor.execute("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?", (table_id,))
        else:
            cursor.execute("""
                UPDATE table_orders
                SET paid_amount = ?, unallocated_paid_amount = ?, paid_cost = ?
                WHERE id = ?
            """, (new_paid_amount, new_unallocated_paid, new_paid_cost, order["id"]))

        bump_sync_version(conn)
        conn.commit()

        updated_order = None
        if not closes_table:
            cursor.execute("SELECT * FROM table_orders WHERE id = ?", (order["id"],))
            updated_order = build_table_order_detail(cursor, cursor.fetchone())

        voucher_note = f" • Voucher #{pay_alloc['card_voucher']}" if pay_alloc["card_voucher"] else ""
        split_audit = f" [{payer_label or split_mode}]" if not closes_table or fin["payments"] else ""
        log_audit(
            "VENTA_REGISTRADA",
            "Ventas",
            f"Cobró {table['name']}{split_audit} (#{ticket_no}) por ${total_final_sale:,.0f} COP ({pay_alloc['payment_method']}{voucher_note}) • Mesero: {waiter_name} • Cajero: {seller_name}",
            user=cur_user,
            request=request,
            target_ref=f"{table['name']} (#{ticket_no})",
            amount=total_final_sale,
        )
        if discount_amt > 0:
            disc_reason = (req.notes or "").strip() or "Descuento manual aplicado en cobro de mesa"
            log_audit(
                "DESCUENTO_MANUAL",
                "Ventas",
                f"Aplicó descuento manual de ${discount_amt:,.0f} COP en {table['name']} (#{ticket_no}) • Subtotal: ${subtotal_sale:,.0f} → Neto: ${net_subtotal:,.0f}",
                user=cur_user,
                request=request,
                event_category="DESCUENTO",
                target_ref=f"{table['name']} (#{ticket_no})",
                amount=discount_amt,
                reason=disc_reason,
                metadata={
                    "ticket_no": ticket_no,
                    "table_name": table["name"],
                    "subtotal": subtotal_sale,
                    "discount_amount": discount_amt,
                    "net_subtotal": net_subtotal,
                },
            )

        msg = (
            f"¡{table['name']} cobrada y liberada! Ticket #{ticket_no}"
            if closes_table
            else f"Pago individual #{ticket_no} registrado. Saldo pendiente en {table['name']}: ${remaining_after:,.0f}"
        )

        return {
            "success": True,
            "sale_id": sale_id,
            "ticket_no": ticket_no,
            "table_id": table["id"],
            "table_name": table["name"],
            "table_order_id": order["id"],
            "table_closed": closes_table,
            "payer_label": payer_label,
            "split_type": split_type_final,
            "table_gross_subtotal": fin["gross_subtotal"],
            "table_paid_before": fin["paid_amount"],
            "table_remaining_after": remaining_after,
            "updated_order": updated_order,
            "waiter_name": waiter_name,
            "order_type": "Mesa",
            "subtotal": subtotal_sale,
            "discount_amount": discount_amt,
            "tip_amount": tip_amt,
            "tax_iva": tax_iva,
            "tax_iva_pct": req.iva_pct if req.apply_iva else 0.0,
            "tax_impoconsumo": tax_impoconsumo,
            "tax_impoconsumo_pct": req.impoconsumo_pct if req.apply_impoconsumo else 0.0,
            "total_sale": total_final_sale,
            "total_profit": total_profit,
            "seller_name": seller_name,
            "items_count": len(sale_items_data),
            "items": sale_items_data,
            "notes": notes_final,
            "sale_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "payment_method": pay_alloc["payment_method"],
            "cash_amount": pay_alloc["cash_amount"],
            "card_amount": pay_alloc["card_amount"],
            "transfer_amount": pay_alloc["transfer_amount"],
            "payment_breakdown": pay_alloc["breakdown_list"],
            "card_voucher": pay_alloc["card_voucher"],
            "card_brand": pay_alloc["card_brand"],
            "card_last4": pay_alloc["card_last4"],
            "dataphone_tx_ref": pay_alloc["dataphone_tx_ref"],
            "customer_email": req.customer_email or "",
            "customer_phone": req.customer_phone or "",
            "message": msg,
        }
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


# ----------------- ENDPOINTS: KITCHEN & BAR DISPLAY (KDS) -----------------
@app.get("/api/kitchen/orders")
def get_kitchen_orders(request: Request, station: str = "Todos", include_ready: bool = True):
    get_current_user(request)
    conn = get_db()
    cursor = conn.cursor()

    statuses = "('PENDIENTE', 'EN_PREPARACION', 'LISTO')" if include_ready else "('PENDIENTE', 'EN_PREPARACION')"
    q = f"""
        SELECT
            toi.*,
            to2.order_no, to2.table_id, to2.waiter_name, to2.customer_name, to2.guests,
            t.name as table_name, t.code as table_code, t.zone as table_zone
        FROM table_order_items toi
        JOIN table_orders to2 ON toi.table_order_id = to2.id
        JOIN restaurant_tables t ON to2.table_id = t.id
        WHERE to2.status IN ('ABIERTA', 'CUENTA_SOLICITADA')
          AND toi.prep_status IN {statuses}
    """
    params = []
    if station and station != "Todos":
        q += " AND toi.prep_station = ?"
        params.append(station)
    q += " ORDER BY toi.created_at ASC, toi.id ASC"

    cursor.execute(q, params)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    # Group by (table_order_id, round_no) so each round becomes a clear kitchen/bar ticket
    tickets_map = {}
    for r in rows:
        key = f"{r['table_order_id']}_R{r['round_no']}"
        if key not in tickets_map:
            tickets_map[key] = {
                "ticket_key": key,
                "table_order_id": r["table_order_id"],
                "order_no": r["order_no"],
                "round_no": r["round_no"],
                "table_id": r["table_id"],
                "table_name": r["table_name"],
                "table_code": r["table_code"],
                "table_zone": r["table_zone"],
                "waiter_name": r["waiter_name"],
                "customer_name": r["customer_name"],
                "guests": r["guests"],
                "created_at": r["created_at"],
                "elapsed_minutes": calc_elapsed_minutes(r["created_at"]),
                "items": []
            }
        tickets_map[key]["items"].append({
            "id": r["id"],
            "product_id": r["product_id"],
            "product_name": r["product_name"],
            "prep_station": r["prep_station"],
            "quantity": r["quantity"],
            "item_notes": r["item_notes"],
            "prep_status": r["prep_status"],
            "added_by": r["added_by"],
            "created_at": r["created_at"]
        })

    return list(tickets_map.values())


# ----------------- ENDPOINTS: DIRECT POS SALES (MOSTRADOR / PARA LLEVAR) -----------------
@app.post("/api/sales")
def create_sale(sale: SaleCreate, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    if not sale.items:
        raise HTTPException(status_code=400, detail="El carrito no tiene productos")

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")
        next_id = cursor.fetchone()[0]
        ticket_no = f"PP-{1000 + next_id}"

        subtotal_sale = 0.0
        total_cost = 0.0
        sale_items_data = []

        for item in sale.items:
            if item.quantity <= 0:
                raise HTTPException(status_code=400, detail="La cantidad de cada producto debe ser mayor a 0.")
            cursor.execute("SELECT * FROM products WHERE id = ?", (item.product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto con ID {item.product_id} no existe")
            if not prod["is_available"]:
                raise HTTPException(status_code=400, detail=f"'{prod['name']}' está marcado como no disponible hoy.")

            if prod["track_stock"] == 1:
                if prod["stock_current"] < item.quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Stock insuficiente para '{prod['name']}'. Disponible: {prod['stock_current']}, solicitado: {item.quantity}"
                    )
                cursor.execute("UPDATE products SET stock_current = stock_current - ? WHERE id = ?", (item.quantity, prod["id"]))

            sub_sale = prod["sale_price"] * item.quantity
            sub_cost = prod["cost_price"] * item.quantity
            sub_profit = sub_sale - sub_cost

            subtotal_sale += sub_sale
            total_cost += sub_cost

            sale_items_data.append({
                "product_id": prod["id"],
                "product_name": prod["name"],
                "quantity": item.quantity,
                "unit_cost": prod["cost_price"],
                "unit_price": prod["sale_price"],
                "subtotal_sale": sub_sale,
                "subtotal_cost": sub_cost,
                "subtotal_profit": sub_profit
            })

        if (sale.discount_amount or 0.0) < 0 or (sale.tip_amount or 0.0) < 0 or sale.iva_pct < 0 or sale.impoconsumo_pct < 0:
            raise HTTPException(status_code=400, detail="Propinas, descuentos e impuestos no pueden ser negativos.")
        discount_amt = min(subtotal_sale, float(sale.discount_amount or 0.0))
        net_subtotal = max(0.0, subtotal_sale - discount_amt)
        total_profit = net_subtotal - total_cost

        tax_iva = round(net_subtotal * (sale.iva_pct / 100.0), 2) if sale.apply_iva else 0.0
        tax_impoconsumo = round(net_subtotal * (sale.impoconsumo_pct / 100.0), 2) if sale.apply_impoconsumo else 0.0
        tip_amt = float(sale.tip_amount or 0.0)
        total_final_sale = net_subtotal + tax_iva + tax_impoconsumo + tip_amt

        seller = cur_user["full_name"] if cur_user else (sale.seller_name or "Cajero")
        order_type = (sale.order_type or "Mostrador").strip()

        cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
        active_cr = cursor.fetchone()
        active_cr_id = active_cr["id"] if active_cr else None

        pay_alloc = resolve_payment_allocation(
            cursor=cursor,
            payment_method=sale.payment_method,
            total_final_sale=total_final_sale,
            payment_splits=sale.payment_splits,
            card_voucher=sale.card_voucher,
            card_brand=sale.card_brand,
            card_last4=sale.card_last4,
            dataphone_tx_ref=sale.dataphone_tx_ref,
        )

        cursor.execute("""
            INSERT INTO sales (
                ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit,
                notes, status, customer_email, customer_phone, subtotal, tax_iva, tax_iva_pct,
                tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id,
                table_name, waiter_name, order_type, tip_amount, discount_amount,
                cash_amount, card_amount, transfer_amount, payment_breakdown,
                card_voucher, card_brand, card_last4, dataphone_tx_ref
            )
            VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticket_no,
            pay_alloc["payment_method"],
            total_final_sale,
            total_cost,
            total_profit,
            sale.notes or "",
            sale.customer_email or "",
            sale.customer_phone or "",
            subtotal_sale,
            tax_iva,
            sale.iva_pct if sale.apply_iva else 0.0,
            tax_impoconsumo,
            sale.impoconsumo_pct if sale.apply_impoconsumo else 0.0,
            seller,
            active_cr_id,
            order_type,
            tip_amt,
            discount_amt,
            pay_alloc["cash_amount"],
            pay_alloc["card_amount"],
            pay_alloc["transfer_amount"],
            pay_alloc["payment_breakdown"],
            pay_alloc["card_voucher"],
            pay_alloc["card_brand"],
            pay_alloc["card_last4"],
            pay_alloc["dataphone_tx_ref"],
        ))
        sale_id = cursor.lastrowid

        if pay_alloc["dataphone_tx_ref"]:
            cursor.execute("""
                UPDATE dataphone_transactions
                SET sale_id = ?, updated_at = datetime('now', 'localtime')
                WHERE tx_ref = ?
            """, (sale_id, pay_alloc["dataphone_tx_ref"]))

        for sit in sale_items_data:
            cursor.execute("""
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sale_id, sit["product_id"], sit["product_name"], sit["quantity"],
                sit["unit_cost"], sit["unit_price"], sit["subtotal_sale"],
                sit["subtotal_cost"], sit["subtotal_profit"]
            ))

        bump_sync_version(conn)
        conn.commit()

        voucher_note = f" • Voucher #{pay_alloc['card_voucher']}" if pay_alloc["card_voucher"] else ""
        log_audit(
            "VENTA_REGISTRADA",
            "Ventas",
            f"Venta #{ticket_no} ({order_type}) cobrada por ${total_final_sale:,.0f} COP ({pay_alloc['payment_method']}{voucher_note}) - Atendido por {seller}",
            user=cur_user,
            request=request,
            target_ref=f"Ticket #{ticket_no} ({order_type})",
            amount=total_final_sale,
        )
        if discount_amt > 0:
            disc_reason = (sale.notes or "").strip() or "Descuento manual aplicado en POS Rápido"
            log_audit(
                "DESCUENTO_MANUAL",
                "Ventas",
                f"Aplicó descuento manual de ${discount_amt:,.0f} COP en {order_type} (#{ticket_no}) • Subtotal: ${subtotal_sale:,.0f} → Neto: ${net_subtotal:,.0f}",
                user=cur_user,
                request=request,
                event_category="DESCUENTO",
                target_ref=f"Ticket #{ticket_no}",
                amount=discount_amt,
                reason=disc_reason,
                metadata={
                    "ticket_no": ticket_no,
                    "order_type": order_type,
                    "subtotal": subtotal_sale,
                    "discount_amount": discount_amt,
                    "net_subtotal": net_subtotal,
                },
            )

        return {
            "success": True,
            "sale_id": sale_id,
            "ticket_no": ticket_no,
            "table_name": "",
            "waiter_name": "",
            "order_type": order_type,
            "subtotal": subtotal_sale,
            "discount_amount": discount_amt,
            "tip_amount": tip_amt,
            "tax_iva": tax_iva,
            "tax_iva_pct": sale.iva_pct if sale.apply_iva else 0.0,
            "tax_impoconsumo": tax_impoconsumo,
            "tax_impoconsumo_pct": sale.impoconsumo_pct if sale.apply_impoconsumo else 0.0,
            "total_sale": total_final_sale,
            "total_profit": total_profit,
            "seller_name": seller,
            "items_count": len(sale_items_data),
            "items": sale_items_data,
            "sale_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "payment_method": pay_alloc["payment_method"],
            "cash_amount": pay_alloc["cash_amount"],
            "card_amount": pay_alloc["card_amount"],
            "transfer_amount": pay_alloc["transfer_amount"],
            "payment_breakdown": pay_alloc["breakdown_list"],
            "card_voucher": pay_alloc["card_voucher"],
            "card_brand": pay_alloc["card_brand"],
            "card_last4": pay_alloc["card_last4"],
            "dataphone_tx_ref": pay_alloc["dataphone_tx_ref"],
            "customer_email": sale.customer_email or "",
            "customer_phone": sale.customer_phone or "",
            "message": f"¡Venta registrada con éxito! Ticket #{ticket_no}"
        }
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.get("/api/sales/{sale_id}")
def get_sale(sale_id: int, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    is_admin = user.get("role") == "superadmin"
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
    sale = cursor.fetchone()
    if not sale:
        conn.close()
        raise HTTPException(status_code=404, detail="Venta no encontrada")

    sale_data = dict(sale)
    try:
        sale_data["payment_breakdown"] = json.loads(sale_data.get("payment_breakdown") or "[]")
    except Exception:
        sale_data["payment_breakdown"] = []
    cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (sale_id,))
    sale_data["items"] = [dict(r) for r in cursor.fetchall()]
    if not is_admin:
        sale_data["total_cost"] = 0.0
        sale_data["total_profit"] = 0.0
        for it in sale_data["items"]:
            it["unit_cost"] = 0.0
            it["subtotal_cost"] = 0.0
            it["subtotal_profit"] = 0.0
    if not sale_data.get("subtotal") or sale_data["subtotal"] == 0:
        sale_data["subtotal"] = sale_data["total_sale"]
    conn.close()
    return sale_data


@app.post("/api/sales/{sale_id}/refund")
def refund_sale(sale_id: int, refund: SaleRefund, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    clean_reason = (refund.reason or "").strip()
    if not clean_reason:
        raise HTTPException(status_code=400, detail="El motivo de anulación / devolución es obligatorio.")
    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
        sale = cursor.fetchone()
        if not sale:
            raise HTTPException(status_code=404, detail="La venta no existe")
        if sale["status"] == "Devuelta":
            raise HTTPException(status_code=400, detail="Esta venta ya fue devuelta / anulada anteriormente")

        cursor.execute("SELECT product_name, quantity FROM sale_items WHERE sale_id = ?", (sale_id,))
        sale_item_rows = cursor.fetchall()
        affected_summary = ", ".join(f"{r['quantity']}x {r['product_name']}" for r in sale_item_rows)

        table_order_id = sale["table_order_id"] if "table_order_id" in sale.keys() else None
        open_table_order = None
        if table_order_id:
            cursor.execute("SELECT * FROM table_orders WHERE id = ?", (table_order_id,))
            ord_row = cursor.fetchone()
            if ord_row and ord_row["status"] in ("ABIERTA", "CUENTA_SOLICITADA"):
                open_table_order = ord_row

        restored_items = []
        if open_table_order:
            # Reverse partial payment on the STILL OPEN table order without adding phantom physical stock
            split_t = (sale["split_type"] or "") if "split_type" in sale.keys() else ""
            if split_t == "items" and sale["settled_items_json"]:
                try:
                    settled = json.loads(sale["settled_items_json"] or "[]")
                except Exception:
                    settled = []
                for sit in settled:
                    cursor.execute("""
                        UPDATE table_order_items
                        SET paid_quantity = MAX(0, paid_quantity - ?)
                        WHERE id = ? AND table_order_id = ?
                    """, (int(sit.get("quantity") or 0), int(sit.get("table_order_item_id") or 0), open_table_order["id"]))
            else:
                cursor.execute("""
                    UPDATE table_orders
                    SET unallocated_paid_amount = MAX(0, unallocated_paid_amount - ?)
                    WHERE id = ?
                """, (float(sale["subtotal"] or 0.0), open_table_order["id"]))

            cursor.execute("""
                UPDATE table_orders
                SET paid_cost = MAX(0, paid_cost - ?)
                WHERE id = ?
            """, (float(sale["total_cost"] or 0.0), open_table_order["id"]))
            cursor.execute("SELECT * FROM table_orders WHERE id = ?", (open_table_order["id"],))
            refreshed_ord = cursor.fetchone()
            fin_after = compute_order_financials(cursor, refreshed_ord)
            cursor.execute("UPDATE table_orders SET paid_amount = ? WHERE id = ?", (fin_after["paid_amount"], open_table_order["id"]))
        else:
            cursor.execute("""
                SELECT si.*, p.track_stock
                FROM sale_items si
                LEFT JOIN products p ON si.product_id = p.id
                WHERE si.sale_id = ?
            """, (sale_id,))
            items = cursor.fetchall()

            for it in items:
                if it["track_stock"] == 1:
                    cursor.execute("UPDATE products SET stock_current = stock_current + ? WHERE id = ?", (it["quantity"], it["product_id"]))
                    restored_items.append(f"{it['product_name']} (+{it['quantity']})")

        cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
        active_reg = cursor.fetchone()
        refund_reg_id = active_reg["id"] if active_reg else None

        cursor.execute("""
            UPDATE sales
            SET status = 'Devuelta', refund_date = datetime('now', 'localtime'), refund_reason = ?, refund_cash_register_id = ?
            WHERE id = ?
        """, (clean_reason, refund_reg_id, sale_id))

        bump_sync_version(conn)
        conn.commit()

        target_ref = f"Ticket #{sale['ticket_no']}" + (f" ({sale['table_name']})" if sale["table_name"] else "")
        log_audit(
            "VENTA_DEVUELTA",
            "Ventas",
            f"Anuló venta {target_ref} por ${sale['total_sale']:,.0f} COP ({affected_summary or sale['order_type'] or 'Venta'}). Motivo: {clean_reason}",
            user=cur_user,
            request=request,
            event_category="ANULACION",
            target_ref=target_ref,
            amount=float(sale["total_sale"] or 0.0),
            reason=clean_reason,
            metadata={
                "ticket_no": sale["ticket_no"],
                "table_name": sale["table_name"] or "",
                "affected_items": affected_summary,
                "payment_method": sale["payment_method"] or "",
            },
        )

        if open_table_order:
            extra_msg = " El saldo volvió a quedar pendiente en la mesa abierta sin alterar inventario."
        else:
            extra_msg = f" Stock restaurado: {', '.join(restored_items)}." if restored_items else ""
        return {
            "success": True,
            "message": f"Venta {sale['ticket_no']} anulada exitosamente.{extra_msg}",
            "refunded_amount": sale["total_sale"],
            "ticket_no": sale["ticket_no"]
        }
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.post("/api/sales/{sale_id}/send-email")
def send_sale_email(sale_id: int, req: EmailInvoiceRequest, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
    sale = cursor.fetchone()
    if not sale:
        conn.close()
        raise HTTPException(status_code=404, detail="Venta no encontrada")

    email = req.email.strip()
    if not email or "@" not in email:
        conn.close()
        raise HTTPException(status_code=400, detail="Dirección de correo electrónico inválida")

    cursor.execute("UPDATE sales SET customer_email = ? WHERE id = ?", (email, sale_id))
    conn.commit()
    conn.close()

    log_audit("FACTURA_CORREO", "Ventas", f"Registró correo '{email}' en ticket #{sale['ticket_no']}", user=cur_user, request=request)
    return {"success": True, "email": email, "message": f"Comprobante digital y factura #{sale['ticket_no']} enviada a: {email}"}


@app.get("/api/sales")
def list_sales(request: Request, limit: int = 100):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    is_admin = bool(user and user.get("role") == "superadmin")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales ORDER BY id DESC LIMIT ?", (limit,))
    sales = [dict(r) for r in cursor.fetchall()]

    for s in sales:
        try:
            s["payment_breakdown"] = json.loads(s.get("payment_breakdown") or "[]")
        except Exception:
            s["payment_breakdown"] = []
        cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (s["id"],))
        s["items"] = [dict(it) for it in cursor.fetchall()]
        if not is_admin:
            s["total_cost"] = 0.0
            s["total_profit"] = 0.0
            for it in s["items"]:
                it["unit_cost"] = 0.0
                it["subtotal_cost"] = 0.0
                it["subtotal_profit"] = 0.0

    conn.close()
    return sales


# ----------------- ENDPOINTS: PURCHASES -----------------
@app.post("/api/purchases")
def create_purchase(pur: PurchaseCreate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if pur.quantity <= 0 or pur.unit_cost < 0 or not pur.supplier.strip():
        raise HTTPException(status_code=400, detail="Proveedor válido, cantidad > 0 y costo >= 0 son obligatorios.")
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM products WHERE id = ?", (pur.product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    total_cost = pur.quantity * pur.unit_cost
    cursor.execute("""
        INSERT INTO purchases (invoice_no, purchase_date, supplier, product_id, product_name, quantity, unit_cost, total_cost, payment_method, payment_status)
        VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        pur.invoice_no or f"FAC-{datetime.now().strftime('%m%d%H%M')}",
        pur.supplier,
        pur.product_id,
        prod["name"],
        pur.quantity,
        pur.unit_cost,
        total_cost,
        pur.payment_method,
        pur.payment_status
    ))

    cursor.execute("UPDATE products SET stock_current = stock_current + ?, cost_price = ? WHERE id = ?", (pur.quantity, pur.unit_cost, pur.product_id))
    bump_sync_version(conn)
    conn.commit()
    conn.close()
    return {"success": True, "message": f"Compra registrada. Se sumaron {pur.quantity} unidades a '{prod['name']}'."}


@app.get("/api/purchases")
def list_purchases(request: Request, limit: int = 50):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM purchases ORDER BY id DESC LIMIT ?", (limit,))
    purchases = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return purchases


# ----------------- ENDPOINTS: EXPENSES -----------------
@app.get("/api/expenses")
def list_expenses(request: Request, limit: int = 50):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT ?", (limit,))
    expenses = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return expenses


@app.post("/api/expenses")
def create_expense(exp: ExpenseCreate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    if exp.amount <= 0 or not exp.concept.strip():
        raise HTTPException(status_code=400, detail="Concepto obligatorio y monto mayor a 0.")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO expenses (expense_date, category, concept, amount, payment_method, recipient)
        VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?)
    """, (exp.category, exp.concept.strip(), exp.amount, exp.payment_method, exp.recipient or ""))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    log_audit("GASTO_REGISTRADO", "Gastos", f"{exp.category}: {exp.concept.strip()} por ${exp.amount:,.0f} COP", user=cur_user, request=request)
    return {"success": True, "id": new_id, "message": "Gasto operativo registrado"}


@app.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()
    return {"success": True, "message": "Gasto eliminado"}


# ----------------- EXPORT TO EXCEL -----------------
@app.get("/api/export/excel")
def export_excel(request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()

    wb = openpyxl.Workbook()
    f_header = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    fill_header = PatternFill(start_color="0F293A", end_color="0F293A", fill_type="solid")

    # 1. Sheet Carta & Inventario
    ws1 = wb.active
    ws1.title = "Carta e Inventario COP"
    headers1 = ["Código", "Plato / Producto", "Categoría", "Estación", "Control Stock", "Stock Actual", "Costo (COP)", "Precio Venta (COP)", "Margen Unitario (COP)", "Margen %"]
    ws1.append(headers1)
    for col_num in range(1, len(headers1) + 1):
        cell = ws1.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    cursor.execute("SELECT * FROM products ORDER BY category, name")
    for r in cursor.fetchall():
        profit = r["sale_price"] - r["cost_price"]
        margin_pct = (profit / r["sale_price"]) if r["sale_price"] > 0 else 0
        ws1.append([
            r["code"], r["name"], r["category"], r["prep_station"] or "Cocina",
            "Sí (Unidad)" if r["track_stock"] else "Al momento",
            r["stock_current"] if r["track_stock"] else "-",
            r["cost_price"], r["sale_price"], profit, margin_pct
        ])

    for row in range(2, ws1.max_row + 1):
        ws1.cell(row=row, column=7).number_format = '"$"#,##0'
        ws1.cell(row=row, column=8).number_format = '"$"#,##0'
        ws1.cell(row=row, column=9).number_format = '"$"#,##0'
        ws1.cell(row=row, column=10).number_format = '0.0%'

    # 2. Sheet Ventas
    ws2 = wb.create_sheet(title="Ventas y Mesas COP")
    headers2 = [
        "Ticket", "Fecha", "Tipo", "Mesa", "Mesero", "Cajero", "Método de Pago",
        "Efectivo (COP)", "Datáfono (COP)", "Nequi/Transfer (COP)", "Voucher / Ref Datáfono",
        "Subtotal (COP)", "Descuento (COP)", "IVA (COP)", "INC (COP)", "Propina (COP)",
        "Total Cobrado (COP)", "Costo (COP)", "Ganancia Bruta (COP)", "Estado", "Notas"
    ]
    ws2.append(headers2)
    for col_num in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    cursor.execute("SELECT * FROM sales ORDER BY id DESC")
    for r in cursor.fetchall():
        voucher_str = " ".join(p for p in [
            r["card_voucher"] or "",
            r["card_brand"] or "",
            f"****{r['card_last4']}" if r["card_last4"] else "",
            r["dataphone_tx_ref"] or "",
        ] if p).strip()
        ws2.append([
            r["ticket_no"], r["sale_date"], r["order_type"] or "Mostrador",
            r["table_name"] or "-", r["waiter_name"] or "-", r["seller_name"] or "Cajero",
            r["payment_method"],
            r["cash_amount"] or 0, r["card_amount"] or 0, r["transfer_amount"] or 0, voucher_str,
            r["subtotal"] or r["total_sale"], r["discount_amount"] or 0,
            r["tax_iva"] or 0, r["tax_impoconsumo"] or 0, r["tip_amount"] or 0,
            r["total_sale"], r["total_cost"], r["total_profit"],
            r["status"] or "Completada", r["notes"] or ""
        ])
    for row in range(2, ws2.max_row + 1):
        for col_idx in [8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19]:
            ws2.cell(row=row, column=col_idx).number_format = '"$"#,##0'

    # 3. Sheet Gastos
    ws3 = wb.create_sheet(title="Gastos Operativos COP")
    headers3 = ["Fecha", "Categoría", "Concepto", "Monto (COP)", "Método de Pago", "Beneficiario"]
    ws3.append(headers3)
    for col_num in range(1, len(headers3) + 1):
        cell = ws3.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    cursor.execute("SELECT * FROM expenses ORDER BY id DESC")
    for r in cursor.fetchall():
        ws3.append([r["expense_date"], r["category"], r["concept"], r["amount"], r["payment_method"], r["recipient"]])
    for row in range(2, ws3.max_row + 1):
        ws3.cell(row=row, column=4).number_format = '"$"#,##0'

    # 4. Sheet Cierres de Caja Z & Arqueo Datáfono
    ws4 = wb.create_sheet(title="Cierres de Caja Z COP")
    headers4 = [
        "Turno #", "Apertura", "Cierre", "Cajero", "Estado",
        "Base Inicial", "Ventas Efectivo", "Ventas Datáfono", "Nequi/Transfer",
        "Efectivo Esperado", "Efectivo Contado", "Dif. Efectivo",
        "Lote Datáfono Contado", "Dif. Datáfono", "Comisión %", "Comisión Est.",
        "Retención Est.", "Neto Banco Est.", "Notas"
    ]
    ws4.append(headers4)
    for col_num in range(1, len(headers4) + 1):
        cell = ws4.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    cursor.execute("SELECT * FROM cash_registers ORDER BY id DESC")
    for r in cursor.fetchall():
        ws4.append([
            r["id"], r["opened_at"], r["closed_at"] or "", r["closed_by"] or r["opened_by"], r["status"],
            r["initial_cash"] or 0, r["cash_sales"] or 0, r["card_sales"] or 0, r["transfer_sales"] or 0,
            r["expected_cash"] or 0, r["counted_cash"] or 0, r["difference"] or 0,
            r["counted_card"] or 0, r["card_difference"] or 0,
            (r["commission_pct"] or 0) / 100.0, r["estimated_card_commission"] or 0,
            r["estimated_card_retention"] or 0, r["estimated_card_net"] or 0,
            r["notes"] or ""
        ])
    for row in range(2, ws4.max_row + 1):
        for col_idx in [6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18]:
            ws4.cell(row=row, column=col_idx).number_format = '"$"#,##0'
        ws4.cell(row=row, column=15).number_format = '0.00%'

    for sheet in [ws1, ws2, ws3, ws4]:
        for col in sheet.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            sheet.column_dimensions[col_letter].width = max(max_len + 3, 12)

    conn.close()

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    filename = f"Reporte_Finanzas_Playa_Paisa_COP_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ----------------- CASH REGISTER & SHIFTS -----------------
@app.get("/api/cash-register/current")
def get_current_cash_register(request: Request):
    get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    settings = get_dataphone_settings(cursor)
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        return {"is_open": False, "register": None, "dataphone_settings": serialize_dataphone_settings(settings, False)}

    metrics = compute_cash_register_metrics(cursor, reg, settings)
    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id DESC", (reg["id"],))
    movements = [dict(r) for r in cursor.fetchall()]
    conn.close()

    return {
        "is_open": True,
        "register": {
            "id": reg["id"],
            "opened_at": reg["opened_at"],
            "opened_by": reg["opened_by"],
            "status": reg["status"],
            "notes": reg["notes"],
            **metrics,
            "dataphone_provider": settings["dataphone_provider"],
            "dataphone_terminal_name": settings["dataphone_terminal_name"],
            "movements": movements
        }
    }


@app.post("/api/cash-register/open")
def open_cash_register(data: CashRegisterOpen, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    if data.initial_cash < 0:
        raise HTTPException(status_code=400, detail="La base inicial en efectivo no puede ser negativa.")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' LIMIT 1")
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Ya existe un turno de caja abierto. Ciérrelo antes de abrir uno nuevo.")

    opener = user["full_name"] if user else (data.opened_by or "Cajero")
    cursor.execute("""
        INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
        VALUES (datetime('now', 'localtime'), ?, ?, 'ABIERTA', ?)
    """, (opener, data.initial_cash, data.notes or ""))
    reg_id = cursor.lastrowid
    conn.commit()
    conn.close()

    open_notes = (data.notes or "").strip()
    log_audit(
        "APERTURA_CAJA",
        "Caja",
        f"Apertura de turno de caja #{reg_id} por {opener} • Base inicial: ${data.initial_cash:,.0f} COP" + (f" • Obs: {open_notes}" if open_notes else ""),
        user=user,
        request=request,
        event_category="APERTURA",
        target_ref=f"Turno #{reg_id}",
        amount=data.initial_cash,
        reason=open_notes,
        metadata={
            "shift_id": reg_id,
            "opened_by": opener,
            "initial_cash": data.initial_cash,
            "observations": open_notes,
        },
    )
    return {"success": True, "register_id": reg_id, "message": "Turno de caja abierto correctamente."}


@app.post("/api/cash-register/movement")
def add_cash_movement(data: CashMovementCreate, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="El monto del movimiento debe ser mayor a 0")
    if data.movement_type not in ["INGRESO", "RETIRO"]:
        raise HTTPException(status_code=400, detail="Tipo de movimiento no válido.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=400, detail="No hay una caja abierta para registrar movimientos")

    author = user["full_name"] if user else (data.user_name or "Cajero")
    cursor.execute("""
        INSERT INTO cash_movements (cash_register_id, movement_type, amount, concept, user_name, created_at)
        VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (reg["id"], data.movement_type, data.amount, data.concept.strip(), author))
    mov_id = cursor.lastrowid
    conn.commit()
    conn.close()

    log_audit(
        "MOVIMIENTO_CAJA",
        "Caja",
        f"Movimiento de caja #{reg['id']}: {data.movement_type} por ${data.amount:,.0f} COP - {data.concept}",
        user=user,
        request=request,
        event_category="CAJA",
        target_ref=f"Turno #{reg['id']}",
        amount=data.amount,
        reason=(data.concept or "").strip(),
        metadata={"shift_id": reg["id"], "movement_type": data.movement_type},
    )
    return {"success": True, "movement_id": mov_id, "message": "Movimiento registrado con éxito."}


@app.post("/api/cash-register/close")
def close_cash_register(data: CashRegisterClose, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    if data.counted_cash < 0:
        raise HTTPException(status_code=400, detail="El efectivo contado no puede ser negativo.")
    if data.counted_card is not None and data.counted_card < 0:
        raise HTTPException(status_code=400, detail="El total del cierre de lote de datáfono no puede ser negativo.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=400, detail="No hay ningún turno de caja abierto para cerrar")

    reg_id = reg["id"]
    opened_at = reg["opened_at"]
    closer = user["full_name"] if user else (data.closed_by or "Cajero")
    settings = get_dataphone_settings(cursor)
    metrics = compute_cash_register_metrics(cursor, reg, settings)

    counted_cash = float(data.counted_cash)
    difference = counted_cash - metrics["expected_cash"]
    counted_card = float(data.counted_card) if data.counted_card is not None else metrics["card_sales"]
    card_difference = counted_card - metrics["card_sales"]

    notes = reg["notes"] or ""
    if data.notes:
        notes = f"{notes} | Cierre: {data.notes.strip()}".strip(" |")

    cursor.execute("UPDATE sales SET cash_register_id = ? WHERE cash_register_id IS NULL AND sale_date >= ?", (reg_id, opened_at))
    cursor.execute("""
        UPDATE cash_registers SET
            closed_at = datetime('now', 'localtime'),
            closed_by = ?,
            status = 'CERRADA',
            cash_sales = ?, card_sales = ?, transfer_sales = ?,
            cash_in = ?, cash_out = ?, cash_expenses = ?, cash_refunds = ?,
            expected_cash = ?, counted_cash = ?, difference = ?,
            counted_card = ?, card_difference = ?,
            commission_pct = ?, retention_pct = ?,
            estimated_card_commission = ?, estimated_card_retention = ?, estimated_card_net = ?,
            total_sales_count = ?, notes = ?
        WHERE id = ?
    """, (
        closer,
        metrics["cash_sales"], metrics["card_sales"], metrics["transfer_sales"],
        metrics["cash_in"], metrics["cash_out"], metrics["cash_expenses"], metrics["cash_refunds"],
        metrics["expected_cash"], counted_cash, difference,
        counted_card, card_difference,
        metrics["commission_pct"], metrics["retention_pct"],
        metrics["estimated_card_commission"], metrics["estimated_card_retention"], metrics["estimated_card_net"],
        metrics["sales_count"], notes, reg_id
    ))
    conn.commit()

    cursor.execute("SELECT * FROM cash_registers WHERE id = ?", (reg_id,))
    closed_reg = dict(cursor.fetchone())
    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id ASC", (reg_id,))
    movements = [dict(r) for r in cursor.fetchall()]
    conn.close()

    close_obs = (data.notes or "").strip()
    diff_tag = "Cuadre exacto" if abs(difference) < 1 else (f"Sobrante +${difference:,.0f}" if difference > 0 else f"Faltante -${abs(difference):,.0f}")
    log_audit(
        "CIERRE_CAJA",
        "Caja",
        (
            f"Cierre de turno #{reg_id} por {closer} • Efectivo Esp/Cont/Dif: "
            f"${metrics['expected_cash']:,.0f}/${counted_cash:,.0f}/${difference:,.0f} ({diff_tag}) • "
            f"Datáfono Lote Esp/Cont/Dif: ${metrics['card_sales']:,.0f}/${counted_card:,.0f}/${card_difference:,.0f}"
            + (f" • Obs: {close_obs}" if close_obs else "")
        ),
        user=user,
        request=request,
        event_category="CIERRE",
        target_ref=f"Turno #{reg_id}",
        amount=counted_cash,
        reason=close_obs or diff_tag,
        metadata={
            "shift_id": reg_id,
            "closed_by": closer,
            "expected_cash": round(metrics["expected_cash"], 2),
            "counted_cash": round(counted_cash, 2),
            "difference": round(difference, 2),
            "expected_card": round(metrics["card_sales"], 2),
            "counted_card": round(counted_card, 2),
            "card_difference": round(card_difference, 2),
            "observations": close_obs,
        },
    )

    return {
        "success": True,
        "report": {
            **closed_reg,
            "total_sales": metrics["total_sales"],
            "card_tx_count": metrics["card_tx_count"],
            "movements": movements
        }
    }


@app.get("/api/cash-register/history")
def list_cash_register_history(request: Request, limit: int = 50):
    get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'CERRADA' ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


@app.get("/api/cash-register/{shift_id}/report")
def get_shift_report(shift_id: int, request: Request):
    get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE id = ?", (shift_id,))
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=404, detail="Turno no encontrado")

    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id ASC", (shift_id,))
    movements = [dict(r) for r in cursor.fetchall()]
    conn.close()

    reg_dict = dict(reg)
    total_sales = (reg_dict["cash_sales"] or 0) + (reg_dict["card_sales"] or 0) + (reg_dict["transfer_sales"] or 0)
    return {**reg_dict, "total_sales": total_sales, "movements": movements}


# ----------------- DATAPHONE CONNECTOR, SIMULATOR & SETTINGS -----------------
@app.get("/api/settings/dataphone")
def api_get_dataphone_settings(request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    is_admin = user["role"] == "superadmin"
    conn = get_db()
    cursor = conn.cursor()
    settings = get_dataphone_settings(cursor)
    conn.close()
    return serialize_dataphone_settings(settings, is_admin=is_admin)


@app.put("/api/settings/dataphone")
def api_update_dataphone_settings(data: DataphoneSettingsUpdate, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    is_admin = user["role"] == "superadmin"

    admin_only_fields = (
        data.dataphone_provider,
        data.dataphone_terminal_name,
        data.dataphone_webhook_url,
        data.dataphone_api_key,
        data.dataphone_voucher_required,
        data.dataphone_auto_send,
    )
    if not is_admin and any(v is not None for v in admin_only_fields):
        raise HTTPException(
            status_code=403,
            detail="Solo el Super Admin puede modificar el proveedor, webhook, credenciales o reglas de voucher del datáfono."
        )

    updates = []
    if data.dataphone_commission_pct is not None:
        if data.dataphone_commission_pct < 0 or data.dataphone_commission_pct > 30:
            raise HTTPException(status_code=400, detail="El porcentaje de comisión debe estar entre 0% y 30%.")
        updates.append(("dataphone_commission_pct", str(round(float(data.dataphone_commission_pct), 2))))

    if data.dataphone_retention_pct is not None:
        if data.dataphone_retention_pct < 0 or data.dataphone_retention_pct > 30:
            raise HTTPException(status_code=400, detail="El porcentaje de retención debe estar entre 0% y 30%.")
        updates.append(("dataphone_retention_pct", str(round(float(data.dataphone_retention_pct), 2))))

    if is_admin:
        if data.dataphone_provider is not None:
            prov = data.dataphone_provider.strip().upper()
            if prov not in ("SIMULATOR", "WEBHOOK", "ASSISTED"):
                raise HTTPException(status_code=400, detail="Modo de datáfono inválido. Use SIMULATOR, WEBHOOK o ASSISTED.")
            updates.append(("dataphone_provider", prov))
        if data.dataphone_terminal_name is not None:
            t_name = data.dataphone_terminal_name.strip()[:80] or "Datáfono Caja Principal"
            updates.append(("dataphone_terminal_name", t_name))
        if data.dataphone_webhook_url is not None:
            clean_url = validate_webhook_url(data.dataphone_webhook_url)
            updates.append(("dataphone_webhook_url", clean_url))
        if data.dataphone_api_key is not None and not data.dataphone_api_key.startswith("••••"):
            updates.append(("dataphone_api_key", data.dataphone_api_key.strip()[:256]))
        if data.dataphone_voucher_required is not None:
            updates.append(("dataphone_voucher_required", "1" if data.dataphone_voucher_required else "0"))
        if data.dataphone_auto_send is not None:
            updates.append(("dataphone_auto_send", "1" if data.dataphone_auto_send else "0"))

    conn = get_db()
    cursor = conn.cursor()
    for key, val in updates:
        cursor.execute("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now', 'localtime'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', 'localtime')
        """, (key, val))
    conn.commit()
    settings = get_dataphone_settings(cursor)
    conn.close()

    log_audit(
        "CONFIG_DATAFONO",
        "Caja",
        f"Actualizó configuración Datáfono (Modo: {settings['dataphone_provider']}, Comisión: {settings['dataphone_commission_pct']}%, Retención: {settings['dataphone_retention_pct']}%)",
        user=user,
        request=request
    )
    return {"success": True, "settings": serialize_dataphone_settings(settings, is_admin=is_admin), "message": "Configuración de datáfono guardada."}


@app.post("/api/dataphone/test")
def test_dataphone_connection(request: Request):
    user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    settings = get_dataphone_settings(cursor)
    conn.close()

    provider = settings["dataphone_provider"]
    if provider == "SIMULATOR":
        return {
            "success": True,
            "provider": provider,
            "message": f"Terminal '{settings['dataphone_terminal_name']}' en modo Simulador Local listo para pruebas."
        }
    if provider == "ASSISTED":
        return {
            "success": True,
            "provider": provider,
            "message": f"Terminal '{settings['dataphone_terminal_name']}' en modo Asistido (independiente) activo."
        }
    if not settings["dataphone_webhook_url"]:
        raise HTTPException(status_code=400, detail="Configura primero la URL Webhook antes de probar la conexión.")

    t0 = time.perf_counter()
    ok, http_status, raw_text, parsed, err_msg = dispatch_dataphone_webhook(
        settings["dataphone_webhook_url"],
        settings["dataphone_api_key"],
        {
            "event": "ping",
            "restaurant": "Playa Paisa",
            "terminal": settings["dataphone_terminal_name"],
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    log_audit("PRUEBA_DATAFONO", "Caja", f"Prueba Webhook Datáfono -> ok={ok}, status={http_status}, latencia={latency_ms}ms", user=user, request=request)
    if not ok:
        raise HTTPException(
            status_code=502,
            detail=f"El webhook no respondió correctamente ({err_msg or 'sin conexión'}, {latency_ms} ms)."
        )
    return {
        "success": True,
        "provider": provider,
        "http_status": http_status,
        "latency_ms": latency_ms,
        "response": parsed,
        "message": f"Conexión Webhook exitosa (HTTP {http_status} en {latency_ms} ms)."
    }


@app.post("/api/dataphone/intents")
def create_dataphone_intent(data: DataphoneIntentCreate, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="El monto a cobrar en datáfono debe ser mayor a 0.")

    conn = get_db()
    cursor = conn.cursor()
    settings = get_dataphone_settings(cursor)
    provider = settings["dataphone_provider"]
    terminal_name = settings["dataphone_terminal_name"]
    amount = round(float(data.amount), 2)
    tx_ref = f"TX-PP-{datetime.now().strftime('%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

    if provider == "WEBHOOK" and not settings["dataphone_webhook_url"]:
        conn.close()
        raise HTTPException(status_code=400, detail="El modo WEBHOOK requiere configurar una URL Webhook en Caja.")

    status = "PENDIENTE"
    approval_code = ""
    voucher_no = ""
    card_brand = (data.card_brand_hint or "")[:32]
    card_last4 = ""
    response_payload = ""
    error_message = ""
    webhook_url = settings["dataphone_webhook_url"] if provider == "WEBHOOK" else ""

    if provider == "WEBHOOK":
        ok, http_status, raw_text, parsed, err_msg = dispatch_dataphone_webhook(
            webhook_url,
            settings["dataphone_api_key"],
            {
                "event": "payment_intent",
                "tx_ref": tx_ref,
                "amount": amount,
                "currency": "COP",
                "source_type": data.source_type,
                "table_id": data.table_id,
                "terminal": terminal_name,
                "cashier": user["full_name"],
            }
        )
        response_payload = raw_text
        if not ok:
            status = "ERROR"
            error_message = err_msg or "Error de conexión con Webhook"
        else:
            remote_status = str(parsed.get("status") or "").strip().upper()
            if remote_status in ("APROBADA", "APPROVED", "PAID", "SUCCESS"):
                status = "APROBADA"
                approval_code = str(parsed.get("approval_code") or parsed.get("auth_code") or "")[:32]
                voucher_no = str(parsed.get("voucher_no") or approval_code)[:48]
                card_brand = str(parsed.get("card_brand") or card_brand)[:32]
                card_last4 = re.sub(r"\D", "", str(parsed.get("card_last4") or ""))[-4:]
            elif remote_status in ("RECHAZADA", "DECLINED", "FAILED", "REJECTED"):
                status = "RECHAZADA"
                error_message = str(parsed.get("error_message") or parsed.get("message") or "Transacción rechazada por la pasarela")[:200]
            else:
                status = "PROCESANDO"

    cursor.execute("""
        INSERT INTO dataphone_transactions (
            tx_ref, provider, terminal_name, amount, currency, source_type, table_id,
            status, approval_code, voucher_no, card_brand, card_last4, webhook_url,
            response_payload, error_message, created_by
        ) VALUES (?, ?, ?, ?, 'COP', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tx_ref, provider, terminal_name, amount, (data.source_type or "POS")[:16], data.table_id,
        status, approval_code, voucher_no, card_brand, card_last4, webhook_url,
        response_payload, error_message, user["full_name"]
    ))
    conn.commit()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    tx_row = dict(cursor.fetchone())
    conn.close()

    log_audit(
        "DATAFONO_INTENT",
        "Caja",
        f"Envió cobro datáfono {tx_ref} por ${amount:,.0f} COP ({provider}) -> {status}",
        user=user,
        request=request
    )
    return {"success": status != "ERROR", "transaction": tx_row}


@app.post("/api/dataphone/intents/{tx_ref}/simulate")
def simulate_dataphone_intent(tx_ref: str, data: DataphoneSimulateRequest, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    tx = cursor.fetchone()
    if not tx:
        conn.close()
        raise HTTPException(status_code=404, detail="Transacción de datáfono no encontrada.")
    if tx["provider"] != "SIMULATOR":
        conn.close()
        raise HTTPException(status_code=400, detail="Solo las transacciones en modo SIMULATOR pueden simularse.")
    if tx["sale_id"]:
        conn.close()
        raise HTTPException(status_code=400, detail="Esta transacción ya está asociada a una venta completada.")

    act = (data.action or "APPROVE").strip().upper()
    if act == "APPROVE":
        rand_num = uuid.uuid4().hex[:6].upper()
        approval_code = (data.approval_code or f"AP{rand_num}")[:32]
        voucher_no = (data.voucher_no or f"V-{rand_num}")[:48]
        brand = (data.card_brand or "Visa")[:32]
        last4 = re.sub(r"\D", "", (data.card_last4 or "4582"))[-4:] or "4582"
        cursor.execute("""
            UPDATE dataphone_transactions
            SET status = 'APROBADA', approval_code = ?, voucher_no = ?, card_brand = ?, card_last4 = ?,
                error_message = '', updated_at = datetime('now', 'localtime')
            WHERE tx_ref = ?
        """, (approval_code, voucher_no, brand, last4, tx_ref))
        audit_detail = f"Simulación APROBADA {tx_ref} (${tx['amount']:,.0f} COP) • {brand} ****{last4} • Voucher {voucher_no}"
    elif act == "DECLINE":
        reason = (data.reason or "Fondos insuficientes / Rechazada")[:200]
        cursor.execute("""
            UPDATE dataphone_transactions
            SET status = 'RECHAZADA', error_message = ?, updated_at = datetime('now', 'localtime')
            WHERE tx_ref = ?
        """, (reason, tx_ref))
        audit_detail = f"Simulación RECHAZADA {tx_ref}: {reason}"
    elif act == "CANCEL":
        cursor.execute("""
            UPDATE dataphone_transactions
            SET status = 'CANCELADA', updated_at = datetime('now', 'localtime')
            WHERE tx_ref = ?
        """, (tx_ref,))
        audit_detail = f"Simulación CANCELADA {tx_ref}"
    else:
        conn.close()
        raise HTTPException(status_code=400, detail="Acción de simulación inválida. Use APPROVE, DECLINE o CANCEL.")

    conn.commit()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    updated = dict(cursor.fetchone())
    conn.close()

    log_audit("DATAFONO_SIMULACION", "Caja", audit_detail, user=user, request=request)
    return {"success": True, "transaction": updated}


@app.post("/api/dataphone/intents/{tx_ref}/cancel")
def cancel_dataphone_intent(tx_ref: str, request: Request):
    user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    tx = cursor.fetchone()
    if not tx:
        conn.close()
        raise HTTPException(status_code=404, detail="Transacción de datáfono no encontrada.")
    if tx["sale_id"]:
        conn.close()
        raise HTTPException(status_code=400, detail="No se puede cancelar una transacción ya cobrada en un ticket.")
    cursor.execute("""
        UPDATE dataphone_transactions
        SET status = 'CANCELADA', updated_at = datetime('now', 'localtime')
        WHERE tx_ref = ?
    """, (tx_ref,))
    conn.commit()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    updated = dict(cursor.fetchone())
    conn.close()
    log_audit("DATAFONO_CANCELADA", "Caja", f"Canceló intento datáfono {tx_ref}", user=user, request=request)
    return {"success": True, "transaction": updated}


@app.get("/api/dataphone/intents/{tx_ref}")
def get_dataphone_intent(tx_ref: str, request: Request):
    get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (tx_ref,))
    tx = cursor.fetchone()
    conn.close()
    if not tx:
        raise HTTPException(status_code=404, detail="Transacción no encontrada.")
    return {"transaction": dict(tx)}


@app.get("/api/dataphone/transactions")
def list_dataphone_transactions(request: Request, limit: int = 30):
    get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dataphone_transactions ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


@app.post("/api/dataphone/webhook/callback")
def dataphone_webhook_callback(data: DataphoneWebhookCallback, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    settings = get_dataphone_settings(cursor)
    expected_secret = settings.get("dataphone_api_key", "")
    provided_secret = (request.headers.get("X-Webhook-Secret") or request.headers.get("Authorization", "").replace("Bearer ", "")).strip()

    if not expected_secret or not provided_secret or not hmac.compare_digest(expected_secret, provided_secret):
        conn.close()
        raise HTTPException(status_code=401, detail="Firma o secreto de webhook inválido.")

    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (data.tx_ref,))
    tx = cursor.fetchone()
    if not tx:
        conn.close()
        raise HTTPException(status_code=404, detail="Referencia tx_ref no encontrada.")

    st_upper = (data.status or "").strip().upper()
    new_status = "APROBADA" if st_upper in ("APROBADA", "APPROVED", "PAID", "SUCCESS") else "RECHAZADA"
    last4 = re.sub(r"\D", "", (data.card_last4 or ""))[-4:]
    cursor.execute("""
        UPDATE dataphone_transactions
        SET status = ?, approval_code = ?, voucher_no = ?, card_brand = ?, card_last4 = ?,
            error_message = ?, updated_at = datetime('now', 'localtime')
        WHERE tx_ref = ?
    """, (
        new_status,
        (data.approval_code or "")[:32],
        (data.voucher_no or data.approval_code or "")[:48],
        (data.card_brand or "")[:32],
        last4,
        (data.error_message or "")[:200],
        data.tx_ref,
    ))
    conn.commit()
    cursor.execute("SELECT * FROM dataphone_transactions WHERE tx_ref = ?", (data.tx_ref,))
    updated = dict(cursor.fetchone())
    conn.close()

    log_audit("DATAFONO_CALLBACK", "Caja", f"Callback Webhook {data.tx_ref} -> {new_status}", request=request)
    return {"success": True, "transaction": updated}


# ----------------- SYSTEM INFO & NETWORK -----------------
@app.get("/api/system-info")
def get_system_info():
    local_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        try:
            hostname = socket.gethostname()
            ips = socket.gethostbyname_ex(hostname)[2]
            lan_ips = [ip for ip in ips if not ip.startswith("127.")]
            if lan_ips:
                local_ip = lan_ips[0]
        except Exception:
            pass
    return {
        "local_ip": local_ip,
        "port": 8000,
        "wifi_url": f"http://{local_ip}:8000",
        "restaurant": "Playa Paisa (@playa.paisa)"
    }


# ----------------- SERVE FRONTEND -----------------
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")


@app.get("/", response_class=HTMLResponse)
def serve_index():
    index_file = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Frontend index.html no encontrado</h1>"


if os.path.exists(FRONTEND_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIR, "assets")), name="assets")
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
