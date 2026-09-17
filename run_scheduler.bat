@echo off
REM Zanjir-loyiha 24/7 scheduler (Windows avtoishga tushirish uchun)
cd /d C:\Zanjir-loyiha
set PYTHONIOENCODING=utf-8
if not exist logs mkdir logs
"C:\Users\Surface\AppData\Local\Programs\Python\Python311\python.exe" -u main.py --scheduler >> logs\scheduler.log 2>&1
