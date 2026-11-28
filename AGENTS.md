# Reglas de Desarrollo y Control de Versiones — Simple POS Multisector

Este proyecto es el sistema **Simple POS Multisector** desarrollado por **LoNet Solutions**, adaptable para **Restaurantes, Bares, Licoreras, Minimarkets y Tiendas**.

## Repositorio Oficial en GitHub
- **Remoto (`origin`)**: `https://github.com/Luisigle97/Fredy-Burguer-Simple-Pos.git`
- **Rama principal**: `main`

## Política Obligatoria de Control de Versiones
**Cada vez que se modifique, corrija o actualice cualquier archivo de este proyecto**, el agente (y el equipo) DEBE completar el ciclo de versionamiento antes de dar por terminada la tarea:

1. **Sincronizar activos frontend (si aplica)**:
   - Si se edita `frontend/index.html` o `src/input.css`, ejecutar `npm run build:css` y copiar `frontend/index.html` + `frontend/assets/css/app.css` hacia `hostinger-deploy/`.
2. **Verificar calidad y tests antes de confirmar el commit**:
   - Si cambia `backend/`, ejecutar `py backend/test_integration.py` contra el servidor local y restaurar `backend/playa_paisa.db` limpio con `py backend/init_db.py` (o conservar datos reales solo si el usuario así lo indica).
   - No subir archivos temporales, capturas de QA ni fotos de prueba en `backend/uploads/`.
3. **Commit semántico en `main`**:
   - Ejecutar `git add .` revisando `git status -s` para no incluir secretos (`.env`) ni temporales.
   - Usar mensajes claros con prefijo semántico:
     - `feat:` nueva funcionalidad o módulo
     - `fix:` corrección de error o UI
     - `security:` mejora de autenticación/RBAC/validación
     - `docs:` manuales o README
     - `chore:` mantenimiento, dependencias o scripts
4. **Push inmediato a GitHub**:
   - Subir cada cambio confirmado con `git push -u origin main`.
   - Para hitos o versiones estables importantes, crear y subir tag anotado (`git tag -a v2.x.x -m "..." && git push origin v2.x.x`).
