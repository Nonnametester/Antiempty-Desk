param(
    [switch]$OtaOnly,
    [string]$OutDir = "",
    [string]$UpdateUrl = "https://github.com/Nonnametester/Antiempty-Desk/releases/latest/download/version.json",
    [string]$DownloadBaseUrl = "https://github.com/Nonnametester/Antiempty-Desk/releases/latest/download",
    [string]$Changelog = ""
)

$ErrorActionPreference = 'Stop'
$appDir = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $appDir "runtime"
$scriptPath = Join-Path $PSScriptRoot "build_release.py"
$manifestPath = Join-Path $appDir "data\addons21\sequoia_spelling\manifest.json"

$ver = "1.0.0"
if (Test-Path $manifestPath) {
    $mObj = Get-Content -Raw -Encoding UTF8 $manifestPath | ConvertFrom-Json
    if ($mObj.version) {
        $ver = [string]$mObj.version
    }
}
if (-not $DownloadBaseUrl) {
    $DownloadBaseUrl = "https://github.com/Nonnametester/Antiempty-Desk/releases/download/v$ver"
}

$env:PYTHONHOME = $runtimeDir
$env:PATH = "$runtimeDir;$env:PATH"

$pyArgs = @('python', $scriptPath)
if ($OutDir) {
    $pyArgs += @('--out', $OutDir)
}
if ($OtaOnly) {
    $pyArgs += '--ota-only'
}
if ($UpdateUrl) {
    $pyArgs += @('--update-url', $UpdateUrl)
}
if ($DownloadBaseUrl) {
    $pyArgs += @('--download-base-url', $DownloadBaseUrl)
}
if ($Changelog) {
    $pyArgs += @('--changelog', $Changelog)
}

$code = @'
using System;
using System.Runtime.InteropServices;
public class PyRunner {
    [DllImport("python313.dll", CharSet = CharSet.Unicode)]
    public static extern int Py_Main(int argc, string[] argv);
}
'@
Add-Type -TypeDefinition $code
$rc = [PyRunner]::Py_Main($pyArgs.Count, $pyArgs)
exit $rc
