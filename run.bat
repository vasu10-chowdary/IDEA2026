@echo off
:: ══════════════════════════════════════════════════════════════════════════════
:: run.bat — One-click startup for the Meeting Minutes AI System (Windows)
:: ══════════════════════════════════════════════════════════════════════════════

echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║       MeetingMind AI — Starting Up...        ║
echo  ╚══════════════════════════════════════════════╝
echo.

:: Check .env exists
if not exist .env (
    echo  [WARNING] .env file not found. Copying from .env.example...
    copy .env.example .env
    echo  [ACTION REQUIRED] Edit .env and add your API keys, then re-run this script.
    pause
    exit /b 1
)

:: Create data directory
if not exist data\chroma_db mkdir data\chroma_db

:: Install dependencies
echo  [1/2] Installing dependencies...
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo  [ERROR] pip install failed. Check your Python environment.
    pause
    exit /b 1
)

echo.
echo  [2/2] Starting Streamlit app...
echo  Open your browser at: http://localhost:8501
echo.
streamlit run app.py --server.port 8501 --server.headless false
