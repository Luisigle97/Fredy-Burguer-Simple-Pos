# 🌴 Playa Paisa — POS Restaurante, Control de Mesas & Comandas Móviles

<p align="center">
  <img src="https://img.shields.io/badge/Stack-FastAPI%20%2B%20SQLite%20WAL%20%2B%20Tailwind-f97316?style=for-the-badge" alt="Stack Tecnológico">
  <img src="https://img.shields.io/badge/Moneda-COP%20(Pesos%20Colombianos)-10b981?style=for-the-badge" alt="Moneda COP">
  <img src="https://img.shields.io/badge/UI-Responsive%20PC%20%2B%20Tablet%20%2B%20M%C3%B3vil-06b6d4?style=for-the-badge" alt="Responsive UX">
  <img src="https://img.shields.io/badge/Desarrollado%20Por-LoNet%20Solutions-38bdf8?style=for-the-badge" alt="LoNet Solutions">
</p>

Sistema POS integral para **Playa Paisa Restaurante & Bar (`@playa.paisa`)**, desarrollado sobre **Python FastAPI + SQLite (modo WAL) + Tailwind CSS + Lucide Icons + Chart.js**. Diseñado para operar en red local Wi-Fi con **Control Visual de Mesas por Zonas**, **Comandas Móviles por Rondas**, **Monitor KDS Cocina & Barra**, **División de Cuentas / Pago Individual**, **Auditoría Forense**, **Rendimiento & Liquidación de Propinas**, **Gestión de Imágenes** y **Caja Registradora Z en COP**.

