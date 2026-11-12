# 📘 Manual de Uso Operativo — Simple POS Multisector

**Sistema POS Adaptable para Restaurantes, Bares, Licoreras, Minimarkets y Tiendas**  
Personalizable con Logo, Marca, NIT y Giro Comercial • Moneda: **COP (Pesos Colombianos)**

---

## 📑 Índice Rápido
1. [Puesta en Marcha del Servidor Local](#1-puesta-en-marcha-del-servidor-local)
2. [Conectar Celulares y Tablets por Wi-Fi](#2-conectar-celulares-y-tablets-por-wi-fi)
3. [Roles de Usuario y Credenciales Iniciales](#3-roles-de-usuario-y-credenciales-iniciales)
4. [Personalización de Marca, Logo y Giro Comercial (Admin)](#4-personalización-de-marca-logo-y-giro-comercial-admin)
5. [Control Visual de Mesas por Zonas](#5-control-visual-de-mesas-por-zonas)
6. [Guía del Mesero: Tomar Pedidos por Rondas y Notas](#6-guía-del-mesero-tomar-pedidos-por-rondas-y-notas)
7. [Monitor de Cocina & Barra (KDS)](#7-monitor-de-cocina--barra-kds)
8. [Cobro de Mesas, Propinas e Impuestos](#8-cobro-de-mesas-propinas-e-impuestos)
9. [POS Rápido y Lector de Código de Barras / SKU](#9-pos-rápido-y-lector-de-código-de-barras--sku)
10. [Caja Registradora, Movimientos y Cierre Reporte Z](#10-caja-registradora-movimientos-y-cierre-reporte-z)
11. [Ventas, Facturas, Tickets 80mm y Devoluciones](#11-ventas-facturas-tickets-80mm-y-devoluciones)
12. [Catálogo, Categorías Libres, Stock e Imágenes](#12-catálogo-categorías-libres-stock-e-imágenes)
13. [Rendimiento de Meseros, Ventas y Propinas (Admin)](#13-rendimiento-de-meseros-ventas-y-propinas-admin)
14. [Auditoría y Trazabilidad de Usuarios (Admin)](#14-auditoría-y-trazabilidad-de-usuarios-admin)
15. [Uso en Teléfono / Tablet (`< 1200px`) y Preguntas Frecuentes](#15-uso-en-teléfono--tablet--1200px-y-preguntas-frecuentes)

---

## 1. Puesta en Marcha del Servidor Local

1. En la computadora principal (Caja o Recepción), abre la carpeta del proyecto y haz **doble clic en `iniciar_servidor.bat`**.
   - Si deseas iniciarlo desde PowerShell o CMD:
     ```powershell
     cd backend
     py -m uvicorn main:app --host 0.0.0.0 --port 8000
     ```
2. El navegador de la PC se abrirá automáticamente en **`http://127.0.0.1:8000`**.
3. **Importante:** No cierres la ventana negra de la consola mientras el restaurante esté atendiendo; al cerrarla se detiene el servidor local.

---

## 2. Conectar Celulares y Tablets por Wi-Fi

No se requiere instalar ninguna aplicación adicional en los teléfonos ni tablets; el sistema funciona directo en el navegador móvil (Chrome o Safari).

1. Asegúrate de que la **PC de Caja** y los **celulares/tablets** estén conectados a la **misma red Wi-Fi** del establecimiento.
2. En la barra superior del sistema, pulsa el botón **📱 Wi-Fi QR**.
3. Con la cámara del celular o tablet, escanea el **código QR** que aparece en pantalla (o escribe manualmente la dirección mostrada, por ejemplo `http://192.168.1.13:8000`).
4. Inicia sesión con el usuario propio de cada colaborador.
5. **Tip recomendado en celular:** En el navegador móvil elige *"Agregar a pantalla de inicio"* para abrir **Simple POS** como una app a pantalla completa.

> ⚠️ **Si el celular no carga la página:** Revisa el Firewall de Windows en la PC servidor. Cuando Windows pregunte la primera vez por permisos de `python.exe` o `uvicorn`, habilita el acceso para **Redes Privadas**. También puedes verificar que el puerto TCP `8000` esté permitido en la red local.

---

## 3. Roles de Usuario y Credenciales Iniciales

| Rol | Usuario | Contraseña | Qué puede hacer en el sistema |
| :--- | :--- | :--- | :--- |
| 👑 **Super Admin** (`superadmin`) | `admin` | `admin123` | Control total: personalización de negocio/logo/sector, Mesas, Cocina KDS, POS, Ventas (incluyendo anular ventas), Caja Z, Carta & Stock, Finanzas, Compras, Gastos, Usuarios, Auditoría y Excel. |
| 🧾 **Cajero / Barra** (`vendedor`) | `cajero` | `cajero123` | Control de Mesas, cobro y anulación de cuentas en mesa, Cocina & Barra KDS, POS Rápido, Ventas & Facturas, Caja (apertura, ingresos/retiros, cierre Z) y pausar/activar productos agotados. |
| 🍽️ **Mesero Móvil** (`mesero`) | `mesero` / `mesero2` | `mesero123` | Mapa de Mesas, abrir mesas, tomar pedidos por rondas con notas, marcar platos entregados, cambiar de mesa, mostrar Pre-Cuenta, pedir cuenta a Caja y consultar Cocina/Carta. |

> **Recomendación de seguridad:** Antes de operar en producción real, entra a **Usuarios** con `admin`, cambia las contraseñas iniciales y crea un usuario individual para cada colaborador.

---

## 4. Personalización de Marca, Logo y Giro Comercial (Admin)

Desde la cabecera superior (ícono de lápiz **✏️**) o desde **Menú Principal → Personalizar Negocio & Sector** en móvil/tablet:

1. **Identidad y Tickets:** sube tu logotipo (`JPG`, `PNG` o `WEBP`, máx. 5 MB) y define Nombre Comercial, Subtítulo/Eslogan, Instagram/Usuario, NIT/RUT, Teléfono, Dirección, Prefijo de Ticket (por ejemplo `POS`, `BAR`, `MKT`) y pie de comprobante 80mm.
2. **Sector / Tipo de Establecimiento:** elige entre **Restaurante**, **Bar / Gastrobar**, **Licorera**, **Minimarket** o **Tienda**:
   - Al elegir **Licorera**, **Minimarket** o **Tienda**, puedes desactivar *Mesas*, *Cocina KDS* y *Meseros* para operar directamente en **POS Rápido** con control de inventario por unidad y lector de códigos de barras/SKU.
   - También puedes personalizar individualmente qué módulos mostrar y la pantalla inicial al iniciar sesión.

---

## 5. Control Visual de Mesas por Zonas

Cuando el módulo de Mesas está activo, la vista principal **Mesas** se organiza por las zonas configuradas del negocio:
- **☀️ Terraza:** `Mesa Terraza 1` (`P1`) a `Mesa Terraza 4` (`P4`), `Mesa VIP 5` (`P5`) y `Mesa VIP 6` (`P6`).
- **🍽️ Salón Principal:** `Salón 1` (`K1`) a `Salón 4` (`K4`), `Lounge 1` (`S1`) y `Lounge 2` (`S2`).
- **🍹 Barra Lounge:** `Barra 1` (`B1`) y `Barra 2` (`B2`).

### Colores y Estados de Cada Mesa

| Estado | Apariencia | Significado |
| :--- | :--- | :--- |
| **LIBRE** | Borde verde esmeralda | Mesa disponible; al tocarla se abre una orden nueva. |
| **OCUPADA** | Borde turquesa | Orden activa. Muestra mesero asignado, tiempo abierto (`⏱ Xm`), ítems pendientes (`🔥`) / listos (`✅`) y consumo acumulado en COP. |
| **💳 CUENTA** | Borde ámbar parpadeante | El mesero presionó **Pedir Cuenta**. Además parpadea la alerta superior **`Cuenta`** para avisar a Caja. |
| **RESERVADA** | Borde índigo | Mesa reservada por el administrador con nota (ej. *Cumpleaños 8pm*). |

- **Filtros rápidos:** Puedes filtrar por cualquiera de las zonas activas (o zonas personalizadas según el giro del negocio), por estado o buscar por nombre de mesa, mesero o cliente.
- **Administrar mesas (`superadmin`):** Usa **`+ Nueva Mesa`** para agregar más mesas o toca el ícono de ajustes (⚙️) en una tarjeta para editar nombre, zona, capacidad, reservar o eliminar (si está libre).

---

## 6. Guía del Mesero: Tomar Pedidos por Rondas y Notas

Diseñado específicamente para operar con una mano en celular o tablet:

1. **Abrir o entrar a una mesa:** Toca la tarjeta de la mesa en **Mesas**.
   - En celulares verás dos pestañas superiores dentro de la mesa: **`🍽️ Tomar Pedido`** y **`🧾 Cuenta`**.
   - En PC o tablet grande verás el catálogo a la izquierda y la cuenta/rondas a la derecha al mismo tiempo.
2. **Registrar comensales:** Ajusta `👥 Comensales` (`-` / `+`) y, si deseas, escribe un alias del cliente (ej. *Familia Gómez* o *Gorra Roja*).
3. **Agregar platos y bebidas:**
   - Filtra por categoría (ej. *Platos Paisas & Parrilla*, *Pescados & Mariscos*, *Cócteles & Micheladas*, *Cervezas*) o busca en la barra superior.
   - Toca **`+ Pedir`** en cada producto. Puedes ajustar cantidades (`-` / `+`) en la zona inferior antes de despachar.
4. **Agregar notas para Cocina o Barra:**
   - En el borrador inferior, toca **`📝 Agregar nota`** debajo del plato elegido.
   - Selecciona uno o varios atajos con un toque (*Sin cebolla*, *Término 3/4*, *Bien fría*, *Sin hielo*, *Arroz con coco*, *Poco picante*, *Para compartir*) o escribe instrucciones personalizadas y pulsa **Guardar Nota**.
5. **Enviar Ronda:**
   - Pulsa **`Enviar Ronda`**. El pedido se guarda como `Ronda #1` (y las adiciones posteriores serán `Ronda #2`, `Ronda #3`, etc.).
   - Cocina, Barra y Caja se actualizan automáticamente en ~2.5 segundos gracias a la sincronización en vivo.
6. **Seguimiento y Entrega:**
   - Cuando Cocina o Barra marca un plato como **`LISTO`**, el mesero ve la etiqueta verde parpadeante en **`🧾 Cuenta`**. Al llevarlo a la mesa, pulsa **`Entregar`** (`ENTREGADO`).
   - Si el cliente se arrepiente **antes** de que Cocina empiece el plato (`PENDIENTE`), el mesero puede retirarlo con el botón de papelera (el stock se devuelve automáticamente si era bebida inventariada). Una vez en preparación, solo Cajero o Admin pueden cancelarlo.
7. **Acciones de Mesa en `🧾 Cuenta`:**
   - **Pedir Cuenta:** Cambia la mesa a estado `CUENTA` y enciende la alerta en Caja.
   - **Cambiar Mesa:** Traslada toda la cuenta activa a cualquier otra mesa que esté `LIBRE`.
   - **Ver Pre-Cuenta:** Muestra el resumen informativo con el detalle consumido, abonos parciales previos (si existen), servicio voluntario sugerido (10%) e incluye la calculadora rápida **`⚖️ Calcular entre personas (÷ N)`** para informar cuánto corresponde a cada comensal.

---

## 6. Monitor de Cocina & Barra (KDS)

Ideal para dejar una pantalla, tablet o PC en Cocina y/o en Barra:

1. Entra a la pestaña **Cocina & Barra**.
2. Filtra por estación según la pantalla: **`Todos`**, **`🔥 Cocina`** o **`🍹 Barra`**.
3. Los pedidos llegan ordenados **FIFO** (el más antiguo primero) agrupados por mesa y número de ronda, destacando en recuadro amarillo las notas del mesero (`📝`).
4. El contador **`⏱ Xm`** indica el tiempo transcurrido (cambia a ámbar desde 10 min y a alerta roja desde 20 min).
5. Avanza cada producto con un toque:
   - **`🔥 Empezar`** (`PENDIENTE` → `EN_PREPARACION`)
   - **`✅ ¡Listo!`** (`EN_PREPARACION` → `LISTO`)
   - **`🍽️ Entregado`** (`LISTO` → `ENTREGADO`)
6. Usa **`Mostrar listos`** si deseas ocultar o mantener visibles los ítems ya terminados, y **`Sonido: ON / OFF`** para activar el timbre sonoro cuando entre una nueva ronda.

---

## 7. Cobro de Mesas, Cuentas Separadas (Pago Individual), Propinas e Impuestos

Disponible para roles **Cajero (`vendedor`)** y **Super Admin (`superadmin`)**:

1. Cuando una mesa pida la cuenta (alerta superior **`Cuenta`** o tarjeta amarilla parpadeando), tócala para abrir su cuenta.
2. Verifica las rondas enviadas y el **Consumo acumulado** (si ya existen pagos parciales previos verás el bloque **`👥 Pagos Individuales Registrados`**, el monto abonado y el **Saldo pendiente**).
3. Elige cómo cobrar:
   - **`Cobrar & Liberar Mesa`:** Abre el modal en modo **Cuenta Completa** (o **Saldo Restante**) para liquidar el total pendiente y liberar la mesa.
   - **`👥 Pago Individual / Dividir`:** Abre el modal de cobro por persona con dos modalidades:
     - **`🍽️ Por Ítems`:** Selecciona los platos o bebidas y la cantidad exacta que paga esa persona (por ejemplo `1x Bandeja Paisa + 2x Cerveza`), opcionalmente escribe su nombre (`Persona 1 - Carlos`) y genera su factura individual `PP-xxxx`. Los ítems quedan marcados como **`✅ Pagado`** (o parcial **`💳 X/Y Pagado`**) y la mesa **permanece abierta** hasta saldar todos los ítems pendientes.
     - **`⚖️ Partes / Monto`:** Divide el saldo pendiente en **partes iguales** (`÷2`, `÷3`, `÷4`, `÷5` o N comensales) o ingresa un monto libre a abonar. Cuando el último comensal paga el saldo restante, la mesa se cierra y pasa a **`LIBRE`** automáticamente.
4. Configura los detalles del pago de esa persona o mesa:
   - **Propina Voluntaria:** elige `0%`, `10%`, `15%` o ingresa un valor manual en COP.
   - **Descuento (COP)** e impuestos opcionales (**IVA 19%** / **Impoconsumo 8%**).
   - **Método de pago:** `Efectivo`, `Nequi / Daviplata`, `💳 Datáfono`, `Transferencia` o `🔀 Pago Mixto` (incluso cada persona de la mesa puede pagar con un método diferente).
   - Si elige **`Efectivo`**, escribe cuánto entrega el cliente en *Efectivo entregado* para calcular automáticamente la **Devuelta / Cambio**.
   - Si elige **`Datáfono`** (o **`Mixto`** con monto en Datáfono), puede anotar el **N° de Voucher / Aprobación**, franquicia y últimos 4 dígitos (opcional según configuración de Caja) y/o pulsar **`📡 Enviar al Datáfono`** para procesar el cobro en el **Simulador Local** o mediante el **Conector Webhook** configurado.
   - Si elige **`Pago Mixto`**, reparte el total entre **Efectivo**, **Datáfono** y **Nequi/Transferencia** (usa el botón **`Resto`** para completar automáticamente la diferencia).
   - Opcionalmente ingresa **WhatsApp** o **Correo** del cliente para el comprobante.
5. Pulsa **`Registrar Pago Individual`** (si queda saldo en la mesa) o **`Confirmar Cobro & Imprimir Ticket`** (al saldar el 100%):
   - Se genera una factura `PP-xxxx` independiente por cada cobro, se registra en la caja abierta y, al completarse el 100% del consumo de la mesa, la mesa vuelve automáticamente a **`LIBRE`**.
- **Anular Cuenta (solo en casos excepcionales):** El botón **`Anular Cuenta`** cancela toda la orden abierta de la mesa y libera la mesa devolviendo al inventario las bebidas descontadas (si ya existen pagos individuales, primero anula esos tickets desde **Ventas & Facturas**, lo cual devuelve el saldo pendiente a la mesa abierta sin duplicar inventario).

---

## 9. POS Rápido y Lector de Código de Barras / SKU

Usa la pestaña **POS Rápido** (`superadmin` / `vendedor`) en ventas directas de mostrador, licoreras, minimarkets, tiendas, para llevar o domicilios:

1. Selecciona el canal superior: **`Mostrador`**, **`Para Llevar`** o **`Domicilio`**.
2. **Lector de Código de Barras / SKU (Express):** escanea el código de barras del producto o escribe el SKU exacto en el buscador superior y presiona **`Enter`**; el artículo se agrega de inmediato al carrito y limpia la caja de texto para el siguiente escaneo.
3. **Categorías desplegables y búsqueda inteligente:** Tanto en **escritorio (`>= 1200px`)** como en **teléfono y tablet (`< 1200px`)**, utiliza el selector desplegable de **Categorías** para filtrar el catálogo. Al enfocar o escribir en el buscador, la categoría regresa automáticamente a **`Todos`**.
4. **Vista móvil y tablet optimizada:** En pantallas `< 1200px`, el POS Rápido adopta el formato en dos pestañas limpias (**Catálogo** y **Pedido**) con barra inferior fija para revisar ítems, total acumulado y acceder al cobro con un toque.
5. Ajusta propina, descuento, IVA/Impoconsumo, método de pago (`Efectivo`, `Nequi`, `Datáfono`, `Mixto`) y pulsa **`Cobrar & Emitir Ticket`**.

---

## 10. Caja Registradora, Movimientos y Cierre Reporte Z

Disponible en la pestaña **Caja** para **Cajero** y **Super Admin**:

1. **Apertura de Turno:** Al iniciar la jornada, pulsa **`+ Abrir Turno de Caja`**, ingresa la **Base inicial en efectivo (COP)** (por ejemplo `$100.000`) y una nota opcional. La píldora superior cambiará a verde **`Caja Abierta`**.
2. **Movimientos de Caja:** Con el turno abierto puedes registrar **INGRESO** (ej. cambio adicional) o **RETIRO** (ej. vale de domicilio o pago menor en efectivo) desde **`+ Ingreso / Retiro`**.
3. **Configuración de Datáfono, Comisiones y Conector:** En el panel inferior de **Caja** puedes ajustar el **`% Comisión Datáfono`** y **`% Retención Bancaria`** (informativos para ver neto estimado a banco). Como **Super Admin** también puedes elegir entre **`Simulador Local`**, **`Webhook / API Externa`** (con URL y secreto HMAC) o **`Asistido Manual`**, definir si el N° de Voucher es obligatorio y revisar el **Monitor Conector Datáfono**.
4. **Cierre, Arqueo de Lote Datáfono y Reporte Z:** Al terminar el turno pulsa **`Cerrar Caja (Reporte Z)`**, ingresa el *Efectivo contado real* y el *Total tirilla Cierre de Lote Datáfono*. El sistema calculará la **Diferencia de Efectivo**, la **Diferencia de Lote Datáfono**, las comisiones informativas y emitirá el **Reporte Z imprimible (80mm)**. Todos los cierres quedan guardados en el **Historial de Turnos Cerrados**.

---

## 10. Ventas, Facturas, Tickets 80mm y Devoluciones

- En **Ventas & Facturas** puedes consultar todo el historial de tickets (`#PP-xxxx`) provenientes tanto de Mesas como de POS Rápido, filtrando por número de ticket, mesa, mesero, cajero o método de pago.
- Pulsa **`Ticket`** para reabrir el comprobante térmico 80mm y:
  - **Imprimir 80mm:** abre el diálogo de impresión adaptado a impresoras térmicas de 80mm.
  - **WhatsApp:** prepara el detalle del consumo en texto listo para enviar al número del cliente.
  - **PDF:** descarga archivo PDF (requiere conexión a internet en el navegador para cargar `html2pdf`).
  - **Correo:** registra envío de factura por correo.
- **Anular / Devolver Venta (solo `superadmin`):** Desde el botón **`Anular`** puedes marcar una venta como `Devuelta` ingresando el motivo; si contenía bebidas con inventario contado (`track_stock = 1`), su stock se restaura automáticamente y el valor queda reflejado en la auditoría.

---

## 11. Carta, Control de Inventario y Gestión de Imágenes

En la pestaña **Carta & Stock** (en teléfonos y tablets `< 1200px` cada producto se muestra como tarjeta apilada sin scroll horizontal):
- **Todos los roles (incluyendo meseros):** pueden buscar platos, filtrar por categoría y verificar en tiempo real si un producto está `DISPONIBLE`, `PREPARACION` (preparado al momento), `REORDENAR` o `AGOTADO`.
- **Pausar/Activar rápido (`cajero` y `admin`):** Si en pleno servicio se termina un ingrediente o plato, pulsa **`Pausar`** en esa tarjeta o fila para marcarlo como `AGOTADO` al instante en los celulares de los meseros (y **`Activar`** cuando vuelva a estar disponible).
- **Gestión completa e Imágenes por Producto (`superadmin`):**
  - Pulsa **`+ Nuevo Plato / Producto`** o **`Editar`** para configurar SKU, nombre, categoría, presentación, descripción, costo y precio de venta.
  - **Subida Drag & Drop de Fotografías:** Arrastra una imagen (`JPG`, `PNG` o `WEBP`, máximo **5 MB**) sobre la zona punteada del formulario o haz clic en **Subir foto** para cargarla desde computador o cámara móvil. El sistema valida el formato real del archivo y muestra una vista previa cuadrada (`aspect-square`).
  - **Eliminar Imagen:** Usa el botón rojo **`Eliminar imagen`** junto a la vista previa y confirma en el cuadro modal para desvincular la foto del plato y liberar el archivo físico si ya no se usa.
  - **Estación de Comanda:** elige **`🔥 Cocina`** o **`🍹 Barra`** para definir en qué pantalla del KDS aparecerá.
  - **Controlar inventario físico:** márcalo para cervezas, gaseosas, botellas y empaques por unidad (`Stock Actual` / `Stock Mínimo`); déjalo desmarcado para platos cocinados bajo pedido (*Preparado al momento*).
  - **Ajuste rápido (`Stock`):** permite sumar o restar unidades por merma, cortesía o ingreso manual indicando motivo.

---

## 12. Rendimiento de Meseros, Ventas y Propinas (Admin)

Módulo exclusivo para **Super Admin (`superadmin`)** en la pestaña **Meseros**:

1. **Filtros de Período:** Alterna con un clic entre **`Hoy`**, **`Esta semana`**, **`Este mes`** o elige fechas **`Personalizado`** (`Desde` / `Hasta`).
2. **KPIs y Podio Top 3:** Visualiza el total vendido por meseros sobre cuentas cerradas, el **Ticket Promedio**, el **Podio visual Top 3 Meseros** y el desglose exacto de propinas cobradas en **Efectivo** vs **Electrónico** (Datáfono, Nequi, Transferencia).
3. **Liquidar / Entregar Propinas:** Pulsa **`Liquidar`** sobre cualquier mesero con saldo **`PENDIENTE`**; verifica en el modal de confirmación el total en efectivo y electrónico, anota observaciones opcionales (ej. *Firmó comprobante*) y confirma para marcar las propinas como **`ENTREGADA`** y guardar el registro en el **Historial de Liquidaciones de Propinas**.
4. **Exportar Propinas Excel:** Descarga con el botón **`Exportar Propinas`** un archivo `.xlsx` con el detalle por mesero y el historial completo de entregas.

---

## 13. Auditoría y Trazabilidad de Usuarios (Admin)

Módulo exclusivo para **Super Admin (`superadmin`)** accesible desde el ícono **🛡️ Auditoría** o el menú principal:

- **Eventos registrados automáticamente:**
  - **Apertura y Cierre / Arqueo de Caja** (usuario, turno, base inicial, esperado vs contado, diferencia).
  - **Anulaciones de Cuentas / Ventas** (usuario autorizador, mesa/ticket, monto afectado, ítems y **motivo obligatorio**).
  - **Eliminaciones** (ítems retirados de comandas, productos, usuarios, gastos o imágenes).
  - **Descuentos manuales**, **Cambios de precios**, **Liquidación de propinas** y **Gestión de imágenes**.
- **Filtros combinados:** Filtra por fecha **`Desde` / `Hasta`**, **`Usuario`**, **`Tipo de Evento`** o usa el **buscador rápido** por mesa, ticket, producto o motivo. En teléfonos y tablets se presenta como tarjetas claras sin desbordamiento.

---

## 14. Administración: Finanzas, Compras, Gastos y Usuarios

Módulos adicionales exclusivos para **Super Admin (`superadmin`)**:

- **Finanzas:** Panel con KPIs reales (Ingresos Totales, Utilidad Neta tras gastos, Propinas de Meseros, Gastos Operativos, Valor del Stock y total de tickets), gráfico de **Ventas por Categoría**, gráfico de **Métodos de Pago** y Top de platos/bebidas más vendidos.
- **Compras:** Registra entradas de mercancía con proveedor y N° de factura; suma automáticamente unidades al stock y actualiza su costo unitario.
- **Gastos:** Registra egresos operativos (*Insumos Cocina*, *Nómina / Turnos*, *Servicios Públicos*, *Arriendo*, *Hielo & Gas*, *Mantenimiento*, *Otros*). Si se pagan en *Efectivo* con un turno abierto, Caja los descuenta del efectivo esperado.
- **Usuarios:** Crea usuarios nuevos asignando rol (`mesero`, `vendedor` Cajero o `superadmin`), edita datos o restablece su contraseña (`Clave`).
- **Exportar Excel (botón 📊 Excel):** Descarga un archivo `.xlsx` de 4 hojas en COP (*Carta e Inventario*, *Ventas y Mesas*, *Gastos Operativos*, *Cierres de Caja Z*).

---

## 15. Uso en Teléfono / Tablet (`< 1200px`) y Preguntas Frecuentes

### Navegación y Confirmaciones Seguras en Móvil / Tablet (`< 1200px`)
- Toda la navegación de módulos, herramientas rápidas (**Wi-Fi QR**, **Manual de Uso**, **Auditoría**, **Excel**) y enlaces de **LoNet Solutions / Soporte** se agrupan en el botón superior **Menú Principal** y en la barra inferior de acceso rápido.
- El propio **Manual de Uso** cambia automáticamente a un menú desplegable compacto en móvil y tablet.
- Todas las acciones críticas (eliminar, anular, cerrar turno, liquidar propinas, cerrar sesión) muestran un **Modal de Confirmación Personalizado** con detalle e ingreso obligatorio de motivo cuando aplica, evitando diálogos nativos bloqueantes del navegador.

### Preguntas Frecuentes
1. **Un mesero ve el sistema desactualizado en su celular:**  
   La aplicación sincroniza automáticamente cada ~2.5 segundos (`🟢 En vivo`). Si el celular perdió señal Wi-Fi momentáneamente, pulsa el botón **`Actualizar`** dentro de **Mesas**.
2. **El mesero intenta agregar más cervezas y dice *Stock máximo alcanzado*:**  
   Ese producto tiene `Controlar inventario físico` activo (`track_stock = 1`) y alcanzó el límite disponible en sistema. Verifica en **Carta & Stock** (con `admin`) si llegó nueva mercancía y regístrala en **Compras** o mediante **Stock** (+ ajuste).
3. **¿Cómo hago copia de seguridad o subo cambios a GitHub (`Simple-Pos-Restaurante`)?**  
   La base de datos completa vive en el archivo `backend/playa_paisa.db`. Para respaldar tu proyecto y subir cambios al repositorio `https://github.com/Luisigle97/Simple-Pos-Restaurante`, configura tu usuario Git la primera vez (`git config user.name` y `git config user.email`) y ejecuta **`subir_a_github.bat`**.
4. **¿Qué hacer si deseo reiniciar la base de datos de cero antes de inaugurar?**  
   Detén el servidor, elimina `backend\playa_paisa.db` (junto con archivos `-wal`/`-shm` si existen) y ejecuta `py backend\init_db.py` para restaurar únicamente las 14 mesas y los 44 productos base sin historial de pruebas.
