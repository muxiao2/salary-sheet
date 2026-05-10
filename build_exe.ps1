$ErrorActionPreference = "Stop"
Write-Host "开始打包个人计算工具..."
python -m PyInstaller --noconfirm --clean --windowed --name "个人计算工具" main.py
Write-Host "打包完成，exe 文件位于 dist\个人计算工具\个人计算工具.exe"
