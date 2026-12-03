param([Parameter(Mandatory)][string]$Work)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
$PSNativeCommandUseErrorActionPreference = $true
$repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$app = Join-Path $Work 'MoDocs'
$out = Join-Path $Work 'packages'
New-Item -ItemType Directory -Path "$app\controller", $out | Out-Null
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/win32icon:$repo\brand\modocs-icon.ico" "/win32manifest:$PSScriptRoot\shell.manifest" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll "/out:$app\MoDocs.exe" "$PSScriptRoot\DocumentHost.cs" "$PSScriptRoot\ArabicRibbon.cs" "$PSScriptRoot\Workspace.cs" "$PSScriptRoot\Shell.cs" "$PSScriptRoot\EditorBridge.cs"
Copy-Item "$PSScriptRoot\arabic_tools.py","$PSScriptRoot\editor.py","$PSScriptRoot\export_service.py","$repo\src\windows\office\adapter.py","$repo\src\foundation\office_queue.py","$PSScriptRoot\session_files.py","$repo\src\windows\office\worker.py","$repo\src\foundation\office_input.py" "$app\controller\"
Copy-Item "$repo\LICENSE","$PSScriptRoot\NOTICE.txt","$PSScriptRoot\QUICKSTART.txt" $app

$msi = Join-Path $Work 'LibreOffice_26.8.3_Win_x86-64.msi'
curl.exe --fail --location --silent --show-error --max-time 300 --output $msi "https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi"
if ((Get-FileHash $msi).Hash -ne '0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94') { throw 'Unexpected MSI digest' }
$sig = Get-AuthenticodeSignature $msi
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'The Document Foundation') { throw 'Unexpected MSI signer' }
$layout = Join-Path $Work 'layout'
$extract = Start-Process msiexec.exe -ArgumentList "/a `"$msi`" /qn TARGETDIR=`"$layout`"" -Wait -PassThru
if ($extract.ExitCode) { throw "Extraction failed ($($extract.ExitCode))" }
$exe = @(Get-ChildItem $layout -Filter soffice.exe -Recurse -File)
if ($exe.Count -ne 1) { throw 'Incomplete runtime layout' }
$runtime = $exe[0].Directory.Parent.FullName
Move-Item $runtime "$app\runtime"
$embeddedMsi = Join-Path "$app\runtime" (Split-Path $msi -Leaf)
if (Test-Path $embeddedMsi) { Remove-Item -LiteralPath $embeddedMsi }
if (!(Test-Path "$app\runtime\LICENSE.html")) { throw 'Missing upstream notices' }
