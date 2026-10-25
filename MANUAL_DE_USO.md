# 📖 MANUAL DE USO Y ADMINISTRACIÓN
## Sistema de Gestión: Licores & Cervezas (POS, Fotos, IVA e Impoconsumo, Login por Roles, Hostinger & Finanzas COP)

> **Desarrollado por:** [LoNet Solutions](https://lonetsolutions.com/)  
> **Centro de Soporte Técnico:** [https://lonetsolutions.com/soporte/](https://lonetsolutions.com/soporte/)

Este manual te guiará paso a paso en el uso de tu sistema de ventas, control de inventario con fotos, facturación electrónica, impresión de tirillas, envío por WhatsApp, cobro opcional de impuestos colombianos (**IVA 19% e Impoconsumo 8%**), gestión de usuarios por roles (**Super Admin y Vendedor**), tanto en la **Nube en Hostinger** como en tu **Servidor Local sin internet**.

---

## 📑 Tabla de Contenido
1. [Modalidades de Acceso: Nube (Hostinger) vs Servidor Local](#1-modalidades-de-acceso-nube-hostinger-vs-servidor-local)
2. [Cuentas de Acceso y Control de Roles (Super Admin vs Vendedor)](#2-cuentas-de-acceso-y-control-de-roles-super-admin-vs-vendedor)
3. [Módulo de Gestión de Usuarios y Accesos (Exclusivo Super Admin)](#3-módulo-de-gestión-de-usuarios-y-accesos-exclusivo-super-admin)
4. [Ventana de Auditoría & Historial de Movimientos de Cuentas](#4-ventana-de-auditoría--historial-de-movimientos-de-cuentas)
5. [Diseño Adaptativo Móvil y Distribución en Teléfonos (Top Header)](#5-diseño-adaptativo-móvil-y-distribución-en-teléfonos-top-header)
6. [Cómo Conectar Celulares y Tablets por Wi-Fi o Internet](#6-cómo-conectar-celulares-y-tablets-por-wi-fi-o-internet)
7. [Módulo Punto de Venta (POS) y Facturación Inmediata](#7-módulo-punto-de-venta-pos-y-facturación-inmediata)
8. [Cobro Opcional de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)](#8-cobro-opcional-de-impuestos-colombianos-iva-19-e-impoconsumo-8)
9. [Opciones al Cobrar: Imprimir Tirilla, WhatsApp, PDF y Correo](#9-opciones-al-cobrar-imprimir-tirilla-whatsapp-pdf-y-correo)
10. [Subir y Ajustar Fotos de Productos](#10-subir-y-ajustar-fotos-de-productos)
11. [Módulo de Ventas & Devoluciones (Anular Ventas Cobradas)](#11-módulo-de-ventas--devoluciones-anular-ventas-cobradas)
12. [Módulo de Inventario y Alertas de Stock](#12-módulo-de-inventario-y-alertas-de-stock)
13. [Módulo de Compras (Entradas de Mercancía)](#13-módulo-de-compras-entradas-de-mercancía)
14. [Módulo de Gastos Operativos (Enfriadores, Hielo, Servicios)](#14-módulo-de-gastos-operativos-enfriadores-hielo-servicios)
15. [Sistema de Apertura y Cierre de Caja Registradora (Turnos, Arqueo & Reporte Z)](#15-sistema-de-apertura-y-cierre-de-caja-registradora-turnos-arqueo--reporte-z)
16. [Módulo de Dashboard y Finanzas](#16-módulo-de-dashboard-y-finanzas)
17. [Copia de Seguridad y Exportación a Excel](#17-copia-de-seguridad-y-exportación-a-excel)
18. [Repositorio de Código en GitHub](#18-repositorio-de-código-en-github)

---

## 1. Modalidades de Acceso: Nube (Hostinger) vs Servidor Local

El sistema está configurado para operar en dos modalidades según tus necesidades:

### 🌐 Opción A: Acceso en la Nube (Hostinger 24/7)
Tu plataforma se encuentra desplegada y lista para usar en internet en:
👉 **`https://silver-emu-794595.hostingersite.com/`**

- **Ventajas:**
  - Accede desde cualquier celular, tablet o computador en cualquier parte del mundo.
  - Conexión segura protegida con certificado SSL (**HTTPS**).
  - No requiere tener la computadora del negocio encendida para consultar ventas o inventario.

---

### 💻 Opción B: Servidor Local (100% Offline sin Internet)
Si la licorera se queda sin internet o prefieres operar en una máquina local fija:
1. Abre la carpeta del sistema:
   `C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores`
2. Haz doble clic en el archivo:
   👉 **`iniciar_servidor.bat`**
3. Se abrirá la ventana de comandos e inmediatamente se cargará tu navegador en:
   **`http://127.0.0.1:8000`**
4. Deja abierta la ventana negra de comandos mientras el negocio esté operando.

---

## 2. Cuentas de Acceso y Control de Roles (Super Admin vs Vendedor)

El sistema cuenta con autenticación segura y separación estricta de permisos. El inicio de sesión se realiza ingresando manualmente usuario y contraseña:

| Perfil / Rol | Usuario Predeterminado | Contraseña | Permisos y Alcance |
| :--- | :--- | :--- | :--- |
| 👑 **Super Admin** | `admin` | `admin123` | **Control total**: POS, Inventario con fotos, Costos de compra, Márgenes de ganancia, Compras a proveedores, Gastos operativos, Finanzas, Devoluciones, **Gestión de Usuarios** y Exportación a Excel. |
| 👤 **Vendedor** | `vendedor` | `vendedor123` | **Solo Ventas**: Acceso exclusivo al Punto de Venta (POS) y visualización/reimpresión de tirillas. **Bloqueado:** No ve costos de compra, no ve ganancias, no puede devolver ventas, ni entrar a inventario, gastos, compras, usuarios o Excel. |

---

## 3. Módulo de Gestión de Usuarios y Accesos (Exclusivo Super Admin)

El Super Admin tiene a su disposición la pestaña **`Usuarios`** en la barra de navegación:

1. **Ver cuentas creadas:**
   - Tabla completa con el nombre de usuario, nombre del empleado, rol (👑 Super Admin o 👤 Vendedor), estado (🟢 Activo o 🔴 Inactivo) y fecha de registro.
   - Tarjetas superiores con el conteo de total de cuentas, administradores y vendedores activos.

2. **Crear nuevo usuario (Cajero / Vendedor):**
   - Presiona el botón azul **`+ Nuevo Usuario`**.
   - Ingresa: Nombre Completo, Nombre de Usuario (Login), Contraseña inicial (mínimo 4 caracteres), Rol (Super Admin o Vendedor) y Estado (Activo/Inactivo).
   - Presiona **`Guardar Usuario`**.

3. **Cambiar contraseña de cualquier usuario:**
   - En la fila del usuario, presiona el botón amarillo **`🔑 Clave`**.
   - Escribe la nueva contraseña y presiona **`Actualizar Clave`**.
   - Por seguridad, el sistema cierra las sesiones activas de ese usuario para obligarlo a identificarse con la nueva clave.

4. **Editar información y suspender accesos:**
   - En la fila del usuario, presiona el botón morado **`✏️ Editar`**.
   - Puedes actualizar el nombre del empleado, ascenderlo de rol, o cambiar su estado a *🔴 Inactivo* para bloquearle el acceso si ya no trabaja en el turno.

5. **Eliminar cuentas de usuario:**
   - Presiona el botón rojo **`🗑️ Eliminar`**.
   - **Protecciones de seguridad:** Un Super Admin no puede auto-eliminarse mientras está en sesión, ni tampoco se permite eliminar al último Super Admin del negocio.

---

## 4. Ventana de Auditoría & Historial de Movimientos de Cuentas

*(Exclusivo para Super Admin)*

Para garantizar la máxima seguridad y control en tu negocio, el sistema incluye un **Módulo de Auditoría Inmutable** que rastrea todas las actividades críticas en tiempo real:

### 🛡️ ¿Cómo acceder a la Auditoría?
1. **Desde la barra superior (Top Header):** Presiona el botón morado **`🛡️ Auditoría`**.
2. **Desde la pestaña `Usuarios`:** Presiona el botón **`🛡️ Historial Auditoría`**.

### 📋 Actividades Auditadas Automáticamente:
- **Seguridad & Sesiones:**
  - 🟢 `LOGIN_EXITOSO`: Registro de qué usuario ingresó al sistema, fecha, hora y dirección IP.
  - 🔴 `LOGIN_FALLIDO`: Intentos no autorizados con contraseñas incorrectas.
  - 🟠 `LOGIN_BLOQUEADO`: Intentos de ingreso con usuarios suspendidos o inactivos.
  - ⚪ `LOGOUT`: Cierre de sesión de cualquier usuario o cajero.
- **Gestión de Cuentas:**
  - 🔵 `USUARIO_CREADO`: Creación de nuevas cuentas de vendedor o administrador.
  - 🟠 `USUARIO_MODIFICADO`: Cambios de nombre, activación/desactivación o ascenso de rol.
  - 🟣 `PASSWORD_CAMBIADA`: Actualizaciones de contraseñas de acceso.
  - 🔴 `USUARIO_ELIMINADO`: Eliminación de personal del sistema.
- **Operaciones de Caja y Stock:**
  - 🟢 `VENTA_REGISTRADA`: Número de ticket cobrado, monto total en COP, medio de pago y empleado que atendió.
  - 🔴 `VENTA_DEVUELTA`: Devoluciones autorizadas por el administrador, ticket, monto devuelto y motivo especificado.
  - 🔵 `STOCK_AJUSTADO`: Ajustes manuales de existencias en el inventario con motivo.

### 🔍 Herramientas de la Ventana de Auditoría:
- **Buscador en tiempo real:** Filtra instantáneamente por nombre de usuario, acción o detalle.
- **Filtro por Módulo:** Seguridad, Usuarios, Ventas o Inventario.
- **Filtro por Tipo de Acción:** Login, Creación, Devolución, etc.
- **Vista Responsiva:** Tabla detallada en computadores y tarjetas táctiles optimizadas en celulares.

---

## 5. Diseño Adaptativo Móvil y Distribución en Teléfonos (Top Header)

El sistema cuenta con una arquitectura visual optimizada específicamente para pantallas móviles de 360px a 414px (smartphones Android y iPhone):

- **Distribución Limpia y Sin Desbordamiento:**
  - El logo y título **`LICORES & CERVEZAS [COP]`** se auto-ajustan proporcionalmente evitando saltos de línea antiestéticos o scroll horizontal.
  - En teléfonos, el enlace directo a **[LoNet Solutions](https://lonetsolutions.com/)** se muestra en tipografía compacta bajo el título.
- **Optimización de Botones de Cabecera:**
  - El botón `📱 Móvil Wi-Fi` se oculta automáticamente en teléfonos (ya que estás operando directamente desde el móvil) liberando espacio útil, y se muestra en computadores y tablets.
  - Los botones de acción rápida (`🛡️ Auditoría`, `📖 Manual`, `🎧 Soporte`, `Avatar` y `Cerrar Sesión`) cuentan con proporciones táctiles de fácil toque con el pulgar.
- **Barra de Navegación Inferior (Bottom Bar):**
  - Acceso inmediato a **POS, Ventas, Stock, Finanzas, Compras, Gastos y Usuarios** al alcance de una sola mano.

---

## 6. Cómo Conectar Celulares y Tablets por Wi-Fi o Internet

- **Desde Internet (Hostinger):**
  Abre Chrome o Safari en tu celular o tablet e ingresa a:
  👉 **`https://silver-emu-794595.hostingersite.com/`**
- **En Red Wi-Fi Local (Sin Internet):**
  1. Conecta el celular a la misma red Wi-Fi de la computadora del negocio.
  2. En la barra superior de la computadora, haz clic en **`📱 Móvil Wi-Fi`**.
  3. Apunta la cámara del celular al **Código QR** y toca el enlace para empezar a vender en mesas.

---

## 7. Módulo Punto de Venta (POS) y Facturación Inmediata

1. Toca cualquier cerveza o licor para agregarlo a la orden (verás la foto o ícono del producto).
2. Modifica cantidades con **`+`** o **`-`**.
3. En celulares, toca la barra flotante verde inferior **`Ver Carrito`** para revisar el pedido.
4. Presiona **`Cobrar e Imprimir`** (o pulsa la tecla **F9** en teclado de PC).
5. Selecciona el método de pago:
   - **Efectivo:** Digita el dinero recibido o toca los botones de billetes (\$10k, \$20k, \$50k, \$100k) para ver el **Cambio / Vueltas**.
   - **Nequi / Daviplata / Bancolombia / Datáfono / Fiado**.

---

## 8. Cobro Opcional de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)

En Colombia, las licoreras y bares pueden requerir o no aplicar impuestos al momento de cobrar:

1. Al abrir la ventana de cobro (**F9** o botón verde), verás la sección **Impuestos Colombia (Opcionales)**.
2. Dispones de dos casillas independientes:
   - ☑️ **IVA Colombia (+19%):** Calcula automáticamente el 19% sobre el subtotal de los productos.
   - ☑️ **Impoconsumo INC (+8%):** Calcula automáticamente el 8% de impuesto nacional al consumo.
3. Puedes activar **ninguno** (venta tradicional al detal), **uno de ellos**, o **ambos** a la vez.
4. La pantalla recalcula en tiempo real el desglose:
   $$\text{Total} = \text{Subtotal} + \text{IVA (19\%)} + \text{Impoconsumo (8\%)}$$
5. En la tirilla impresa, PDF, WhatsApp y reporte Excel se detalla con precisión cada impuesto cobrado y el nombre del vendedor responsable.

---

## 9. Opciones al Cobrar: Imprimir Tirilla, WhatsApp, PDF y Correo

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
  Ticket: #T-1020
  Fecha: 2026-10-25 15:30:00
  Pago: Nequi
  Atendido por: Vendedor de Turno
  --------------------------------
  • 1x Aguardiente Antioqueño Tapa Azul 750ml = $ 54.000
  --------------------------------
  Subtotal: $ 54.000
  IVA (19%): $ 10.260
  Impoconsumo (8%): $ 4.320
  TOTAL PAGADO: $ 68.580 COP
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

## 10. Subir y Ajustar Fotos de Productos

Puedes agregar y modificar fotos en cualquier momento:
- **Al crear un nuevo producto:** En la pestaña **`Inventario`** presiona **`+ Producto`** y selecciona la imagen.
- **En productos ya existentes (Ajuste de Fotos):**
  1. En la tabla de **`Inventario`**, haz clic en el botón **`Ajustar`** o directamente sobre la foto/icono del producto.
  2. Presiona **`Subir / Cambiar Foto`**.
  3. Selecciona una imagen desde la PC o **toma una foto con la cámara del celular o tablet**.
  4. También dispones del botón **`Quitar`** si deseas remover la foto y volver al icono general.
  5. Presiona **`Guardar Cambios`**. La foto se actualizará de inmediato en el POS y en el Inventario.

---

## 11. Módulo de Ventas & Devoluciones (Anular Ventas Cobradas)

*(Exclusivo para Super Admin)*

Si un cliente pide cambiar de bebida o hubo una equivocación en el cobro:
1. Con la sesión de **Super Admin**, ve a la pestaña **`Ventas & Facturas`**.
2. Ubica la venta (ejemplo: **T-1020**).
3. Presiona el botón rojo **`↩️ Devolver`**.
4. Escribe el motivo de la anulación y confirma.
5. **Efecto automático:**
   - Las botellas y latas vuelven a sumarse a la bodega.
   - El dinero y los impuestos cobrados se descuentan de las ventas netas del día para que el cuadre de caja sea exacto.
   - La venta queda sellada como **DEVUELTA / ANULADA**.

---

## 12. Módulo de Inventario y Alertas de Stock

*(Exclusivo para Super Admin)*

- 🟢 **DISP (Verde):** Existencias óptimas.
- 🟡 **BAJO (Amarillo):** Llegó al stock mínimo de reorden.
- 🔴 **AGOTADO (Rojo):** Sin existencias (el sistema bloquea ventas accidentales).
- **Botón `Ajustar`:** Abre el panel para:
  - Subir o reemplazar la foto de la botella.
  - Ajustar el stock físico (+ para entradas directas, - para roturas o mermas con motivo).
  - Modificar precios de compra (costo) y venta en pesos colombianos (COP).

---

## 13. Módulo de Compras (Entradas de Mercancía)

*(Exclusivo para Super Admin)*

Cuando llegue el camión de Bavaria o tu distribuidor de licores:
1. Ve a la pestaña **`Compras`** > **`+ Registrar`**.
2. Selecciona proveedor, producto, cantidad comprada y costo unitario.
3. Presiona **`Sumar al Inventario`** y las existencias se actualizarán de inmediato.

---

## 14. Módulo de Gastos Operativos (Enfriadores, Hielo, Servicios)

*(Exclusivo para Super Admin)*

Registra en la pestaña **`Gastos`**:
- **Servicios:** Recibo de luz mensual por neveras y enfriadores cerveceros.
- **Insumos:** Bolsas de hielo gourmet y vasos desechables.
- **Transporte / Fletes:** Flete de camión de reparto.
- **Personal:** Turnos de fin de semana o cajero.
- **Arriendo.**

---

## 15. Sistema de Apertura y Cierre de Caja Registradora (Turnos, Arqueo & Reporte Z)

El sistema cuenta con un módulo profesional de control de caja registradora para cajeros y administradores:

### A. Apertura de Turno de Caja
1. Al iniciar la jornada laboral, haz clic en el botón superior **`Caja Cerrada`** o ingresa a la pestaña **`Caja`**.
2. Presiona **`Abrir Turno de Caja con Base`**.
3. Ingresa la **Base Inicial de Caja (COP)** (efectivo con el que arranca la gaveta para entregar cambio). Puedes usar los botones de acceso rápido ($50.000, $100.000, $200.000, $300.000).
4. El indicador superior cambiará a verde: `🟢 Caja Abierta (#Turno)`.

### B. Movimientos Manuales de Caja
Durante el turno pueden ocurrir movimientos de dinero no asociados a ventas directas:
- **`+ Entrada de Efectivo`**: Ingreso de dinero extra para cambio de billetes o base adicional.
- **`- Retiro de Efectivo`**: Salida controlada de dinero (retiro de seguridad a caja fuerte, pago imprevisto).
Cada movimiento queda auditado con fecha, hora, responsable y concepto.

### C. Arqueo y Cierre de Caja (Reporte Z)
Al finalizar el turno o jornada:
1. En la pestaña **`Caja`**, haz clic en **`Cerrar Caja & Arqueo`**.
2. El sistema muestra el balance teórico en tiempo real:
   - Base Inicial
   - (+) Ventas en Efectivo
   - (±) Movimientos Netos (Entradas / Salidas)
   - (-) Gastos Pagados en Efectivo
   - (-) Devoluciones en Efectivo
   - **(=) Efectivo Teórico Esperado en Gaveta**
3. El cajero ingresa el **Efectivo Real Contado** del arqueo físico.
4. El sistema calcula inmediatamente la diferencia:
   - `Cuadre Exacto ✅ ($0)`
   - `Sobrante de Caja 🟢 (+ $X)`
   - `Faltante de Caja 🔴 (- $X)`
5. Al confirmar el cierre, se genera de inmediato el **Comprobante Térmico Reporte Z (58mm/80mm)** con desglose de ventas por medios de pago, diferencias y líneas de firma para cajero y administrador.

### D. Historial de Turnos
En la parte inferior de la pestaña **`Caja`**, se conserva el historial inmutable de todos los turnos anteriores, con acceso en 1 clic para consultar o reimprimir cualquier Reporte Z.

---

## 16. Módulo de Dashboard y Finanzas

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

## 17. Copia de Seguridad y Exportación a Excel

*(Exclusivo para Super Admin)*

- **Descargar Reporte Excel:** Haz clic en el botón superior **`Excel`** para descargar el archivo con:
  1. **Inventario COP:** Códigos, productos, existencias, precios de costo y venta, y márgenes unitarios.
  2. **Ventas COP:** Ticket, fecha, método de pago, subtotal, IVA 19%, Impoconsumo 8%, total cobrado, ganancia bruta, estado y vendedor.
  3. **Gastos Operativos COP:** Fecha, concepto, categoría y monto en pesos colombianos.
- **Copia de Respaldo de Base de Datos:**
  El archivo SQLite que guarda toda tu información se encuentra en:
  `backend/licorera.db` (en servidor local) o en `data/licorera.db` (en Hostinger).

---

## 18. Repositorio de Código y Control de Versiones en GitHub

El proyecto está vinculado a tu repositorio oficial en GitHub:
👉 **[https://github.com/Luisigle97/Modulo-Simple-POS](https://github.com/Luisigle97/Modulo-Simple-POS)**

### 🚀 Cómo sincronizar y subir cambios automáticamente:
Dispones de un script de 1 solo clic en la carpeta del proyecto:
1. Haz doble clic en el archivo:
   👉 **`subir_a_github.bat`**
2. El script detectará los cambios, creará el commit y los enviará automáticamente a la rama `main` en GitHub.

### ⌨️ O desde la consola / terminal:
```bash
git add .
git commit -m "Actualización del sistema POS"
git push -u origin main
```

> **Autenticación SSH Configurada:** Tu clave SSH ya se encuentra vinculada exitosamente a tu cuenta de GitHub (`Luisigle97`). Las subidas se ejecutan de forma directa e inmediata sin solicitar contraseñas.
