@echo off
chcp 65001 >nul
title PANEL CREADOR DE VIDEOS PARA NINOS - YouTube Kids Studio
set PYTHONUTF8=1
cd /d "%~dp0"

python -c "import socket,sys; s=socket.socket(); s.settimeout(0.4); ok=(s.connect_ex(('127.0.0.1',5070))==0); s.close(); sys.exit(0 if ok else 1)" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo Panel Infantil ya activo en http://127.0.0.1:5070 - abriendo navegador...
    start "" http://127.0.0.1:5070
    exit /b 0
)

python -c "import flask, edge_tts, gradio_client, huggingface_hub, PIL, numpy, scipy, requests, faster_whisper" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Instalando librerias del Panel Infantil...
    python -m pip install -q -r requirements.txt
)

set AUTO_OPEN_BROWSER=1
python app.py
pause
