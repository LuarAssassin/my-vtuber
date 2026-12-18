$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot 'studio')
if (!(Test-Path 'node_modules/vite/bin/vite.js')) {
    npm ci --cache ../work/npm-cache
    if ($LASTEXITCODE) {throw 'Dependency installation failed'}
}
npm run dev
