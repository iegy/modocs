$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = "$env:RUNNER_TEMP\m"; $evidence = "$env:RUNNER_TEMP\evidence"; New-Item -ItemType Directory -Force $work, $evidence, C:\t | Out-Null
gh run download 51802902151 -R iegy/modocs -n application -D $work; if ($LASTEXITCODE) { throw 'download' }
7z x -bso0 -bsp0 "-o$work\app" "$work\app.zip"; Remove-Item "$work\app.zip"
icacls C:\t /grant 'Everyone:(OI)(CI)F' | Out-Null
$trial = {
    param($pkg, $launch)
    $app = $pkg.InstallLocation; $python = (Get-ChildItem "$app\runtime\program\python-core-*\bin\python.exe").FullName; $coreHome = Split-Path (Split-Path $python)
    "Installed at $app"
    # The service exactly as the application starts it, with a stack every 15 seconds while it does not answer.
    $probe = @'
import faulthandler, os, sys, threading, time
case = sys.argv.pop(1)
stacks = open(rf"C:\t\{case}-stack.txt", "w"); start = time.monotonic()
faulthandler.dump_traceback_later(15, repeat=True, file=stacks)
script = sys.argv[1]; sys.argv = sys.argv[1:]
print("start", file=stacks, flush=True)
import builtins
real = builtins.__import__; depth = [0]
def slow(name, *a, **k):
    t = time.monotonic(); depth[0] += 1
    try: return real(name, *a, **k)
    finally:
        depth[0] -= 1
        if time.monotonic() - t > 0.5: print(f"{time.monotonic()-start:7.2f} {'  ' * depth[0]}import {name} {time.monotonic()-t:.2f}s", file=stacks, flush=True)
builtins.__import__ = slow
import runpy
try: runpy.run_path(script, run_name="__main__")
except BaseException as error: print("END", repr(error), file=stacks, flush=True); raise
'@
    [IO.File]::WriteAllText('C:\t\probe.py', $probe)
    foreach ($case in 'outside', 'inside', 'inside-breakaway') {
        New-Item -ItemType Directory -Force "C:\t\$case-session" | Out-Null
        [IO.File]::WriteAllText("C:\t\$case.in", "{`"cmd`":`"manifest`"}`n")
        [IO.File]::WriteAllText("C:\t\$case.cmd", "@set PYTHONHOME=$coreHome`r`n@set PATH=$app\runtime\program;%PATH%`r`n@set PYTHONPATH=$app\runtime\program`r`n@set UNO_PATH=$app\runtime\program`r`n@set PYTHONIOENCODING=utf-8`r`n@cd /d $app\runtime\program`r`n@echo %time% >> C:\t\$case.log`r`n@(type C:\t\$case.in & ping -n 60 127.0.0.1 > nul) | `"$python`" -B -s C:\t\probe.py $case `"$app\toolbox\tool_service.pyc`" `"$app\runtime\program`" C:\t\$case-session > C:\t\$case.out 2>> C:\t\$case.log`r`n@echo exit %errorlevel% %time% >> C:\t\$case.log`r`n")
        switch ($case) {
            'outside' { Start-Process cmd "/c C:\t\$case.cmd" }
            'inside' { Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command C:\Windows\System32\cmd.exe -Args "/c C:\t\$case.cmd" -PreventBreakaway }
            default { Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command C:\Windows\System32\cmd.exe -Args "/c C:\t\$case.cmd" }
        }
        Start-Sleep 75
        "== $case"; Get-Content "C:\t\$case.log" -ErrorAction SilentlyContinue; (Get-Content "C:\t\$case.out" -Raw -ErrorAction SilentlyContinue) -replace '(?s)^(.{160}).*$', 'ANSWER $1'; Get-Content "C:\t\$case-stack.txt" -ErrorAction SilentlyContinue | Select-Object -First 90
        Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
    }
    Get-MpComputerStatus -ErrorAction SilentlyContinue | Select-Object RealTimeProtectionEnabled, AntivirusEnabled | Out-String
}
try { & "$root\tools\build_msix.ps1" -AppDir "$work\app\MoDocs" -Version 0.8.0.0 -Out "$work\out" -Test -TestLaunch $trial *>&1 | Tee-Object "$evidence\trial.log" } catch { "BUILD: $_" | Tee-Object -Append "$evidence\trial.log" }
