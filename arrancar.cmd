@echo off
rem Instala y arranca Encaja. Opciones: -SoloInstalar  -Pruebas
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\arrancar.ps1" %*
set CODIGO=%errorlevel%
if not "%CODIGO%"=="0" pause
exit /b %CODIGO%
