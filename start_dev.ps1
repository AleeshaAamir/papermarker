# Launches both FastAPI backend (port 8000) and React Vite frontend (port 5173)
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Paper Marker Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"

Write-Host "Starting Paper Marker Frontend on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev"
