@echo off
chcp 65001 > nul
echo =========================================================================
echo   SINCRONIZACIÓN AUTOMÁTICA CON GITHUB
echo   Repositorio: https://github.com/Luisigle97/Modulo-Simple-POS
echo =========================================================================
echo.
echo 1. Preparando archivos modificados...
git add .

echo 2. Creando punto de guardado (commit)...
set /p commit_msg="Escribe el mensaje de la actualizacion (o pulsa ENTER para automatico): "
if "%commit_msg%"=="" set commit_msg=Actualizacion automatica del sistema POS

git commit -m "%commit_msg%"

echo.
echo 3. Enviando actualizaciones a GitHub (rama main)...
git push -u origin main

if %ERRORLEVEL% EQU 0 (
    echo.
    echo =========================================================================
    echo  ¡LISTO! Tu proyecto esta 100%% actualizado en GitHub:
    echo  https://github.com/Luisigle97/Modulo-Simple-POS
    echo =========================================================================
) else (
    echo.
    echo [NOTA] Si GitHub te solicita credenciales:
    echo  - Usuario: Luisigle97
    echo  - Password: Tu Token de Acceso Personal (PAT) de GitHub
    echo    (Puedes crearlo en GitHub > Settings > Developer Settings > Personal Access Tokens)
)
echo.
pause
