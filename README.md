# Fredy Burguer — Simple POS (Caja, Mesas, Comandas & Inventario)

<p align="center">
  <img src="https://img.shields.io/badge/Negocio-Fredy%20Burguer-f97316?style=for-the-badge" alt="Fredy Burguer">
  <img src="https://img.shields.io/badge/Stack-PHP%208%20%7C%20FastAPI%20%7C%20SQLite%20WAL%20%7C%20Tailwind-10b981?style=for-the-badge" alt="Stack Tecnológico">
  <img src="https://img.shields.io/badge/Build-Minificado%20%2B%20Ofuscado%20%2B%20Sin%20Sourcemaps-06b6d4?style=for-the-badge" alt="Build Producción">
  <img src="https://img.shields.io/badge/Desarrollado%20Por-LoNet%20Solutions-38bdf8?style=for-the-badge" alt="LoNet Solutions">
</p>

Sistema **Simple POS** personalizado para **Fredy Burguer** (*Lo Más Exótico del Sabor a Cada Mordida*), desarrollado sobre **PHP 8 + SQLite (modo WAL)** para despliegue en Hostinger y **Python FastAPI** para ejecución local, con frontend compilado, minificado y ofuscado en `hostinger-deploy/`.

- **URL en Producción (Hostinger):** https://intent-yellow-peafowl-13.hostingersite.com/
- **Repositorio Oficial:** https://github.com/Luisigle97/Fredy-Burguer-Simple-Pos
- **Manual Operativo Detallado:** [MANUAL_DE_USO.md](MANUAL_DE_USO.md)
- **Desarrollado por:** [LoNet Solutions](https://lonetsolutions.com) • [Mesa de Soporte](https://lonetsolutions.com/soporte/)

---

## ✨ Funcionalidades Clave

1. **Carta Completa de Fredy Burguer (63 productos en 9 categorías):**
   - `Hamburguesas`, `Perros Calientes`, `Salchipapas`, `Desgranados`, `Patacones`, `Arepas`, `Picadas`, `Asados` y `Jugos & Bebidas` (Jugos Plus con Morro en agua/leche + Milo).
2. **Control de Acceso por Roles (RBAC) y Seguridad:**
   - **`superadmin`**: Control total del sistema, finanzas mensuales, usuarios, claves secretas, zonas y marca (incluye cuenta técnica protegida `soportelonet`).
   - **`vendedor` (Cajero)**: Apertura/cierre de caja (Reporte Z), cobros en Mesas y POS Rápido, historial de ventas, cambio de estado de comandas y anulación de ventas con **Clave Secreta**.
   - **`cocinero`**: Acceso dedicado a **Cocina & Barra (KDS)** y **Carta & Stock** (cambio de estado de comandas y **Pausar / Activar** platos agotados).
   - **`mesero`**: Toma de pedidos por rondas en **Mesas** y vista de **solo lectura** en **Cocina & Barra (KDS)**. Bloqueado automáticamente cuando la caja está cerrada.
   - **Clave Secreta de Autorización**: Asignada exclusivamente por `superadmin` a cuentas `superadmin` y `vendedor`; exigida por backend (`403` si falta o es incorrecta) al anular ventas o eliminar productos.
3. **Control de Turno de Caja y Notificaciones en Tiempo Real:**
   - No se pueden abrir mesas ni enviar comandas si no hay una caja abierta.
   - El mesero visualiza el estado **Caja Abierta / Caja Cerrada** y queda bloqueado hasta que inicie el turno.
   - Al abrir caja, se notifica con alerta sonora y modal a **Mesero**, **Cocinero** y **Cajero**.
4. **Mesas y Zonas Dinámicas:**
   - Estado inicial limpio con zona **`Terraza`** y **`Mesa 1`**, **`Mesa 2`**.
   - El Administrador puede agregar o eliminar zonas dinámicamente desde **Mesas → Zonas**.
5. **Cobro Seguro, Factura a Empresa (NIT) y Logo Circular:**
   - **Modal de confirmación** con resumen completo antes de cobrar y liberar mesa.
   - Opción **Factura a nombre de Persona o Empresa (NIT)** en Mesas y POS Rápido, imprimiendo los datos en el ticket 80mm y enviando la factura en HTML al correo electrónico del cliente.
   - **Recortador circular de logo** integrado al subir el logotipo del negocio, mostrándolo en círculo pequeño encima del nombre en facturas y precuentas.
6. **Finanzas por Mes y Zona Horaria Cartagena, Colombia (`America/Bogota`):**
   - Evolución de ventas **mes a mes** con gráfico y filtro mensual en **Finanzas**.
   - Reportes Excel (`.xlsx`), Reportes Z y registros en base de datos sincronizados a hora de **Cartagena, Colombia (UTC-5)**.

---

## 🛠️ Build de Producción y Despliegue

```powershell
# Instalar dependencias de build (Tailwind CSS, Terser, javascript-obfuscator, html-minifier-terser)
npm install

# Compilar CSS minificado, minificar/ofuscar JS sin sourcemaps, cache-busting y minificar HTML en hostinger-deploy/
npm run build
```

- **Archivos generados en `hostinger-deploy/`:**
  - `hostinger-deploy/index.html` (HTML minificado sin comentarios, con referencias `?v=...`)
  - `hostinger-deploy/assets/js/app.min.js` (bundle JS minificado y ofuscado, sin `console.log` ni sourcemaps)
  - `hostinger-deploy/assets/css/app.css` (Tailwind CSS minificado)
  - `hostinger-deploy/api/*.php` (API modular PHP 8 + SQLite WAL)
