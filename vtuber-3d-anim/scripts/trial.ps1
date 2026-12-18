param([int]$Version)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:TEMP=(Resolve-Path work/tmp).Path
$env:TMP=$env:TEMP
$env:BLENDER_USER_CONFIG="$env:TEMP/config"
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OPENBLAS_NUM_THREADS='1'
& D:\Blender\blender.exe -b --python-exit-code 1 -P scripts/build_animation.py -- $Version *> "work/v$Version.log"
if ($LASTEXITCODE -ne 0) {Get-Content "work/v$Version.log" -Tail 25;throw 'Bake failed'}
Select-String -Path "work/v$Version.log" -Pattern 'AUDIT'
python scripts/studies.py $Version
if ($LASTEXITCODE -ne 0) {throw 'Studies failed'}