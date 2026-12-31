@echo off
rem Curveball: Diamond Dynasty del jugador: estado, copias de seguridad y descargas (dd_tool.py).
chcp 65001 >nul
cd /d "%~dp0"
set PY=python\python.exe
if not exist "%PY%" (
  echo No encuentro python\python.exe: instala Diamond Dynasty desde Curveball.exe primero.
  pause
  exit /b 1
)
:menu
echo.
echo  === Diamond Dynasty sin conexion ===
echo  1  Ver el estado
echo  2  Guardar una copia de mi equipo
echo  3  Volver a una copia anterior
echo  4  Descargar cartas e imagenes nuevas
echo  5  Descargar equipamiento nuevo
echo  6  Salir
choice /c 123456 /n /m " Elige: "
if errorlevel 6 exit /b 0
if errorlevel 5 (call "%~dp0fetch-cosmetics.bat" & goto menu)
if errorlevel 4 (call "%~dp0fetch-cards.bat" & goto menu)
if errorlevel 3 goto restore
if errorlevel 2 ("%PY%" -I -X utf8 dd_tool.py --game .. copia & goto menu)
"%PY%" -I -X utf8 dd_tool.py --game .. estado
goto menu
:restore
"%PY%" -I -X utf8 dd_tool.py --game .. copias
set N=
set /p N= Numero de la copia (Enter para cancelar): 
if "%N%"=="" goto menu
"%PY%" -I -X utf8 dd_tool.py --game .. restaurar "%N%"
goto menu
