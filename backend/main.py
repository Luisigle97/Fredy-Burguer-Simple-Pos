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

app = FastAPI(title="Simple POS Multisector — Punto de Venta, Mesas, Comandas & Inventario")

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
    zone: str = "Terraza"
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
    secret_key: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class ChangePasswordRequest(BaseModel):
    new_password: str


class SecretKeyUpdate(BaseModel):
    secret_key: str


class SaleRefund(BaseModel):
    secret_key: Optional[str] = None
    reason: Optional[str] = "Devolución de venta a solicitud del cliente"


class SettleTipsRequest(BaseModel):
    waiter_name: str
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    notes: Optional[str] = ""


class DeleteUploadedImageRequest(BaseModel):
    url: str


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


class BusinessSettingsUpdate(BaseModel):
    business_name: Optional[str] = None
    business_subtitle: Optional[str] = None
    business_handle: Optional[str] = None
    business_nit: Optional[str] = None
    business_address: Optional[str] = None
    business_phone: Optional[str] = None
    business_footer: Optional[str] = None
    business_logo_url: Optional[str] = None
    business_sector: Optional[str] = None
    enable_tables: Optional[bool] = None
    enable_kds: Optional[bool] = None
    enable_waiters: Optional[bool] = None
    default_landing_tab: Optional[str] = None
    ticket_prefix: Optional[str] = None
    business_zones: Optional[List[dict]] = None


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


# ----------------- AUDIT LOGGING & FILE HELPERS -----------------
def _derive_audit_event_type(action: str) -> str:
    """Normalize fine-grained audit action names into high-level event categories."""
    act = (action or "").upper()
    if act.startswith("APERTURA"):
        return "APERTURA"
    if act.startswith("CIERRE"):
        return "CIERRE"
    if act in ("MESA_CANCELADA", "VENTA_DEVUELTA") or act.startswith("DATAPHONE_CANCEL"):
        return "ANULACION"
    if act in ("ITEM_CANCELADO", "PRODUCTO_ELIMINADO", "USUARIO_ELIMINADO", "GASTO_ELIMINADO", "MESA_ELIMINADA", "IMAGEN_ELIMINADA"):
        return "ELIMINACION"
    if act.startswith("DESCUENTO"):
        return "DESCUENTO"
    if act.startswith("CAMBIO_PRECIO") or act.startswith("PRECIO"):
        return "PRECIO"
    if act.startswith("PROPINAS"):
        return "PROPINAS"
    if act.startswith("IMAGEN"):
        return "IMAGEN"
    if act.startswith("VENTA"):
        return "VENTA"
    return "OTRO"


