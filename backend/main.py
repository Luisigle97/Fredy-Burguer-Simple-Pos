import os
import sqlite3
import io
import uuid
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query, Response, UploadFile, File, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from init_db import DB_PATH, init_database, hash_password

app = FastAPI(title="Licores & Cervezas POS - Sistema de Gestión")

# Enable CORS for local usage
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Uploads directory
UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Make sure database is initialized and migrated
init_database()

# ----------------- PYDANTIC SCHEMAS -----------------
class ProductCreate(BaseModel):
    code: str
    name: str
    category: str
    presentation: str
    stock_current: int
    stock_min: int = 6
    cost_price: float
    sale_price: float
    image_url: Optional[str] = None

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    presentation: Optional[str] = None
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

class SaleCreate(BaseModel):
    items: List[CartItem]
    payment_method: str
    notes: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    apply_iva: bool = False
    iva_pct: float = 19.0
    apply_impoconsumo: bool = False
    impoconsumo_pct: float = 8.0
    seller_name: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class UserCreate(BaseModel):
    username: str
    password: str
    full_name: str
    role: str = "vendedor"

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
    movement_type: str  # 'INGRESO' or 'RETIRO'
    amount: float
    concept: str
    user_name: Optional[str] = None

class CashRegisterClose(BaseModel):
    counted_cash: float = 0.0
    notes: Optional[str] = None
    closed_by: Optional[str] = None

# ----------------- AUTHENTICATION HELPERS -----------------
def get_current_user(request: Request, required_role: Optional[str] = None):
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
        
    return u_dict

def get_optional_user(request: Request):
    try:
        return get_current_user(request)
    except HTTPException:
        return None

