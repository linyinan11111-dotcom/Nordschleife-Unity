param([switch]$Preview,[switch]$Ready,[switch]$NoPlayer,[switch]$Test)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$editor='C:\Program Files\Unity\Hub\Editor\2022.3.62f2\Editor\Unity.exe'
function Invoke-SurveyEditor([string]$method) {
    $log=Join-Path $pwd "Checks\$method.log"
    $p=Start-Process -FilePath $editor -ArgumentList "-batchmode -quit -projectPath `"$pwd\Project`" -executeMethod BuildRing.$method -logFile `"$log`"" -PassThru -WindowStyle Hidden -Wait
    if($p.ExitCode -ne 0){Get-Content $log -Tail 60; throw "$method failed"}
}
if(-not $Ready){
    if($Preview){python -u Tools/export.py --preview}else{python -u Tools/export.py}
    if($LASTEXITCODE -ne 0){throw "Data export failed"}
}
Invoke-SurveyEditor 'Assemble'
if(-not $NoPlayer){Invoke-SurveyEditor 'Player'}
if($Test){
    $proc=Start-Process -FilePath "$pwd\Demo\Nordschleife.exe" -ArgumentList "-ringTest -screen-width 1600 -screen-height 960 -screen-fullscreen 0 -logFile `"$pwd\Checks\Run.log`"" -WindowStyle Hidden -PassThru
    if(-not $proc.WaitForExit(150000)){throw "Player test timed out"}
    if(-not (Select-String 'RING_TEST 3' Checks/Run.log -Quiet)){throw "Player verification failed"}
}
