@echo off
cd /d "C:\Users\27418\Documents\New project 2\Netease_url-main"
set PYTHONIOENCODING=utf-8
set PORT=5000
"C:\Users\27418\Documents\New project 2\Netease_url-main\.venv\Scripts\python.exe" main.py 1>>"C:\Users\27418\Documents\New project 2\Netease_url-main\server-current.out.log" 2>>"C:\Users\27418\Documents\New project 2\Netease_url-main\server-current.err.log"
