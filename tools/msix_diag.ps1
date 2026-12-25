$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = "$env:RUNNER_TEMP\m"; $evidence = "$env:RUNNER_TEMP\evidence"; New-Item -ItemType Directory -Force $work, $evidence, C:\dumps, C:\t | Out-Null
curl.exe -sSfL -o "$work\p.zip" https://github.com/iegy/modocs/releases/download/v0.8.0-beta.1/MoDocs-portable-x64.zip
7z x "$work\p.zip" "-o$work\app" -bso0 -bsp0
Remove-Item "$work\p.zip"
foreach ($name in 'soffice.bin','soffice.exe','python.exe','MoDocs.exe') {
    $key = "HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\$name"
    New-Item $key -Force | Out-Null
    Set-ItemProperty $key DumpFolder C:\dumps; Set-ItemProperty $key DumpType 2 -Type DWord; Set-ItemProperty $key DumpCount 3 -Type DWord
}
Copy-Item "$root\tests\fixtures\windows-engine\writer.docx" C:\t\in.docx
icacls C:\t /grant 'Everyone:(OI)(CI)F' | Out-Null; icacls C:\dumps /grant 'Everyone:(OI)(CI)F' | Out-Null
$trial = {
    param($pkg, $launch)
    $app = $pkg.InstallLocation; $python = (Get-ChildItem "$app\runtime\program\python-core-*\bin\python.exe").FullName; $coreHome = Split-Path (Split-Path $python)
    "Installed at $app"
    $probe = "import sys,os,traceback; o=open(r'C:\t\OUT','w')`ntry:`n  sys.stdout=sys.stderr=o`n  print(sys.version, sys.path)`n  import json,ctypes,ssl,zlib,hashlib,PIL.Image,pikepdf`n  print('imports ok', os.environ.get('TEMP'), os.getcwd())`nexcept BaseException: traceback.print_exc(file=o)`no.close()"
    foreach ($case in @(@('outside',$false), @('inside',$true))) {
        [IO.File]::WriteAllText("C:\t\$($case[0]).py", $probe.Replace('OUT', "$($case[0]).txt"))
        [IO.File]::WriteAllText("C:\t\$($case[0]).cmd", "@set PYTHONHOME=$coreHome`r`n@set PATH=$app\runtime\program;%PATH%`r`n@set PYTHONPATH=$app\toolbox`r`n`"$python`" -B -s C:\t\$($case[0]).py > C:\t\$($case[0]).log 2>&1`r`n@echo exit %errorlevel% >> C:\t\$($case[0]).log`r`n")
        if ($case[1]) { Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command C:\Windows\System32\cmd.exe -Args "/c C:\t\$($case[0]).cmd" -PreventBreakaway } else { cmd /c "C:\t\$($case[0]).cmd" }
        Start-Sleep 40
        "== $($case[0])"; Get-Content "C:\t\$($case[0]).log", "C:\t\$($case[0]).txt" -ErrorAction SilentlyContinue
    }
    # The application as a person starts it, asked to open a file.
    [IO.File]::WriteAllText('C:\t\app.cs', @"
using System; using System.IO; using System.Reflection; using System.Threading.Tasks;
class P { static void Main() { var log = new StreamWriter(@"C:\t\bridge.txt") { AutoFlush = true };
 try { AppDomain.CurrentDomain.SetData("APPBASE", @"$app\"); var a = Assembly.LoadFrom(@"$app\MoDocs.exe"); var t = a.GetType("EditorBridge"); var c = t.GetConstructors(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)[0];
  var args = new object[c.GetParameters().Length]; args[0] = "tool_service.py"; if (args.Length > 2) args[2] = "toolbox"; var b = c.Invoke(args); var verify = t.GetMethod("Verify", BindingFlags.Static|BindingFlags.NonPublic);
  log.WriteLine("made"); var call = (Task)t.GetMethod("Call").Invoke(b, new object[] { new { cmd = "manifest" } }); call.Wait(40000); var pr = (System.Diagnostics.Process)t.GetField("process", BindingFlags.Instance|BindingFlags.NonPublic).GetValue(b); log.WriteLine("exited " + pr.HasExited + " " + (pr.HasExited ? pr.ExitCode.ToString("x") : "")); log.WriteLine("status " + call.Status); }
 catch (Exception e) { log.WriteLine(e.GetBaseException()); } } }
"@)
    & "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 /out:C:\t\app.exe C:\t\app.cs
    [IO.File]::WriteAllText('C:\t\bridge.cmd', "C:\t\app.exe > C:\t\bridge.log 2>&1`r`n")
    Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command C:\Windows\System32\cmd.exe -Args "/c C:\t\bridge.cmd" -PreventBreakaway
    Start-Sleep 60; '== bridge'; Get-Content C:\t\bridge.log, C:\t\bridge.txt -ErrorAction SilentlyContinue
    Get-ChildItem "$app\*.sha256" | ForEach-Object { $list = $_; $bad = 0; $base = $app; switch ($_.BaseName) { 'controller' { $base = "$app\controller" } 'toolbox' { $base = "$app\toolbox" } }
        foreach ($line in Get-Content $list) { $path = Join-Path $base $line.Substring(66); if (!(Test-Path -LiteralPath $path)) { if ($bad++ -lt 8) { "MISSING $($list.Name): $($line.Substring(66))" } } elseif ((Get-FileHash -LiteralPath $path).Hash -ne $line.Substring(0,64)) { if ($bad++ -lt 8) { "CHANGED $($list.Name): $($line.Substring(66))" } } }
        "$($list.Name): $bad bad" }
}
$env:MODOCS_DIAG = '1'
try { & "$root\tools\build_msix.ps1" -AppDir "$work\app\MoDocs" -Version 0.8.0.0 -Out "$work\out" -Test -TestLaunch $trial *>&1 | Tee-Object "$evidence\trial.log" } catch { "BUILD: $_" | Tee-Object -Append "$evidence\trial.log" }
Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = 'Application Error'; StartTime = (Get-Date).AddMinutes(-30) } -ErrorAction SilentlyContinue | Format-List TimeCreated, Message | Out-File "$evidence\events.txt"
Get-ChildItem C:\dumps | ForEach-Object {
    "== $($_.Name) $($_.Length)"
    & "${env:ProgramFiles(x86)}\Windows Kits\10\Debuggers\x64\cdb.exe" -z $_.FullName -c '.lines; .ecxr; kn 60; ~*k 40; !peb; lm; q' > "$evidence\$($_.BaseName).txt" 2>&1
    Get-Content "$evidence\$($_.BaseName).txt" | Select-String -Pattern '^[0-9a-f]{2} ' | Select-Object -First 60
}
Get-Content "$evidence\events.txt" | Select-Object -First 40