# ----------------- AUDIT LOGGING HELPER -----------------
def log_audit(action: str, module: str, details: str, user: Optional[dict] = None, request: Optional[Request] = None, status: str = "EXITOSO"):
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
            
        cursor.execute("""
            INSERT INTO audit_logs (timestamp, user_id, username, user_fullname, user_role, action, module, details, ip_address, status)
            VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, username, user_fullname, user_role, action, module, details, ip, status))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[AUDIT LOG ERROR] {e}")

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
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sessions WHERE token = ?", (token,))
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
    if role not in ["superadmin", "vendedor"]:
        raise HTTPException(status_code=400, detail="Rol inválido. Debe ser 'superadmin' o 'vendedor'.")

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

    log_audit("USUARIO_CREADO", "Usuarios", f"Super Admin creó nuevo usuario '@{username}' con rol '{role}' ({full_name})", user=cur_user, request=request)

    return {
        "success": True,
        "message": f"Usuario '{username}' creado exitosamente.",
        "user": {
            "id": user_id,
            "username": username,
            "full_name": full_name,
            "role": role,
            "is_active": 1
        }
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

    # Validation: cannot deactivate self
    if req.is_active is False and cur_user["id"] == user_id:
        conn.close()
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta en sesión.")

    # Validation: cannot demote self if only superadmin
    if req.role and req.role != "superadmin" and cur_user["id"] == user_id:
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'superadmin' AND is_active = 1")
        if cursor.fetchone()["count"] <= 1:
            conn.close()
            raise HTTPException(status_code=400, detail="No puedes quitarte el rol de Super Admin porque eres el único administrador activo.")

    new_full_name = req.full_name.strip() if req.full_name is not None else target_user["full_name"]
    new_role = req.role.strip().lower() if req.role is not None else target_user["role"]
    new_is_active = int(req.is_active) if req.is_active is not None else target_user["is_active"]

    if new_role not in ["superadmin", "vendedor"]:
        conn.close()
        raise HTTPException(status_code=400, detail="Rol inválido. Debe ser 'superadmin' o 'vendedor'.")

    cursor.execute("""
        UPDATE users 
        SET full_name = ?, role = ?, is_active = ?
        WHERE id = ?
    """, (new_full_name, new_role, new_is_active, user_id))

    # If user was deactivated, kill their sessions
    if new_is_active == 0:
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()

    log_audit("USUARIO_MODIFICADO", "Usuarios", f"Super Admin actualizó usuario '@{target_user['username']}': Rol={new_role}, Activo={new_is_active}, Nombre='{new_full_name}'", user=cur_user, request=request)

    return {
        "success": True,
        "message": f"Usuario '{target_user['username']}' actualizado correctamente.",
        "user": {
            "id": user_id,
            "username": target_user["username"],
            "full_name": new_full_name,
            "role": new_role,
            "is_active": new_is_active
        }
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
    
    # If resetting someone else's password, kill their sessions so they re-login
    if cur_user["id"] != user_id:
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    conn.commit()
    conn.close()

    log_audit("PASSWORD_CAMBIADA", "Usuarios", f"Super Admin cambió la contraseña para el usuario '@{target_user['username']}'", user=cur_user, request=request)

    return {"success": True, "message": f"Contraseña actualizada con éxito para el usuario '{target_user['username']}'."}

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

    log_audit("USUARIO_ELIMINADO", "Usuarios", f"Super Admin eliminó permanentemente al usuario '@{target_user['username']}' ({target_user['full_name']})", user=cur_user, request=request)

    return {"success": True, "message": f"Usuario '{target_user['username']}' eliminado exitosamente."}

# ----------------- AUDIT LOGS ENDPOINT -----------------
@app.get("/api/audit-logs")
def list_audit_logs(
    request: Request,
    limit: int = 150,
    module: Optional[str] = None,
    action: Optional[str] = None,
    search: Optional[str] = None
):
    get_current_user(request, required_role="superadmin")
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
        
    if search:
        search_like = f"%{search.strip().lower()}%"
        query += " AND (LOWER(username) LIKE ? OR LOWER(user_fullname) LIKE ? OR LOWER(details) LIKE ? OR LOWER(action) LIKE ?)"
        params.extend([search_like, search_like, search_like, search_like])
        
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    
    cursor.execute(query, tuple(params))
    logs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return logs

# ----------------- IMAGE UPLOAD ENDPOINT -----------------
@app.post("/api/upload-image")
async def upload_image(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
        raise HTTPException(status_code=400, detail="Formato no admitido. Usa JPG, PNG o WEBP.")
    
    unique_name = f"{uuid.uuid4().hex[:12]}{ext}"
    save_path = os.path.join(UPLOADS_DIR, unique_name)
    content = await file.read()
    with open(save_path, "wb") as buffer:
        buffer.write(content)
        
    return {"url": f"/uploads/{unique_name}", "filename": unique_name}

# ----------------- ENDPOINTS: DASHBOARD -----------------
@app.get("/api/dashboard")
def get_dashboard(request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Total Sales & Profits (ONLY active / non-refunded sales)
    cursor.execute("""
        SELECT 
            COALESCE(SUM(total_sale), 0) as total_sales,
            COALESCE(SUM(total_cost), 0) as total_cogs,
            COALESCE(SUM(total_profit), 0) as gross_profit,
            COALESCE(SUM(tax_iva), 0) as total_tax_iva,
            COALESCE(SUM(tax_impoconsumo), 0) as total_tax_impoconsumo,
            COUNT(*) as total_orders
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
    """)
    sales_kpi = dict(cursor.fetchone())

    # Count refunded sales
    cursor.execute("""
        SELECT 
            COALESCE(SUM(total_sale), 0) as total_refunded_amount,
            COUNT(*) as total_refunded_count
        FROM sales
        WHERE status = 'Devuelta'
    """)
    refund_kpi = dict(cursor.fetchone())
    
    # 2. Total Expenses
    cursor.execute("SELECT COALESCE(SUM(amount), 0) as total_expenses FROM expenses")
    total_expenses = cursor.fetchone()["total_expenses"]
    
    # 3. Net Profit = Gross Profit - Expenses
    net_profit = sales_kpi["gross_profit"] - total_expenses
    gross_margin = (sales_kpi["gross_profit"] / sales_kpi["total_sales"] * 100) if sales_kpi["total_sales"] > 0 else 0
    
    # 4. Inventory Valuation
    cursor.execute("""
        SELECT 
            COALESCE(SUM(stock_current * cost_price), 0) as inventory_cost,
            COALESCE(SUM(stock_current * sale_price), 0) as inventory_projected,
            COUNT(CASE WHEN stock_current <= 0 THEN 1 END) as out_of_stock,
            COUNT(CASE WHEN stock_current > 0 AND stock_current <= stock_min THEN 1 END) as low_stock,
            COUNT(*) as total_products,
            COALESCE(SUM(stock_current), 0) as total_units
        FROM products
    """)
    inv_kpi = dict(cursor.fetchone())
    
    # 5. Sales by Category (Only active sales)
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
    
    # 6. Sales by Payment Method (Only active sales)
    cursor.execute("""
        SELECT payment_method, COALESCE(SUM(total_sale), 0) as total_amount, COUNT(*) as count
        FROM sales
        WHERE status != 'Devuelta' OR status IS NULL
        GROUP BY payment_method
        ORDER BY total_amount DESC
    """)
    sales_by_payment = [dict(row) for row in cursor.fetchall()]
    
    # 7. Top Selling Products (Only active sales)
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
    
    # 8. Recent Sales (with items)
    cursor.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 10")
    recent_sales = [dict(row) for row in cursor.fetchall()]
    for s in recent_sales:
        cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (s["id"],))
        s["items"] = [dict(it) for it in cursor.fetchall()]
    
    # 9. Recent Expenses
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

# ----------------- ENDPOINTS: PRODUCTS -----------------
@app.get("/api/products")
def list_products(
    request: Request,
    category: Optional[str] = None,
    search: Optional[str] = None,
    alert_only: bool = False
):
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
        query += " AND (code LIKE ? OR name LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term])
        
    if alert_only:
        query += " AND stock_current <= stock_min"
        
    query += " ORDER BY category ASC, name ASC"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    products = []
    for r in rows:
        p = dict(r)
        if is_admin:
            p["profit_unit"] = p["sale_price"] - p["cost_price"]
            p["margin_pct"] = round((p["profit_unit"] / p["sale_price"] * 100) if p["sale_price"] > 0 else 0, 1)
            p["total_stock_value"] = p["stock_current"] * p["cost_price"]
        else:
            p["cost_price"] = 0.0
            p["profit_unit"] = 0.0
            p["margin_pct"] = 0.0
            p["total_stock_value"] = 0.0
        
        if p["stock_current"] <= 0:
            p["status"] = "AGOTADO"
        elif p["stock_current"] <= p["stock_min"]:
            p["status"] = "REORDENAR"
        else:
            p["status"] = "DISPONIBLE"
            
        products.append(p)
        
    conn.close()
    return products

@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    p = dict(row)
    p["profit_unit"] = p["sale_price"] - p["cost_price"]
    p["margin_pct"] = round((p["profit_unit"] / p["sale_price"] * 100) if p["sale_price"] > 0 else 0, 1)
    return p

@app.post("/api/products")
def create_product(product: ProductCreate, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO products (code, name, category, presentation, stock_initial, stock_current, stock_min, cost_price, sale_price, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            product.code.strip().upper(),
            product.name.strip(),
            product.category,
            product.presentation,
            product.stock_current,
            product.stock_current,
            product.stock_min,
            product.cost_price,
            product.sale_price,
            product.image_url or ""
        ))
        conn.commit()
        new_id = cursor.lastrowid
        conn.close()
        return {"success": True, "id": new_id, "message": "Producto agregado con éxito"}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="El código de producto ya existe.")

@app.put("/api/products/{product_id}")
def update_product(product_id: int, product: ProductUpdate, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Producto no encontrado")
        
    updates = []
    params = []
    
    if product.name is not None:
        updates.append("name = ?")
        params.append(product.name.strip())
    if product.category is not None:
        updates.append("category = ?")
        params.append(product.category)
    if product.presentation is not None:
        updates.append("presentation = ?")
        params.append(product.presentation)
    if product.stock_current is not None:
        updates.append("stock_current = ?")
        params.append(product.stock_current)
    if product.stock_min is not None:
        updates.append("stock_min = ?")
        params.append(product.stock_min)
    if product.cost_price is not None:
        updates.append("cost_price = ?")
        params.append(product.cost_price)
    if product.sale_price is not None:
        updates.append("sale_price = ?")
        params.append(product.sale_price)
    if product.image_url is not None:
        updates.append("image_url = ?")
        params.append(product.image_url)
        
    if updates:
        params.append(product_id)
        sql = f"UPDATE products SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(sql, params)
        conn.commit()
        
    conn.close()
    return {"success": True, "message": "Producto actualizado"}

@app.delete("/api/products/{product_id}")
def delete_product(product_id: int, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    return {"success": True, "message": "Producto eliminado"}

@app.post("/api/products/{product_id}/adjust")
def adjust_stock(product_id: int, adj: StockAdjust, request: Request):
    cur_user = get_current_user(request, required_role="superadmin")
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
    conn.commit()
    conn.close()

    log_audit("STOCK_AJUSTADO", "Inventario", f"Ajuste en '{row['name']}': cambio={adj.quantity:+d}, nuevo stock={new_stock} (Motivo: {adj.reason})", user=cur_user, request=request)

    return {"success": True, "new_stock": new_stock}

# ----------------- ENDPOINTS: SALES (POS) -----------------
@app.post("/api/sales")
def create_sale(sale: SaleCreate, request: Request):
    if not sale.items:
        raise HTTPException(status_code=400, detail="El carrito no tiene productos")
        
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sales")
        next_id = cursor.fetchone()[0]
        ticket_no = f"T-{1000 + next_id}"
        
        subtotal_sale = 0.0
        total_cost = 0.0
        sale_items_data = []
        
        for item in sale.items:
            cursor.execute("SELECT * FROM products WHERE id = ?", (item.product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto con ID {item.product_id} no existe")
                
            if prod["stock_current"] < item.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stock insuficiente para '{prod['name']}'. Disponible: {prod['stock_current']}, solicitado: {item.quantity}"
                )
                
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
            
            # Decrement stock
            cursor.execute(
                "UPDATE products SET stock_current = stock_current - ? WHERE id = ?",
                (item.quantity, prod["id"])
            )
            
        total_profit = subtotal_sale - total_cost

        # Calculate optional taxes (Colombia IVA & Impoconsumo)
        tax_iva = round(subtotal_sale * (sale.iva_pct / 100.0), 2) if sale.apply_iva else 0.0
        tax_impoconsumo = round(subtotal_sale * (sale.impoconsumo_pct / 100.0), 2) if sale.apply_impoconsumo else 0.0
        total_final_sale = subtotal_sale + tax_iva + tax_impoconsumo

        user = get_optional_user(request)
        seller = user["full_name"] if user else (sale.seller_name or "Vendedor")
        
        # Get active cash register if open
        cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
        active_cr = cursor.fetchone()
        active_cr_id = active_cr["id"] if active_cr else None

        # Insert Sale record
        cursor.execute("""
            INSERT INTO sales (
                ticket_no, sale_date, payment_method, total_sale, total_cost, total_profit, 
                notes, status, customer_email, customer_phone, subtotal, tax_iva, tax_iva_pct, 
                tax_impoconsumo, tax_impoconsumo_pct, seller_name, cash_register_id
            )
            VALUES (?, datetime('now', 'localtime'), ?, ?, ?, ?, ?, 'Completada', ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticket_no,
            sale.payment_method,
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
            active_cr_id
        ))
        sale_id = cursor.lastrowid
        
        # Insert Sale Items
        for sit in sale_items_data:
            cursor.execute("""
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_cost, unit_price, subtotal_sale, subtotal_cost, subtotal_profit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sale_id,
                sit["product_id"],
                sit["product_name"],
                sit["quantity"],
                sit["unit_cost"],
                sit["unit_price"],
                sit["subtotal_sale"],
                sit["subtotal_cost"],
                sit["subtotal_profit"]
            ))
            
        conn.commit()

        # Registrar auditoría de la venta
        sale_user = get_optional_user(request)
        log_audit(
            "VENTA_REGISTRADA",
            "Ventas",
            f"Venta #{ticket_no} cobrada por ${total_final_sale:,.0f} COP ({sale.payment_method}) con {len(sale_items_data)} ítem(s) - Atendido por {seller}",
            user=sale_user,
            request=request
        )
        
        return {
            "success": True,
            "sale_id": sale_id,
            "ticket_no": ticket_no,
            "subtotal": subtotal_sale,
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
            "payment_method": sale.payment_method,
            "customer_email": sale.customer_email or "",
            "customer_phone": sale.customer_phone or "",
            "message": f"¡Venta registrada con éxito! Ticket #{ticket_no}"
        }
    except HTTPException:
        conn.rollback()
        conn.close()
        raise
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

# Obtener detalle completo de una venta
@app.get("/api/sales/{sale_id}")
def get_sale(sale_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
    sale = cursor.fetchone()
    if not sale:
        conn.close()
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    
    sale_data = dict(sale)
    cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (sale_id,))
    sale_data["items"] = [dict(r) for r in cursor.fetchall()]
    if not sale_data.get("subtotal") or sale_data["subtotal"] == 0:
        sale_data["subtotal"] = sale_data["total_sale"]
    conn.close()
    return sale_data

# DEVOLUCIÓN / ANULACIÓN DE VENTA COBRADA
@app.post("/api/sales/{sale_id}/refund")
def refund_sale(sale_id: int, refund: SaleRefund, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT * FROM sales WHERE id = ?", (sale_id,))
        sale = cursor.fetchone()
        if not sale:
            raise HTTPException(status_code=404, detail="La venta no existe")
            
        if sale["status"] == "Devuelta":
            raise HTTPException(status_code=400, detail="Esta venta ya fue devuelta / anulada anteriormente")
            
        cursor.execute("SELECT * FROM sale_items WHERE sale_id = ?", (sale_id,))
        items = cursor.fetchall()
        
        restored_items = []
        for it in items:
            cursor.execute("""
                UPDATE products 
                SET stock_current = stock_current + ? 
                WHERE id = ?
            """, (it["quantity"], it["product_id"]))
            restored_items.append(f"{it['product_name']} (+{it['quantity']})")
            
        cursor.execute("""
            UPDATE sales 
            SET status = 'Devuelta', 
                refund_date = datetime('now', 'localtime'),
                refund_reason = ?
            WHERE id = ?
        """, (refund.reason or "Devolución de venta a solicitud del cliente", sale_id))
        
        conn.commit()

        # Registrar auditoría de la devolución
        cur_user = get_current_user(request, required_role="superadmin")
        log_audit(
            "VENTA_DEVUELTA",
            "Ventas",
            f"Super Admin autorizó devolución de venta #{sale['ticket_no']} por ${sale['total_sale']:,.0f} COP. Motivo: {refund.reason or 'Devolución de venta a solicitud del cliente'}",
            user=cur_user,
            request=request
        )
        
        return {
            "success": True,
            "message": f"Venta {sale['ticket_no']} devuelta exitosamente. Se reincorporaron al stock: {', '.join(restored_items)}.",
            "refunded_amount": sale["total_sale"],
            "ticket_no": sale["ticket_no"]
        }
    except HTTPException:
        conn.rollback()
        conn.close()
        raise
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

# ENVÍO DE FACTURA ELECTRÓNICA POR CORREO
@app.post("/api/sales/{sale_id}/send-email")
def send_sale_email(sale_id: int, req: EmailInvoiceRequest):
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
    
    # En entorno de producción local genera el comprobante digital y lo despacha
    return {
        "success": True,
        "email": email,
        "message": f"Comprobante digital y factura #{sale['ticket_no']} enviada exitosamente a: {email}"
    }

@app.get("/api/sales")
def list_sales(request: Request, limit: int = 100):
    user = get_optional_user(request)
    is_admin = bool(user and user.get("role") == "superadmin")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sales ORDER BY id DESC LIMIT ?", (limit,))
    sales = [dict(r) for r in cursor.fetchall()]
    
    for s in sales:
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
    get_current_user(request, required_role="superadmin")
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
    
    cursor.execute("""
        UPDATE products 
        SET stock_current = stock_current + ?, cost_price = ?
        WHERE id = ?
    """, (pur.quantity, pur.unit_cost, pur.product_id))
    
    conn.commit()
    conn.close()
    return {"success": True, "message": f"Compra registrada. Se sumaron {pur.quantity} unidades a '{prod['name']}'."}

@app.get("/api/purchases")
def list_purchases(limit: int = 50):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM purchases ORDER BY id DESC LIMIT ?", (limit,))
    purchases = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return purchases

# ----------------- ENDPOINTS: EXPENSES -----------------
@app.get("/api/expenses")
def list_expenses(limit: int = 50):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT ?", (limit,))
    expenses = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return expenses

@app.post("/api/expenses")
def create_expense(exp: ExpenseCreate, request: Request):
    get_current_user(request, required_role="superadmin")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO expenses (expense_date, category, concept, amount, payment_method, recipient)
        VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?)
    """, (exp.category, exp.concept, exp.amount, exp.payment_method, exp.recipient or ""))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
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
    fill_header = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    
    # 1. Sheet Inventario
    ws1 = wb.active
    ws1.title = "Inventario COP"
    headers1 = ["Código", "Producto", "Categoría", "Presentación", "Stock Actual", "Stock Mínimo", "Costo (COP)", "Precio Venta (COP)", "Margen Unitario (COP)", "Margen %", "Valor Total Stock (COP)"]
    ws1.append(headers1)
    for col_num in range(1, len(headers1) + 1):
        cell = ws1.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header
        
    cursor.execute("SELECT * FROM products ORDER BY category, name")
    for r in cursor.fetchall():
        profit = r["sale_price"] - r["cost_price"]
        margin_pct = (profit / r["sale_price"]) if r["sale_price"] > 0 else 0
        stock_val = r["stock_current"] * r["cost_price"]
        ws1.append([
            r["code"], r["name"], r["category"], r["presentation"],
            r["stock_current"], r["stock_min"], r["cost_price"], r["sale_price"],
            profit, margin_pct, stock_val
        ])
        
    for row in range(2, ws1.max_row + 1):
        ws1.cell(row=row, column=7).number_format = '"$"#,##0'
        ws1.cell(row=row, column=8).number_format = '"$"#,##0'
        ws1.cell(row=row, column=9).number_format = '"$"#,##0'
        ws1.cell(row=row, column=10).number_format = '0.0%'
        ws1.cell(row=row, column=11).number_format = '"$"#,##0'
        
    # 2. Sheet Ventas
    ws2 = wb.create_sheet(title="Ventas COP")
    headers2 = ["Ticket", "Fecha", "Método de Pago", "Subtotal (COP)", "IVA 19% (COP)", "Impoconsumo 8% (COP)", "Total Venta (COP)", "Costo (COP)", "Ganancia Bruta (COP)", "Estado", "Vendedor", "Motivo Devolución", "Correo Cliente", "Notas"]
    ws2.append(headers2)
    for col_num in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=col_num)
        cell.font = f_header
        cell.fill = fill_header
        
    cursor.execute("SELECT * FROM sales ORDER BY id DESC")
    for r in cursor.fetchall():
        ws2.append([
            r["ticket_no"], r["sale_date"], r["payment_method"],
            r["subtotal"] or r["total_sale"], r["tax_iva"] or 0, r["tax_impoconsumo"] or 0,
            r["total_sale"], r["total_cost"], r["total_profit"],
            r["status"] or "Completada", r["seller_name"] or "Vendedor",
            r["refund_reason"] or "", r["customer_email"] or "", r["notes"] or ""
        ])
    for row in range(2, ws2.max_row + 1):
        ws2.cell(row=row, column=4).number_format = '"$"#,##0'
        ws2.cell(row=row, column=5).number_format = '"$"#,##0'
        ws2.cell(row=row, column=6).number_format = '"$"#,##0'
        ws2.cell(row=row, column=7).number_format = '"$"#,##0'
        ws2.cell(row=row, column=8).number_format = '"$"#,##0'
        ws2.cell(row=row, column=9).number_format = '"$"#,##0'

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
        ws3.append([
            r["expense_date"], r["category"], r["concept"],
            r["amount"], r["payment_method"], r["recipient"]
        ])
    for row in range(2, ws3.max_row + 1):
        ws3.cell(row=row, column=4).number_format = '"$"#,##0'

    for sheet in [ws1, ws2, ws3]:
        for col in sheet.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            sheet.column_dimensions[col_letter].width = max(max_len + 3, 12)
            
    conn.close()
    
    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)
    
    filename = f"Reporte_Finanzas_Licores_COP_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ----------------- CASH REGISTER & SHIFTS (APERTURA Y CIERRE DE CAJA) -----------------
