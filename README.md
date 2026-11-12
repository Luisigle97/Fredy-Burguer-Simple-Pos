# 🌴 Playa Paisa — POS Restaurante, Control de Mesas & Comandas Móviles

Sistema POS a la medida para **Playa Paisa Restaurante & Bar (`@playa.paisa`)**, desarrollado sobre FastAPI + SQLite (WAL) + Tailwind CSS, con control visual de mesas por zonas, toma de pedidos móvil/tablet para meseros por Wi-Fi local, monitor de Cocina & Barra (KDS) y caja registradora en pesos colombianos (COP).

- **Repositorio:** `https://github.com/Luisigle97/Simple-Pos-Restaurante`
- **Base original:** `Modulo-Simple-POS`

## ✨ Funcionalidades Principales

- **Control Visual de Mesas por Zonas (`Zona Playa`, `Terraza Kiosco`, `Salón & Barra`):** Estados en vivo (`LIBRE`, `OCUPADA`, `CUENTA` titilando al pedir cuenta, `RESERVADA`), tiempo transcurrido, mesero asignado, consumo acumulado y transferencia entre mesas libres.
- **Comanda Móvil / Tablet para Meseros:** Optimizado para pantallas táctiles (`390px+`) vía red Wi-Fi local (con QR instantáneo). Permite tomar pedidos por **Rondas** (`Ronda #1`, `Ronda #2`...), agregar **notas rápidas de cocina/barra** (`Sin cebolla`, `Término 3/4`, `Bien fría`, `Sin hielo`, `Arroz con coco`), marcar platos entregados y solicitar la cuenta.
- **Monitor KDS Cocina & Barra:** Tickets FIFO agrupados por mesa y ronda, filtro por estación (`🔥 Cocina` / `🍹 Barra`), alertas por tiempo de espera y alerta sonora opcional.
- **POS Rápido + Caja & Reporte Z:** Ventas por `Mostrador`, `Para Llevar` o `Domicilio`, propina voluntaria (0% / 10% / 15% / personalizada), impuestos opcionales (IVA / Impoconsumo), cálculo de devuelta, ticket térmico 80mm, WhatsApp, PDF y arqueo Z.
- **Carta & Stock Inteligente:** 44 productos iniciales (platos paisas, pescados/mariscos, entradas, cócteles/micheladas, cervezas, bebidas, licores, postres), distinción entre *Preparado al momento* y *Control de stock físico*, pausa rápida `Disponible/Agotado` y fotos.
- **Finanzas, Compras, Gastos, Usuarios & Auditoría:** Roles `superadmin`, `vendedor` (Cajero/Barra) y `mesero`, bitácora de auditoría y exportación a Excel.

## 🚀 Cómo Iniciar el Servidor Local

1. Asegúrate de tener Python 3.10+ instalado con `fastapi`, `uvicorn` y `openpyxl` (o instala con `pip install -r backend/requirements.txt`).
2. Ejecuta doble clic en `iniciar_servidor.bat` o por consola:

```powershell
cd backend
py init_db.py
py -m uvicorn main:app --host 0.0.0.0 --port 8000
```

3. **Desde la PC (Caja / Cocina):** abre `http://127.0.0.1:8000`
4. **Desde Celulares y Tablets de Meseros:** haz clic en el botón **Wi-Fi QR** en la barra superior y escanea el código QR desde la misma red Wi-Fi.

## 🔑 Usuarios de Prueba

| Rol | Usuario | Contraseña | Acceso |
| :--- | :--- | :--- | :--- |
| 👑 Super Admin | `admin` | `admin123` | Control total, finanzas, compras, gastos, usuarios, auditoría |
| 🧾 Cajero / Barra | `cajero` | `cajero123` | Mesas, cobro de mesas, POS Rápido, caja Z, ventas, cocina, pausar platos |
| 🌴 Mesero Móvil | `mesero` | `mesero123` | Mapa de mesas, toma de comandas con notas, cocina KDS, pedir cuenta |
| 🌴 Mesero 2 | `mesero2` | `mesero123` | Segundo perfil de mesero para pruebas simultáneas |
