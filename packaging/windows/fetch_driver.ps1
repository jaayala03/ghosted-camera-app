# Downloads the prebuilt Unity Capture filter (MIT) at a pinned commit into packaging\vendor\unitycapture.
$ErrorActionPreference = "Stop"
$commit = "3ed54c325e0ad71afcf4f246c07e5e17b3d7f2d2"
$dest = Join-Path $PSScriptRoot "..\vendor\unitycapture"
New-Item -ItemType Directory -Force $dest | Out-Null
foreach ($dll in "UnityCaptureFilter32.dll", "UnityCaptureFilter64.dll") {
    $url = "https://raw.githubusercontent.com/schellingb/UnityCapture/$commit/Install/$dll"
    Invoke-WebRequest $url -OutFile (Join-Path $dest $dll)
}
Get-ChildItem $dest
