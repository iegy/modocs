param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Evidence)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
New-Item -ItemType Directory -Force $Evidence | Out-Null
$runner = Join-Path $App 'MoDocs.GuiSmoke.exe'
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /platform:x64 /codepage:65001 /target:exe "/out:$runner" "/r:$App\MoDocs.exe" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:Accessibility.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /r:System.Xml.Linq.dll "$PSScriptRoot\WorkspaceSmoke.cs"
try {
    foreach ($phase in 'workspace','restart') {
        $process = Start-Process $runner -ArgumentList "$phase `"$Evidence`"" -NoNewWindow -PassThru -RedirectStandardOutput "$Evidence/$phase.log" -RedirectStandardError "$Evidence/$phase-error.log"
        if (!$process.WaitForExit(150000)) { $process.Kill($true); throw "$phase timed out" }
        Get-Content "$Evidence/$phase.log","$Evidence/$phase-error.log"
        if ($process.ExitCode -ne 0) { throw "$phase failed ($($process.ExitCode))" }
    }
} finally { Remove-Item -LiteralPath $runner }
