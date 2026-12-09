@echo off
REM Instala (la primera vez) y abre el asistente. Windows.
setlocal
cd /d "%~dp0"

set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
if not defined PY (
  echo No encontre Python 3.10 o superior. Instalalo desde https://www.python.org/downloads/
  echo y marca la casilla "Add python.exe to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creando entorno virtual...
  %PY% -m venv .venv || goto :error
)

echo Instalando dependencias (la primera vez tarda 1-3 minutos)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :error

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo *** Se creo el archivo .env: abre .env y pega tu llave en GEMINI_API_KEY= ***
  echo     (llave gratuita: https://aistudio.google.com/apikey^)
  echo.
)

echo Abriendo http://localhost:8501 ... (Ctrl+C para detener)
start "" cmd /c "timeout /t 5 >nul & start http://localhost:8501"
".venv\Scripts\python.exe" -m streamlit run app.py
goto :eof

:error
echo.
echo Ocurrio un error. Revisa la seccion "Problemas comunes" del README.
pause
exit /b 1
