@echo off
title JYM STORE - INVENTARIO MULTI-BODEGA
color 0A
chcp 65001 >nul

cd /d "%~dp0"

echo ==============================================================================
echo        INICIANDO JYM STORE - SISTEMA DE INVENTARIO Y REMISIONES
echo ==============================================================================
echo.

set "PY_CMD=python"
where python >nul 2>&1
if %errorlevel% neq 0 (
    if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    ) else if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else (
        echo [ERROR] No se encontro Python en el equipo.
        pause
        exit /b 1
    )
)

echo [1/2] Verificando base de datos SQLite...
"%PY_CMD%" -c "import database; database.init_db()"

echo [2/2] Lanzando servidor web (abriendo aplicacion en pantalla)...
echo.

"%PY_CMD%" server.py 5000

if %errorlevel% neq 0 (
    echo.
    echo El servidor finalizo. Presiona una tecla para salir.
    pause
)
