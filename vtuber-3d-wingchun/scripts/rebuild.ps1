# Run from Windows PowerShell with Blender 5.3, FFmpeg, Python, NumPy and Pillow.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
foreach ($directory in @('out','work','work/tmp')) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
}
$env:TEMP=(Resolve-Path work/tmp).Path
$env:TMP=$env:TEMP
$env:BLENDER_USER_CONFIG="$env:TEMP/config"
$env:PYTHONDONTWRITEBYTECODE='1'
$b='D:\Blender\blender.exe'
& $b -b --factory-startup --python-exit-code 1 -P scripts/build_wingchun.py -- 9 final
if ($LASTEXITCODE -ne 0) {throw 'Bake failed'}
foreach ($step in @('package_glb','validate_asset','sheet')) {
    python "scripts/$step.py" 9
    if ($LASTEXITCODE -ne 0) {throw $step}
}
foreach ($step in @('metrics','roundtrip','hair_check','check_interpolation','render')) {
    & $b -b out/azure_magus_wingchun.blend --python-exit-code 1 -P "scripts/$step.py" -- v09
    if ($LASTEXITCODE -ne 0) {throw $step}
}
python scripts/deliver.py
if ($LASTEXITCODE -ne 0) {throw 'Encode or decoded check failed'}
