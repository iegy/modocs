param(
    [Parameter(Mandatory)] [string] $Work,
    [Parameter(Mandatory)] [string] $Evidence,
    [switch] $TestMsix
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

function Invoke-WithNetworkBlock {
    param([string] $SourceRoot, [string] $RuleRoot, [scriptblock] $Action)

    $ruleGroup = "MoDocs-R02-$([guid]::NewGuid())"
    $disabled = @(Get-NetFirewallProfile | Where-Object Enabled -eq 'False' |
        Select-Object -ExpandProperty Name)
    try {
        if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled True }
        $executables = @(Get-ChildItem $SourceRoot -File -Recurse | Where-Object {
            $_.Extension -ieq '.exe' -or $_.Name -ieq 'soffice.bin'
        })
        foreach ($binary in $executables) {
            $relative = [IO.Path]::GetRelativePath($SourceRoot, $binary.FullName)
            $programPath = Join-Path $RuleRoot $relative
            New-NetFirewallRule -DisplayName "$ruleGroup $($binary.Name)" -Group $ruleGroup `
                -Enabled True -Profile Any -Direction Outbound -Action Block -Program $programPath |
                Out-Null
        }
        $active = @(Get-NetFirewallRule -PolicyStore ActiveStore -Group $ruleGroup)
        if ($active.Count -ne $executables.Count -or $active.Count -eq 0) {
            throw 'App-local firewall rules are missing or inactive'
        }
        Write-Host "Active outbound block rules for $($active.Count) executable images"
        & $Action
    }
    finally {
        Remove-NetFirewallRule -Group $ruleGroup -ErrorAction SilentlyContinue
        if ($disabled) { Set-NetFirewallProfile -Profile $disabled -Enabled False }
    }
}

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
    $interpreters = @(Get-ChildItem $program -Filter python.exe -File -Recurse | Where-Object {
        $_.Directory.Name -eq 'bin' -and $_.Directory.Parent.Name -like 'python-core-*'
    })
    if ($interpreters.Count -ne 1) { throw "Expected one bundled interpreter, found $($interpreters.Count)" }
    $python = $interpreters[0].FullName
    $pythonHome = $interpreters[0].Directory.Parent.FullName
    Write-Host "Using the bundled interpreter $([IO.Path]::GetRelativePath($runtime, $python)) directly"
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

    $pythonEnvironment = @{
        PATH = "$program;$env:PATH"
        PYTHONPATH = $program
        PYTHONHOME = $pythonHome
        UNO_PATH = $program
        URE_BOOTSTRAP = "vnd.sun.star.pathname:$(Join-Path $program 'fundamental.ini')"
        PYTHONDONTWRITEBYTECODE = '1'
    }
    $hostPython = (Get-Command python.exe).Source
    $previousEnvironment = @{}
    try {
        foreach ($setting in $pythonEnvironment.GetEnumerator()) {
            $previousEnvironment[$setting.Key] = [Environment]::GetEnvironmentVariable($setting.Key)
            [Environment]::SetEnvironmentVariable($setting.Key, $setting.Value)
        }
        & $python "$PSScriptRoot/roundtrip.py" network $address allowed
        Invoke-WithNetworkBlock -SourceRoot $runtime -RuleRoot $runtime -Action {
            & $python "$PSScriptRoot/roundtrip.py" network $address blocked
            & $python "$PSScriptRoot/roundtrip.py" roundtrip $program $fixtures $outputs --version $version
            if (-not $TestMsix) {
                & $hostPython -I "$repo/src/windows/office/smoke.py" $program "$Evidence/r04"
                & $python "$repo/src/windows/shell/test/workspace/profile_startup.py" $program "$Evidence/office-profile-startup.csv"
            }
            & $python "$PSScriptRoot/roundtrip.py" network $address blocked
        }
    }
    finally {
        foreach ($setting in $previousEnvironment.GetEnumerator()) {
            [Environment]::SetEnvironmentVariable($setting.Key, $setting.Value)
        }
    }
    python "$PSScriptRoot/verify.py" $fixtures $manifest --outputs $outputs

    if (-not $TestMsix) { return }

    $appDir = Join-Path $Work 'package-app'
    $dist = Join-Path $Work 'package-dist'
    $proof = Join-Path $appDir 'engine-proof'
    $probeBuild = Join-Path $Work 'package-project'
    New-Item -ItemType Directory -Path $probeBuild | Out-Null
    Copy-Item "$PSScriptRoot/MoDocs.EngineProof.csproj", "$PSScriptRoot/Program.cs" $probeBuild
    dotnet publish "$probeBuild/MoDocs.EngineProof.csproj" -c Release -r win-x64 `
        --self-contained -p:PublishSingleFile=true -o $appDir
    New-Item -ItemType Directory -Path $proof | Out-Null
    Copy-Item -LiteralPath $runtime -Destination "$appDir/runtime" -Recurse
    $administrativeMsi = Join-Path "$appDir/runtime" $name
    if (Test-Path $administrativeMsi) { Remove-Item -LiteralPath $administrativeMsi }
    Copy-Item -LiteralPath $fixtures -Destination "$proof/fixtures" -Recurse
    Copy-Item "$PSScriptRoot/roundtrip.py" $proof
    # The packaged loader searches the executable directory, not PATH, for python313.dll.
    $packagedInterpreter = 'program/modocs-python.exe'
    Copy-Item -LiteralPath $python -Destination "$appDir/runtime/$packagedInterpreter"
    $store = Get-Content "$repo/packaging/store-identity.json" -Raw | ConvertFrom-Json
    $packageWork = Join-Path $env:LOCALAPPDATA "Packages/$($store.expectedPackageFamilyName)/LocalCache/Local/MoDocs/r02-engine"
    @($packagedInterpreter, $address, $version, [IO.Path]::GetRelativePath($runtime, $pythonHome), $packageWork) |
        Set-Content "$proof/test-settings.txt" -Encoding utf8NoBOM

    $packageTestStarted = Get-Date
    & "$repo/tools/build_msix.ps1" -AppDir $appDir -Out $dist -Test `
        -TestLaunchTimeoutSeconds 180 -TestLaunch {
            param($Package, [scriptblock] $Launch)

            $writableRuntime = Join-Path $packageWork 'writable-runtime'
            if (Test-Path -LiteralPath $packageWork) { throw "Expected a fresh package work directory: $packageWork" }
            New-Item -ItemType Directory -Path $packageWork | Out-Null
            Copy-Item -LiteralPath "$appDir/runtime" -Destination $writableRuntime -Recurse

            try {
                Invoke-WithNetworkBlock -SourceRoot $appDir -RuleRoot $Package.InstallLocation -Action {
                    Invoke-WithNetworkBlock -SourceRoot "$appDir/runtime" -RuleRoot $writableRuntime -Action {
                        & $Launch "$packageWork/roundtrips.failed"
                    }
                }
            }
            finally {
                if (Test-Path "$packageWork/packaged-engine.log") {
                    Copy-Item "$packageWork/packaged-engine.log" $Evidence
                    Get-Content "$Evidence/packaged-engine.log"
                }
                if (Test-Path "$packageWork/outcomes.json") {
                    Copy-Item "$packageWork/outcomes.json" $Evidence
                    $outcomes = Get-Content "$packageWork/outcomes.json" -Raw | ConvertFrom-Json
                    foreach ($outcome in $outcomes) {
                        if ($outcome.Location -notin @('windowsapps', 'writable')) { throw 'Unexpected diagnostic layout' }
                        $trial = Join-Path $packageWork $outcome.Location
                        $trialEvidence = Join-Path $Evidence $outcome.Location
                        New-Item -ItemType Directory -Path $trialEvidence | Out-Null
                        if (Test-Path "$trial/startup.log") {
                            Copy-Item "$trial/startup.log" $trialEvidence
                        }
                        if ($outcome.Passed) {
                            python "$PSScriptRoot/verify.py" "$trial/fixtures" $manifest --outputs "$trial/documents"
                            Copy-Item -LiteralPath "$trial/documents" -Destination "$trialEvidence/documents" -Recurse
                            Write-Host "$($outcome.Location): independent acceptance passed"
                        }
                    }
                }
                $events = @(Get-WinEvent -FilterHashtable @{
                    LogName = 'Application'
                    Id = 1000, 1001
                    StartTime = $packageTestStarted
                } -ErrorAction SilentlyContinue | Where-Object Message -match 'soffice|modocs-python')
                if ($events) {
                    $events | Format-List TimeCreated, Id, ProviderName, Message |
                        Out-File "$Evidence/packaged-engine-events.log" -Width 240
                    Get-Content "$Evidence/packaged-engine-events.log"
                }
            }
        }
    $signedPackage = Join-Path $dist 'MoDocs-Windows-TESTSIGNED.msix'
    $packageInfo = Get-Item $signedPackage
    Write-Host "Test-signed MSIX $($packageInfo.Length) bytes SHA-256 $((Get-FileHash $signedPackage).Hash)"
}
finally {
    Stop-Transcript
}
