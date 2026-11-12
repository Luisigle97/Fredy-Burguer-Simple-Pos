@echo off
title Simple POS Multisector - Servidor Local (COP)
echo =====================================================================
echo    SIMPLE POS MULTISECTOR - RESTAURANTES, BARES, LICORERAS Y TIENDAS
echo =====================================================================
echo.
echo * Acceso desde esta PC (Caja / Cocina): http://127.0.0.1:8000
echo * Acceso desde Celulares y Tablets de Meseros (Misma red Wi-Fi):
echo   Inicia sesion en la PC y haz clic en "Red Wi-Fi / Celular" arriba
echo   o ejecuta 'ipconfig' (ejemplo: http://192.168.1.X:8000)
echo.
cd /d "%~dp0backend"
start http://127.0.0.1:8000
echo Servidor escuchando en todas las interfaces de red (0.0.0.0:8000)...
echo Presiona Ctrl + C para detener el servidor cuando termines.
echo.
py -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
