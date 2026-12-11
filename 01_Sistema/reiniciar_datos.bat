@echo off
chcp 65001 >nul
title SuperMarket System - Reiniciar datos de demostracion
cd /d "%~dp0"
echo Esto BORRA todas las ventas y compras registradas y vuelve a cargar los datos iniciales
echo (incluida la Venta N.o 1001 del diagrama de objetos).
echo Cierre primero la ventana del servidor si esta abierta.
echo.
set /p RESP=Escriba SI para continuar:
if /i not "%RESP%"=="SI" exit /b 0
set "PY=python"
python --version >nul 2>&1
if errorlevel 1 set "PY=py -3"
%PY% datos_iniciales.py --reiniciar
pause
