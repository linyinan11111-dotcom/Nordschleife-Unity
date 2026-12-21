param([switch]$Offline,[switch]$NoPlayer)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Path Data,Checks,Cache,Bake -Force | Out-Null
function Invoke-RingPython([string]$ScriptFile) {
    python -u "Tools/$ScriptFile"
    if($LASTEXITCODE -ne 0){throw "Error in $ScriptFile"}
}
if(-not $Offline){Invoke-RingPython download.py}
Invoke-RingPython ortho.py
Invoke-RingPython imagery.py
Invoke-RingPython lidar.py
Invoke-RingPython export.py
Invoke-RingPython verify.py
Invoke-RingPython cloud_export.py
& "$PSScriptRoot/assemble.ps1" -Ready -NoPlayer:$NoPlayer

