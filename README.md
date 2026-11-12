# Simple POS Multisector — Caja, Mesas, Comandas & Inventario

<p align="center">
  <img src="https://img.shields.io/badge/Stack-FastAPI%20%7C%20PHP%208%20%2B%20SQLite%20WAL%20%2B%20Tailwind-f97316?style=for-the-badge" alt="Stack Tecnológico">
  <img src="https://img.shields.io/badge/Sectores-Restaurantes%20%7C%20Bares%20%7C%20Licoreras%20%7C%20Minimarkets%20%7C%20Tiendas-10b981?style=for-the-badge" alt="Multisector">
  <img src="https://img.shields.io/badge/UI-Light%20Default%20%2B%20Dark%20Mode%20%2B%20Mobile%20Ready-06b6d4?style=for-the-badge" alt="Responsive UX">
  <img src="https://img.shields.io/badge/Desarrollado%20Por-LoNet%20Solutions-38bdf8?style=for-the-badge" alt="LoNet Solutions">
</p>

Sistema **POS Multisector** adaptable para **Restaurantes, Bares, Licoreras, Minimarkets y Tiendas**, desarrollado sobre **Python FastAPI + SQLite (modo WAL) + Tailwind CSS + Lucide Icons + Chart.js**, e incluyendo **API modular en PHP 8** lista para despliegue en hosting compartido (Hostinger). Diseñado para operar en red local Wi-Fi o en la nube con **Personalización de Logo y Giro Comercial**, **POS Rápido con Lector de Código de Barras/SKU**, **Control Visual de Mesas por Zonas**, **Comandas Móviles & Monitor KDS**, **División de Cuentas / Pago Individual**, **Auditoría Forense**, **Rendimiento & Liquidación de Propinas** y **Caja Registradora Z en COP**.

