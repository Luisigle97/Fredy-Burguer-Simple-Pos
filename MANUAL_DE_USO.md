# Manual de Uso Operativo — Fredy Burguer (Simple POS)

**Sistema:** Simple POS — Fredy Burguer (*Lo Más Exótico del Sabor a Cada Mordida*)  
**URL en Producción:** https://intent-yellow-peafowl-13.hostingersite.com/  
**Teléfonos del Negocio:** 311 796 2520 / 323 418 6668  
**Zona Horaria:** Cartagena, Colombia (`America/Bogota`, UTC-5)  
**Soporte Técnico:** [LoNet Solutions](https://lonetsolutions.com/soporte/)

---

## Índice Rápido

1. [Roles del Sistema y Permisos (RBAC)](#1-roles-del-sistema-y-permisos-rbac)
2. [Estado de Caja, Bloqueo de Mesero y Notificaciones](#2-estado-de-caja-bloqueo-de-mesero-y-notificaciones)
3. [Personalización de Marca, Recorte Circular de Logo y Zonas](#3-personalización-de-marca-recorte-circular-de-logo-y-zonas)
4. [Guía del Mesero: Mesas, Rondas y Notas](#4-guía-del-mesero-mesas-rondas-y-notas)
5. [Guía del Cocinero: Monitor KDS y Pausa en Carta](#5-guía-del-cocinero-monitor-kds-y-pausa-en-carta)
6. [Guía de Caja: Confirmación de Cobro, Factura a Empresa (NIT) y Reporte Z](#6-guía-de-caja-confirmación-de-cobro-factura-a-empresa-nit-y-reporte-z)
7. [Clave Secreta para Anulaciones y Eliminación de Productos](#7-clave-secreta-para-anulaciones-y-eliminación-de-productos)
8. [Finanzas por Mes, Reportes Excel y Auditoría](#8-finanzas-por-mes-reportes-excel-y-auditoría)
9. [Conectar Celulares y Tablets por Wi-Fi QR](#9-conectar-celulares-y-tablets-por-wi-fi-qr)

---

## 1. Roles del Sistema y Permisos (RBAC)

El sistema cuenta con 4 roles operativos y una cuenta técnica protegida de soporte:

| Rol | Acceso en Navegación | Comandas (KDS) | Carta & Stock | Caja / Cobros |
| :--- | :--- | :--- | :--- | :--- |
| **`superadmin`** | Acceso total | Ver y cambiar estado | Ver, crear, editar, pausar y eliminar (con clave secreta) | Abrir/cerrar caja, cobrar y anular (con clave secreta) |
| **`vendedor` (Cajero)** | Mesas, KDS, POS Rápido, Ventas, Caja, Carta | Ver y cambiar estado | Ver y pausar/activar platos | Abrir/cerrar caja, cobrar y anular (con clave secreta) |
| **`cocinero`** | **Exclusivo:** Cocina & Barra (KDS) y Carta & Stock | Ver y cambiar estado (`Empezar` → `Listo` → `Entregado`) | Ver y pausar/activar platos agotados | Sin acceso |
| **`mesero`** | Mesas y Cocina & Barra (KDS) | **Solo lectura** (bloqueado para cambiar estado) | Sin edición | Sin acceso |

- **Cuenta protegida `soportelonet`:** Cuenta Super Admin reservada para soporte técnico de LoNet Solutions. No puede ser eliminada, desactivada ni modificada por otros administradores.
- **Solicitar credenciales:** Por seguridad, la pantalla de inicio de sesión no muestra botones ni contraseñas de prueba. Solicita tu usuario y contraseña al Administrador.

---

## 2. Estado de Caja, Bloqueo de Mesero y Notificaciones

1. **Caja abierta obligatoria para operar:**
   - Si no existe un turno de caja abierto (`ABIERTA`), el sistema bloquea la apertura de mesas y el envío de comandas tanto en la interfaz como en el servidor.
2. **Indicador y bloqueo para Mesero:**
   - El mesero ve en la barra superior (y menú móvil) si la caja está **Caja Abierta** o **Caja Cerrada**.
   - Si el mesero inicia sesión con la caja cerrada (o si la caja se cierra durante su turno), aparece la pantalla de espera **"Caja Cerrada — Esperar a que empiece el turno"** impidiendo tomar pedidos.
3. **Notificación automática al abrir turno:**
   - Cuando el Cajero o el Administrador abre un turno en **Caja → + Abrir Turno de Caja**, el sistema reproduce un aviso sonoro y muestra una notificación a **Mesero**, **Cocinero** y **Cajero**, desbloqueando automáticamente la operación del mesero.

---

## 3. Personalización de Marca, Recorte Circular de Logo y Zonas

### Subir y recortar el logotipo
1. Como **Super Admin**, haz clic en el ícono de lápiz junto al nombre **Fredy Burguer** en la cabecera superior.
2. Pulsa **Subir Logo** y selecciona una imagen (`JPG`, `PNG` o `WEBP`, máx. 5 MB).
3. Se abrirá la herramienta **Ajustar y Recortar Logo**:
   - Arrastra la imagen para centrarla dentro de la guía circular.
   - Ajusta el **Zoom** (`1.0x` a `3.5x`) o pulsa **Centrar**.
   - Pulsa **Recortar y Subir** y luego **Guardar Configuración**.
4. El logo recortado aparecerá en un círculo pequeño encima del nombre del negocio en todas las **facturas/tickets 80mm** y **precuentas**.

### Gestionar Zonas y Mesas
- El sistema inicia con la zona **`Terraza`** y 2 mesas iniciales (**`Mesa 1`** y **`Mesa 2`**).
- Desde **Mesas**, el Administrador puede:
  - Pulsar **Zonas** para **agregar nuevas zonas** (con emoji y nombre) o **eliminar zonas** existentes (si una zona tiene mesas activas, el sistema pide confirmación y las reasigna automáticamente).
  - Pulsar **+ Nueva Mesa** o tocar el ícono de edición en cualquier mesa para crear, editar o eliminar mesas.

---

## 4. Guía del Mesero: Mesas, Rondas y Notas

1. Con la caja abierta, entra a **Mesas** y filtra por zona (`Terraza` u otras zonas creadas).
2. Toca una mesa, ajusta el número de **Comensales** y agrega productos desde el menú de **Fredy Burguer**.
3. Usa **Agregar nota** para añadir indicaciones rápidas (`Sin cebolla`, `Sin salsa`, `Sin pepinillos`, `Salsas aparte`, `Bien cocida`, `Para llevar`, `Domicilio`).
4. Pulsa **Enviar Ronda** para despachar la comanda a Cocina o Barra (`Ronda #1`, `Ronda #2`, etc.).
5. Puedes consultar **Ver Pre-Cuenta**, **Cambiar Mesa** o pulsar **Pedir Cuenta** para alertar a Caja.
6. En **Cocina & Barra**, puedes monitorear en tiempo real cuándo un plato pasa a **LISTO**, en modo **solo lectura**.

---

## 5. Guía del Cocinero: Monitor KDS y Pausa en Carta

1. Al iniciar sesión con el rol **`cocinero`**, entras directamente a **Cocina & Barra (KDS)**.
2. Filtra las comandas por **Todos**, **Cocina** o **Barra**. Los pedidos aparecen en orden de llegada (**FIFO**) con reloj de tiempo transcurrido (`⏱ Xm`).
3. Avanza el estado de cada ítem pulsando:
   - **🔥 Empezar** (`EN_PREPARACION`)
   - **✅ ¡Listo!** (`LISTO`)
   - **🍽️ Entregado** (`ENTREGADO`)
4. Si un producto o ingrediente se agota, entra a **Carta & Stock** y pulsa **Pausar** (o **Activar** cuando vuelva a estar disponible) para que los meseros no lo puedan pedir.

---

## 6. Guía de Caja: Confirmación de Cobro, Factura a Empresa (NIT) y Reporte Z

1. **Cobro en Mesas con Confirmación:**
   - Al cobrar una mesa (cuenta completa o **Pago Individual / Dividir** por ítems o partes iguales) y pulsar **Confirmar Cobro & Imprimir Ticket**, se abre un **modal de confirmación** mostrando: mesa, detalle de productos, subtotal, descuentos, propina, método de pago, devuelta y **TOTAL A COBRAR**.
   - Confirma con **Sí, Cobrar y Liberar** para emitir el ticket y liberar la mesa.
2. **Factura a nombre de Persona o Empresa (NIT) y Envío por Correo:**
   - Tanto en **Cobrar Mesa** como en **POS Rápido**, marca la casilla **`Factura a nombre de Persona o Empresa (NIT)`**.
   - Selecciona **Persona Jurídica / Empresa (NIT)** o **Persona Natural (C.C.)**, ingresa **Razón Social / Nombre**, **NIT / Cédula**, dirección (opcional) y **Correo electrónico**.
   - Al confirmar la venta, los datos fiscales aparecen en el bloque **FACTURADO A** del ticket y la factura se envía automáticamente al correo ingresado (también puedes reenviarla desde el botón **Correo** del ticket).
3. **Cierre de Caja (Reporte Z):**
   - Al finalizar la jornada, ve a **Caja → Cerrar Caja** para ingresar el efectivo contado y el cierre de lote del datáfono, generando el **Reporte Z** 80mm.

---

## 7. Clave Secreta para Anulaciones y Eliminación de Productos

Por seguridad antifraude, las acciones destructivas requieren una **Clave Secreta** adicional a la contraseña de inicio de sesión:

1. **Asignación (solo `superadmin`):**
   - Entra a **Usuarios** y pulsa **Clave Secreta** en cualquier cuenta `superadmin` o `vendedor` (cajero).
   - También puedes definirla al crear un nuevo usuario `superadmin` o `vendedor`.
2. **Uso obligatorio:**
   - **Anular venta** (`Ventas & Facturas → Anular`, disponible para `superadmin` y `vendedor`): solicita motivo obligatorio + **Clave Secreta**.
   - **Eliminar producto** (`Carta & Stock → Eliminar`, exclusivo `superadmin`): solicita **Clave Secreta**.
   - Si la cuenta no tiene clave secreta asignada o se ingresa incorrecta, el servidor bloquea la operación (`403 Forbidden`).

---

## 8. Finanzas por Mes, Reportes Excel y Auditoría

- **Finanzas por Mes (`superadmin`):** En la pestaña **Finanzas** visualiza el gráfico **Evolución de Ventas por Mes (COP)**, la tabla **Resumen Mensual de Ventas** y el selector superior de **Mes** para consultar el acumulado histórico o filtrar un mes específico.
- **Exportación Excel (`.xlsx`) con hora Cartagena, Colombia:** Descarga el reporte financiero completo desde el botón **Excel** (o **Exportar Propinas** en Meseros). Todos los nombres de archivo y registros de fecha/hora están sincronizados a **Cartagena, Colombia (`America/Bogota`, UTC-5)**.
- **Auditoría:** Revisa en **Auditoría** la bitácora de aperturas/cierres de caja, anulaciones, eliminaciones, descuentos, cambios de claves secretas y modificaciones de marca.

---

## 9. Conectar Celulares y Tablets por Wi-Fi QR

1. Conecta el celular o tablet a la red Wi-Fi del negocio (o abre la URL en la nube).
2. En la barra superior del sistema, pulsa **Wi-Fi QR** y escanea el código con la cámara del dispositivo.
3. Inicia sesión con el usuario asignado (`mesero`, `cocinero` o `cajero`).
