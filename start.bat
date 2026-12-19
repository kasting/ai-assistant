@echo off
rem 启动双助理（协调助理 + 监督助理），接本地 strata 模型。
cd /d "%~dp0"
python server\server.py
