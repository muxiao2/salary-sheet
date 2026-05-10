$ErrorActionPreference = "Stop"
Write-Host "正在运行测试..."
python -m unittest discover -s tests -p "test_*unittest.py"
