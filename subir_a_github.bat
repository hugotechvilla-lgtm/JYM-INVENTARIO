@echo off
title Subir JYM STORE a GitHub
cd /d "%~dp0"
echo ======================================================
echo   Subiendo actualizaciones de JYM STORE a GitHub...
echo ======================================================

git init 2>nul
git add .
git reset HEAD datos/ 2>nul
git commit -m "Actualizacion JYM STORE & INVENTARIO" 2>nul
git branch -M main

REM Configurar remoto si no existe
git remote remove origin 2>nul
git remote add origin https://github.com/hugotechvilla-lgtm/JYM-INVENTARIO.git

echo.
echo Conectando con GitHub y subiendo cambios...
git push -u origin main

echo.
echo ======================================================
echo   Todo subido exitosamente a GitHub!
echo ======================================================
pause

