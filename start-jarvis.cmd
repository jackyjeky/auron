@echo off
title JARVIS OVERKILL
cd /d %~dp0
echo Memulai JARVIS OVERKILL di http://localhost:8765 ...
start "" http://localhost:8765
python server.py
pause
