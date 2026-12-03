param(
    [Parameter(Mandatory)] [string] $Work,
    [Parameter(Mandatory)] [string] $Evidence
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$version = '26.8.3'
$expectedDigest = '0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94'
$name = "LibreOffice_${version}_Win_x86-64.msi"
$url = "https://download.documentfoundation.org/libreoffice/stable/$version/win/x86_64/$name"
$repo = (Resolve-Path "$PSScriptRoot/../../..").Path
$fixtures = Join-Path $repo 'tests/fixtures/windows-engine'
$Work = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Work)
$Evidence = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Evidence)
New-Item -ItemType Directory -Path $Work, $Evidence | Out-Null
$msi = Join-Path $Work $name
$layout = Join-Path $Work 'layout'
$msiLog = Join-Path $Evidence 'msi-extract.log'
$transcript = Join-Path $Evidence 'windows-engine.log'

Start-Transcript -Path $transcript
try {
    $os = Get-CimInstance Win32_OperatingSystem
    Write-Host "$($os.Caption) $($os.Version) $($os.OSArchitecture) image=$env:ImageVersion"
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Expected an x64 Windows runner' }
    curl.exe --fail --location --silent --show-error --max-time 300 --output $msi $url
    $digest = (Get-FileHash -Algorithm SHA256 $msi).Hash.ToLowerInvariant()
    if ($digest -ne $expectedDigest) { throw "MSI digest mismatch: $digest" }
    $signature = Get-AuthenticodeSignature -FilePath $msi
    if ($signature.Status -ne 'Valid' -or
        $signature.SignerCertificate.Subject -notmatch 'The Document Foundation') {
        throw "MSI signature: $($signature.Status), $($signature.SignerCertificate.Subject)"
    }
    Write-Host "LibreOffice $version x64 MSI SHA-256 $digest"
    Write-Host "Authenticode: $($signature.Status) | $($signature.SignerCertificate.Subject)"
    $arguments = "/a `"$msi`" /qn TARGETDIR=`"$layout`" /L*v `"$msiLog`""
    $extract = Start-Process msiexec.exe -ArgumentList $arguments -Wait -PassThru
    if ($extract.ExitCode -ne 0) { throw "MSI administrative extraction failed: $($extract.ExitCode)" }

    $soffice = @(Get-ChildItem $layout -Filter soffice.exe -File -Recurse)
    if ($soffice.Count -ne 1) { throw "Expected one app-local soffice.exe, found $($soffice.Count)" }
    $program = $soffice[0].Directory.FullName
    $runtime = $soffice[0].Directory.Parent.FullName
    $python = Join-Path $program 'python.exe'
    if (-not (Test-Path $python -PathType Leaf)) {
        $python = (Get-ChildItem $program -Filter python.exe -File -Recurse |
            Select-Object -First 1).FullName
    }
    if (-not $python) { throw 'No bundled LibreOffice Python executable was extracted' }
    $licenses = @(Get-ChildItem $runtime -Filter 'license*' -File -Recurse |
        Where-Object Name -in @('LICENSE.html', 'LICENSE', 'LICENSE.txt'))
    if (-not $licenses) { throw 'Could not find license notices in the extracted artifact' }
    $licenses | ForEach-Object {
        Write-Host "Notice $($_.FullName.Substring($runtime.Length + 1)) SHA-256 $((Get-FileHash $_.FullName).Hash)"
    }

    $manifest = Join-Path $Evidence 'input-sha256.json'
    $outputs = Join-Path $Evidence 'documents'
    python "$PSScriptRoot/verify.py" $fixtures $manifest
    $address = (Resolve-DnsName github.com -Type A | Where-Object Type -eq A |
        Select-Object -First 1).IPAddress
    if (-not $address) { throw 'Could not resolve the TCP egress control address' }

    $previousPath = $env:PATH
    $previousPythonPath = $env:PYTHONPATH
    $env:PATH = "$program;$previousPath"
    $env:PYTHONPATH = $program
    $ruleGroup = "MoDocs-R02-$([guid]::NewGuid())"
    $disabled = @(Get-NetFirewallProfile | Where-Object Enabled -eq 'False' |
        Select-Object -ExpandProperty Name)
    try {
        & $python "$PSScriptRoot/roundtrip.py" network $address allowed
        if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled True }
        $executables = @(Get-ChildItem $runtime -File -Recurse | Where-Object {
            $_.Extension -ieq '.exe' -or $_.Name -ieq 'soffice.bin'
        })
        foreach ($binary in $executables) {
            New-NetFirewallRule -DisplayName "$ruleGroup $($binary.Name)" -Group $ruleGroup `
                -Enabled True -Profile Any -Direction Outbound -Action Block -Program $binary.FullName |
                Out-Null
        }
        $active = @(Get-NetFirewallRule -PolicyStore ActiveStore -Group $ruleGroup)
        if ($active.Count -ne $executables.Count) { throw 'Some app-local firewall rules are inactive' }
        Write-Host "Active outbound block rules for $($active.Count) app-local runtime executables"
        & $python "$PSScriptRoot/roundtrip.py" network $address blocked
        & $python "$PSScriptRoot/roundtrip.py" roundtrip $program $fixtures $outputs --version $version
        & $python "$PSScriptRoot/roundtrip.py" network $address blocked
    }
    finally {
        Remove-NetFirewallRule -Group $ruleGroup -ErrorAction SilentlyContinue
        if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled False }
        $env:PATH = $previousPath
        $env:PYTHONPATH = $previousPythonPath
    }
    python "$PSScriptRoot/verify.py" $fixtures $manifest --outputs $outputs
}
finally {
    Stop-Transcript
}