- **Repositorio Principal:** `https://github.com/Luisigle97/Simple-Pos-Restaurante`
- **Showcase Público:** `https://github.com/Luisigle97/Modulo-Simple-POS-showcase`
- **Desarrollado por:** [LoNet Solutions](https://lonetsolutions.com) • [Mesa de Soporte](https://lonetsolutions.com/soporte/)

---

## ✨ Funcionalidades Principales

### 🏪 1. Adaptabilidad Multisector & Marca Personalizable (`superadmin`)
* Desde el editor **Personalizar Negocio, Logo y Sector** (ícono de lápiz en la cabecera superior o en el menú móvil) el **Super Admin** configura en vivo:
  * **Logotipo propio** (`JPG`, `PNG`, `WEBP` hasta 5 MB), nombre comercial, subtítulo, usuario/Instagram, NIT/RUT, teléfono, dirección, prefijo de ticket (ej. `POS`, `MKT`, `BAR`) y mensaje de pie de tirilla.
  * **5 Giros Comerciales con configuración automática:**
    * **Restaurante:** activa Mesas, Cocina/Barra KDS, Meseros/Propinas y arranque en Mesas.
    * **Bar / Gastrobar:** zonas de barra/lounge/VIP, coctelería/botellas y arranque en Mesas.
    * **Licorera / Depósito:** oculta módulos de Mesas, KDS y Meseros, y arranca directo en **POS Rápido** con control de inventario estricto.
    * **Minimarket / Despensa:** catálogo optimizado por categorías retail, stock por unidad y cobro ágil con escáner.
    * **Tienda / Comercio:** flujo directo de mostrador, categorías personalizadas desde el formulario de producto y tickets 80mm configurables.

### ⚡ 2. POS Rápido con Lector de Código de Barras / SKU & UX Responsive
* **Escáner Express con Enter:** escanea un código de barras/EAN o escribe un código SKU en `#pos-search` y presiona **Enter** para sumar instantáneamente el producto al carrito y limpiar el campo listo para el siguiente artículo.
* **POS Rápido en móvil y tablet (`< 1200px`):** pestañas limpias entre **Catálogo** y **Pedido** más barra inferior adhesiva (*sticky bar*) de cobro rápido.
* **Selector Unificado de Categorías:** menú desplegable de categorías en **escritorio, tablet y móvil**; al activar o escribir en el buscador, el filtro regresa automáticamente a **`Todos`**.

### 🗺️ 3. Control Visual de Mesas por Zonas
* Tres zonas operativas iniciales (**`Terraza`**, **`Salón Principal`**, **`Barra Lounge`**) con **14 mesas precargadas**, adaptándose dinámicamente a las zonas del sector o nuevas zonas creadas.
* Estados en vivo con sincronización cada ~2.5s: **`LIBRE`**, **`OCUPADA`**, **`💳 CUENTA`** (alerta parpadeante) y **`RESERVADA`**.
* Indicadores por tarjeta: mesero asignado, tiempo transcurrido (`⏱ Xm`), ítems pendientes/listos, consumo acumulado en COP y saldo abonado/restante.

### 📱 4. Comanda Móvil / Tablet & Monitor KDS Cocina / Barra
* **Pedido por Rondas (`Ronda #1`, `Ronda #2`...)** y **notas rápidas táctiles** adaptadas al sector comercial.
* **Pre-Cuenta y Calculadora:** detalle consumido, abonos previos, propina sugerida (10%) y divisor rápido entre comensales (`÷ N`).
* **Monitor KDS:** tickets ordenados **FIFO** filtrables por **`Todos`**, **`🔥 Cocina`** o **`🍹 Barra`**, semáforo de demora (+10 / +20 min) y alerta sonora opcional.

### 💳 5. Cobro, Cuentas Separadas & Datáfono Configurable
* **Cobro Completo o Individual / Dividido:** por **Ítems específicos**, **Partes Iguales (`÷ N`)** o **Monto libre** con emisión de tickets independientes hasta saldar la mesa.
* **Métodos de Pago:** `Efectivo` (cálculo automático de devuelta), `Nequi / Daviplata`, `💳 Datáfono`, `Transferencia` y `🔀 Pago Mixto`.
* **Integración Datáfono:** modos **Simulador Local**, **Webhook / API Externa (HMAC)** o **Asistido Manual**.
* **Comprobantes:** tirilla térmica **80mm** con cabecera comercial/fiscal dinámica, compartir por WhatsApp, PDF y registro de correo.

### 💰 6. Caja Registradora, Arqueo & Reporte Z
* Apertura obligatoria con base inicial en efectivo, ingresos/retiros de caja y arqueo final comparando efectivo contado vs esperado + **Cierre de Lote Datáfono**, comisiones y retenciones.
* Historial completo de turnos cerrados y **Reporte Z** 80mm con identidad del negocio.

### 📦 7. Catálogo, Categorías Libres, Stock Inteligente & Imágenes
* **44 productos base precargados** en 8 categorías iniciales, con opción **`+ Nueva categoría...`** para crear categorías propias al vuelo desde el formulario.
* Pausa instantánea **`Disponible / Agotado`** en vivo y gestión de imágenes con **Drag & Drop** (`JPG`, `PNG`, `WEBP`, máx. 5 MB), validación de *magic bytes* y limpieza automática de archivos huérfanos en disco.

### 🏆 8. Meseros, Auditoría Forense, Finanzas & Excel (`superadmin`)
* **Meseros y Propinas:** ranking **Podio Top 3**, ticket promedio, propinas Efectivo vs Electrónico, liquidación en `tip_settlements` y exportación a Excel.
* **Auditoría y Trazabilidad Forense:** bitácora con filtros por fecha, usuario, buscador y tipo de evento (incluyendo `CONFIG_MARCA`, aperturas/cierres de caja, anulaciones con motivo obligatorio, descuentos, precios e imágenes).
* **Finanzas & Excel (`.xlsx`):** tablero de utilidad neta con gráficos **Chart.js** y reporte multi-hoja en COP con nombre comercial dinámico.

---

## 🛠️ Arquitectura y Despliegue

* **Backend Local / VPS:** Python 3.10+, FastAPI, Uvicorn ASGI, SQLite 3 (WAL + migraciones idempotentes), `openpyxl`.
* **Hosting Compartido (Hostinger PHP):** carpeta `hostinger-deploy/` con frontend sincronizado y API modular en `hostinger-deploy/api/` (`index.php`, `db.php`, `helpers.php`, `xlsx.php`, `routes_auth_inv.php`, `routes_tables_sales.php`, `routes_cash_reports.php`).
* **Frontend:** `frontend/index.html` + **Tema Claro (Light Mode) por defecto** + Dark Mode + Tailwind CSS v3 compilado (`src/input.css` → `assets/css/app.css`).

---

## 🚀 Cómo Iniciar el Servidor Local

1. Instala las dependencias de Python:

```powershell
pip install -r backend/requirements.txt
```

2. Inicia con doble clic en **`iniciar_servidor.bat`** o manualmente desde PowerShell:

```powershell
cd backend
py init_db.py
py -m uvicorn main:app --host 0.0.0.0 --port 8000
```

3. **Desde la PC (Caja / Mostrador):** abre `http://127.0.0.1:8000`
4. **Desde Celulares y Tablets:** pulsa **Wi-Fi QR** en la barra superior y escanea el código desde la misma red Wi-Fi.

### 🧪 Pruebas y Compilación Frontend

```powershell
# Recompilar CSS si modificas src/input.css o clases Tailwind en frontend/index.html
npm run build:css

# Ejecutar suite completa de integración (18 grupos de prueba) contra http://127.0.0.1:8000
py backend/test_integration.py
```

---

## 🔑 Usuarios Iniciales de Prueba

| Rol | Usuario | Contraseña | Permisos |
| :--- | :--- | :--- | :--- |
| 👑 Super Admin | `admin` | `admin123` | Control total: personalización de negocio/sector/logo, mesas, finanzas, meseros, compras, gastos, usuarios, auditoría e imágenes |
| 🧾 Cajero / Barra | `cajero` | `cajero123` | Mesas, cobro completo/individual, POS Rápido, caja Z, ventas, KDS cocina, pausar productos |
| 🍽️ Mesero Móvil | `mesero` | `mesero123` | Mapa de mesas, comandas por rondas con notas, KDS, pre-cuenta y pedir cuenta |
| 🍽️ Mesero 2 | `mesero2` | `mesero123` | Segundo perfil de mesero para operación y ranking simultáneo |
