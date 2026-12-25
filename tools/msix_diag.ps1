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
    $program = Join-Path $pkg.InstallLocation 'runtime\program'
    "Installed at $($pkg.InstallLocation)"
    foreach ($case in @(@('plain','soffice.bin',''), @('named','soffice.exe',''))) {
        $out = "C:\t\$($case[0])"; New-Item -ItemType Directory -Force $out | Out-Null
        $line = "-env:UserInstallation=file:///C:/t/profile-$($case[0]) --headless --norestore --convert-to pdf --outdir $out C:\t\in.docx"
        Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId MoDocs -Command "$program\$($case[1])" -Args $line -PreventBreakaway
        for ($i = 0; $i -lt 60 -and !(Test-Path "$out\in.pdf"); $i++) { Start-Sleep 1; if ($i -gt 12 -and !(Get-Process soffice.bin -ErrorAction SilentlyContinue)) { break } }
        "$($case[0]): pdf=$(Test-Path "$out\in.pdf") after $i s; running=$([bool](Get-Process soffice.bin -ErrorAction SilentlyContinue))"
        Get-Process soffice* -ErrorAction SilentlyContinue | Stop-Process -Force
    }
    Start-Process explorer.exe "shell:AppsFolder\$($pkg.PackageFamilyName)!MoDocs"; Start-Sleep 25
    Get-Process MoDocs, python, soffice.bin -ErrorAction SilentlyContinue | Format-Table Name, Id, Responding, MainWindowTitle, Path | Out-String -Width 220
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $bmp = New-Object Drawing.Bitmap $b.Width, $b.Height; $g = [Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen(0, 0, 0, 0, $bmp.Size); $bmp.Save("$env:RUNNER_TEMP\evidence\home.png")
    Get-Process MoDocs -ErrorAction SilentlyContinue | Stop-Process -Force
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
