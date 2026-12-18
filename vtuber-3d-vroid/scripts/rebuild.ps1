param([string]$Pass='local',[switch]$Maps,[switch]$NoQA)
# PowerShell 5.1 treats redirected native stderr as ErrorRecord even for informational Blender messages.
$ErrorActionPreference='Continue'
Set-Location (Split-Path -Parent $PSScriptRoot)
foreach ($folder in 'work','qa','tex','blender','studio/public/model','studio/public/textures'){
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
}
$Blender='D:\Blender\blender.exe'
if (!(Test-Path -LiteralPath $Blender)) {throw 'Set the Blender path before rebuilding.'}
if ($Maps -or !(Test-Path work/base.glb) -or !(Test-Path work/base.json)){
    & $Blender --background --factory-startup --python-exit-code 1 --python scripts/inspect_base.py *> work/inspect.txt
    if($LASTEXITCODE){throw 'Base extraction failed'}
}
if($Maps -or !(Test-Path tex/Fringe.png)){
    python scripts/maps.py
    if($LASTEXITCODE){throw 'Texture build failed'}
}
& $Blender --background --factory-startup --python-exit-code 1 --python scripts/model.py *> work/build.log
if($LASTEXITCODE){Get-Content work/build.log -Tail 15;throw 'Blender failed'}
python scripts/pack.py
if($LASTEXITCODE){throw 'Packaging failed'}
& $Blender --background --factory-startup blender/azure_magus_vroid.blend --python-exit-code 1 --python scripts/blend_check.py
if($LASTEXITCODE){throw 'Packed project failed verification'}
python scripts/check_face.py
if($LASTEXITCODE){throw 'Native expression drift'}
Push-Location studio
try {
    node validate.mjs
    if($LASTEXITCODE){throw 'Asset validation failed'}
    npm run build
    if($LASTEXITCODE){throw 'Studio build failed'}
} finally {Pop-Location}
if(!$NoQA){
    python scripts/qa.py $Pass
    if($LASTEXITCODE){throw 'Playwright failed'}
    python scripts/runtime.py
    if($LASTEXITCODE){throw 'Runtime checks failed'}
    python scripts/archive.py $Pass
    if($LASTEXITCODE){throw 'QA archive or source identity check failed'}
}
