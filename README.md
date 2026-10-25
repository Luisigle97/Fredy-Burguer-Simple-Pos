# 🍺 Sistema de Gestión: Licores & Cervezas (Modulo Simple POS)

> **Desarrollado por:** [LoNet Solutions](https://lonetsolutions.com/)  
> **Centro de Soporte:** [https://lonetsolutions.com/soporte/](https://lonetsolutions.com/soporte/)  
> **Plataforma en Vivo (Hostinger):** [https://silver-emu-794595.hostingersite.com/](https://silver-emu-794595.hostingersite.com/)  
> **Repositorio Oficial:** [https://github.com/Luisigle97/Modulo-Simple-POS](https://github.com/Luisigle97/Modulo-Simple-POS)

Sistema completo para la administración integral de licoreras, estancos, distribuidoras y bares. Diseñado específicamente para el mercado colombiano, funcionando 100% en **Pesos Colombianos (COP)** con persistencia en base de datos SQLite, soporte en la Nube (Hostinger) y servidor web local offline.

---

## 🚀 Cómo iniciar el sistema

### Opción 1: Con un solo clic (Recomendado)
Haz doble clic en el archivo:
👉 **`iniciar_servidor.bat`**

Este archivo:
1. Inicia el servidor backend local en `http://127.0.0.1:8000`.
2. Abre automáticamente tu navegador web predeterminado en el sistema.

### Opción 2: Desde la consola / terminal
```powershell
cd "C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores\backend"
py -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Luego abre tu navegador en: **`http://127.0.0.1:8000`**

---

## ⚡ Módulos del Sistema

### 1. 🛒 Punto de Venta Rápido (POS)
- **Buscador en tiempo real** por nombre o código de producto (Águila, Póker, Club Colombia, Old Parr, Antioqueño, etc.).
- **Filtros por categorías colombianas**: Cervezas Nacionales, Importadas, Aguardientes, Rones, Whiskies, Tequilas, Vodkas, Vinos, Mezcladores y Hielo.
- **Carrito de compra dinámico**: agregar con un clic, modificar cantidades (+ / -), cálculo de subtotal y total.
- **Cobro Inteligente en COP**:
  - Métodos de pago colombianos: **Efectivo**, **Nequi**, **Daviplata**, **Transferencia Bancolombia**, **Datáfono / Tarjeta**, **Crédito / Fiado**.
  - **Calculadora de Vueltas / Cambio**: Atajos para billetes comunes de \$10.000, \$20.000, \$50.000 y \$100.000 COP con cálculo instantáneo del cambio a devolver.
  - Al completar la venta: **descuenta el stock en tiempo real** y registra el costo y la ganancia en la base de datos.

### 2. 📦 Control de Inventario & Alertas
- Tabla interactiva con: Código, Nombre, Categoría, Stock actual, Alerta, Costo Unitario, Precio Venta, Ganancia Unit., Margen % y Valorización del Stock.
- **Semáforo de estado de existencias**:
  - 🟢 `DISPONIBLE`: Stock suficiente.
  - 🟡 `REORDENAR`: El producto llegó a su stock mínimo sugerido.
  - 🔴 `AGOTADO`: 0 existencias (el sistema bloquea ventas accidentales).
- **Botón `+ Nuevo Producto`**: Formulario modal para registrar nuevas referencias.
- **Botón `Ajustar`**: Permite registrar mermas, botellas rotas, degustaciones o correcciones de conteo físico.

### 3. 📊 Dashboard Financiero en Tiempo Real
- **Métricas Clave (KPIs)**:
  - 💵 **Ventas Totales Brutas (COP)**
  - 📦 **Costo de Mercancía Vendida (COGS en COP)**
  - 📈 **Ganancia Bruta (COP)**
  - 🏷️ **Margen Bruto Promedio %**
  - 📉 **Gastos Operativos Totales (COP)**
  - 🏆 **GANANCIA NETA REAL (COP)** (Ganancia Bruta menos todos los gastos)
  - 🧊 **Valor del Inventario en Bodega** (a precio de costo y proyección si se vende todo)
- **Gráficos interactivos**:
  - Participación de ventas por categoría de licor/cerveza.
  - Recaudo desglosado por método de pago (Nequi, Efectivo, Datáfono, etc.).
- **Top 5 productos más vendidos** y registro de transacciones recientes.

### 4. 🚚 Compras a Proveedores (Entradas de Mercancía)
- Registro de facturas de proveedores (Bavaria, Postobón, Diageo, Fábrica de Licores de Antioquia, etc.).
- Al registrar la compra, el sistema **suma automáticamente las unidades al inventario** y actualiza el costo de adquisición si varió.

### 5. 🧾 Control de Gastos Operativos
- Permite registrar gastos propios de una licorera:
  - **Servicios públicos (Energía/Luz)**: Indispensable para medir el costo de enfriadores y vitrinas cerveceras.
  - **Insumos**: Bolsas de hielo gourmet, vasos plásticos, servilletas.
  - **Transporte & Fletes**: Fletes de camión Bavaria o distribuidores.
  - **Personal**: Turnos de fines de semana, bartender o cajero.
  - **Alquiler**: Arriendo del local comercial.
- Se descuentan en vivo en el Dashboard para reflejar tu **Ganancia Neta Líquida**.

### 6. 💰 Apertura y Cierre de Caja Registradora (Turnos, Arqueo & Reporte Z)
- **Apertura de Turno con Base Inicial**: Configuración del dinero inicial para cambio ($50k, $100k, $200k, etc.) con indicador en vivo en la barra superior.
- **Movimientos de Efectivo Manuales**: Entradas para cambio y retiros de seguridad con justificación auditada.
- **Arqueo y Cierre (Cuadre de Turno)**: Resumen financiero en tiempo real, ingreso del conteo físico de gaveta y cálculo instantáneo de sobrante o faltante.
- **Comprobante Térmico Reporte Z**: Impresión en formato ticket 58mm/80mm con desglose de métodos de pago y firmas de entrega/recibo.
- **Historial Completo**: Registro de todos los turnos anteriores para consulta y reimpresión.

### 7. 📥 Exportación a Excel (.xlsx)
- Botón directo en la barra superior para descargar un archivo Excel con todas las hojas (Inventario, Ventas y Gastos) debidamente formateadas en Pesos Colombianos con fórmulas.

---

## 🛠️ Tecnologías Utilizadas
- **Backend**: Python 3 con **FastAPI** y **Uvicorn** (asíncrono, alto rendimiento).
- **Base de Datos**: **SQLite 3** local (`backend/licorera.db`), con integridad referencial y transacciones ACID.
- **Frontend**: Single Page Application (SPA) responsiva con **Tailwind CSS**, **Chart.js** y **Lucide Icons**.
- **Motor de Reportes**: **openpyxl** para generación y descarga de libros Excel.
- **Despliegue Cloud**: **Hostinger** (PHP 8.3 + SQLite + SPA nativa).
