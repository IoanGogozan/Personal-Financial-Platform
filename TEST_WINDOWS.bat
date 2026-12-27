@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
echo Ruleaza mai intai START_WINDOWS.bat.
pause
exit /b 1
)
set OPENBLAS_NUM_THREADS=1
".venv\Scripts\python.exe" -m unittest discover -s tests -v
pause
