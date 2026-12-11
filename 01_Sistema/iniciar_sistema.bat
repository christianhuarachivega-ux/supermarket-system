@echo off
chcp 65001 >nul
title SuperMarket System - Servidor local
cd /d "%~dp0"
echo ==============================================================
echo   SUPERMARKET SYSTEM - Servidor local del supermercado
echo ==============================================================
echo.
echo [1/4] Verificando Python...
rem En algunas computadoras Python se llama "python" y en otras "py".
set "PY=python"
python --version >nul 2>&1
if errorlevel 1 set "PY=py -3"
%PY% --version >nul 2>&1
if errorlevel 1 goto sin_python
%PY% --version
echo [2/4] Verificando librerias Flask, SQLAlchemy y Waitress...
%PY% -c "import flask, sqlalchemy, waitress" >nul 2>&1
if not errorlevel 1 goto base_datos
echo   Instalando librerias por unica vez, requiere internet...
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto sin_librerias
:base_datos
echo [3/4] Preparando la base de datos...
%PY% datos_iniciales.py
if errorlevel 1 goto error_datos
echo [4/4] Iniciando el sistema...
echo   El navegador se abrira solo cuando el servidor este listo.
echo.
echo   Mantenga esta ventana abierta mientras usa el sistema.
echo   Para cerrarlo presione CTRL + C.
echo.
%PY% app.py --abrir-navegador
pause
exit /b 0

:sin_python
echo.
echo   No se encontro Python. Instale Python 3.10 o superior desde https://www.python.org
echo   y marque la opcion "Add Python to PATH" durante la instalacion.
pause
exit /b 1

:sin_librerias
echo.
echo   No se pudieron instalar las librerias. Revise su conexion a internet.
pause
exit /b 1

:error_datos
echo.
echo   No se pudo preparar la base de datos. Revise el mensaje de arriba.
pause
exit /b 1
