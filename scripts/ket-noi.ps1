# KET NOI 1 CHAM (Windows). Bao dam co Python roi chuyen sang ket_noi.py.
# Cach dung: powershell -ExecutionPolicy Bypass -File ket-noi.ps1 [--yes] [--kiem-tra] ...
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Find-Python {
    foreach ($n in 'python', 'py') {
        $c = Get-Command $n -ErrorAction SilentlyContinue
        # Bo qua ban "gia" trong WindowsApps (chi mo Microsoft Store)
        if ($c -and $c.Source -notmatch 'WindowsApps\\python') { return $c.Source }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    Write-Host 'Chua co Python. Dang cai Python 3.12 qua winget...'
    winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $py = Find-Python
    if (-not $py) {
        Write-Host 'Khong cai duoc Python. Tai tai https://python.org (tick "Add to PATH") roi chay lai.'
        exit 1
    }
}

& $py (Join-Path $PSScriptRoot 'ket_noi.py') @args
exit $LASTEXITCODE
