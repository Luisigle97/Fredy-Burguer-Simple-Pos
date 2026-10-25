# 📖 MANUAL DE USO Y ADMINISTRACIÓN
## Sistema de Gestión: Licores & Cervezas (POS, Fotos, IVA e Impoconsumo, Login por Roles, WhatsApp & Finanzas COP)

Este manual te guiará paso a paso en el uso de tu sistema local de ventas, control de inventario con fotos, facturación electrónica, impresión de tirillas, envío por WhatsApp, cobro opcional de impuestos colombianos (**IVA 19% e Impoconsumo 8%**), y gestión de usuarios por roles (**Super Admin y Vendedor**).

---

## 📑 Tabla de Contenido
1. [Cómo Iniciar el Servidor en la Computadora](#1-cómo-iniciar-el-servidor-en-la-computadora)
2. [Panel de Login y Control de Roles (Super Admin vs Vendedor)](#2-panel-de-login-y-control-de-roles-super-admin-vs-vendedor)
3. [Cómo Conectar Celulares y Tablets por Wi-Fi](#3-cómo-conectar-celulares-y-tablets-por-wi-fi)
4. [Módulo Punto de Venta (POS) y Facturación Inmediata](#4-módulo-punto-de-venta-pos-y-facturación-inmediata)
5. [Cobro Opcional de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)](#5-cobro-opcional-de-impuestos-colombianos-iva-19-e-impoconsumo-8)
6. [Opciones al Cobrar: Imprimir Tirilla, WhatsApp, PDF y Correo](#6-opciones-al-cobrar-imprimir-tirilla-whatsapp-pdf-y-correo)
7. [Subir y Ajustar Fotos de Productos](#7-subir-y-ajustar-fotos-de-productos)
8. [Módulo de Ventas & Devoluciones (Anular Ventas Cobradas)](#8-módulo-de-ventas--devoluciones-anular-ventas-cobradas)
9. [Módulo de Inventario y Alertas de Stock](#9-módulo-de-inventario-y-alertas-de-stock)
10. [Módulo de Compras (Entradas de Mercancía)](#10-módulo-de-compras-entradas-de-mercancía)
11. [Módulo de Gastos Operativos (Enfriadores, Hielo, Servicios)](#11-módulo-de-gastos-operativos-enfriadores-hielo-servicios)
12. [Módulo de Dashboard y Cierre de Caja / Finanzas](#12-módulo-de-dashboard-y-cierre-de-caja--finanzas)
13. [Copia de Seguridad y Exportación a Excel](#13-copia-de-seguridad-y-exportación-a-excel)

---

## 1. Cómo Iniciar el Servidor en la Computadora

1. Abre la carpeta del sistema:
   `C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores`
2. Haz doble clic en el archivo:
   👉 **`iniciar_servidor.bat`**
3. Se abrirá la ventana de comandos e inmediatamente se cargará tu navegador web en:
   **`http://127.0.0.1:8000`**
4. Deja abierta la ventana negra de comandos mientras el negocio esté operando.

---

## 2. Panel de Login y Control de Roles (Super Admin vs Vendedor)

El sistema cuenta con autenticación segura y separación estricta de permisos según el perfil del trabajador:

| Perfil / Rol | Usuario Predeterminado | Contraseña | Permisos y Alcance |
| :--- | :--- | :--- | :--- |
| 👑 **Super Admin** | `admin` | `admin123` | **Control total**: POS, Inventario con fotos, Costos de compra, Márgenes de ganancia, Compras a proveedores, Gastos operativos, Finanzas, Devoluciones, **Gestión de Usuarios** y Exportación a Excel. |
| 👤 **Vendedor** | `vendedor` | `vendedor123` | **Solo Ventas**: Acceso exclusivo al Punto de Venta (POS) y visualización/reimpresión de tirillas. **Bloqueado:** No ve costos de compra, no ve ganancias, no puede devolver ventas, ni entrar a inventario, gastos, compras, usuarios o Excel. |

### 👥 Módulo de Gestión de Usuarios (Exclusivo Super Admin)
El Super Admin tiene a su disposición la pestaña **`Usuarios`** en la barra superior (o en el menú inferior en móviles):

1. **Ver cuentas creadas:**
   - Visualiza en una tabla limpia el nombre de usuario, nombre completo, rol (Super Admin o Vendedor), estado (Activo o Inactivo) y fecha de creación.
   - Tarjetas superiores con el conteo de total de cuentas, administradores y vendedores activos.

2. **Crear nuevo usuario:**
   - Presiona el botón azul **`+ Nuevo Usuario`**.
   - Ingresa: Nombre Completo, Nombre de Usuario (Login), Contraseña inicial (mínimo 4 caracteres), Rol (Super Admin o Vendedor) y Estado (Activo/Inactivo).
   - Presiona **`Guardar Usuario`**.

3. **Cambiar contraseña de cualquier usuario:**
   - En la fila del usuario, presiona el botón amarillo **`🔑 Clave`**.
   - Escribe la nueva contraseña en el cuadro emergente y presiona **`Actualizar Clave`**.
   - Por seguridad, el sistema cierra las sesiones activas de ese usuario para obligarlo a iniciar con la nueva clave.

4. **Editar información y permisos:**
   - En la fila del usuario, presiona el botón morado **`✏️ Editar`**.
   - Puedes actualizar el nombre completo, cambiar el rol entre Vendedor y Super Admin, o desactivar temporalmente la cuenta si el empleado ya no trabaja en el turno.

5. **Eliminar cuentas de usuario:**
   - Presiona el botón rojo **`🗑️ Eliminar`**.
   - El sistema solicita confirmación antes de borrar la cuenta.
   - **Mecanismos de Protección Integrados:**
     - Un Super Admin **no puede auto-eliminarse** por accidente mientras está en sesión.
     - El sistema **impide eliminar al último Super Admin** para garantizar que el negocio nunca quede sin administrador.

---

## 3. Cómo Conectar Celulares y Tablets por Wi-Fi

1. Conecta tu celular o tablet a la **misma red Wi-Fi** de la licorera.
2. En la barra superior, haz clic en el botón **`📱 Móvil Wi-Fi`**.
3. Apunta la cámara de tu celular al **Código QR** en pantalla.
4. Toca el enlace (ejemplo: `http://192.168.1.9:8000`) y podrás cobrar caminando por el local o las mesas desde cualquier dispositivo móvil o tablet.

---

## 4. Módulo Punto de Venta (POS) y Facturación Inmediata

1. Toca cualquier cerveza o licor para agregarlo a la orden (verás la foto o ícono del producto).
2. Modifica cantidades con **`+`** o **`-`**.
3. Presiona **`Cobrar e Imprimir`** (o presiona **F9** en teclado de PC).
4. Selecciona el método de pago:
   - **Efectivo:** Digita el dinero recibido o toca los botones de billetes (\$20k, \$50k, \$100k) para ver las **Vueltas / Cambio**.
   - **Nequi / Daviplata / Bancolombia / Datáfono**.

---

## 5. Cobro Opcional de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)

En Colombia, las licoreras, bares y expendios de bebidas pueden requerir aplicar o no impuestos al momento de facturar:

1. Al abrir la ventana de cobro (**F9** o botón verde), verás la sección **Impuestos Colombia (Opcionales)**.
2. Dispones de dos casillas independientes:
   - ☑️ **IVA Colombia (+19%):** Calcula automáticamente el 19% sobre el subtotal de los productos.
   - ☑️ **Impoconsumo INC (+8%):** Calcula automáticamente el 8% de impuesto nacional al consumo.
3. Puedes activar **ninguno** (por defecto para venta al detal sin factura fiscal), **uno de ellos**, o **ambos** a la vez.
4. La pantalla recalcula en tiempo real el desglose:
   $$\text{Total} = \text{Subtotal} + \text{IVA (19\%)} + \text{Impoconsumo (8\%)}$$
5. En la tirilla impresa, PDF, WhatsApp y reporte Excel se detalla con precisión cada impuesto cobrado y el nombre del vendedor responsable.

---

## 6. Opciones al Cobrar: Imprimir Tirilla, WhatsApp, PDF y Correo

Una vez cobrada la venta, se despliega la tirilla de factura con 4 opciones inmediatas:

### 🖨️ 1. Imprimir Tirilla / Factura
- Presiona **`Imprimir`**.
- El sistema activa el diálogo de impresión optimizado para tirilla térmica (58mm u 80mm) o formato media carta sin márgenes innecesarios.

### 📱 2. Compartir a WhatsApp
- Presiona **`WhatsApp`**.
- Si ingresaste el teléfono del cliente, se abrirá WhatsApp con el chat del cliente y el mensaje estructurado con subtotal, impuestos y vendedor:
  ```text
  🍺 LICORERA & CERVECERÍA 🍺
  🧾 COMPROBANTE DE COMPRA
  --------------------------------
  Ticket: #T-1012
  Fecha: 2026-10-25 15:30:00
  Pago: Efectivo
  Atendido por: Vendedor de Turno
  --------------------------------
  • 2x Cerveza Águila Original 330ml = $ 7.600
  --------------------------------
  Subtotal: $ 7.600
  IVA (19%): $ 1.444
  Impoconsumo (8%): $ 608
  TOTAL PAGADO: $ 9.652 COP
  --------------------------------
  ¡Muchas gracias por su compra! 🍻
  ```

### 📥 3. Descargar PDF
- Presiona **`PDF`**.
- El sistema genera y descarga automáticamente el archivo `Factura_T-XXXX.pdf` con diseño profesional de tirilla para enviar o archivar.

### ✉️ 4. Enviar a Correo Electrónico
- Presiona **`Al Correo`**.
- Escribe el correo del cliente y presiona **Enviar Factura**. Quedará registrado en la base de datos.

---

## 7. Subir y Ajustar Fotos de Productos

Puedes agregar y modificar fotos en cualquier momento:
- **Al crear un nuevo producto:** En la pestaña **`Inventario`** presiona **`+ Producto`** y selecciona la imagen.
- **En productos ya existentes (Ajuste de Fotos):**
  1. En la tabla de **`Inventario`**, haz clic en el botón **`Ajustar`** o directamente sobre la foto/icono del producto.
  2. Presiona **`Subir / Cambiar Foto`**.
  3. Selecciona una imagen desde la PC o **toma una foto con la cámara del celular o tablet**.
  4. También dispones del botón **`Quitar`** si deseas remover la foto y volver al icono general.
  5. Presiona **`Guardar Cambios`**. La foto se actualizará de inmediato en el POS y en el Inventario.

---

## 8. Módulo de Ventas & Devoluciones (Anular Ventas Cobradas)

*(Exclusivo para Super Admin)*

Si un cliente pide cambiar de bebida o hubo una equivocación en el cobro:
1. Con la sesión de **Super Admin**, ve a la pestaña **`Ventas & Facturas`**.
2. Ubica la venta (ejemplo: **T-1012**).
3. Presiona el botón rojo **`↩️ Devolver`**.
4. Escribe el motivo de la anulación y confirma.
5. **Efecto automático:**
   - Las botellas y latas vuelven a sumarse a la bodega.
   - El dinero y los impuestos cobrados se descuentan de las ventas netas del día para que el cuadre de caja sea exacto.
   - La venta queda sellada como **DEVUELTA / ANULADA**.

---

## 9. Módulo de Inventario y Alertas de Stock

*(Exclusivo para Super Admin)*

- 🟢 **DISP (Verde):** Existencias óptimas.
- 🟡 **BAJO (Amarillo):** Llegó al stock mínimo de reorden.
- 🔴 **AGOTADO (Rojo):** Sin existencias (el sistema bloquea ventas accidentales).
- **Botón `Ajustar`:** Abre el panel para:
  - Subir o reemplazar la foto de la botella.
  - Ajustar el stock físico (+ para entradas directas, - para roturas o mermas con motivo).
  - Modificar precios de compra (costo) y venta en pesos colombianos (COP).

---

## 10. Módulo de Compras (Entradas de Mercancía)

*(Exclusivo para Super Admin)*

Cuando llegue el camión de Bavaria o tu distribuidor de licores:
1. Ve a la pestaña **`Compras`** > **`+ Registrar`**.
2. Selecciona proveedor, producto, cantidad comprada y costo unitario.
3. Presiona **`Sumar al Inventario`** y las existencias se actualizarán de inmediato.

---

## 11. Módulo de Gastos Operativos (Enfriadores, Hielo, Servicios)

*(Exclusivo para Super Admin)*

Registra en la pestaña **`Gastos`**:
- **Servicios:** Recibo de luz mensual por neveras y enfriadores cerveceros.
- **Insumos:** Bolsas de hielo gourmet y vasos desechables.
- **Transporte / Fletes:** Flete de camión de reparto.
- **Personal:** Turnos de fin de semana o cajero.
- **Arriendo.**

---

## 12. Módulo de Dashboard y Cierre de Caja / Finanzas

*(Exclusivo para Super Admin)*

- **Ventas Activas:** Ingresos brutos en COP (sin contar devoluciones).
- **Costo de Mercancía (COGS):** Costo de compra de lo vendido.
- **Ganancia Bruta:** Ventas - Costo de productos.
- **Gastos Operativos:** Luz, hielo, arriendo, nómina.
- **GANANCIA NETA REAL (Recuadro verde):**
  $$\text{Ganancia Neta} = \text{Ganancia Bruta} - \text{Gastos Operativos}$$
  Dinero 100% líquido disponible para el dueño.
- **Recaudo por Medio de Pago:** Cuánto dinero debe haber en efectivo en el cajón y cuánto en Nequi/Daviplata/Bancolombia.

---

## 13. Copia de Seguridad y Exportación a Excel

*(Exclusivo para Super Admin)*

- **Descargar Excel:** Haz clic en el botón superior **`Excel`** para descargar un archivo `.xlsx` profesional con 3 hojas:
  1. **Inventario COP:** Códigos, productos, existencias, precios de costo y venta, y márgenes unitarios.
  2. **Ventas COP:** Ticket, fecha, método de pago, subtotal, IVA 19%, Impoconsumo 8%, total cobrado, ganancia bruta, estado y vendedor.
  3. **Gastos Operativos COP:** Fecha, concepto, categoría y monto en pesos colombianos.
- **Copia de Respaldo de Base de Datos:**
  El archivo SQLite que guarda toda tu información se encuentra en:
  `C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores\backend\licorera.db`
  Puedes copiarlo a una memoria USB o Google Drive cuando desees.