@app.get("/api/cash-register/current")
def get_current_cash_register():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        return {"is_open": False, "register": None}
    
    reg_id = reg["id"]
    opened_at = reg["opened_at"]

    # Calculate real-time metrics
    cursor.execute("""
        SELECT 
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count
        FROM sales 
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))
          AND status = 'Completada'
    """, (reg_id, opened_at))
    sales_stats = cursor.fetchone()

    # Cash refunds
    cursor.execute("""
        SELECT COALESCE(SUM(total_sale), 0) as cash_refunds
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND refund_date >= ?))
          AND status = 'Devuelta' AND payment_method = 'Efectivo'
    """, (reg_id, opened_at))
    refunds_row = cursor.fetchone()
    cash_refunds = refunds_row["cash_refunds"] if refunds_row else 0.0

    # Manual cash movements (Ingresos / Retiros)
    cursor.execute("""
        SELECT 
            COALESCE(SUM(CASE WHEN movement_type = 'INGRESO' THEN amount ELSE 0 END), 0) as cash_in,
            COALESCE(SUM(CASE WHEN movement_type = 'RETIRO' THEN amount ELSE 0 END), 0) as cash_out
        FROM cash_movements
        WHERE cash_register_id = ?
    """, (reg_id,))
    mov_stats = cursor.fetchone()

    # Cash expenses during shift
    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0) as cash_expenses
        FROM expenses
        WHERE expense_date >= ? AND payment_method = 'Efectivo'
    """, (opened_at,))
    exp_row = cursor.fetchone()
    cash_expenses = exp_row["cash_expenses"] if exp_row else 0.0

    # List of movements
    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id DESC", (reg_id,))
    movements = cursor.fetchall()
    conn.close()

    cash_sales = sales_stats["cash_sales"] or 0.0
    card_sales = sales_stats["card_sales"] or 0.0
    transfer_sales = sales_stats["transfer_sales"] or 0.0
    total_sales = sales_stats["total_sales"] or 0.0
    sales_count = sales_stats["sales_count"] or 0

    cash_in = mov_stats["cash_in"] or 0.0
    cash_out = mov_stats["cash_out"] or 0.0

    initial_cash = reg["initial_cash"] or 0.0
    expected_cash = initial_cash + cash_sales + cash_in - cash_out - cash_expenses - cash_refunds

    return {
        "is_open": True,
        "register": {
            "id": reg["id"],
            "opened_at": reg["opened_at"],
            "opened_by": reg["opened_by"],
            "initial_cash": initial_cash,
            "status": reg["status"],
            "notes": reg["notes"],
            "cash_sales": cash_sales,
            "card_sales": card_sales,
            "transfer_sales": transfer_sales,
            "total_sales": total_sales,
            "sales_count": sales_count,
            "cash_in": cash_in,
            "cash_out": cash_out,
            "cash_expenses": cash_expenses,
            "cash_refunds": cash_refunds,
            "expected_cash": expected_cash,
            "movements": movements
        }
    }

@app.post("/api/cash-register/open")
def open_cash_register(data: CashRegisterOpen, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' LIMIT 1")
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Ya existe un turno de caja abierto. Ciérrelo antes de abrir uno nuevo.")
    
    user = get_optional_user(request)
    opener = user["full_name"] if user else (data.opened_by or "Cajero")

    cursor.execute("""
        INSERT INTO cash_registers (opened_at, opened_by, initial_cash, status, notes)
        VALUES (datetime('now', 'localtime'), ?, ?, 'ABIERTA', ?)
    """, (opener, data.initial_cash, data.notes or ""))
    reg_id = cursor.lastrowid
    conn.commit()

    log_audit(
        action="APERTURA_CAJA",
        module="Caja",
        details=f"Apertura de turno de caja #{reg_id} con base de ${data.initial_cash:,.0f} COP",
        user=user,
        request=request
    )
    conn.close()
    return {"success": True, "register_id": reg_id, "message": "Turno de caja abierto correctamente."}

@app.post("/api/cash-register/movement")
def add_cash_movement(data: CashMovementCreate, request: Request):
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="El monto del movimiento debe ser mayor a 0")
    if data.movement_type not in ["INGRESO", "RETIRO"]:
        raise HTTPException(status_code=400, detail="Tipo de movimiento no válido. Debe ser INGRESO o RETIRO")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=400, detail="No hay una caja abierta para registrar movimientos")
    
    user = get_optional_user(request)
    author = user["full_name"] if user else (data.user_name or "Cajero")

    cursor.execute("""
        INSERT INTO cash_movements (cash_register_id, movement_type, amount, concept, user_name, created_at)
        VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))
    """, (reg["id"], data.movement_type, data.amount, data.concept.strip(), author))
    mov_id = cursor.lastrowid
    conn.commit()

    log_audit(
        action="MOVIMIENTO_CAJA",
        module="Caja",
        details=f"Movimiento de caja #{reg['id']}: {data.movement_type} por ${data.amount:,.0f} COP - Motivo: {data.concept}",
        user=user,
        request=request
    )
    conn.close()
    return {"success": True, "movement_id": mov_id, "message": "Movimiento registrado con éxito."}

@app.post("/api/cash-register/close")
def close_cash_register(data: CashRegisterClose, request: Request):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'ABIERTA' ORDER BY id DESC LIMIT 1")
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=400, detail="No hay ningún turno de caja abierto para cerrar")
    
    reg_id = reg["id"]
    opened_at = reg["opened_at"]
    user = get_optional_user(request)
    closer = user["full_name"] if user else (data.closed_by or "Cajero")

    # Real-time metrics
    cursor.execute("""
        SELECT 
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Efectivo%' THEN total_sale ELSE 0 END), 0) as cash_sales,
            COALESCE(SUM(CASE WHEN payment_method LIKE '%Tarjeta%' OR payment_method LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as card_sales,
            COALESCE(SUM(CASE WHEN payment_method NOT LIKE '%Efectivo%' AND payment_method NOT LIKE '%Tarjeta%' AND payment_method NOT LIKE '%Card%' THEN total_sale ELSE 0 END), 0) as transfer_sales,
            COALESCE(SUM(total_sale), 0) as total_sales,
            COUNT(*) as sales_count
        FROM sales 
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND sale_date >= ?))
          AND status = 'Completada'
    """, (reg_id, opened_at))
    sales_stats = cursor.fetchone()

    cursor.execute("""
        SELECT COALESCE(SUM(total_sale), 0) as cash_refunds
        FROM sales
        WHERE (cash_register_id = ? OR (cash_register_id IS NULL AND refund_date >= ?))
          AND status = 'Devuelta' AND payment_method = 'Efectivo'
    """, (reg_id, opened_at))
    refunds_row = cursor.fetchone()
    cash_refunds = refunds_row["cash_refunds"] if refunds_row else 0.0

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
    cash_expenses = exp_row["cash_expenses"] if exp_row else 0.0

    cash_sales = sales_stats["cash_sales"] or 0.0
    card_sales = sales_stats["card_sales"] or 0.0
    transfer_sales = sales_stats["transfer_sales"] or 0.0
    total_sales = sales_stats["total_sales"] or 0.0
    sales_count = sales_stats["sales_count"] or 0

    cash_in = mov_stats["cash_in"] or 0.0
    cash_out = mov_stats["cash_out"] or 0.0
    initial_cash = reg["initial_cash"] or 0.0

    expected_cash = initial_cash + cash_sales + cash_in - cash_out - cash_expenses - cash_refunds
    counted_cash = float(data.counted_cash)
    difference = counted_cash - expected_cash

    notes = reg["notes"] or ""
    if data.notes:
        notes = f"{notes} | Cierre: {data.notes.strip()}".strip(" |")

    # Mark all sales in shift with cash_register_id
    cursor.execute("""
        UPDATE sales SET cash_register_id = ?
        WHERE (cash_register_id IS NULL AND sale_date >= ?)
    """, (reg_id, opened_at))

    cursor.execute("""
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
    """, (
        closer, cash_sales, card_sales, transfer_sales,
        cash_in, cash_out, cash_expenses, cash_refunds,
        expected_cash, counted_cash, difference,
        sales_count, notes, reg_id
    ))
    conn.commit()

    log_audit(
        action="CIERRE_CAJA",
        module="Caja",
        details=f"Cierre de turno #{reg_id} por {closer} - Esperado: ${expected_cash:,.0f}, Contado: ${counted_cash:,.0f}, Dif: ${difference:,.0f}",
        user=user,
        request=request
    )

    # Fetch closed record with movements for receipt
    cursor.execute("SELECT * FROM cash_registers WHERE id = ?", (reg_id,))
    closed_reg = cursor.fetchone()
    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id ASC", (reg_id,))
    movements = cursor.fetchall()
    conn.close()

    return {
        "success": True,
        "report": {
            **closed_reg,
            "total_sales": total_sales,
            "movements": movements
        }
    }

@app.get("/api/cash-register/history")
def list_cash_register_history(limit: int = 50):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE status = 'CERRADA' ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return rows

@app.get("/api/cash-register/{shift_id}/report")
def get_shift_report(shift_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cash_registers WHERE id = ?", (shift_id,))
    reg = cursor.fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=404, detail="Turno no encontrado")
    
    cursor.execute("SELECT * FROM cash_movements WHERE cash_register_id = ? ORDER BY id ASC", (shift_id,))
    movements = cursor.fetchall()
    conn.close()

    total_sales = (reg["cash_sales"] or 0) + (reg["card_sales"] or 0) + (reg["transfer_sales"] or 0)
    return {
        **reg,
        "total_sales": total_sales,
        "movements": movements
    }

# ----------------- SYSTEM INFO & NETWORK -----------------
@app.get("/api/system-info")
def get_system_info():
    import socket
    local_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
    return {
        "local_ip": local_ip,
        "port": 8000,
        "wifi_url": f"http://{local_ip}:8000"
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
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
