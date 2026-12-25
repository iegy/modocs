# Repeats slide menu commands against an already built portable package, with this checkout's controller.
param([Parameter(Mandatory)][string]$Work, [switch]$OnTestDesktop, [switch]$ServerSmoke)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
$shell = (Resolve-Path "$PSScriptRoot/../..").Path
$app = Join-Path $Work 'portable/MoDocs'
$evidence = Join-Path $Work 'gui'
if (!$OnTestDesktop) {
    New-Item -ItemType Directory -Force $evidence | Out-Null
    7z x "$Work/packages/MoDocs-portable-x64.zip" "-o$(Join-Path $Work portable)" -bso0 -bsp0
    if ($LASTEXITCODE) { throw 'Portable extraction failed' }
    $python = (Get-ChildItem "$app/runtime/program/python-core-*/bin/python.exe").FullName
    $env:PATH = "$app/runtime/program;$env:PATH"
    $list = Join-Path $app 'controller.sha256'
    $lines = Get-Content -LiteralPath $list
    foreach ($name in 'editor','editor_trace','engine_idle','slide_arabic') {
        $target = Join-Path $app "controller/${name}.pyc"
        $env:PYTHONHOME = Split-Path (Split-Path $python)
        & $python -B -s -c "import py_compile,sys;py_compile.compile(sys.argv[1],sys.argv[2],sys.argv[3],True,-1,py_compile.PycInvalidationMode.UNCHECKED_HASH)" "$shell/$name.py" $target "$name.py"
        if ($LASTEXITCODE) { throw "Compile failed: $name ($LASTEXITCODE)" }
        $digest = (Get-FileHash -LiteralPath $target).Hash.ToLowerInvariant()
        $lines = @($lines | Where-Object { $_.Substring(66) -ne "$name.pyc" }) + "$digest  $name.pyc"
    }
    $env:PYTHONHOME = $null
    [IO.File]::WriteAllLines($list, [string[]]$lines)
    Add-Type -Path "$shell/test/ClientDesktop.cs"
    $status = [ClientDesktop]::Run((Get-Process -Id $PID).Path, $PSCommandPath, $Work, [bool]$ServerSmoke)
    Get-ChildItem $evidence -Recurse -Include '*.log','engine-stall.txt' | ForEach-Object { "== $($_.Name)"; Get-Content $_.FullName -Tail 60 }
    if ($status -ne 0) { throw "Slide stress failed ($status)" }
    return
}
$runner = Join-Path $app 'MoDocs.GuiSmoke.exe'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$runner" "/r:$app\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:Accessibility.dll /r:System.Security.dll /r:System.Management.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$shell\test\workspace\WorkspaceSmoke.cs" "$shell\test\NativeKeyboard.cs" > "$evidence\csc.log"
if ($LASTEXITCODE) { exit 9 }
$fixtures = (Resolve-Path "$shell/../../../tests/fixtures/windows-engine").Path
$env:MODOCS_GUI_DIAGNOSTICS = $evidence
$process = Start-Process $runner -ArgumentList "slide-stress `"$evidence`" `"$fixtures`"" -NoNewWindow -PassThru -RedirectStandardOutput "$evidence/stress.log" -RedirectStandardError "$evidence/stress-error.log"
if (!$process.WaitForExit(1000 * ([int]$env:MODOCS_STRESS_SECONDS + 330))) { $process.Kill($true); exit 8 }
exit $process.ExitCode
