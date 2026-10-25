# 📖 MANUAL INTEGRAL DE USO Y ADMINISTRACIÓN
## Sistema de Gestión Simple POS — Licores, Cervezas & Retail
### *(Ventas, Facturación, Control de Caja, Inventario con Fotos, Impuestos DIAN, Roles & Finanzas COP)*

> **Desarrollador Oficial:** [LoNet Solutions](https://lonetsolutions.com/)  
> **Centro de Soporte & Asistencia:** [https://lonetsolutions.com/soporte/](https://lonetsolutions.com/soporte/)  
> **Repositorio Oficial:** [https://github.com/Luisigle97/Modulo-Simple-POS](https://github.com/Luisigle97/Modulo-Simple-POS)  
> **Plataforma en Producción:** [https://silver-emu-794595.hostingersite.com/](https://silver-emu-794595.hostingersite.com/)  
> **Live Demo Interactivo:** [https://lonetsolutions.com/demo/pos/](https://lonetsolutions.com/demo/pos/)  

---

## 📑 Tabla de Contenido General

1. [Visión General de la Plataforma](#1-visión-general-de-la-plataforma)
2. [Arquitectura y Modos de Despliegue (Local Offline vs Nube Hostinger)](#2-arquitectura-y-modos-de-despliegue-local-offline-vs-nube-hostinger)
3. [Seguridad, Cuentas de Acceso y Jerarquía de Roles](#3-seguridad-cuentas-de-acceso-y-jerarquía-de-roles)
4. [Módulo de Gestión de Usuarios y Cambio de Claves](#4-módulo-de-gestión-de-usuarios-y-cambio-de-claves)
5. [Módulo Punto de Venta (POS) y Operatoria Rápida](#5-módulo-punto-de-venta-pos-y-operatoria-rápida)
6. [Régimen de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)](#6-régimen-de-impuestos-colombianos-iva-19-e-impoconsumo-8)
7. [Medios de Pago Colombianos y Control de Vueltas](#7-medios-de-pago-colombianos-y-control-de-vueltas)
8. [Sistema Integral de Apertura y Cierre de Caja (Turnos, Arqueo & Reporte Z)](#8-sistema-integral-de-apertura-y-cierre-de-caja-turnos-arqueo--reporte-z)
9. [Facturación, Comprobantes e Impresión Térmica](#9-facturación-comprobantes-e-impresión-térmica)
10. [Módulo de Ventas & Anulaciones (Devolución de Tickets)](#10-módulo-de-ventas--anulaciones-devolución-de-tickets)
11. [Módulo de Inventario, Semáforo de Stock y Carga de Fotografías](#11-módulo-de-inventario-semáforo-de-stock-y-carga-de-fotografías)
12. [Módulo de Compras (Entradas de Mercancía de Proveedores)](#12-módulo-de-compras-entradas-de-mercancía-de-proveedores)
13. [Módulo de Gastos Operativos (Enfriadores, Hielo, Nómina y Arriendo)](#13-módulo-de-gastos-operativos-enfriadores-hielo-nómina-y-arriendo)
14. [Dashboard Financiero y Rentabilidad Líquida en Tiempo Real](#14-dashboard-financiero-y-rentabilidad-líquida-en-tiempo-real)
15. [Módulo de Auditoría Forense y Trazabilidad de Eventos](#15-módulo-de-auditoría-forense-y-trazabilidad-de-eventos)
16. [Conectividad Móvil por Red Wi-Fi Local (Meseros / Comanderas)](#16-conectividad-móvil-por-red-wi-fi-local-meseros--comanderas)
17. [Copias de Seguridad y Exportación a Excel](#17-copias-de-seguridad-y-exportación-a-excel)
18. [Control de Versiones y Mantenimiento con GitHub](#18-control-de-versiones-y-mantenimiento-con-github)

---

## 1. Visión General de la Plataforma

**Simple POS** es una solución integral de software diseñada para optimizar los procesos comerciales de licoreras, estancos, cervecerías, gastrobares, minimarkets y tiendas de conveniencia en Colombia.

### ✨ Principales Características:
- **Agilidad Extrema en Mostrador:** Registro de ventas en menos de 3 segundos con teclado (F9), pantalla táctil o lector de códigos de barras.
- **Doble Modo Operativo:** Funciona 100% desconectado de internet en red local o sincronizado en la nube 24/7.
- **Control de Turnos de Caja Registradora:** Apertura con base inicial en efectivo, registro de entradas y retiros manuales, arqueo físico asistido con cálculo en vivo de sobrantes/faltantes y emisión del **Reporte Z** térmico.
- **Multicanal de Facturación:** Impresión de tirillas de 58mm y 80mm, envío con un solo toque a **WhatsApp** del cliente, descarga de **PDF** y despacho por correo electrónico.
- **Cumplimiento Tributario Colombiano:** Selección opcional por venta de **IVA (19%)** e **Impoconsumo INC (8%)**.
- **Gestión Visual de Inventario:** Galería de fotografías para cada producto (tomadas directamente desde la cámara del celular o subidas desde el computador), alertas semafóricas (🟢 Óptimo, 🟡 Bajo, 🔴 Agotado) y control de mermas.
- **Finanzas en Tiempo Real:** Cálculo automático de Costo de Mercancía Vendida (COGS), Margen Comercial y **Ganancia Neta Líquida** descontando gastos operativos de refrigeración y servicios.

---

## 2. Arquitectura y Modos de Despliegue (Local Offline vs Nube Hostinger)

La plataforma cuenta con un núcleo de software dual para garantizar que el negocio **nunca se detenga**, incluso si hay cortes de energía o caídas en la conexión a internet.

```
┌────────────────────────────────────────────────────────────────────────┐
│                   SIMPLE POS — ARQUITECTURA DUAL                       │
├───────────────────────────────────┬────────────────────────────────────┤
│   MODO A: LOCAL OFFLINE (PC)      │   MODO B: NUBE HOSTINGER 24/7      │
│   • Python 3.10+ / FastAPI        │   • PHP 8.3 / SQLite 3             │
│   • Uvicorn ASGI Server           │   • Apache / LiteSpeed             │
│   • Base de datos: licorera.db    │   • Base de datos: licorera.db     │
│   • Sin dependencia de internet   │   • Certificado SSL (HTTPS)        │
│   • Acceso: http://127.0.0.1:8000 │   • Acceso global desde cualquier  │
│   • Inicio con 1 clic:            │     lugar y dispositivo.           │
│     iniciar_servidor.bat          │                                    │
└───────────────────────────────────┴────────────────────────────────────┘
```

### 💻 Opción A: Servidor Local (100% Offline)
Ideal para puntos de venta fijos que requieren máxima velocidad y tolerancia a fallas de internet.
1. Abre la carpeta del sistema en tu equipo principal:
   `C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores`
2. Ejecuta haciendo doble clic en el archivo:
   👉 **`iniciar_servidor.bat`**
3. El sistema iniciará el motor FastAPI y abrirá automáticamente tu navegador predeterminado en:
   **`http://127.0.0.1:8000`**
4. Mantén abierta la consola de comandos mientras el establecimiento esté en horario de atención.

### 🌐 Opción B: Despliegue en la Nube (Hostinger)
Permite a los administradores y dueños supervisar ventas, inventario y finanzas en tiempo real desde cualquier lugar del mundo.
- **Dominio de Producción:** [https://silver-emu-794595.hostingersite.com/](https://silver-emu-794595.hostingersite.com/)
- **Demostración en Vivo:** [https://lonetsolutions.com/demo/pos/](https://lonetsolutions.com/demo/pos/)
- Totalmente protegido mediante cifrado SSL de 256 bits y respaldos programados en el hosting.

---

## 3. Seguridad, Cuentas de Acceso y Jerarquía de Roles

El sistema implementa separación estricta de responsabilidades mediante control de acceso basado en roles (RBAC).

```
                     ┌───────────────────────┐
                     │   ACCESO AL SISTEMA   │
                     └──────────┬────────────┘
                                │
                 ┌──────────────┴──────────────┐
                 ▼                             ▼
       👑 SUPER ADMINISTRADOR         👤 VENDEDOR / CAJERO
       • Control total del sistema    • Punto de Venta (POS)
       • Costos de compra y márgenes  • Consulta de tickets propios
       • Modificación de inventario   • Turno de Caja (Arqueo/Cierre)
       • Compras a proveedores        • Reimpresión de tirillas
       • Gastos operativos            
       • Anulación de ventas (Dev)    🚫 RESTRINGIDO:
       • Gestión de usuarios y claves • Sin acceso a costos ni margen
       • Auditoría forense            • Sin acceso a inventario/gastos
       • Exportación a Excel          • Sin permiso para anular ventas
```

### Credenciales Predeterminadas:
| Perfil / Rol | Usuario | Contraseña | Alcance y Permisos |
| :--- | :--- | :--- | :--- |
| 👑 **Super Admin** | `admin` | `admin123` | Control total del sistema, auditoría, configuración, usuarios, costos y reportes financieros. |
| 👤 **Vendedor** | `vendedor` | `vendedor123` | Operación ágil de ventas en POS, consulta de tickets, apertura y cierre de su turno de caja registradora. |

> [!IMPORTANT]
> Se recomienda cambiar las contraseñas predeterminadas inmediatamente después de la instalación inicial utilizando el módulo de gestión de usuarios.

---

## 4. Módulo de Gestión de Usuarios y Cambio de Claves

*(Exclusivo para Super Administradores)*

Ubicado en la pestaña **`Usuarios`** de la barra de navegación:

1. **Monitoreo de Personal:**
   - Panel de control con métricas en tiempo real de cuentas totales, administradores activos y cajeros habilitados.
   - Tabla detallada con nombre de usuario, nombre del empleado, rol asignado, estado operativo y fecha de registro.
2. **Creación de Nuevos Colaboradores:**
   - Presiona el botón azul **`+ Nuevo Usuario`**.
   - Completa el formulario con:
     - Nombre Completo (ej: *Carlos Mario Gómez*).
     - Nombre de Usuario único (ej: *carlos_caja*).
     - Contraseña temporal (mínimo 4 caracteres).
     - Rol de acceso (*Super Admin* o *Vendedor*).
     - Estado inicial (*Activo*).
   - Haz clic en **`Guardar Usuario`**. La acción quedará registrada en el log de auditoría.
3. **Cambio Rápido de Contraseña:**
   - En la fila del usuario correspondiente, presiona el botón amarillo **`🔑 Clave`**.
   - Digita la nueva clave y confirma en **`Actualizar Clave`**.
   - Por protocolo de seguridad, las sesiones activas del usuario se invalidan de inmediato para exigir la nueva contraseña.
4. **Modificación y Suspensión de Cuentas:**
   - Presiona el botón morado **`✏️ Editar`** para actualizar nombres o suspender temporalmente el acceso marcando el estado como *🔴 Inactivo*.
5. **Eliminación Segura de Usuarios:**
   - Presiona el botón rojo **`🗑️ Eliminar`**.
   - El sistema cuenta con salvaguardas que impiden la auto-eliminación del administrador en sesión y evitan que el negocio se quede sin al menos un Super Admin activo.

---

## 5. Módulo Punto de Venta (POS) y Operatoria Rápida

La pantalla de venta está optimizada ergonómicamente con una paleta oscura de alto contraste (*Obsidian Dark* con acentos *Malt Gold*), reduciendo la fatiga visual del cajero durante turnos nocturnos.

### Pasos para Realizar una Venta:
1. **Búsqueda del Producto:**
   - **Lector de Código de Barras:** Escanea el código en la lata o botella; el producto se agregará de forma instantánea al carrito.
   - **Buscador Predictivo:** Escribe cualquier fragmento del nombre (ej: *Antioqueño*, *Águila*, *Corona*, *Whisky*).
   - **Filtros por Categoría:** Toca los filtros superiores (*Todas, Cervezas Nacionales, Cervezas Importadas, Licores, Aguardientes, Rones, Whiskies, Cigarrillos, Snacks*).
2. **Selección y Cantidades:**
   - Haz clic o pulsa con el dedo sobre la tarjeta del producto deseado.
   - En el panel del carrito (a la derecha en PC o en la barra flotante inferior en celulares):
     - Usa los botones **`+`** y **`-`** para modificar unidades.
     - Usa el botón rojo de papelera para remover un ítem.
3. **Finalización de la Venta:**
   - Pulsa el botón verde **`Cobrar e Imprimir`** o presiona la tecla **F9** en tu teclado.
   - Se abrirá la ventana modal de liquidación y cobro.

---

## 6. Régimen de Impuestos Colombianos (IVA 19% e Impoconsumo 8%)

En Colombia, las normativas de la DIAN exigen diferentes esquemas tributarios según la tipología del negocio (régimen simplificado/no responsable de IVA, régimen común, o negocios de expendio de bebidas a la mesa con Impuesto Nacional al Consumo).

Simple POS resuelve esta necesidad mediante **selectores independientes y automáticos**:

```
┌────────────────────────────────────────────────────────┐
│          SELECCIÓN DE IMPUESTOS EN EL COBRO            │
├────────────────────────────────────────────────────────┤
│ [ ] Sin Impuestos (Venta al detal directa)             │
│ [x] IVA Colombia (+19%)                                │
│ [x] Impuesto Nacional al Consumo - INC (+8%)           │
└────────────────────────────────────────────────────────┘
```

- **Cálculo en Tiempo Real:**
  $$\text{Subtotal} = \sum (\text{Precio Unitario} \times \text{Cantidad})$$
  $$\text{IVA (19\%)} = \text{Subtotal} \times 0.19$$
  $$\text{Impoconsumo (8\%)} = \text{Subtotal} \times 0.08$$
  $$\text{Total a Cobrar} = \text{Subtotal} + \text{IVA} + \text{Impoconsumo}$$
- **Flexibilidad:** El cajero puede dejar ambos desmarcados para ventas al detal exentas, activar únicamente el IVA (19%), únicamente el Impoconsumo (8%), o ambos si la legislación de su establecimiento lo exige.
- El desglose tributario exacto se imprime en la tirilla, se envía en el mensaje de WhatsApp y se audita en los reportes de Excel.

---

## 7. Medios de Pago Colombianos y Control de Vueltas

Al liquidar una venta, el cajero puede seleccionar el canal de pago correspondiente:

1. **Efectivo:**
   - El sistema despliega botones rápidos de denominaciones de billetes colombianos:
     **`$10.000`** | **`$20.000`** | **`$50.000`** | **`$100.000`**
   - También permite digitar un valor personalizado recibido del cliente.
   - Calcula de forma instantánea el valor del **Cambio / Vueltas** a entregar en números grandes y destacados para evitar errores de conteo en horas de alta afluencia.
2. **Transferencias Digitales (Nequi / Daviplata / Bancolombia / QR):**
   - Muestra el valor exacto a transferir para que el cliente escanee el código QR del negocio.
   - El cobro ingresa directamente a las métricas electrónicas sin alterar la gaveta de efectivo físico.
3. **Datáfono / Tarjetas Débito y Crédito:**
   - Registro para conciliación con vouchers de Redebán o Credibanco.
4. **Fiado / Crédito:**
   - Permite registrar el nombre del cliente y teléfono para control de cartera.

---

## 8. Sistema Integral de Apertura y Cierre de Caja (Turnos, Arqueo & Reporte Z)

El módulo de caja registradora garantiza un control estricto de los flujos de dinero físico, previniendo fugas no autorizadas y facilitando los cambios de turno entre cajeros.

```
       CICLO DE VIDA DEL TURNO DE CAJA
       ──────────────────────────────
           [1. APERTURA CON BASE]
                     │
                     ▼
       ┌─────────────────────────────┐
       │   JORNADA ACTIVA DE VENTAS  │
       │  • Ventas en Efectivo       │
       │  • Entradas manuales (+)    │
       │  • Retiros manuales (-)     │
       │  • Gastos en efectivo (-)   │
       │  • Devoluciones (-)         │
       └─────────────┬───────────────┘
                     │
                     ▼
           [2. ARQUEO FÍSICO]
         (Conteo de billetes/monedas)
                     │
                     ▼
           [3. CÁLCULO DE DIFERENCIA]
         (Exacto / Sobrante / Faltante)
                     │
                     ▼
           [4. CIERRE Y REPORTE Z]
         (Tirilla térmica con firmas)
```

### A. Apertura de Turno con Base
1. Al iniciar la jornada, la barra superior muestra el botón ámbar **`Caja Cerrada`**.
2. Haz clic en el botón o ingresa a la pestaña **`Caja`** y presiona **`Abrir Turno de Caja con Base`**.
3. Ingresa el monto en efectivo con el que arranca la gaveta (base para cambio). Dispones de botones rápidos de:
   **`$50.000`** | **`$100.000`** | **`$200.000`** | **`$300.000`**
4. Agrega una nota opcional (ej: *Turno de la tarde - Recibe Carlos M.*).
5. Al confirmar, el indicador superior cambia a verde activo:
   `🟢 Caja Abierta (#Turno)`

### B. Movimientos Manuales de Efectivo
Durante el turno pueden presentarse movimientos no vinculados a ventas directas:
- **`+ Entrada de Efectivo`**: Ingreso de sencillo adicional para dar cambio o aportes de capital del propietario.
- **`- Retiro de Efectivo`**: Retiros de seguridad para transferir excedentes a la caja fuerte, adelantos de turno o pagos menores a domiciliarios.
- Cada movimiento requiere un concepto explicativo y queda registrado con fecha, hora y responsable.

### C. Fórmulas de Conciliación y Efectivo Esperado
El sistema calcula el efectivo teórico exacto que debe existir físicamente en el cajón mediante la siguiente ecuación:

$$\text{Efectivo Esperado} = \text{Base Inicial} + \text{Ventas en Efectivo} + \text{Entradas} - \text{Retiros} - \text{Gastos en Efectivo} - \text{Devoluciones}$$

> [!NOTE]
> Las ventas procesadas por Nequi, Daviplata o Tarjeta se auditan por separado y **no incrementan el saldo físico de la gaveta de efectivo**, asegurando que el arqueo de billetes nunca se descuadre por cobros digitales.

### D. Arqueo Físico y Cierre de Turno
1. Al finalizar la jornada, ingresa a la pestaña **`Caja`** y haz clic en el botón rojo **`Cerrar Caja & Arqueo`**.
2. Cuenta físicamente todos los billetes y monedas presentes en la gaveta y digita el total en el campo **Efectivo Real Contado**.
3. El sistema calcula en vivo la diferencia de caja:
   - ✅ **Cuadre Perfecto ($0):** El dinero físico coincide exactamente con los registros del sistema.
   - 🟢 **Sobrante de Caja (+ $X):** Existe más dinero físico del registrado.
   - 🔴 **Faltante de Caja (- $X):** Falta dinero físico respecto a lo esperado.
4. Escribe observaciones finales y presiona **`Confirmar y Cerrar Turno`**.

### E. Comprobante Térmico Reporte Z
Al confirmar el cierre se genera inmediatamente el **Reporte Z de Cierre de Caja**, optimizado para formato térmico (58mm u 80mm), que incluye:
- Encabezado con datos del establecimiento y número consecutivo de turno.
- Nombre del cajero responsable y fecha/hora exacta de apertura y cierre.
- Detalle de la Base Inicial y Movimientos de Efectivo.
- Resumen de ventas desglosadas por canal (Efectivo, Tarjetas, Transferencias).
- Descuentos por gastos operativos y devoluciones en efectivo.
- Comparativa matemática: Efectivo Esperado vs Efectivo Contado y Diferencia final.
- Líneas impresas de firma y cédula para el Cajero y el Administrador.

### F. Historial de Turnos Anteriores
Todos los turnos quedan almacenados en la base de datos de manera inmutable. Cualquier turno cerrado puede consultarse o reimprimirse en cualquier momento desde la tabla histórica de la pestaña **`Caja`**.

---

## 9. Facturación, Comprobantes e Impresión Térmica

Inmediatamente después de confirmar el cobro en el POS, el sistema despliega el comprobante con 4 canales de despacho directo:

```
┌────────────────────────────────────────────────────────┐
│             OPCIONES DE DESPACHO DE FACTURA            │
├──────────────┬──────────────┬─────────────┬────────────┤
│ 🖨️ IMPRIMIR  │ 📱 WHATSAPP  │   📥 PDF    │ ✉️ CORREO  │
│ Tirilla POS  │ Directo con  │ Descarga de │ Factura    │
│ 58mm / 80mm  │ texto listo  │ archivo .pdf│ por email  │
└──────────────┴──────────────┴─────────────┴────────────┘
```

1. **Imprimir Tirilla POS:**
   - Abre el cuadro de diálogo de impresión del sistema operativo.
   - Formato compacto de tirilla con márgenes cero, perfecto para impresoras térmicas USB, Bluetooth o de red (Epson, Bixolon, Xprinter, POS-58, POS-80).
2. **Compartir por WhatsApp:**
   - Si se digitó el celular del cliente, se abre WhatsApp Web o la App móvil con el chat del cliente y el mensaje estructurado con el detalle de los productos, subtotal, impuestos aplicados y el nombre del cajero.
3. **Descargar Factura en PDF:**
   - Genera de forma nativa en el navegador un archivo `Factura_T-XXXX.pdf` con diseño profesional para almacenamiento digital o auditoría contable.
4. **Enviar a Correo Electrónico:**
   - Permite registrar el correo electrónico del cliente para remitirle copia digital de su compra.

---

## 10. Módulo de Ventas & Anulaciones (Devolución de Tickets)

*(Exclusivo para Super Administradores)*

Si ocurre una equivocación en el pedido o el cliente solicita cambiar su producto antes de consumirlo:

1. Ingresa a la pestaña **`Ventas & Facturas`**.
2. Utiliza el buscador para localizar el ticket mediante el número consecutivo (ej: *T-1025*) o el nombre del cliente.
3. Haz clic en el botón rojo **`↩️ Devolver`**.
4. Escribe el motivo de la devolución (ej: *Cliente cambió cerveza por licor*) y confirma la operación.
5. **Efectos automáticos del sistema:**
   - Las unidades vendidas se reincorporan instantáneamente a las existencias de bodega.
   - Si la venta fue cobrada en efectivo, el monto se descuenta del turno de caja activo para mantener el cuadre intacto.
   - La venta cambia su estado a **DEVUELTA** y la acción queda registrada en el log de auditoría con la firma del Super Admin.

---

## 11. Módulo de Inventario, Semáforo de Stock y Carga de Fotografías

*(Exclusivo para Super Administradores)*

El catálogo de productos cuenta con un sistema visual de semáforo de existencias:
- 🟢 **DISP (Verde):** Existencias saludables por encima del umbral mínimo.
- 🟡 **BAJO (Amarillo):** El producto ha alcanzado el nivel de reorden (alerta preventiva para reposición).
- 🔴 **AGOTADO (Rojo):** Existencias en cero. El POS bloquea automáticamente la venta para evitar compromisos con clientes.

### Gestión de Fotografías de Productos:
- **Al crear un nuevo producto:** En la pestaña **`Inventario`** presiona **`+ Producto`**, diligencia los datos y selecciona la imagen.
- **En productos existentes:**
  1. En la tabla de inventario, haz clic en el botón **`Ajustar`** o pulsa directamente sobre la foto del producto.
  2. Haz clic en **`Subir / Cambiar Foto`**.
  3. Puedes elegir una imagen guardada en tu computador o **tomar una fotografía al instante con la cámara de tu celular o tablet**.
  4. Presiona **`Guardar Cambios`**. La fotografía se refrescará de inmediato tanto en el catálogo del POS como en la lista de bodega.

### Ajuste Rápido de Mermas y Roturas:
Desde la misma ventana de ajuste puedes registrar aumentos o disminuciones manuales de inventario (por botellas rotas, vencimientos o consumo de cortesía) indicando la justificación para control administrativo.

---

## 12. Módulo de Compras (Entradas de Mercancía de Proveedores)

*(Exclusivo para Super Administradores)*

Cada vez que el negocio recibe pedidos de cerveceras (Bavaria, Central Cervecera) o distribuidores de licores:

1. Ve a la pestaña **`Compras`** y presiona **`+ Registrar Entrada`**.
2. Selecciona el proveedor del listado o digita uno nuevo.
3. Elige el producto que ingresa a la bodega, la cantidad de unidades o cajas y el costo unitario de compra en pesos colombianos (COP).
4. Presiona **`Sumar al Inventario`**.
5. Las existencias se incrementarán automáticamente y el sistema actualizará el costo unitario para calcular con exactitud los márgenes de rentabilidad futuros.

---

## 13. Módulo de Gastos Operativos (Enfriadores, Hielo, Nómina y Arriendo)

*(Exclusivo para Super Administradores)*

Para conocer la rentabilidad real de un negocio de bebidas es indispensable registrar los costos operativos inherentes al servicio:

1. Ingresa a la pestaña **`Gastos`** y haz clic en **`+ Registrar Gasto`**.
2. Selecciona la categoría correspondiente:
   - ⚡ **Servicios Públicos:** Factura de energía eléctrica por enfriadores, congeladores cerveceros y aire acondicionado.
   - 🧊 **Insumos de Barra:** Bolsas de hielo en tubo/gourmet, vasos desechables, pitillos y servilletas.
   - 🚚 **Fletes y Transporte:** Costos de acarreo o transporte mayorista.
   - 👥 **Nómina y Turnos:** Pago a meseros, cajeros de fin de semana o personal de seguridad.
   - 🏢 **Arrendamiento y Mantenimiento:** Alquiler del local comercial o servicio técnico de neveras.
3. Selecciona el medio de pago utilizado:
   - Si se pagó con **Efectivo de la Caja**, el monto se descontará automáticamente del turno de caja activo en el balance de arqueo.
   - Si se pagó por **Transferencia Bancaria**, el gasto se computará en las finanzas del negocio sin alterar la gaveta de efectivo.

---

## 14. Dashboard Financiero y Rentabilidad Líquida en Tiempo Real

*(Exclusivo para Super Administradores)*

El panel financiero ofrece visibilidad total del rendimiento económico del negocio sin necesidad de esperar al cierre mensual:

```
┌────────────────────────────────────────────────────────┐
│           CÁLCULO DE LA GANANCIA NETA REAL             │
├────────────────────────────────────────────────────────┤
│   (+) Ventas Totales Netas (Sin devoluciones)          │
│   (-) Costo de Mercancía Vendida (COGS)                │
│   ───────────────────────────────────────────────────  │
│   (=) Ganancia Comercial Bruta                         │
│   (-) Total Gastos Operativos (Luz, Hielo, Nómina)     │
│   ───────────────────────────────────────────────────  │
│   (=) GANANCIA NETA LÍQUIDA REAL (En recuadro verde)   │
└────────────────────────────────────────────────────────┘
```

- **Margen Comercial Bruto (%):** Porcentaje de rentabilidad promedio obtenido sobre las ventas de productos.
- **Arqueo por Canal de Recaudo:** Total consolidado acumulado en Efectivo en caja vs dinero recibido en cuentas bancarias (Nequi, Daviplata, Bancolombia).
- **Control de Inventario Valorizado:** Valor total del capital invertido en bodega a precio de costo y a precio proyectado de venta.

---

## 15. Módulo de Auditoría Forense y Trazabilidad de Eventos

*(Exclusivo para Super Administradores)*

Para proteger el patrimonio del negocio contra fraudes o manipulaciones internas, Simple POS incorpora un motor de auditoría inmutable que registra cada evento crítico:

### Eventos Rastreados:
- **Autenticación:** Inicios de sesión exitosos, intentos fallidos con contraseñas erróneas, accesos bloqueados y cierres de sesión con registro de dirección IP y hora.
- **Gestión de Personal:** Altas de usuarios, modificaciones de nombres, cambios de rol, actualizaciones de contraseñas y bajas de empleados.
- **Operaciones de Caja:** Aperturas de turnos, montos de base inicial, entradas y salidas manuales de efectivo, arqueos realizados y diferencias finales de dinero (sobrante/faltante).
- **Ventas y Mercancía:** Ventas completadas, anulaciones/devoluciones de tickets con motivo y ajustes manuales de inventario.

### Herramientas de Inspección:
- **Filtros Dinámicos:** Búsqueda instantánea por palabra clave, filtro por módulo temático (*Caja, Ventas, Usuarios, Inventario, Seguridad*) y filtro por tipo de acción.
- **Interfaz Adaptativa:** Visualización en tabla detallada en computadores y en tarjetas táctiles en celulares y tablets.

---

## 16. Conectividad Móvil por Red Wi-Fi Local (Meseros / Comanderas)

El personal de meseros y comanderos puede utilizar sus propios teléfonos inteligentes (Android o iPhone) o tablets para tomar pedidos en las mesas sin incurrir en costos de hardware adicional:

1. Conecta los dispositivos móviles a la misma red Wi-Fi de la computadora central del negocio.
2. En la barra superior de la computadora, haz clic en el botón **`📱 Móvil Wi-Fi`**.
3. Se desplegará un **Código QR interactivo** generado con la dirección IP local de la computadora (ej: `http://192.168.1.50:8000`).
4. Abre la cámara del celular o tablet, escanea el código QR y pulsa en el enlace.
5. El mesero podrá autenticarse con su usuario de vendedor y registrar ventas en las mesas de forma sincronizada y fluida.

---

## 17. Copias de Seguridad y Exportación a Excel

*(Exclusivo para Super Administradores)*

### Descarga de Reportes en Excel (.xlsx):
En la barra superior, pulsa el botón verde **`Excel`** para generar y descargar un libro de trabajo consolidado con 3 hojas estructuradas:
1. **Hoja 1 - Inventario COP:** Códigos, referencias, categorías, existencias físicas, precios de costo, precios de venta y margen de ganancia unitario.
2. **Hoja 2 - Historial de Ventas COP:** Número de ticket, fecha y hora, vendedor, medio de pago, subtotal, IVA 19%, Impoconsumo 8%, total cobrado, ganancia bruta y estado.
3. **Hoja 3 - Gastos Operativos COP:** Consecutivo, fecha, concepto del gasto, categoría y valor en pesos colombianos.

### Respaldo de la Base de Datos:
Toda la información operativa (catálogo, transacciones, turnos de caja, clientes y auditoría) reside en una base de datos relacional SQLite de alto rendimiento:
- **En Servidor Local:** `backend/licorera.db`
- **En Nube Hostinger:** `data/licorera.db`
Para realizar una copia de seguridad física completa, basta con copiar dicho archivo a una memoria USB externa o almacenamiento en la nube personal.

---

## 18. Control de Versiones y Mantenimiento con GitHub

El código fuente del sistema está administrado bajo control de versiones en GitHub:
👉 **[https://github.com/Luisigle97/Modulo-Simple-POS](https://github.com/Luisigle97/Modulo-Simple-POS)**

### Procedimiento de Sincronización Rápida:
Dispones de un script automatizado de 1 solo clic en la carpeta del proyecto:
1. Haz doble clic en el archivo:
   👉 **`subir_a_github.bat`**
2. El script detectará los cambios realizados, generará el commit y los enviará a la rama principal `main` en GitHub mediante clave segura SSH configurada.

---

> **Simple POS — Diseñado e Implementado por LoNet Solutions**  
> Para consultas comerciales, personalizaciones a medida de tu negocio o soporte técnico prioritario, visita nuestro portal oficial en [https://lonetsolutions.com/](https://lonetsolutions.com/) o comunícate a través de nuestro [Centro de Soporte](https://lonetsolutions.com/soporte/).
