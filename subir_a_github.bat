@echo off
chcp 65001 >nul
title Subir cambios a GitHub - Simple-Pos-Restaurante (Simple POS Multisector)
echo =====================================================================
echo      CONTROL DE VERSIONES Y RESPALDO EN GITHUB - SIMPLE POS
echo      Repositorio: https://github.com/Luisigle97/Simple-Pos-Restaurante
echo =====================================================================
echo.

cd /d "%~dp0"

git rev-parse --is-inside-work-tree >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Esta carpeta no es un repositorio Git valido.
    pause
    exit /b 1
)

for /f "delims=" %%a in ('git config user.name') do set git_user=%%a
if "%git_user%"=="" git config --local user.name "Luis Miguel Perez Iglesias"
for /f "delims=" %%b in ('git config user.email') do set git_email=%%b
if "%git_email%"=="" git config --local user.email "87453386+Luisigle97@users.noreply.github.com"

git status -s
echo.
set "has_changes="
for /f "delims=" %%c in ('git status --porcelain') do set has_changes=1
if not defined has_changes (
    echo [INFO] No hay cambios locales pendientes por confirmar.
    echo Intentando sincronizar rama main con origin...
    git push -u origin main
    pause
    exit /b 0
)

set /p commit_msg="Escribe una breve nota del cambio (o presiona Enter para nota automatica): "
if "%commit_msg%"=="" (
    for /f "tokens=1-3 delims=/ " %%d in ("%date%") do set today=%%d-%%e-%%f
    set commit_msg=chore: actualizacion Simple POS Multisector (%today%)
)

echo.
echo [1/4] Agregando archivos modificados al staging...
git add .

echo.
echo [2/4] Guardando commit local...
git commit -m "%commit_msg%"
if %errorlevel% neq 0 (
    echo [ERROR] Fallo el commit local.
    pause
    exit /b 1
)

echo.
echo [3/4] Sincronizando con remoto (si existe)...
git fetch origin main >nul 2>&1 && git rebase origin/main >nul 2>&1

echo.
echo [4/4] Subiendo cambios a GitHub (origin main)...
git push -u origin main
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] No se pudo subir a GitHub. Verifica conexion o credenciales.
    pause
    exit /b 1
)

echo.
echo [EXITO] Version confirmada y subida a:
echo https://github.com/Luisigle97/Simple-Pos-Restaurante
git log -1 --oneline
echo.
pause