- **Repositorio Principal:** `https://github.com/Luisigle97/Simple-Pos-Restaurante`
- **Showcase Público:** `https://github.com/Luisigle97/Modulo-Simple-POS-showcase`
- **Live Demo Comercial (Personalizable):** `https://lonetsolutions.com/demo/pos/`
- **Desarrollado por:** [LoNet Solutions](https://lonetsolutions.com) • [Mesa de Soporte](https://lonetsolutions.com/soporte/)

---

## ✨ Funcionalidades Principales

### 🗺️ 1. Control Visual de Mesas por Zonas
* Tres zonas operativas configurables (`Zona Playa`, `Terraza Kiosco`, `Salón & Barra`) con **14 mesas iniciales**.
* Estados en vivo con sincronización cada ~2.5s: **`LIBRE`**, **`OCUPADA`**, **`💳 CUENTA`** (parpadeo en ámbar + alerta en barra superior al pedir la cuenta) y **`RESERVADA`**.
* Indicadores en tarjeta de mesa: mesero asignado, tiempo transcurrido (`⏱ Xm`), contador de ítems pendientes/listos, consumo acumulado en COP y saldo abonado/restante.
* Transferencia instantánea de órdenes abiertas hacia mesas libres y gestión CRUD/reserva para Administradores.

### 📱 2. Comanda Móvil / Tablet para Meseros (Wi-Fi QR)
* Pensado para operar con una sola mano en teléfonos (`390px+`) y tablets sin instalar apps nativas.
* **Pedido por Rondas (`Ronda #1`, `Ronda #2`...):** envío continuo hacia Cocina/Barra con actualización automática.
* **Notas rápidas táctiles:** chips configurables (*Sin cebolla*, *Término 3/4*, *Bien fría*, *Sin hielo*, *Arroz con coco*, etc.) e indicaciones libres.
* **Pre-Cuenta y Calculadora:** vista previa del consumo, abonos previos, propina sugerida (10%) y divisor rápido entre comensales (`÷ N`).

### 🔥 3. Monitor KDS Cocina & Barra
* Tickets ordenados **FIFO** agrupados por mesa y número de ronda con filtro por estación (**`Todos`**, **`🔥 Cocina`**, **`🍹 Barra`**).
* Semáforo visual de espera (cambio de color a partir de 10 y 20 minutos) y alerta sonora opcional (`Sonido: ON / OFF`).
* Flujo de preparación con un toque: **`🔥 Empezar`** → **`✅ ¡Listo!`** → **`🍽️ Entregado`**.

### 💳 4. Cobro de Mesas, Cuentas Separadas & Datáfono Configurable
* **Cobro Completo o Individual / Dividido:**
  * **`🍽️ Por Ítems`:** selecciona exactamente qué platos o bebidas y qué cantidad paga cada persona (`PP-xxxx` independiente); la mesa sigue abierta hasta saldar todos los ítems.
  * **`⚖️ Partes Iguales / Monto`:** división en `÷2`, `÷3`, `÷4`, `÷5` o N partes y abonos libres con cierre automático al pagar el último saldo restante.
* **Métodos de Pago:** `Efectivo` (cálculo automático de devuelta), `Nequi / Daviplata`, `💳 Datáfono`, `Transferencia` y `🔀 Pago Mixto`.
* **Integración Datáfono:** modos **Simulador Local**, **Webhook / API Externa (HMAC)** o **Asistido Manual**, con voucher, franquicia, últimos 4 dígitos y comisiones estimadas.
* **Impuestos & Comprobantes:** propina voluntaria (`0%`, `10%`, `15%`, manual), descuentos, IVA 19%, Impoconsumo 8%, tirilla térmica **80mm**, WhatsApp, PDF y registro de correo.

### ⚡ 5. POS Rápido Rediseñado & UX Responsive (`< 1200px` y Escritorio)
* **POS Rápido adaptado en móvil/tablet:** distribución optimizada con pestañas limpias entre Catálogo y Carrito + barra inferior adhesiva (*sticky bar*) de cobro rápido.
* **Selector Unificado de Categorías:** menú desplegable de categorías tanto en **móvil/tablet** como en **computador (`>= 1200px`)**. Al activar o escribir en el buscador, la categoría vuelve automáticamente a **`Todos`** para buscar en toda la carta sin restricciones previas.
* **Tablas sin scroll horizontal (`< 1200px`):** vistas de Inventario, Meseros y Auditoría transformadas en tarjetas estructuradas (*Card-Lists*) con áreas táctiles mínimas de `44x44px`.
* **Navegación & Modales Seguros:** menú modal en `< 1200px` (con pie de marca LoNet Solutions & Soporte), selector desplegable en el Manual de Uso y **Modal Global de Confirmación Personalizado** (`#modal-confirm`) reemplazando `confirm()`/`prompt()` nativos del navegador.

### 💰 6. Caja Registradora, Arqueo & Reporte Z
* Apertura obligatoria con base inicial en efectivo, ingresos/retiros de caja y arqueo final comparando efectivo contado vs esperado + **Cierre de Lote Datáfono**, comisiones y retenciones.
* Historial completo de turnos cerrados y comprobante Z imprimible en 80mm.

### 🍽️ 7. Carta, Stock Inteligente & Gestión de Imágenes por Producto
* **44 productos precargados** en 8 categorías gastronómicas y de bar, distinguiendo productos **Preparados al momento** vs **Control de stock físico** (con devolución automática al inventario al anular ventas o ítems pendientes).
* Pausa instantánea **`Disponible / Agotado`** en vivo desde Cajero o Admin.
* **Gestor de Imágenes en Modal de Producto:** carga mediante archivo o **Drag & Drop** (`JPG`, `PNG`, `WEBP`, máx. 5 MB), validación de firma real (magic bytes), vista previa cuadrada (`aspect-square`) y eliminación segura con limpieza del archivo huérfano en disco.

### 🏆 8. Rendimiento de Meseros, Propinas & Liquidación (`superadmin`)
* Presets rápidos de fecha (**`Hoy`**, **`Esta semana`**, **`Este mes`**, **`Personalizado`**).
* KPIs generales, **Podio Top 3 Meseros del Período**, ticket promedio, desglose de **Propinas Efectivo vs Electrónico** (Datáfono / Nequi / Transferencia).
* Flujo de **Liquidación y Entrega de Propinas** por mesero con registro en `tip_settlements`, cambio de estado `PENDIENTE → ENTREGADA`, historial de liquidaciones y exportación a **Excel (`.xlsx`)**.

### 🛡️ 9. Auditoría y Trazabilidad Forense (`superadmin`)
* Bitácora automática de eventos críticos: **Apertura de caja**, **Cierre / Arqueo**, **Anulación de cuentas o ventas (con motivo obligatorio)**, **Eliminación de ítems de comanda o registros**, **Descuentos manuales**, **Cambios de precio**, **Liquidación de propinas** y **Gestión de imágenes**.
* Filtros combinados por **rango de fechas**, **usuario**, **tipo de evento** y **buscador rápido**, adaptados a tarjetas móviles en pantallas compactas.

### 📊 10. Finanzas, Compras, Gastos & Exportación Excel
* Tablero con utilidad neta real, valor de inventario y gráficos interactivos **Chart.js** de ventas por categoría y métodos de pago.
* Exportación multi-hoja **Excel (`.xlsx`)** con formato COP (*Carta e Inventario*, *Ventas y Mesas*, *Gastos Operativos*, *Cierres de Caja Z*).

---

## 🛠️ Arquitectura y Requisitos

* **Backend:** Python 3.10+, FastAPI, Uvicorn ASGI, SQLite 3 (WAL + migraciones idempotentes), `openpyxl`.
* **Frontend:** HTML5 monolítico reactivo (`frontend/index.html`) + Tailwind CSS v3 compilado (`src/input.css` → `frontend/assets/css/app.css`) + Lucide Icons + Chart.js + QRCode.js.
* **Red Local Wi-Fi:** Botón **Wi-Fi QR** en la barra superior que detecta la IP LAN y genera el QR para conectar teléfonos y tablets sin instalar aplicaciones.

---

## 🚀 Cómo Iniciar el Servidor Local

1. Asegúrate de tener **Python 3.10+** instalado y las dependencias de `backend/requirements.txt`:

```powershell
pip install -r backend/requirements.txt
```

2. Inicia con doble clic en **`iniciar_servidor.bat`** o manualmente desde PowerShell:

```powershell
cd backend
py init_db.py
py -m uvicorn main:app --host 0.0.0.0 --port 8000
```

3. **Desde la PC (Caja / Cocina):** abre `http://127.0.0.1:8000`
4. **Desde Celulares y Tablets de Meseros:** pulsa **Wi-Fi QR** en la barra superior y escanea el código desde la misma red Wi-Fi.

### 🧪 Pruebas y Compilación Frontend

```powershell
# Recompilar CSS si modificas src/input.css o clases Tailwind en frontend/index.html
npm run build:css

# Ejecutar suite de integración contra el servidor en http://127.0.0.1:8000
py backend/test_integration.py
```

---

## 🔑 Usuarios Iniciales de Prueba

| Rol | Usuario | Contraseña | Permisos |
| :--- | :--- | :--- | :--- |
| 👑 Super Admin | `admin` | `admin123` | Control total: mesas, finanzas, meseros y propinas, compras, gastos, usuarios, auditoría, imágenes y Excel |
| 🧾 Cajero / Barra | `cajero` | `cajero123` | Mesas, cobro completo/individual, POS Rápido, caja Z, ventas, KDS cocina, pausar platos |
| 🌴 Mesero Móvil | `mesero` | `mesero123` | Mapa de mesas, comandas por rondas con notas, KDS, pre-cuenta y pedir cuenta |
| 🌴 Mesero 2 | `mesero2` | `mesero123` | Segundo perfil de mesero para operación y ranking simultáneo |
