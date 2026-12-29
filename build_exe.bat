@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv" (
    echo [1/3] 正在创建 Python 虚拟环境...
    python -m venv .venv
)

echo [2/3] 正在安装依赖与 PyInstaller...
call .venv\Scripts\activate.bat
pip install -r requirements.txt

echo [3/3] 正在打包 Windows 11 可执行文件 (CreatorMonitor.exe)...
pyinstaller --noconfirm --clean --onefile --windowed --name CreatorMonitor --collect-all playwright main.py

if exist "dist\CreatorMonitor.exe" (
    echo.
    echo ============================================
    echo 打包成功！生成文件位置：
    echo %cd%\dist\CreatorMonitor.exe
    echo ============================================
) else (
    echo.
    echo 打包失败，请检查上方报错信息。
)
pause
