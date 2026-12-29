@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv" (
    echo [1/3] 正在创建 Python 虚拟环境...
    python -m venv .venv
)

echo [2/3] 正在安装/检查依赖...
call .venv\Scripts\activate.bat
pip install -r requirements.txt

echo [3/3] 正在启动 博主更新监控助手...
python main.py
pause
