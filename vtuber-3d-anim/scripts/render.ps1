$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:TEMP=(Resolve-Path work/tmp).Path
$env:TMP=$env:TEMP
$env:BLENDER_USER_CONFIG="$env:TEMP/config"
$env:PYTHONDONTWRITEBYTECODE='1'
$blender='D:\Blender\blender.exe'
& $blender -b --python-exit-code 1 -P scripts/build_animation.py -- 25 final *> work/export25.log
if ($LASTEXITCODE -ne 0) {throw 'Export failed'}
& $blender -b out/azure_magus_action.blend --python-exit-code 1 -P scripts/hair_check.py -- v25 *> work/hair25.log
if ($LASTEXITCODE -ne 0) {throw 'Hair verification failed'}
python scripts/package_glb.py
if ($LASTEXITCODE -ne 0) {throw 'Packaging failed'}
python scripts/validate_asset.py
if ($LASTEXITCODE -ne 0) {throw 'Asset verification failed'}
& $blender -b out/azure_magus_action.blend --python-exit-code 1 -P scripts/verify.py -- v25 *> work/verify25.log
if ($LASTEXITCODE -ne 0) {throw 'Verification failed'}
& $blender -b work/azure_magus_action.blend -o //master/### -F PNG -a *> work/render25.log
if ($LASTEXITCODE -ne 0) {throw 'Render failed'}
Get-Content work/render25.log -Tail 5


& $blender -b out/azure_magus_action.blend --python-exit-code 1 -P scripts/roundtrip.py -- v25 *> work/roundtrip.log
if ($LASTEXITCODE -ne 0) {throw 'GLB pose comparison failed'}
& $blender -b out/azure_magus_action.blend --python-exit-code 1 -P scripts/check_interpolation.py *> work/interpolation.log
if ($LASTEXITCODE -ne 0) {throw 'Intermediate pose check failed'}
python scripts/deliver.py
if ($LASTEXITCODE -ne 0) {throw 'Encoding failed'}

python scripts/studies.py 25 final
if ($LASTEXITCODE -ne 0) {throw 'Studies failed'}

python scripts/inspect_encoded.py
if ($LASTEXITCODE -ne 0) {throw 'Decoded comparison failed'}
