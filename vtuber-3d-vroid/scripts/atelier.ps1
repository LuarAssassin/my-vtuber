param(
    [string]$Blender = 'D:\Blender\blender.exe',
    [switch]$Stills,
    [switch]$Browser,
    [switch]$Clips,
    [int]$Port = 5178
)
# Run from the 3D project. Every check is local and leaves the original exports alone.
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    foreach ($dir in 'work','work/temp','qa/atelier','blender/atelier','studio/public/model/atelier') {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $previousTemp = $env:TEMP
    $previousTmp = $env:TMP
    $env:TEMP = $env:TMP = (Resolve-Path -LiteralPath 'work/temp').Path
    function Invoke-AtelierCommand {
        param([string]$Tool, [string[]]$Arguments)
        & $Tool @Arguments
        if ($LASTEXITCODE -ne 0) { throw "$Tool exited with code $LASTEXITCODE" }
    }
    if (!(Test-Path -LiteralPath $Blender)) { throw "Missing Blender executable $Blender" }
    foreach ($item in 'base/AvatarSample_A.vrm','tex/Skin.png','tex/Penny.png','tex/Extra.png','tex/Serge.png','tex/Cuff.png','studio/node_modules/vite') {
        if (!(Test-Path -LiteralPath $item)) { throw "Missing local prerequisite $item" }
    }
    $blenderArgs = @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python')
    Invoke-AtelierCommand $Blender ($blenderArgs + 'scripts/inspect_base.py')
    Invoke-AtelierCommand python @('scripts/atelier_maps.py')
    Invoke-AtelierCommand $Blender ($blenderArgs + @('scripts/model.py','--','--atelier'))
    Invoke-AtelierCommand python @('scripts/pack.py','--atelier')
    $verify = $blenderArgs + @('scripts/atelier_blend_check.py','--')
    if ($Stills) { $verify += '--stills' }
    Invoke-AtelierCommand $Blender $verify
    Push-Location studio
    try {
        Invoke-AtelierCommand node @('validate.mjs','--atelier')
        Invoke-AtelierCommand node @('--test','tests/*.test.mjs')
        Invoke-AtelierCommand npm.cmd @('run','build')
    } finally {
        Pop-Location
    }
    if ($Browser -or $Clips) {
        $parameters = @('--port',"$Port")
        Invoke-AtelierCommand python (@('scripts/atelier_verify.py','--record') + $parameters)
        foreach ($camera in 'portrait','bust') {
            Invoke-AtelierCommand python (@('scripts/atelier_framing.py',"frame_$camera",'--camera',$camera,'--scan') + $parameters)
        }
        Invoke-AtelierCommand python (@('scripts/lookbook.py','atelier_final','--sheet','188','--params','&edition=atelier') + $parameters)
    }
    if ($Clips) {
        if (!(Test-Path -LiteralPath 'work/before/stage.json')) {
            Invoke-AtelierCommand python (@('scripts/lookbook.py','atelier_previous','cover','--params','&edition=original') + $parameters)
        }
        Invoke-AtelierCommand python (@('scripts/portrait_qa.py','--edition','original','--out','work/original-motion.mp4') + $parameters)
        $portraits = 'star','cover','reply','hello','welcome','offering','ponder','joy','bowTilt','front','quarter','far','tail','full','ivory'
        $portraits += 'leftStudy','frontStudy','rightStudy','ivoryStudy','rearStudy','pinStudy','broochStudy','knots'
        Invoke-AtelierCommand python (@('scripts/lookbook.py','print') + $portraits + @('--size','900','--scale','2','--params','&edition=atelier') + $parameters)
        Invoke-AtelierCommand python (@('scripts/portrait_qa.py','--edition','atelier','--out','qa/atelier/motion.mp4') + $parameters)
        Invoke-AtelierCommand python (@('scripts/atelier_show.py','--take','gift','--tall','--size','1280','--out','qa/atelier/star.mp4') + $parameters)
        Invoke-AtelierCommand python (@('scripts/atelier_show.py','--take','reel','--size','1080','--out','qa/atelier/showcase.mp4') + $parameters)
        Invoke-AtelierCommand python (@('scripts/atelier_show.py','--take','gift','--alpha','--size','1080','--supersample','2','--out','qa/atelier/star-cutout.webm') + $parameters)
        Invoke-AtelierCommand python @('scripts/atelier_publish.py')
    }
} finally {
    if ($previousTemp) { $env:TEMP = $previousTemp }
    if ($previousTmp) { $env:TMP = $previousTmp }
    Pop-Location
}
