param([switch]$Completo)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$destFile = Join-Path $repo 'paquete-destino.txt'
$dest = 'E:\ClipForge-paquete'
if (Test-Path $destFile) { $dest = (Get-Content $destFile -TotalCount 1).Trim() }
New-Item -ItemType Directory -Force $dest | Out-Null
$stage = Join-Path $dest '_temporal'
$full = Join-Path $dest 'ClipForge-completo.zip'
$upd = Join-Path $dest 'ClipForge-actualizacion.zip'
$depsMark = Join-Path $dest 'dependencias.txt'
$tar = Join-Path $env:SystemRoot 'System32\tar.exe'

function Copy-Tree($from, $to, [string[]]$xd = @(), [string[]]$xf = @()) {
    $a = @($from, $to, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/XD', '__pycache__') + $xd + @('/XF', '*.pyc') + $xf
    & robocopy @a | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "No se pudo copiar $from" }
}
function Save-Bat($from, $to) { Get-Content $from | Set-Content $to -Encoding ascii }
function Add-App($root) {
    Copy-Tree "$repo\backend\app" "$root\backend\app"
    Copy-Tree "$repo\frontend\dist" "$root\frontend\dist"
    Copy-Item "$repo\backend\requirements.txt" "$root\backend\requirements.txt"
    Save-Bat "$repo\portable\iniciar.bat" "$root\iniciar.bat"
    Copy-Item "$repo\portable\LEEME.txt" "$root\LEEME.txt"
}

Write-Host 'Compilando la interfaz...'
Remove-Item Env:VITE_BASE -ErrorAction SilentlyContinue
& npm --prefix "$repo\frontend" run build | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Fallo la compilacion de la interfaz' }

if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }

Write-Host 'Creando la actualizacion...'
Add-App "$stage\upd"
if (Test-Path $upd) { Remove-Item $upd -Force }
& $tar -a -cf $upd -C "$stage\upd" backend frontend iniciar.bat LEEME.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el ZIP de actualizacion' }

$deps = (Get-FileHash "$repo\backend\requirements.txt").Hash
if ($Completo -or -not (Test-Path $full)) {
    Write-Host 'Creando el paquete completo (varios GB, tarda bastante)...'
    $root = "$stage\full\ClipForge"
    $venv = "$repo\backend\.venv"
    $base = ((Get-Content "$venv\pyvenv.cfg" | Where-Object { $_ -match '^home\s*=' }) -split '=', 2)[1].Trim()
    Copy-Tree $base "$root\python" @("$base\Lib\site-packages", "$base\Doc", "$base\Scripts")
    Copy-Tree "$venv\Lib\site-packages" "$root\python\Lib\site-packages"
    foreach ($dll in 'msvcp140.dll', 'msvcp140_1.dll', 'vcomp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') {
        $s = Join-Path $env:SystemRoot "System32\$dll"
        if ((Test-Path $s) -and -not (Test-Path "$root\python\$dll")) { Copy-Item $s "$root\python\$dll" }
    }
    New-Item -ItemType Directory -Force "$root\ffmpeg" | Out-Null
    foreach ($exe in 'ffmpeg', 'ffprobe', 'yt-dlp') {
        Copy-Item (Get-Command $exe).Source "$root\ffmpeg\$exe.exe"
    }
    $hub = "$env:USERPROFILE\.cache\huggingface\hub\models--Systran--faster-whisper-small"
    Copy-Tree $hub "$root\models\hub\models--Systran--faster-whisper-small"
    Add-App $root
    Save-Bat "$repo\portable\actualizar.bat" "$root\actualizar.bat"
    # Configuracion limpia: sin claves ni rutas de este equipo
    @('WHISPER_MODEL=small', 'WHISPER_DEVICE=auto', 'LLM_PROVIDER=none', 'VIDEO_ENCODER=auto', 'AUTO_RENDER_TOP=6',
      'CORS_ORIGINS=https://sgtxolo.github.io') | Set-Content "$root\env-inicial.txt" -Encoding ascii
    if (Test-Path $full) { Remove-Item $full -Force }
    & $tar -a -cf $full -C "$stage\full" ClipForge
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el ZIP completo' }
    $deps | Set-Content $depsMark -Encoding ascii
}
elseif ((Test-Path $depsMark) -and (Get-Content $depsMark) -ne $deps) {
    Write-Warning 'Han cambiado las librerias: ejecuta crear-paquete.bat completo y envia el paquete completo.'
}

Remove-Item $stage -Recurse -Force
Write-Host ''
Write-Host "Listo en $dest"
Get-ChildItem $dest -Filter *.zip | ForEach-Object { '{0}  {1:N0} MB' -f $_.Name, ($_.Length / 1MB) }
