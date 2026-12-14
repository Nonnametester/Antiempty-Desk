$ErrorActionPreference = 'Stop'
$appDir = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $appDir "runtime"
$scriptPath = Join-Path $PSScriptRoot "build_release.py"

$env:PYTHONHOME = $runtimeDir
$env:PATH = "$runtimeDir;$env:PATH"

$code = @'
using System;
using System.Runtime.InteropServices;
public class PyRunner {
    [DllImport("python313.dll", CharSet = CharSet.Unicode)]
    public static extern int Py_Main(int argc, string[] argv);
}
'@
Add-Type -TypeDefinition $code
$rc = [PyRunner]::Py_Main(2, @('python', $scriptPath))
exit $rc
