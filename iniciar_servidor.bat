@echo off
title Sistema Licores & Cervezas POS (COP) - Servidor Local
echo =====================================================================
echo    INICIANDO SERVIDOR LOCAL: SISTEMA DE LICORES Y CERVEZAS (COP)
echo =====================================================================
echo.
echo * Acceso desde esta PC: http://127.0.0.1:8000
echo * Acceso desde Celulares y Tablets (Misma red Wi-Fi):
echo   Verifica tu IP con el comando 'ipconfig' (ejemplo: http://192.168.1.X:8000)
echo.
cd /d "%~dp0backend"
start http://127.0.0.1:8000
echo Servidor escuchando en todas las interfaces de red (0.0.0.0:8000)...
echo Presiona Ctrl + C para detener el servidor cuando termines.
echo.
py -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
