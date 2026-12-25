param([Parameter(Mandatory)][string]$Work, [string]$VerifiedPortable)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
$PSNativeCommandUseErrorActionPreference = $true
$repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$app = Join-Path $Work 'MoDocs'
$out = Join-Path $Work 'packages'
New-Item -ItemType Directory -Path "$app\controller", $out | Out-Null
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$wpf = "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/WPF"
# WebView2 is optional at run time; only TMO Studio uses it.
$web = Join-Path $Work 'webview2.zip'
curl.exe --fail --location --silent --show-error --max-time 120 --output $web 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4443.33/microsoft.web.webview2.1.0.4443.33.nupkg'
if ((Get-FileHash $web).Hash -ne 'a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b') { throw 'Unexpected WebView2 SDK digest' }
Expand-Archive $web "$Work/webview2"
Copy-Item "$Work/webview2/lib/net462/Microsoft.Web.WebView2.Core.dll", "$Work/webview2/lib/net462/Microsoft.Web.WebView2.WinForms.dll", "$Work/webview2/runtimes/win-x64/native/WebView2Loader.dll" $app
Copy-Item "$Work/webview2/LICENSE.txt" "$app/WebView2-LICENSE.txt"
& $csc "/r:$app/Microsoft.Web.WebView2.Core.dll" "/r:$app/Microsoft.Web.WebView2.WinForms.dll" "/r:$wpf/WindowsBase.dll" "/r:$wpf/PresentationCore.dll" /r:System.Xaml.dll /r:System.Security.dll /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/win32icon:$repo\brand\modocs-icon.ico" "/win32manifest:$PSScriptRoot\shell.manifest" /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll "/out:$app\MoDocs.exe" "$PSScriptRoot\OperationJournal.cs" "$PSScriptRoot\LocalDiagnostics.cs" "$PSScriptRoot\Printing.cs" "$PSScriptRoot\PrintSetup.cs" "$PSScriptRoot\PdfPrintDocument.cs" "$PSScriptRoot\Recovery.cs" "$PSScriptRoot\PdfViewer.cs" "$PSScriptRoot\ImageViewer.cs" "$PSScriptRoot\DocumentHost.cs" "$PSScriptRoot\DocumentCanvas.cs" "$PSScriptRoot\ArabicRibbon.cs" "$PSScriptRoot\WorkspaceText.cs" "$PSScriptRoot\WorkspaceTheme.cs" "$PSScriptRoot\WorkspaceChrome.cs" "$PSScriptRoot\WorkspaceTabs.cs" "$PSScriptRoot\WorkspaceView.cs" "$PSScriptRoot\WriterTools.cs" "$PSScriptRoot\Workspace.cs" "$PSScriptRoot\Shell.cs" "$PSScriptRoot\EditorBridge.cs" "$PSScriptRoot\ToolClient.cs" "$PSScriptRoot\ShellTools.cs" "$PSScriptRoot\TmoStudio.cs" (Get-ChildItem "$PSScriptRoot\*Page.cs").FullName
$wheel = Join-Path $Work 'pdfium.zip'
curl.exe --fail --location --silent --show-error --max-time 120 --output $wheel 'https://files.pythonhosted.org/packages/5d/99/a37b6b902457569468ed5908c94e56cb6c4032541f02cf89f723d42a9148/pypdfium2-5.13.0-py3-none-win_amd64.whl'
if ((Get-FileHash $wheel).Hash -ne '47dcca2a8d507b5fd24f94c3c9d48fb379430f097bc20f01beff6c963ffbcedb') { throw 'Unexpected PDFium wheel digest' }
Expand-Archive $wheel "$app/controller"
$oleWheel = Join-Path $Work 'olefile.zip'
curl.exe --fail --location --silent --show-error --max-time 120 --output $oleWheel 'https://files.pythonhosted.org/packages/17/d3/b64c356a907242d719fc668b71befd73324e47ab46c8ebbbede252c154b2/olefile-0.47-py2.py3-none-any.whl'
if ((Get-FileHash $oleWheel).Hash -ne '543c7da2a7adadf21214938bb79c83ea12b473a4b6ee4ad4bf854e7715e13d1f') { throw 'Unexpected olefile wheel digest' }
Expand-Archive $oleWheel "$app/controller"
Copy-Item "$PSScriptRoot\shared_office.py","$PSScriptRoot\office_profile.py","$PSScriptRoot\pdf_view.py","$PSScriptRoot\editor_trace.py","$PSScriptRoot\engine_idle.py","$PSScriptRoot\arabic_tools.py","$PSScriptRoot\slide_arabic.py","$PSScriptRoot\calc_pivot.py","$PSScriptRoot\calc_table.py","$PSScriptRoot\binary_sheet.py","$PSScriptRoot\binary_slides.py","$PSScriptRoot\delimited.py","$PSScriptRoot\editor.py","$PSScriptRoot\export_service.py","$repo\src\windows\office\adapter.py","$repo\src\foundation\office_queue.py","$PSScriptRoot\session_files.py","$PSScriptRoot\writer_input.py","$repo\src\windows\office\worker.py","$repo\src\foundation\office_input.py" "$app\controller\"
# The same page under two names opens in the interface language.
Copy-Item "$repo\website\help.html" "$app\help-en.html"
Copy-Item "$repo\website\help.html" "$app\help-ar.html"
Copy-Item "$repo\LICENSE","$PSScriptRoot\NOTICE.txt","$PSScriptRoot\QUICKSTART.txt" $app

if ($VerifiedPortable) {
    # Only import the app-local runtime from the accepted R05 x64 producer.
    # All shell/controller code above is compiled or copied from this checkout.
    if ((Get-FileHash -LiteralPath $VerifiedPortable).Hash -ne '70f4e89745f446a872606b8f5b4f0ba30858083b5e874580149b798e4a33907f') {
        throw 'Unexpected R05 portable SHA-256'
    }
    7z x $VerifiedPortable "-o$Work" 'MoDocs/runtime/*' -bso0 -bsp0
    if (!(Test-Path "$app/runtime/program/soffice.exe") -or !(Test-Path "$app/runtime/LICENSE.html")) {
        throw 'Incomplete verified runtime'
    }
    & "$PSScriptRoot/stage_controllers.ps1" -App $app -Repo $repo
    & "$PSScriptRoot/stage_tools.ps1" -App $app -Repo $repo -Work $Work
    return
}
$msi = Join-Path $Work 'LibreOffice_26.8.3_Win_x86-64.msi'
curl.exe --fail --location --silent --show-error --retry 8 --retry-delay 10 --retry-all-errors --continue-at - --max-time 1200 --output $msi "https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi"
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

& "$PSScriptRoot/stage_controllers.ps1" -App $app -Repo $repo
& "$PSScriptRoot/stage_tools.ps1" -App $app -Repo $repo -Work $Work
# An installed Store package adds 90 characters before each of these, and Windows stops at 260.
$long = @(Get-ChildItem $app -Recurse -File | Where-Object { $_.FullName.Length - $app.Length - 1 -gt 150 })
if ($long) { throw "Paths too long to install: $($long[0].FullName.Substring($app.Length + 1))" }
