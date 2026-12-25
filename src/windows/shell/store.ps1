# Makes the Microsoft Store package from a built application, uses it as an installed package, and collects the submission kit.
param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Out, [string]$Version = '0.8.1.0', [int]$Minutes = 45)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../../..").Path
$App = [IO.Path]::GetFullPath($App); $Out = [IO.Path]::GetFullPath($Out)
$kit = Join-Path $Out 'kit'; $evidence = Join-Path $Out 'evidence'; $trial = Join-Path $Out 'trial'
New-Item -ItemType Directory -Force $kit, $evidence, "$kit/screenshots", "$kit/logos", "$kit/reports" | Out-Null
Set-DisplayResolution -Width 1920 -Height 1080 -Force -ErrorAction SilentlyContinue

# The package for submission. It stays unsigned: Microsoft signs it after certification.
& "$repo/tools/build_msix.ps1" -AppDir $App -Version $Version -Out "$Out/release"
$release = "$Out/release/MoDocs-Windows.msix"

# The same files plus the test driver, as an older version, signed with a certificate that never leaves this machine.
robocopy $App $trial /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw 'Copy failed' }
& "$repo/src/windows/shell/test/tools/run.ps1" -App $trial -Evidence $evidence -BuildOnly
$use = {
    param($package, $launch)
    $family = $package.PackageFamilyName
    $arguments = "`"$repo/tests/fixtures`" `"$evidence`" signature ar ocean light"
    Invoke-CommandInDesktopPackage -PackageFamilyName $family -AppId MoDocs -Command (Join-Path $package.InstallLocation 'MoDocs.GuiSmoke.exe') -Args "$arguments `"$evidence/tools.log`"" -PreventBreakaway
    $until = (Get-Date).AddMinutes($Minutes)
    do { Start-Sleep 5; $log = Get-Content "$evidence/tools.log" -Raw -ErrorAction SilentlyContinue } until ($log -match 'FINISHED' -or (Get-Date) -gt $until)
    Get-Content "$evidence/tools.log"
    if ($log -notmatch 'ALL PASSED') { throw 'The packaged application did not pass' }
    $data = Join-Path $env:LOCALAPPDATA "Packages\$family\LocalCache\Local\MoDocs"
    $kept = @(Get-ChildItem $data -Recurse -File).Count
    if (!$kept) { throw "No private data at $data" }

    $signed = "$Out/release-signed.msix"; Copy-Item $release $signed
    $mark = (Get-ChildItem Cert:\CurrentUser\My | Where-Object FriendlyName -eq 'MoDocs TEST' | Select-Object -First 1).Thumbprint
    $signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
    & $signtool sign /q /fd SHA256 /sha1 $mark $signed; if ($LASTEXITCODE) { throw 'signtool failed' }
    Get-Process MoDocs*, soffice* -ErrorAction SilentlyContinue | Stop-Process -Force
    Add-AppxPackage -Path $signed -ForceApplicationShutdown
    $now = Get-AppxPackage -Name $package.Name
    if ($now.Version -ne $Version) { throw "Upgrade left version $($now.Version)" }
    if (@(Get-ChildItem $data -Recurse -File).Count -lt $kept) { throw 'The upgrade lost private data' }
    if (Test-Path (Join-Path $now.InstallLocation 'MoDocs.GuiSmoke.exe')) { throw 'A test file is in the release' }
    Start-Process explorer.exe "shell:AppsFolder\$family!MoDocs"; Start-Sleep 15
    if (!(Get-Process MoDocs -ErrorAction SilentlyContinue | Where-Object MainWindowTitle)) { throw 'The upgraded application did not open' }
    Get-Process MoDocs | Stop-Process -Force
    "Upgrade from $($package.Version) to $Version kept $kept private files" | Tee-Object "$kit/reports/upgrade.txt"

    $wack = "${env:ProgramFiles(x86)}\Windows Kits\10\App Certification Kit\appcert.exe"
    & $wack reset | Out-Null
    & $wack test -appxpackagepath $signed -reportoutputpath "$kit/reports/wack.xml" | Select-Object -Last 5
    if (Test-Path "$kit/reports/wack.xml") {
        [xml]$report = Get-Content "$kit/reports/wack.xml"
        "Windows App Certification Kit: $($report.REPORT.OVERALL_RESULT)" | Tee-Object "$kit/reports/wack.txt"
        $report.REPORT.REQUIREMENTS.REQUIREMENT.TEST | Where-Object { $_.RESULT.InnerText -ne 'PASS' } | ForEach-Object { "$($_.RESULT.InnerText): $($_.NAME) $(@($_.MESSAGES.MESSAGE.TEXT) -join ' | ')" } | Tee-Object -Append "$kit/reports/wack.txt"
    } else { 'Windows App Certification Kit gave no report on this machine' | Tee-Object "$kit/reports/wack.txt" }
}.GetNewClosure()  # build_msix.ps1 runs this and has a $Version and an $Out of its own.
& "$repo/tools/build_msix.ps1" -AppDir $trial -Version 0.7.9.0 -Out "$Out/trial-package" -Test -TestLaunch $use
if (Test-Path (Join-Path $env:LOCALAPPDATA 'Packages\iegy.netMOHAMMEDHUSSEIN.MoDocs_g4tsa1896qc42\LocalCache\Local\MoDocs')) { throw 'Uninstall left private data' }
'Install, use, upgrade and uninstall passed. Private data is removed with the application.' | Tee-Object -Append "$kit/reports/upgrade.txt"

Copy-Item "$evidence/store-*.png" "$kit/screenshots" -ErrorAction SilentlyContinue
Copy-Item "$repo/brand/generated/store/*" "$kit/logos"
Copy-Item "$repo/packaging/store/*" $kit -Recurse
Copy-Item "$repo/docs/PRIVACY.md", "$repo/THIRD-PARTY-LICENSES.md", "$repo/LICENSE" $kit
Copy-Item "$evidence/tools.log" "$kit/reports/packaged-features.log"
Copy-Item "$Out/release/MoDocs-Windows.msixupload" $kit
Push-Location $kit
Get-ChildItem -Recurse -File | Where-Object Name -ne 'SHA256SUMS' | ForEach-Object { "$((Get-FileHash $_).Hash.ToLowerInvariant())  $((Resolve-Path -Relative $_.FullName).Substring(2) -replace '\\','/')" } | Set-Content SHA256SUMS
Pop-Location
7z a -tzip -mx1 -bso0 "$Out/MoDocs-Microsoft-Store-Kit.zip" "$kit/*"
Get-Item "$Out/MoDocs-Microsoft-Store-Kit.zip" | Select-Object Name, Length
