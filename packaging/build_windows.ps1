# 在 Windows x64 上本地构建单文件 EXE（GitHub Actions 之外的备选方案）
# 用法：在项目根目录执行 powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

Write-Host "== 安装依赖 =="
& $Python -m pip install --upgrade pip
& $Python -m pip install PySide6-Essentials pyinstaller

Write-Host "== 运行全量测试 =="
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "测试失败，停止构建" }

Write-Host "== 构建单文件 EXE =="
& $Python -m PyInstaller packaging/build.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

Write-Host "== 组装运行包 =="
New-Item -ItemType Directory -Force -Path dist-package | Out-Null
Copy-Item dist/ChatRoom.exe dist-package/
Copy-Item packaging/README-Windows.txt dist-package/
$hash = (Get-FileHash dist-package/ChatRoom.exe -Algorithm SHA256).Hash.ToLower()
"$hash  ChatRoom.exe" | Set-Content -Encoding ascii dist-package/SHA256SUMS.txt
Compress-Archive -Path dist-package/* -DestinationPath ChatRoom-Windows-x64.zip -Force

Write-Host "== 完成 =="
Write-Host "产物: $root\ChatRoom-Windows-x64.zip"
Get-Content dist-package/SHA256SUMS.txt
