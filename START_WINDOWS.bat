@echo off
setlocal
cd /d "%~dp0"
echo QuantLab Personal - simulare, fara bani reali
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv .venv
  if not errorlevel 1 goto install
  py -3.13 -m venv .venv
  if not errorlevel 1 goto install
  py -3.11 -m venv .venv
  if not errorlevel 1 goto install
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys; sys.exit(0 if sys.version_info[:2] in [(3,11),(3,12),(3,13)] else 1)"
  if not errorlevel 1 (
    python -m venv .venv
    if not errorlevel 1 goto install
  )
)
echo Python 3.11, 3.12 sau 3.13 este necesar. Recomandat 3.12 x64.
echo Instaleaza de la https://www.python.org/downloads/windows/
pause
exit /b 1
:install
if not exist ".venv\Scripts\python.exe" goto error
if not exist ".venv\quantlab_installed.txt" (
  echo Instalare biblioteci - este necesara conexiune internet.
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto error
  echo OK> ".venv\quantlab_installed.txt"
)
echo Aplicatia va porni la http://127.0.0.1:8501
echo Pentru inchidere, apasa Ctrl+C in aceasta fereastra.
set OPENBLAS_NUM_THREADS=1
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
if errorlevel 1 goto error
exit /b 0
:error
echo A aparut o eroare. Copiaza mesajul si trimite-l pentru diagnostic.
pause
exit /b 1