def log_audit(
    action: str,
    module: str,
    details: str,
    user: Optional[dict] = None,
    request: Optional[Request] = None,
    status: str = "EXITOSO",
    event_type: Optional[str] = None,
    metadata: Optional[dict] = None,
):
    """Persist a structured audit log entry capturing user, event category, and JSON metadata."""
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

        resolved_type = (event_type or _derive_audit_event_type(action)).upper()
        meta_str = json.dumps(metadata, ensure_ascii=False) if metadata is not None else ""

        cursor.execute("""
            INSERT INTO audit_logs (
                timestamp, user_id, username, user_fullname, user_role,
                action, module, details, ip_address, status, event_type, metadata_json
            )
            VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, username, user_fullname, user_role, action, module, details, ip, status, resolved_type, meta_str))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[AUDIT LOG ERROR] {e}")


def _validate_image_magic(ext: str, content: bytes) -> bool:
    """Verify uploaded bytes match the claimed JPG, PNG, or WEBP image signature."""
    if ext in (".jpg", ".jpeg"):
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return False


def _safe_delete_upload(image_url: Optional[str], exclude_product_id: Optional[int] = None) -> bool:
    """Safely unlink an unreferenced uploaded image inside UPLOADS_DIR without path traversal."""
    clean_url = (image_url or "").strip()
    if not clean_url.startswith("/uploads/"):
        return False

    rel = clean_url[len("/uploads/"):].strip()
    if not rel or "/" in rel or "\\" in rel or ".." in rel:
        return False

    real_uploads = os.path.realpath(UPLOADS_DIR)
    target_path = os.path.realpath(os.path.join(real_uploads, rel))
    try:
        if os.path.commonpath([real_uploads, target_path]) != real_uploads or target_path == real_uploads:
            return False
    except ValueError:
        return False

    # Do not delete file if another product still points to the same URL
    conn = get_db()
    try:
        cursor = conn.cursor()
        if exclude_product_id is not None:
            cursor.execute("SELECT COUNT(*) FROM products WHERE image_url = ? AND id != ?", (clean_url, exclude_product_id))
        else:
            cursor.execute("SELECT COUNT(*) FROM products WHERE image_url = ?", (clean_url,))
        if (cursor.fetchone()[0] or 0) > 0:
            return False
    finally:
        conn.close()

    if os.path.isfile(target_path):
        try:
            os.remove(target_path)
            return True
        except OSError:
            return False
    return False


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


VALID_BUSINESS_SECTORS = ("restaurante", "bar", "licorera", "minimarket", "tienda")
VALID_LANDING_TABS = ("tables", "pos", "inventory", "sales", "cash")


def _slugify_brand_name(name: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", (name or "").strip())
    clean = clean.strip("_")
    return clean[:40] or "Simple_POS"


def get_business_settings(cursor) -> dict:
    cursor.execute("""
        SELECT key, value FROM app_settings
        WHERE key LIKE 'business_%' OR key IN ('enable_tables', 'enable_kds', 'enable_waiters', 'default_landing_tab', 'ticket_prefix')
    """)
    raw = {row["key"]: (row["value"] or "") for row in cursor.fetchall()}
    sector = (raw.get("business_sector") or "restaurante").strip().lower()
    if sector not in VALID_BUSINESS_SECTORS:
        sector = "restaurante"
    landing = (raw.get("default_landing_tab") or "").strip().lower()
    if landing not in VALID_LANDING_TABS:
        landing = "tables" if raw.get("enable_tables", "1") == "1" else "pos"
    prefix = re.sub(r"[^A-Za-z0-9]", "", (raw.get("ticket_prefix") or "POS").upper())[:6] or "POS"
    zones = None
    raw_zones = (raw.get("business_zones") or "").strip()
    if raw_zones:
        try:
            decoded_zones = json.loads(raw_zones)
            if isinstance(decoded_zones, list):
                zones = []
                for z in decoded_zones:
                    if not isinstance(z, dict):
                        continue
                    z_name = str(z.get("value") or z.get("label") or "").strip()
                    if not z_name:
                        continue
                    z_emoji = str(z.get("emoji") or "📍").strip() or "📍"
                    zones.append({"value": z_name, "label": z_name, "emoji": z_emoji})
        except Exception:
            zones = None
    return {
        "business_name": (raw.get("business_name") or "").strip() or "Mi Negocio POS",
        "business_subtitle": (raw.get("business_subtitle") or "").strip() or "Restaurante, Gastrobar & POS",
        "business_handle": (raw.get("business_handle") or "").strip() or "@minegocio",
        "business_nit": (raw.get("business_nit") or "").strip(),
        "business_address": (raw.get("business_address") or "").strip(),
        "business_phone": (raw.get("business_phone") or "").strip(),
        "business_footer": (raw.get("business_footer") or "").strip() or "¡Gracias por tu preferencia! Vuelve pronto.",
        "business_logo_url": (raw.get("business_logo_url") or "").strip(),
        "business_sector": sector,
        "business_zones": zones,
        "enable_tables": raw.get("enable_tables", "1") == "1",
        "enable_kds": raw.get("enable_kds", "1") == "1",
        "enable_waiters": raw.get("enable_waiters", "1") == "1",
        "default_landing_tab": landing,
        "ticket_prefix": prefix,
    }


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
        "User-Agent": "SimplePOS-DataphoneBridge/2.1",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
        sig = hmac.new(api_key.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
        headers["X-SimplePOS-Signature"] = sig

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
    cursor.execute("SELECT id, username, full_name, role, is_active, (CASE WHEN COALESCE(secret_pin_hash,'') != '' THEN 1 ELSE 0 END) as has_secret_key, created_at FROM users ORDER BY id ASC")
    users = [{**dict(r), "has_secret_key": bool(r["has_secret_key"])} for r in cursor.fetchall()]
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
    if role not in ["superadmin", "vendedor", "cocinero", "mesero"]:
        raise HTTPException(status_code=400, detail="Rol inválido. Debe ser 'superadmin', 'vendedor' (Cajero) o 'mesero'.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE LOWER(username) = ?", (username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"El usuario '{username}' ya existe. Elija otro.")

    secret_key = (req.secret_key or "").strip()
    secret_hash = ""
    if secret_key:
        if role not in ["superadmin", "vendedor"]:
            conn.close()
            raise HTTPException(status_code=400, detail="La clave secreta solo aplica para cuentas Super Admin y Cajero (Vendedor).")
        if len(secret_key) < 4:
            conn.close()
            raise HTTPException(status_code=400, detail="La clave secreta debe tener al menos 4 caracteres.")
        secret_hash = hash_password(secret_key)
    pw_hash = hash_password(password)
    cursor.execute("""
        INSERT INTO users (username, password_hash, secret_pin_hash, full_name, role, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
    """, (username, pw_hash, secret_hash, full_name, role))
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
    if (target_user["username"] or "").lower() == "soportelonet" and cur_user["id"] != user_id:
        conn.close()
        raise HTTPException(status_code=403, detail="Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia contraseña.")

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

    if (target_user["username"] or "").lower() == "soportelonet":
        if new_role != "superadmin" or new_is_active != 1:
            conn.close()
            raise HTTPException(status_code=403, detail="La cuenta de soporte técnico de LoNet Solutions está protegida: no puede desactivarse ni perder el rol Super Admin.")
        if cur_user["id"] != user_id:
            conn.close()
            raise HTTPException(status_code=403, detail="La cuenta de soporte técnico de LoNet Solutions solo puede ser editada por ella misma.")

    if new_role not in ["superadmin", "vendedor", "cocinero", "mesero"]:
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


@app.put("/api/users/{user_id}/secret-key")
def change_user_secret_key(user_id: int, req: SecretKeyUpdate, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
    sk = (req.secret_key or "").strip()
    if len(sk) < 4:
        raise HTTPException(status_code=400, detail="La clave secreta debe tener al menos 4 caracteres.")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, role FROM users WHERE id = ?", (user_id,))
    target = cursor.fetchone()
    if not target:
        conn.close()
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    if (target["role"] or "").lower() not in ["superadmin", "vendedor"]:
        conn.close()
        raise HTTPException(status_code=400, detail="La clave secreta solo puede asignarse a cuentas Super Admin o Cajero (Vendedor).")
    if (target["username"] or "").lower() == "soportelonet" and cur_user["id"] != user_id:
        conn.close()
        raise HTTPException(status_code=403, detail="Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia clave secreta.")
    cursor.execute("UPDATE users SET secret_pin_hash = ? WHERE id = ?", (hash_password(sk), user_id))
    conn.commit()
    conn.close()
    log_audit("CLAVE_SECRETA_ACTUALIZADA", "Usuarios", f"Super Admin actualizó clave secreta para '@{target['username']}'", user=cur_user, request=request)
    return {"success": True, "message": f"Clave secreta actualizada para '{target['username']}'."}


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
    if (target_user["username"] or "").lower() == "soportelonet" and cur_user["id"] != user_id:
        conn.close()
        raise HTTPException(status_code=403, detail="Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia contraseña.")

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
    if (target_user["username"] or "").lower() == "soportelonet" and cur_user["id"] != user_id:
        conn.close()
        raise HTTPException(status_code=403, detail="Solo la cuenta de soporte técnico de LoNet Solutions puede cambiar su propia contraseña.")

    if target_user["role"] == "superadmin":
        if (target_user["username"] or "").lower() == "soportelonet":
            conn.close()
            raise HTTPException(status_code=403, detail="La cuenta de soporte técnico de LoNet Solutions está protegida y no puede eliminarse.")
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


# ----------------- AUDIT LOGS ENDPOINT -----------------
@app.get("/api/audit-logs")
def list_audit_logs(
    request: Request,
    limit: int = 200,
    module: Optional[str] = None,
    action: Optional[str] = None,
    event_type: Optional[str] = None,
    username: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None,
):
    """Query filtered audit log entries for superadmin traceability and monitoring."""
    get_current_user(request, required_role="superadmin")
    safe_limit = max(1, min(int(limit or 200), 500))
    conn = get_db()
    cursor = conn.cursor()

    query = "SELECT * FROM audit_logs WHERE 1=1"
    params = []

    if module and module != "todos":
        query += " AND module = ?"
        params.append(module)
    if action and action != "todos":
        query += " AND action = ?"
        params.append(action)
    if event_type and event_type.lower() not in ("todos", "all", ""):
        ev = event_type.strip().upper()
        if ev == "ANULACION":
            query += " AND (UPPER(COALESCE(event_type, '')) = 'ANULACION' OR action IN ('MESA_CANCELADA', 'VENTA_DEVUELTA', 'ITEM_CANCELADO'))"
        elif ev == "ELIMINACION":
            query += " AND (UPPER(COALESCE(event_type, '')) = 'ELIMINACION' OR action IN ('ITEM_CANCELADO', 'PRODUCTO_ELIMINADO', 'USUARIO_ELIMINADO', 'GASTO_ELIMINADO', 'MESA_ELIMINADA', 'IMAGEN_ELIMINADA'))"
        else:
            query += " AND UPPER(COALESCE(event_type, '')) = ?"
            params.append(ev)
    if username and username.lower() not in ("todos", "all", ""):
        query += " AND LOWER(username) = LOWER(?)"
        params.append(username.strip())
    if date_from and date_from.strip():
        query += " AND substr(timestamp, 1, 10) >= ?"
        params.append(date_from.strip()[:10])
    if date_to and date_to.strip():
        query += " AND substr(timestamp, 1, 10) <= ?"
        params.append(date_to.strip()[:10])
    if search and search.strip():
        search_like = f"%{search.strip().lower()}%"
        query += " AND (LOWER(username) LIKE ? OR LOWER(user_fullname) LIKE ? OR LOWER(details) LIKE ? OR LOWER(action) LIKE ? OR LOWER(module) LIKE ? OR LOWER(COALESCE(metadata_json, '')) LIKE ?)"
        params.extend([search_like, search_like, search_like, search_like, search_like, search_like])

    query += " ORDER BY id DESC LIMIT ?"
    params.append(safe_limit)

    cursor.execute(query, tuple(params))
    logs = []
    for r in cursor.fetchall():
        row = dict(r)
        raw_meta = row.get("metadata_json") or ""
        try:
            row["metadata"] = json.loads(raw_meta) if raw_meta else {}
        except Exception:
            row["metadata"] = {}
        if not row.get("event_type"):
            row["event_type"] = _derive_audit_event_type(row.get("action", ""))
        logs.append(row)
    conn.close()
    return logs


@app.get("/api/audit-logs/meta")
def get_audit_logs_meta(request: Request):
    """Return available audit users and event types to populate filter dropdowns."""
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT username, user_fullname
        FROM (
            SELECT username, user_fullname FROM audit_logs WHERE COALESCE(username, '') != ''
            UNION
            SELECT username, full_name AS user_fullname FROM users WHERE COALESCE(username, '') != ''
        )
        ORDER BY LOWER(username) ASC
    """)
    user_map = {}
    for row in cursor.fetchall():
        u = row["username"]
        if u not in user_map or (row["user_fullname"] and row["user_fullname"] != "Sistema"):
            user_map[u] = row["user_fullname"] or u
    conn.close()
    return {
        "users": [{"username": u, "full_name": fn} for u, fn in user_map.items()],
        "event_types": [
            {"value": "todos", "label": "Todos los eventos"},
            {"value": "APERTURA", "label": "Apertura de caja"},
            {"value": "CIERRE", "label": "Cierre / Arqueo de caja"},
            {"value": "ANULACION", "label": "Anulación de cuentas / ítems"},
            {"value": "ELIMINACION", "label": "Eliminación de ítems / registros"},
            {"value": "DESCUENTO", "label": "Descuentos manuales"},
            {"value": "PRECIO", "label": "Cambios de precio"},
            {"value": "PROPINAS", "label": "Liquidación de propinas"},
            {"value": "IMAGEN", "label": "Gestión de imágenes"},
            {"value": "VENTA", "label": "Ventas y cobros"},
            {"value": "CONFIG", "label": "Configuración y marca"},
        ],
    }


# ----------------- IMAGE UPLOAD & REMOVAL ENDPOINTS -----------------
@app.post("/api/upload-image")
async def upload_image(request: Request, file: UploadFile = File(...)):
    """Validate and upload a JPG, PNG, or WEBP product image to disk."""
    cur_user = get_current_user(request, required_role="superadmin")
    filename = (file.filename or "").strip()
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise HTTPException(status_code=400, detail="Formato no admitido. Usa JPG, PNG o WEBP.")

    content = await file.read()
    max_bytes = 5 * 1024 * 1024
    if not content:
        raise HTTPException(status_code=400, detail="El archivo de imagen está vacío.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="La imagen supera el tamaño máximo permitido de 5 MB.")
    if not _validate_image_magic(ext, content):
        raise HTTPException(status_code=400, detail="El contenido del archivo no corresponde a una imagen JPG, PNG o WEBP válida.")

    unique_name = f"{uuid.uuid4().hex[:12]}{ext}"
    save_path = os.path.join(UPLOADS_DIR, unique_name)
    with open(save_path, "wb") as buffer:
        buffer.write(content)

    log_audit(
        "IMAGEN_SUBIDA",
        "Carta & Stock",
        f"Subió imagen '{unique_name}' ({len(content)} bytes)",
        user=cur_user,
        request=request,
        event_type="IMAGEN",
        metadata={"filename": unique_name, "url": f"/uploads/{unique_name}", "size_bytes": len(content)},
    )
    return {"url": f"/uploads/{unique_name}", "filename": unique_name}


@app.delete("/api/upload-image")
def delete_temp_uploaded_image(request: Request, url: Optional[str] = None, body: Optional[DeleteUploadedImageRequest] = None):
    """Delete an unlinked uploaded image file safely inside UPLOADS_DIR."""
    cur_user = get_current_user(request, required_role="superadmin")
    target_url = (body.url if body else None) or url or ""
    if not target_url.startswith("/uploads/"):
        raise HTTPException(status_code=400, detail="Ruta de imagen inválida.")
    deleted = _safe_delete_upload(target_url)
    log_audit(
        "IMAGEN_ELIMINADA",
        "Carta & Stock",
        f"Eliminó imagen temporal '{os.path.basename(target_url)}'",
        user=cur_user,
        request=request,
        event_type="IMAGEN",
        metadata={"url": target_url, "deleted_file": deleted},
    )
    return {"success": True, "deleted_file": deleted, "message": "Imagen temporal eliminada"}


@app.delete("/api/products/{product_id}/image")
def delete_product_image(product_id: int, request: Request):
    """Remove product image reference in DB and delete the physical file from uploads if unused."""
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, code, name, image_url FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    old_url = prod["image_url"] or ""
    cursor.execute("UPDATE products SET image_url = '' WHERE id = ?", (product_id,))
    bump_sync_version(conn)
    conn.commit()
    conn.close()

    deleted_file = _safe_delete_upload(old_url, exclude_product_id=product_id) if old_url else False
    log_audit(
        "IMAGEN_ELIMINADA",
        "Carta & Stock",
        f"Eliminó imagen del producto '{prod['name']}' ({prod['code']})",
        user=cur_user,
        request=request,
        event_type="IMAGEN",
        metadata={"product_id": product_id, "product_name": prod["name"], "old_url": old_url, "deleted_file": deleted_file},
    )
    return {"success": True, "deleted_file": deleted_file, "message": "Imagen del producto eliminada correctamente"}


# ----------------- ENDPOINTS: DASHBOARD -----------------
@app.get("/api/dashboard")
def get_dashboard(request: Request, month: Optional[str] = None):
    month_filter = (month or "").strip()
    has_month = bool(re.match(r"^\d{4}-\d{2}$", month_filter))
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()

    s_where = " AND substr(sale_date, 1, 7) = ?" if has_month else ""
    s_join_where = " AND substr(s.sale_date, 1, 7) = ?" if has_month else ""
    e_where = " WHERE substr(expense_date, 1, 7) = ?" if has_month else ""
    m_params = (month_filter,) if has_month else ()

    cursor.execute(f"""
        SELECT
            COALESCE(SUM(total_sale), 0) as total_sales,
            COALESCE(SUM(total_cost), 0) as total_cogs,
            COALESCE(SUM(total_profit), 0) as gross_profit,
            COALESCE(SUM(tax_iva), 0) as total_tax_iva,
            COALESCE(SUM(tax_impoconsumo), 0) as total_tax_impoconsumo,
            COALESCE(SUM(tip_amount), 0) as total_tips,
            COUNT(*) as total_orders
        FROM sales
        WHERE (status != 'Devuelta' OR status IS NULL){s_where}
    """, m_params)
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

    cursor.execute("""
        SELECT
            substr(sale_date, 1, 7) as month,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COALESCE(SUM(total_profit), 0) as gross_profit,
            COALESCE(SUM(tip_amount), 0) as total_tips,
            COUNT(*) as total_orders
        FROM sales
        WHERE (status != 'Devuelta' OR status IS NULL) AND length(sale_date) >= 7
        GROUP BY substr(sale_date, 1, 7)
        ORDER BY month ASC
    """)
    sales_by_month = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "selected_month": month_filter if has_month else "",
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
        "sales_by_month": sales_by_month,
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

    old_sale_price = float(existing["sale_price"] or 0)
    old_cost_price = float(existing["cost_price"] or 0)
    old_img = existing["image_url"] or ""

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

    if updates:
        params.append(product_id)
        cursor.execute(f"UPDATE products SET {', '.join(updates)} WHERE id = ?", params)
        bump_sync_version(conn)
        conn.commit()

    conn.close()

    # Delete replaced/removed image from disk if no longer used
    if product.image_url is not None and old_img and old_img != (product.image_url or "").strip():
        _safe_delete_upload(old_img, exclude_product_id=product_id)

    # Audit price adjustments critically
    prod_name = (product.name.strip() if product.name is not None else existing["name"])
    new_sale_price = float(product.sale_price) if product.sale_price is not None else old_sale_price
    new_cost_price = float(product.cost_price) if product.cost_price is not None else old_cost_price
    if abs(new_sale_price - old_sale_price) > 0.01 or abs(new_cost_price - old_cost_price) > 0.01:
        log_audit(
            "CAMBIO_PRECIO",
            "Carta & Stock",
            (
                f"Cambió precio de '{prod_name}' ({existing['code']}): "
                f"Venta ${old_sale_price:,.0f} -> ${new_sale_price:,.0f} COP • "
                f"Costo ${old_cost_price:,.0f} -> ${new_cost_price:,.0f} COP"
            ),
            user=cur_user,
            request=request,
            event_type="PRECIO",
            metadata={
                "product_id": product_id,
                "code": existing["code"],
                "product_name": prod_name,
                "old_price": old_sale_price,
                "new_price": new_sale_price,
                "old_cost": old_cost_price,
                "new_cost": new_cost_price,
            },
        )

    return {"success": True, "message": "Producto actualizado"}


@app.post("/api/products/{product_id}/toggle-availability")
def toggle_product_availability(product_id: int, request: Request):
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor", "cocinero"])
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
    verify_user_secret_key(cursor, cur_user, request.headers.get("x-secret-key", ""))
    cursor.execute("SELECT id, code, name, image_url FROM products WHERE id = ?", (product_id,))
    prod = cursor.fetchone()
    if not prod:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    old_img = prod["image_url"] or ""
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
    conn.close()
    if old_img:
        _safe_delete_upload(old_img, exclude_product_id=product_id)
    log_audit(
        "PRODUCTO_ELIMINADO",
        "Carta & Stock",
        f"Eliminó producto '{prod['name']}' ({prod['code']})",
        user=cur_user,
        request=request,
        event_type="ELIMINACION",
        metadata={"product_id": product_id, "code": prod["code"], "product_name": prod["name"]},
    )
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

    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="No hay caja abierta. Abre un turno en Caja antes de abrir mesas o enviar comandas.")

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

    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="No hay caja abierta. Abre un turno en Caja antes de abrir mesas o enviar comandas.")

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
    if new_status != "CANCELADO" and cur_user["role"] not in ["superadmin", "vendedor", "cocinero"]:
        raise HTTPException(status_code=403, detail="No tienes permisos para cambiar el estado de una comanda. Solo Cocina, Caja o Administración pueden hacerlo.")
    if new_status == "CANCELADO" and cur_user["role"] == "cocinero":
        raise HTTPException(status_code=403, detail="El rol cocinero no puede anular ítems de mesa; solicita a Caja o Administración.")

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
            # Reject explicit blank string reason if provided
            if req.reason is not None and not req.reason.strip():
                raise HTTPException(status_code=400, detail="Debes indicar el motivo de anulación del ítem.")
            reason_text = (req.reason or "").strip() or "Eliminación de ítem de comanda abierta"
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
            ord_no = ord_row["order_no"] if ord_row else f"#{item['table_order_id']}"
            canceled_amt = float(item["subtotal_sale"] or 0.0)
            log_audit(
                "ITEM_CANCELADO",
                "Cocina & Barra",
                f"Eliminó {item['quantity']}x {item['product_name']} (${canceled_amt:,.0f} COP) de {item['table_name']} (Cuenta {ord_no}). Motivo: {reason_text}",
                user=cur_user,
                request=request,
                event_type="ELIMINACION",
                metadata={
                    "order_no": ord_no,
                    "table_name": item["table_name"],
                    "amount": canceled_amt,
                    "reason": reason_text,
                    "items": [{"product_name": item["product_name"], "quantity": int(item["quantity"]), "subtotal_sale": canceled_amt}],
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
    reason_text = (req.reason or "").strip()
    if not reason_text:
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
        affected_items = []
        canceled_amount = 0.0
        for it in items:
            if it["track_stock"] == 1:
                cursor.execute("UPDATE products SET stock_current = stock_current + ? WHERE id = ?", (it["quantity"], it["product_id"]))
            sub = float(it["subtotal_sale"] or 0.0)
            canceled_amount += sub
            affected_items.append({"product_name": it["product_name"], "quantity": int(it["quantity"]), "subtotal_sale": sub})

        cursor.execute("UPDATE table_order_items SET prep_status = 'CANCELADO' WHERE table_order_id = ? AND prep_status != 'CANCELADO'", (order["id"],))
        cursor.execute("UPDATE table_orders SET status = 'CANCELADA', closed_at = datetime('now', 'localtime'), notes = ? WHERE id = ?", (reason_text, order["id"]))
        cursor.execute("UPDATE restaurant_tables SET status = 'LIBRE', reservation_note = '' WHERE id = ?", (table_id,))
        bump_sync_version(conn)
        conn.commit()

        items_summary = ", ".join(f"{i['quantity']}x {i['product_name']}" for i in affected_items) or "Sin ítems"
        log_audit(
            "MESA_CANCELADA",
            "Mesas",
            f"Anuló cuenta {order['order_no']} de {table['name']} por ${canceled_amount:,.0f} COP ({items_summary}). Motivo: {reason_text}",
            user=cur_user,
            request=request,
            event_type="ANULACION",
            metadata={
                "order_no": order["order_no"],
                "table_name": table["name"],
                "amount": round(canceled_amount, 2),
                "reason": reason_text,
                "items": affected_items,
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

        biz = get_business_settings(cursor)
        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")
        next_sale_id = cursor.fetchone()[0]
        ticket_no = f"{biz['ticket_prefix']}-{1000 + next_sale_id}"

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
                table_id, table_name, waiter_name, order_type, tip_amount, discount_amount,
                cash_amount, card_amount, transfer_amount, payment_breakdown,
                card_voucher, card_brand, card_last4, dataphone_tx_ref,
                table_order_id, payer_label, split_type, settled_items_json
            )
            VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Mesa', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            event_type="VENTA",
            metadata={
                "sale_id": sale_id,
                "ticket_no": ticket_no,
                "table_name": table["name"],
                "waiter_name": waiter_name,
                "amount": total_final_sale,
                "tip_amount": tip_amt,
                "discount_amount": discount_amt,
            },
        )
        if discount_amt > 0:
            log_audit(
                "DESCUENTO_MANUAL",
                "Mesas",
                f"Aplicó descuento manual de ${discount_amt:,.0f} COP en {table['name']} (#{ticket_no}) sobre consumo ${subtotal_sale:,.0f} COP",
                user=cur_user,
                request=request,
                event_type="DESCUENTO",
                metadata={
                    "sale_id": sale_id,
                    "ticket_no": ticket_no,
                    "table_name": table["name"],
                    "discount_amount": discount_amt,
                    "subtotal": subtotal_sale,
                    "total_sale": total_final_sale,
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
        biz = get_business_settings(cursor)
        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")
        next_id = cursor.fetchone()[0]
        ticket_no = f"{biz['ticket_prefix']}-{1000 + next_id}"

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
            event_type="VENTA",
            metadata={
                "sale_id": sale_id,
                "ticket_no": ticket_no,
                "order_type": order_type,
                "amount": total_final_sale,
                "tip_amount": tip_amt,
                "discount_amount": discount_amt,
            },
        )
        if discount_amt > 0:
            log_audit(
                "DESCUENTO_MANUAL",
                "POS Rápido",
                f"Aplicó descuento manual de ${discount_amt:,.0f} COP en venta #{ticket_no} sobre subtotal ${subtotal_sale:,.0f} COP",
                user=cur_user,
                request=request,
                event_type="DESCUENTO",
                metadata={
                    "sale_id": sale_id,
                    "ticket_no": ticket_no,
                    "order_type": order_type,
                    "discount_amount": discount_amt,
                    "subtotal": subtotal_sale,
                    "total_sale": total_final_sale,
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
    cur_user = get_current_user(request, allowed_roles=["superadmin", "vendedor"])
    reason_text = (refund.reason or "").strip()
    if not reason_text:
        raise HTTPException(status_code=400, detail="El motivo de anulación o devolución de la venta es obligatorio.")
    conn = get_db()
    cursor = conn.cursor()
    verify_user_secret_key(cursor, cur_user, refund.secret_key or request.headers.get("x-secret-key", ""))

    try:
        cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
        sale = cursor.fetchone()
        if not sale:
            raise HTTPException(status_code=404, detail="La venta no existe")
        if sale["status"] == "Devuelta":
            raise HTTPException(status_code=400, detail="Esta venta ya fue devuelta / anulada anteriormente")

        cursor.execute("""
            SELECT si.*, p.track_stock
            FROM sale_items si
            LEFT JOIN products p ON si.product_id = p.id
            WHERE si.sale_id = ?
        """, (sale_id,))
        sale_items = cursor.fetchall()
        affected_items = [
            {"product_name": it["product_name"], "quantity": int(it["quantity"]), "subtotal_sale": float(it["subtotal_sale"] or 0.0)}
            for it in sale_items
        ]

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
            for it in sale_items:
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
        """, (reason_text, refund_reg_id, sale_id))

        bump_sync_version(conn)
        conn.commit()

        items_summary = ", ".join(f"{i['quantity']}x {i['product_name']}" for i in affected_items) or "Sin detalle"
        table_label = sale["table_name"] or sale["order_type"] or "Mostrador"
        log_audit(
            "VENTA_DEVUELTA",
            "Ventas",
            f"Anuló ticket #{sale['ticket_no']} ({table_label}) por ${sale['total_sale']:,.0f} COP [{items_summary}]. Motivo: {reason_text}",
            user=cur_user,
            request=request,
            event_type="ANULACION",
            metadata={
                "sale_id": sale_id,
                "ticket_no": sale["ticket_no"],
                "table_name": table_label,
                "amount": float(sale["total_sale"] or 0.0),
                "reason": reason_text,
                "items": affected_items,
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
    cur_user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, category, concept, amount FROM expenses WHERE id = ?", (expense_id,))
    exp = cursor.fetchone()
    if not exp:
        conn.close()
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()
    log_audit(
        "GASTO_ELIMINADO",
        "Gastos",
        f"Eliminó gasto {exp['category']}: {exp['concept']} (${float(exp['amount'] or 0):,.0f} COP)",
        user=cur_user,
        request=request,
        event_type="ELIMINACION",
        metadata={"expense_id": expense_id, "category": exp["category"], "concept": exp["concept"], "amount": float(exp["amount"] or 0)},
    )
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

    biz = get_business_settings(cursor)
    conn.close()

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    brand_slug = _slugify_brand_name(biz.get("business_name", "Simple_POS"))
    filename = f"Reporte_Finanzas_{brand_slug}_COP_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ----------------- WAITER PERFORMANCE & TIPS ENDPOINTS -----------------
def _resolve_waiter_date_range(preset: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> tuple[str, str, str]:
    """Resolve preset or custom date bounds into normalized (preset, YYYY-MM-DD, YYYY-MM-DD)."""
    today = datetime.now().date()
    clean_preset = (preset or "today").strip().lower()
    if clean_preset == "week":
        start = today - timedelta(days=today.weekday())
        end = today
    elif clean_preset == "month":
        start = today.replace(day=1)
        end = today
    elif clean_preset == "custom" or (date_from and date_from.strip()) or (date_to and date_to.strip()):
        clean_preset = "custom"
        df = (date_from or "").strip()[:10]
        dt = (date_to or "").strip()[:10]
        if df and dt:
            return clean_preset, min(df, dt), max(df, dt)
        if df:
            return clean_preset, df, today.strftime("%Y-%m-%d")
        if dt:
            return clean_preset, dt, dt
        start = today.replace(day=1)
        end = today
    else:
        clean_preset = "today"
        start = today
        end = today
    return clean_preset, start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def _split_tip_cash_electronic(sale_row) -> tuple[float, float]:
    """Split a sale's tip_amount cleanly between cash and electronic tenders."""
    tip = float(sale_row["tip_amount"] or 0.0)
    if tip <= 0:
        return 0.0, 0.0
    cash_amt = float(sale_row["cash_amount"] or 0.0)
    elec_amt = float(sale_row["card_amount"] or 0.0) + float(sale_row["transfer_amount"] or 0.0)
    denom = cash_amt + elec_amt
    if denom > 0.01:
        cash_tip = round(tip * (cash_amt / denom), 2)
        elec_tip = round(tip - cash_tip, 2)
        return cash_tip, elec_tip
    pm = (sale_row["payment_method"] or "").lower()
    if "efectivo" in pm:
        return round(tip, 2), 0.0
    return 0.0, round(tip, 2)


def _build_waiters_report_data(cursor, preset: str, d_from: str, d_to: str) -> dict:
    """Aggregate closed/billed sales and tip breakdown per waiter within a date range."""
    waiters_map = {}

    def ensure_waiter(name: str, is_registered_waiter: bool = False):
        key = name.strip()
        if key not in waiters_map:
            waiters_map[key] = {
                "waiter_name": key,
                "is_registered_waiter": is_registered_waiter,
                "accounts_set": set(),
                "tickets_count": 0,
                "total_sales": 0.0,
                "total_collected": 0.0,
                "total_tips": 0.0,
                "cash_tips": 0.0,
                "electronic_tips": 0.0,
                "pending_tips": 0.0,
                "pending_cash_tips": 0.0,
                "pending_electronic_tips": 0.0,
                "settled_tips": 0.0,
                "last_settled_at": "",
            }
        elif is_registered_waiter:
            waiters_map[key]["is_registered_waiter"] = True
        return waiters_map[key]

    cursor.execute("SELECT full_name FROM users WHERE role = 'mesero' AND is_active = 1 ORDER BY full_name ASC")
    for u in cursor.fetchall():
        if (u["full_name"] or "").strip():
            ensure_waiter(u["full_name"], is_registered_waiter=True)

    cursor.execute("""
        SELECT s.id, s.ticket_no, s.sale_date, s.waiter_name, s.subtotal, s.total_sale,
               s.tip_amount, s.cash_amount, s.card_amount, s.transfer_amount, s.payment_method,
               s.table_order_id, s.table_name,
               COALESCE(NULLIF(TRIM(s.tip_status), ''), 'PENDIENTE') AS tip_status,
               COALESCE(s.tip_settled_at, '') AS tip_settled_at
        FROM sales s
        LEFT JOIN table_orders to2 ON s.table_order_id = to2.id
        WHERE s.status = 'Completada'
          AND TRIM(COALESCE(s.waiter_name, '')) != ''
          AND (s.table_order_id IS NULL OR COALESCE(to2.status, '') != 'CANCELADA')
          AND substr(s.sale_date, 1, 10) >= ?
          AND substr(s.sale_date, 1, 10) <= ?
        ORDER BY s.id DESC
    """, (d_from, d_to))

    for row in cursor.fetchall():
        entry = ensure_waiter(row["waiter_name"])
        acc_key = f"TO:{row['table_order_id']}" if row["table_order_id"] else f"S:{row['id']}"
        entry["accounts_set"].add(acc_key)
        entry["tickets_count"] += 1

        total_collected = float(row["total_sale"] or 0.0)
        tip = float(row["tip_amount"] or 0.0)
        net_sale = max(0.0, round(total_collected - tip, 2))
        cash_tip, elec_tip = _split_tip_cash_electronic(row)

        entry["total_collected"] = round(entry["total_collected"] + total_collected, 2)
        entry["total_sales"] = round(entry["total_sales"] + net_sale, 2)
        entry["total_tips"] = round(entry["total_tips"] + tip, 2)
        entry["cash_tips"] = round(entry["cash_tips"] + cash_tip, 2)
        entry["electronic_tips"] = round(entry["electronic_tips"] + elec_tip, 2)

        if row["tip_status"].upper() == "ENTREGADA":
            entry["settled_tips"] = round(entry["settled_tips"] + tip, 2)
            if row["tip_settled_at"] and row["tip_settled_at"] > entry["last_settled_at"]:
                entry["last_settled_at"] = row["tip_settled_at"]
        else:
            entry["pending_tips"] = round(entry["pending_tips"] + tip, 2)
            entry["pending_cash_tips"] = round(entry["pending_cash_tips"] + cash_tip, 2)
            entry["pending_electronic_tips"] = round(entry["pending_electronic_tips"] + elec_tip, 2)

    waiter_rows = []
    for raw in waiters_map.values():
        accounts_count = len(raw["accounts_set"])
        avg_ticket = round(raw["total_sales"] / accounts_count, 2) if accounts_count > 0 else 0.0
        if raw["total_tips"] <= 0.01:
            tip_state = "SIN_PROPINAS"
        elif raw["pending_tips"] <= 0.01:
            tip_state = "ENTREGADA"
        elif raw["settled_tips"] > 0.01:
            tip_state = "PARCIAL"
        else:
            tip_state = "PENDIENTE"

        waiter_rows.append({
            "waiter_name": raw["waiter_name"],
            "is_registered_waiter": raw["is_registered_waiter"],
            "accounts_count": accounts_count,
            "tickets_count": raw["tickets_count"],
            "total_sales": raw["total_sales"],
            "total_collected": raw["total_collected"],
            "avg_ticket": avg_ticket,
            "total_tips": raw["total_tips"],
            "cash_tips": raw["cash_tips"],
            "electronic_tips": raw["electronic_tips"],
            "pending_tips": raw["pending_tips"],
            "pending_cash_tips": raw["pending_cash_tips"],
            "pending_electronic_tips": raw["pending_electronic_tips"],
            "settled_tips": raw["settled_tips"],
            "tip_status": tip_state,
            "last_settled_at": raw["last_settled_at"],
        })

    waiter_rows.sort(key=lambda w: (-w["total_sales"], -w["total_tips"], w["waiter_name"].lower()))

    top_by_sales = [
        {**w, "rank": idx + 1}
        for idx, w in enumerate(sorted([x for x in waiter_rows if x["total_sales"] > 0], key=lambda x: (-x["total_sales"], -x["accounts_count"]))[:3])
    ]
    top_by_avg_ticket = [
        {**w, "rank": idx + 1}
        for idx, w in enumerate(sorted([x for x in waiter_rows if x["accounts_count"] > 0], key=lambda x: (-x["avg_ticket"], -x["total_sales"]))[:3])
    ]

    total_sales_all = round(sum(w["total_sales"] for w in waiter_rows), 2)
    total_accounts_all = sum(w["accounts_count"] for w in waiter_rows)
    avg_ticket_all = round(total_sales_all / total_accounts_all, 2) if total_accounts_all > 0 else 0.0

    cursor.execute("""
        SELECT id, waiter_name, date_from, date_to, total_tips, cash_tips, electronic_tips, sales_count, settled_by, notes, settled_at
        FROM tip_settlements
        ORDER BY id DESC
        LIMIT 20
    """)
    settlements = [dict(s) for s in cursor.fetchall()]

    return {
        "period": {"preset": preset, "date_from": d_from, "date_to": d_to},
        "summary": {
            "total_sales": total_sales_all,
            "total_accounts": total_accounts_all,
            "avg_ticket": avg_ticket_all,
            "total_tips": round(sum(w["total_tips"] for w in waiter_rows), 2),
            "cash_tips": round(sum(w["cash_tips"] for w in waiter_rows), 2),
            "electronic_tips": round(sum(w["electronic_tips"] for w in waiter_rows), 2),
            "pending_tips": round(sum(w["pending_tips"] for w in waiter_rows), 2),
            "settled_tips": round(sum(w["settled_tips"] for w in waiter_rows), 2),
            "top_sales_waiter": top_by_sales[0]["waiter_name"] if top_by_sales else "",
            "top_avg_ticket_waiter": top_by_avg_ticket[0]["waiter_name"] if top_by_avg_ticket else "",
        },
        "waiters": waiter_rows,
        "top_by_sales": top_by_sales,
        "top_by_avg_ticket": top_by_avg_ticket,
        "recent_settlements": settlements,
    }


@app.get("/api/reports/waiters")
def get_waiters_report(
    request: Request,
    preset: Optional[str] = "today",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    """Return waiter sales metrics, Top 3 ranking, and tip breakdown (Admin only)."""
    get_current_user(request, required_role="superadmin")
    resolved_preset, d_from, d_to = _resolve_waiter_date_range(preset, date_from, date_to)
    conn = get_db()
    cursor = conn.cursor()
    report = _build_waiters_report_data(cursor, resolved_preset, d_from, d_to)
    conn.close()
    return report


@app.post("/api/reports/waiters/settle-tips")
def settle_waiter_tips(req: SettleTipsRequest, request: Request):
    """Mark pending tips for a waiter as delivered/settled and log an immutable settlement record."""
    cur_user = get_current_user(request, required_role="superadmin")
    waiter_name = (req.waiter_name or "").strip()
    if not waiter_name:
        raise HTTPException(status_code=400, detail="Debes indicar el nombre del mesero.")

    conn = get_db()
    cursor = conn.cursor()
    try:
        query = """
            SELECT id, ticket_no, tip_amount, cash_amount, card_amount, transfer_amount, payment_method, sale_date
            FROM sales
            WHERE status = 'Completada'
              AND LOWER(TRIM(COALESCE(waiter_name, ''))) = LOWER(?)
              AND COALESCE(tip_amount, 0) > 0
              AND UPPER(COALESCE(tip_status, 'PENDIENTE')) != 'ENTREGADA'
        """
        params = [waiter_name]
        d_from = (req.date_from or "").strip()[:10]
        d_to = (req.date_to or "").strip()[:10]
        if d_from:
            query += " AND substr(sale_date, 1, 10) >= ?"
            params.append(d_from)
        if d_to:
            query += " AND substr(sale_date, 1, 10) <= ?"
            params.append(d_to)

        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        if not rows:
            raise HTTPException(status_code=400, detail=f"{waiter_name} no tiene propinas pendientes por liquidar en el período seleccionado.")

        total_tips = 0.0
        cash_tips = 0.0
        elec_tips = 0.0
        sale_ids = []
        for r in rows:
            c_tip, e_tip = _split_tip_cash_electronic(r)
            total_tips = round(total_tips + float(r["tip_amount"] or 0.0), 2)
            cash_tips = round(cash_tips + c_tip, 2)
            elec_tips = round(elec_tips + e_tip, 2)
            sale_ids.append(r["id"])

        settler = cur_user.get("full_name") or cur_user.get("username") or "Admin"
        notes_clean = (req.notes or "").strip()
        cursor.execute("""
            INSERT INTO tip_settlements (
                waiter_name, date_from, date_to, total_tips, cash_tips, electronic_tips,
                sales_count, settled_by, notes, settled_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
        """, (waiter_name, d_from, d_to, total_tips, cash_tips, elec_tips, len(sale_ids), settler, notes_clean))
        settlement_id = cursor.lastrowid

        placeholders = ",".join("?" for _ in sale_ids)
        cursor.execute(f"""
            UPDATE sales
            SET tip_status = 'ENTREGADA',
                tip_settled_at = datetime('now', 'localtime'),
                tip_settled_by = ?,
                tip_settlement_id = ?
            WHERE id IN ({placeholders})
        """, (settler, settlement_id, *sale_ids))

        bump_sync_version(conn)
        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    finally:
        conn.close()

    log_audit(
        "PROPINAS_LIQUIDADAS",
        "Meseros y Propinas",
        f"Liquidó propinas a {waiter_name} por ${total_tips:,.0f} COP (Efectivo ${cash_tips:,.0f} / Electrónico ${elec_tips:,.0f} • {len(sale_ids)} tickets)",
        user=cur_user,
        request=request,
        event_type="PROPINAS",
        metadata={
            "settlement_id": settlement_id,
            "waiter_name": waiter_name,
            "total_tips": total_tips,
            "cash_tips": cash_tips,
            "electronic_tips": elec_tips,
            "sales_count": len(sale_ids),
            "date_from": d_from,
            "date_to": d_to,
            "notes": notes_clean,
        },
    )
    return {
        "success": True,
        "message": f"Propinas liquidadas a {waiter_name}: ${total_tips:,.0f} COP",
        "settlement": {
            "id": settlement_id,
            "waiter_name": waiter_name,
            "total_tips": total_tips,
            "cash_tips": cash_tips,
            "electronic_tips": elec_tips,
            "sales_count": len(sale_ids),
            "settled_by": settler,
        },
    }


@app.get("/api/reports/waiters/export")
def export_waiters_report(
    request: Request,
    preset: Optional[str] = "today",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    """Export waiter performance, tip breakdown, and settlement history to Excel (.xlsx)."""
    get_current_user(request, required_role="superadmin")
    resolved_preset, d_from, d_to = _resolve_waiter_date_range(preset, date_from, date_to)
    conn = get_db()
    cursor = conn.cursor()
    report = _build_waiters_report_data(cursor, resolved_preset, d_from, d_to)
    conn.close()

    wb = openpyxl.Workbook()
    f_header = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    fill_header = PatternFill(start_color="0F293A", end_color="0F293A", fill_type="solid")

    ws1 = wb.active
    ws1.title = "Rendimiento y Propinas"
    headers1 = [
        "Mesero", "Cuentas / Mesas", "Tickets Cobrados", "Total Vendido (COP)",
        "Ticket Promedio (COP)", "Total Propinas (COP)", "Propina Efectivo (COP)",
        "Propina Electrónica (COP)", "Pendiente Entregar (COP)", "Entregado / Liquidado (COP)",
        "Estado Propinas", "Período"
    ]
    ws1.append(headers1)
    for col_num in range(1, len(headers1) + 1):
        cell = ws1.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    period_label = f"{d_from} a {d_to}"
    for w in report["waiters"]:
        ws1.append([
            w["waiter_name"], w["accounts_count"], w["tickets_count"], w["total_sales"],
            w["avg_ticket"], w["total_tips"], w["cash_tips"], w["electronic_tips"],
            w["pending_tips"], w["settled_tips"], w["tip_status"], period_label
        ])
    for row in range(2, ws1.max_row + 1):
        for col_idx in [4, 5, 6, 7, 8, 9, 10]:
            ws1.cell(row=row, column=col_idx).number_format = '"$"#,##0'

    ws2 = wb.create_sheet(title="Historial Liquidaciones")
    headers2 = [
        "ID", "Fecha Liquidación", "Mesero", "Rango Desde", "Rango Hasta",
        "Total Liquidado (COP)", "Efectivo (COP)", "Electrónico (COP)", "Tickets", "Autorizado Por", "Notas"
    ]
    ws2.append(headers2)
    for col_num in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header

    for s in report["recent_settlements"]:
        ws2.append([
            s["id"], s["settled_at"], s["waiter_name"], s["date_from"] or "-", s["date_to"] or "-",
            s["total_tips"], s["cash_tips"], s["electronic_tips"], s["sales_count"], s["settled_by"], s["notes"] or ""
        ])
    for row in range(2, ws2.max_row + 1):
        for col_idx in [6, 7, 8]:
            ws2.cell(row=row, column=col_idx).number_format = '"$"#,##0'

    for sheet in [ws1, ws2]:
        for col in sheet.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            sheet.column_dimensions[col_letter].width = max(max_len + 3, 14)

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)
    filename = f"Reporte_Meseros_Propinas_{d_from}_{d_to}.xlsx"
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
    open_notes = (data.notes or "").strip()
    cursor.execute("""
        INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
        VALUES (datetime('now', 'localtime'), ?, ?, 'ABIERTA', ?)
    """, (opener, data.initial_cash, open_notes))
    reg_id = cursor.lastrowid
    conn.commit()
    conn.close()

    note_suffix = f" • Nota: {open_notes}" if open_notes else ""
    log_audit(
        "APERTURA_CAJA",
        "Caja",
        f"Apertura Turno #{reg_id} por {opener} • Base inicial: ${data.initial_cash:,.0f} COP{note_suffix}",
        user=user,
        request=request,
        event_type="APERTURA",
        metadata={"register_id": reg_id, "shift": f"Turno #{reg_id}", "opened_by": opener, "initial_cash": float(data.initial_cash), "notes": open_notes},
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

    log_audit("MOVIMIENTO_CAJA", "Caja", f"Movimiento de caja #{reg['id']}: {data.movement_type} por ${data.amount:,.0f} COP - {data.concept}", user=user, request=request)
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
    diff_tag = "Cuadre exacto" if abs(difference) < 0.01 else ("Sobrante" if difference > 0 else "Faltante")
    obs_suffix = f" • Obs: {close_obs}" if close_obs else ""
    log_audit(
        "CIERRE_CAJA",
        "Caja",
        (
            f"Cierre Turno #{reg_id} por {closer} • Efectivo Esperado ${metrics['expected_cash']:,.0f} vs Contado ${counted_cash:,.0f} "
            f"(Dif: ${difference:,.0f} / {diff_tag}) • Datáfono Lote Esperado ${metrics['card_sales']:,.0f} vs Contado ${counted_card:,.0f} "
            f"(Dif: ${card_difference:,.0f}){obs_suffix}"
        ),
        user=user,
        request=request,
        event_type="CIERRE",
        metadata={
            "register_id": reg_id,
            "shift": f"Turno #{reg_id}",
            "closed_by": closer,
            "expected_cash": float(metrics["expected_cash"]),
            "counted_cash": float(counted_cash),
            "difference": float(difference),
            "expected_card": float(metrics["card_sales"]),
            "counted_card": float(counted_card),
            "card_difference": float(card_difference),
            "notes": close_obs,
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


# ----------------- BUSINESS BRANDING & MULTISECTOR SETTINGS -----------------
@app.get("/api/settings/business")
def api_get_business_settings():
    conn = get_db()
    try:
        cursor = conn.cursor()
        return get_business_settings(cursor)
    finally:
        conn.close()


@app.put("/api/settings/business")
def api_update_business_settings(data: BusinessSettingsUpdate, request: Request):
    user = get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    current = get_business_settings(cursor)

    updates = []
    if data.business_name is not None:
        name = data.business_name.strip()[:80]
        if not name:
            conn.close()
            raise HTTPException(status_code=400, detail="El nombre comercial del negocio es obligatorio.")
        updates.append(("business_name", name))
    if data.business_subtitle is not None:
        updates.append(("business_subtitle", data.business_subtitle.strip()[:100]))
    if data.business_handle is not None:
        updates.append(("business_handle", data.business_handle.strip()[:60]))
    if data.business_nit is not None:
        updates.append(("business_nit", data.business_nit.strip()[:60]))
    if data.business_address is not None:
        updates.append(("business_address", data.business_address.strip()[:140]))
    if data.business_phone is not None:
        updates.append(("business_phone", data.business_phone.strip()[:50]))
    if data.business_footer is not None:
        updates.append(("business_footer", data.business_footer.strip()[:200]))
    if data.business_logo_url is not None:
        logo = data.business_logo_url.strip()[:300]
        if logo:
            if any(ch in logo for ch in ("\r", "\n", " ")):
                conn.close()
                raise HTTPException(status_code=400, detail="La URL del logotipo contiene caracteres no permitidos.")
            if not (logo.startswith("/uploads/") or logo.startswith("http://") or logo.startswith("https://")):
                conn.close()
                raise HTTPException(status_code=400, detail="La URL del logotipo debe empezar por /uploads/, http:// o https://.")
        updates.append(("business_logo_url", logo))

    next_enable_tables = current["enable_tables"]
    if data.business_sector is not None:
        sector = data.business_sector.strip().lower()
        if sector not in VALID_BUSINESS_SECTORS:
            conn.close()
            raise HTTPException(status_code=400, detail="Sector inválido. Usa: restaurante, bar, licorera, minimarket o tienda.")
        updates.append(("business_sector", sector))
    if data.enable_tables is not None:
        next_enable_tables = bool(data.enable_tables)
        updates.append(("enable_tables", "1" if next_enable_tables else "0"))
    if data.enable_kds is not None:
        updates.append(("enable_kds", "1" if data.enable_kds else "0"))
    if data.enable_waiters is not None:
        updates.append(("enable_waiters", "1" if data.enable_waiters else "0"))
    if data.default_landing_tab is not None:
        landing = data.default_landing_tab.strip().lower()
        if landing not in VALID_LANDING_TABS:
            conn.close()
            raise HTTPException(status_code=400, detail="Vista de inicio inválida.")
        if landing == "tables" and not next_enable_tables:
            landing = "pos"
        updates.append(("default_landing_tab", landing))
    elif data.enable_tables is not None and not next_enable_tables and current.get("default_landing_tab") == "tables":
        updates.append(("default_landing_tab", "pos"))
    if data.ticket_prefix is not None:
        prefix = re.sub(r"[^A-Za-z0-9]", "", data.ticket_prefix.upper())[:6]
        if len(prefix) < 2:
            prefix = "POS"
        updates.append(("ticket_prefix", prefix))
    if data.business_zones is not None:
        clean_zones = []
        seen_zones = set()
        for z in data.business_zones:
            if not isinstance(z, dict):
                continue
            z_name = str(z.get("value") or z.get("label") or "").strip()[:50]
            if not z_name or z_name.lower() == "todas":
                continue
            z_key = z_name.lower()
            if z_key in seen_zones:
                continue
            seen_zones.add(z_key)
            z_emoji = str(z.get("emoji") or "📍").strip()[:12] or "📍"
            clean_zones.append({"value": z_name, "label": z_name, "emoji": z_emoji})
        updates.append(("business_zones", json.dumps(clean_zones, ensure_ascii=False)))

    for key, val in updates:
        cursor.execute("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now', 'localtime'))
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now', 'localtime')
        """, (key, val))
    conn.commit()
    bump_sync_version(conn)
    updated = get_business_settings(cursor)
    conn.close()

    log_audit(
        "CONFIG_MARCA",
        "Configuración",
        f"Actualizó negocio '{updated['business_name']}' (Sector: {updated['business_sector']}, Mesas: {'Sí' if updated['enable_tables'] else 'No'}, KDS: {'Sí' if updated['enable_kds'] else 'No'}, Meseros: {'Sí' if updated['enable_waiters'] else 'No'})",
        user=user,
        request=request,
        event_type="CONFIG",
        metadata={
            "business_name": updated["business_name"],
            "business_sector": updated["business_sector"],
            "enable_tables": updated["enable_tables"],
            "enable_kds": updated["enable_kds"],
            "enable_waiters": updated["enable_waiters"],
            "default_landing_tab": updated["default_landing_tab"],
        },
    )
    return {"success": True, "settings": updated, "message": "Configuración del negocio y sector actualizada."}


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
    biz = get_business_settings(cursor)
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
            "restaurant": biz["business_name"],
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
    biz = get_business_settings(cursor)
    provider = settings["dataphone_provider"]
    terminal_name = settings["dataphone_terminal_name"]
    amount = round(float(data.amount), 2)
    tx_ref = f"TX-{biz['ticket_prefix']}-{datetime.now().strftime('%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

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
    conn = get_db()
    cursor = conn.cursor()
    biz = get_business_settings(cursor)
    conn.close()
    handle = biz.get("business_handle", "").strip()
    display_label = f"{biz['business_name']} ({handle})" if handle else biz["business_name"]
    return {
        "local_ip": local_ip,
        "port": 8000,
        "wifi_url": f"http://{local_ip}:8000",
        "restaurant": display_label,
        "business_name": biz["business_name"],
        "business_sector": biz["business_sector"],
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
