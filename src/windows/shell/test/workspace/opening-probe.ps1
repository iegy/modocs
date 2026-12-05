param([Parameter(Mandatory)][string]$Baseline, [string]$Candidate,
      [Parameter(Mandatory)][string]$Evidence, [ValidateRange(1,10)][int]$Samples = 3)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Evidence = [IO.Path]::GetFullPath($Evidence)
New-Item -ItemType Directory -Force $Evidence | Out-Null
$fixture = (New-Item -ItemType Directory -Force "$Evidence/fixtures").FullName
$baselineDigest = 'cc6a71849617b71ab712a043e0ef296caf847f6f5e79ee7317b09e99309ec9c0'
if ((Get-FileHash $Baseline).Hash -ne $baselineDigest) { throw 'R10 Windows 10 review baseline digest mismatch' }
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,BuildNumber,TotalVisibleMemorySize | ConvertTo-Json > "$Evidence/os.json"
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json > "$Evidence/cpu.json"
$versions = [ordered]@{ before = $Baseline }
if ($Candidate -and (Get-FileHash $Candidate).Hash -ne $baselineDigest) { $versions.after = $Candidate }
Get-FileHash @($versions.Values) | Select-Object Path,Hash | ConvertTo-Json > "$Evidence/packages.json"
$work = Join-Path (Split-Path -Parent $Evidence) opening-apps
$probeSource = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'OpeningProbe.cs')).Path
$keyboardSource = (Resolve-Path -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'NativeKeyboard.cs')).Path
foreach ($version in $versions.Keys) {
    $destination = Join-Path $work $version
    7z x $versions[$version] "-o$destination" -bso0 -bsp0
    $app = Join-Path $destination MoDocs
    & "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /platform:x64 "/r:$app/MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll "/out:$app/MoDocs.GuiSmoke.exe" $probeSource $keyboardSource
}
function Invoke-Probe($version,$format,$mode,$memory) {
    $csv = "$Evidence/$version-$memory.csv"
    if (!(Test-Path $csv)) {
        'format,operation,sequence,open_ms,child_observed_ms,focus_observed_ms,input_sent_ms,first_edit_ms,lease_ms,integrity_ms,launch_ms,imports_ms,uno_ms,snapshot_ms,model_ms,peer_ms,load_ms,prepare_ms,activate_ms,input_attempts,shell_ready_ms' > $csv
    }
    $exe = Join-Path $work "$version/MoDocs/MoDocs.GuiSmoke.exe"
    $start = [Diagnostics.ProcessStartInfo]::new($exe)
    $start.UseShellExecute = $false
    foreach ($argument in $format,$mode,$fixture,$csv,$memory) { $start.ArgumentList.Add($argument) }
    $process = [Diagnostics.Process]::Start($start)
    try {
        if (!$process.WaitForExit(90000)) { $process.Kill($true); throw "Opening probe timed out for $version $format $mode $memory" }
        if ($process.ExitCode) { throw "Opening probe failed for $version $format $mode $memory" }
    } finally { $process.Dispose() }
}
foreach ($format in 'docx','xlsx','pptx') { Invoke-Probe before $format seed standard }
Get-FileHash (Get-ChildItem $fixture -File).FullName | Select-Object Path,Hash | ConvertTo-Json > "$Evidence/fixtures.json"
for ($sample = 0; $sample -lt $Samples; $sample++) {
    $order = if ($versions.Count -eq 2 -and $sample % 2) { @('after','before') } else { @($versions.Keys) }
    foreach ($format in 'docx','xlsx','pptx') {
        foreach ($memory in 'standard','low') {
            foreach ($mode in 'new','saved') {
                foreach ($version in $order) { Invoke-Probe $version $format $mode $memory }
            }
        }
    }
}
