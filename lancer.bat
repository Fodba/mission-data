@echo off
rem Lance Mission Data et ouvre le navigateur. Fermer cette fenêtre arrête le jeu.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Premiere installation : creation de l'environnement Python...
  python -m venv .venv || goto erreur
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erreur
)
".venv\Scripts\python.exe" -m mission_data %*
goto :eof
:erreur
echo L'installation a echoue. Verifiez que Python 3.10 ou plus recent est installe.
pause
