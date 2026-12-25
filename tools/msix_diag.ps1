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
    $cdb = "${env:ProgramFiles(x86)}\Windows Kits\10\Debuggers\x64\cdb.exe"
    $common = "@set PYTHONHOME=$coreHome`r`n@set PATH=$app\runtime\program;%PATH%`r`n@set PYTHONPATH=$app\runtime\program`r`n@set UNO_PATH=$app\runtime\program`r`n@set PYTHONIOENCODING=utf-8`r`n"
    [IO.File]::WriteAllText('C:\t\hello.py', "import sys, time`nprint('hello', sys.argv[1:], flush=True)`n")
    [IO.File]::WriteAllText('C:\t\in.txt', "{`"cmd`":`"manifest`"}`n")
    $service = "C:\t\probe.py CASE `"$app\toolbox\tool_service.pyc`" `"$app\runtime\program`" C:\t\CASE-session"
    $cases = [ordered]@{
        hello = "`"$python`" -B -s C:\t\hello.py plain"
        hellofile = "`"$python`" -B -s C:\t\hello.py file < C:\t\in.txt"
        hellopipe = "type C:\t\in.txt | `"$python`" -B -s C:\t\hello.py pipe"
        hellocd = "cd /d `"$app\runtime\program`" && `"$python`" -B -s C:\t\hello.py cd < C:\t\in.txt"
        servicefile = "`"$python`" -B -s $service < C:\t\in.txt"
        servicecd = "cd /d `"$app\runtime\program`" && `"$python`" -B -s $service < C:\t\in.txt"
    }
    foreach ($case in $cases.Keys) {
        New-Item -ItemType Directory -Force "C:\t\$case-session" | Out-Null
        [IO.File]::WriteAllText("C:\t\$case.cmd", $common + "@echo %time% > C:\t\$case.log`r`n@(" + $cases[$case].Replace('CASE', $case) + ") > C:\t\$case.out 2>> C:\t\$case.log`r`n@echo exit %errorlevel% %time% >> C:\t\$case.log`r`n")
        Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command C:\Windows\System32\cmd.exe -Args "/c C:\t\$case.cmd" -PreventBreakaway
        $clock = [Diagnostics.Stopwatch]::StartNew()
        while ($clock.Elapsed.TotalSeconds -lt 60 -and "$(Get-Content "C:\t\$case.log" -Raw -ErrorAction SilentlyContinue)" -notmatch 'exit') { Start-Sleep 1 }
        "== $case after $([int]$clock.Elapsed.TotalSeconds)s"; Get-Content "C:\t\$case.log" -ErrorAction SilentlyContinue; (Get-Content "C:\t\$case.out" -Raw -ErrorAction SilentlyContinue) -replace '(?s)^(.{160}).*$', 'ANSWER $1'; Get-Content "C:\t\$case-stack.txt" -ErrorAction SilentlyContinue | Select-Object -First 60
        foreach ($stuck in Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.ExecutablePath -like '*WindowsApps*' }) {
            "STUCK $($stuck.ProcessId) $($stuck.CommandLine)"
            & $cdb -p $stuck.ProcessId -c '~*kn 40; qd' 2>&1 | Where-Object { "$_" -match '^[0-9a-f]{2} |Id:|rror' } | Select-Object -First 60
            Stop-Process -Id $stuck.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    Get-MpComputerStatus -ErrorAction SilentlyContinue | Select-Object RealTimeProtectionEnabled, AntivirusEnabled | Out-String
}
try { & "$root\tools\build_msix.ps1" -AppDir "$work\app\MoDocs" -Version 0.8.0.0 -Out "$work\out" -Test -TestLaunch $trial *>&1 | Tee-Object "$evidence\trial.log" } catch { "BUILD: $_" | Tee-Object -Append "$evidence\trial.log" }
