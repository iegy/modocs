# -Release spends more time on smaller downloads.
param([Parameter(Mandatory)][string]$Work, [switch]$Release)
$ErrorActionPreference = 'Stop'
$Work = [IO.Path]::GetFullPath($Work)
$PSNativeCommandUseErrorActionPreference = $true
$app = Join-Path $Work 'MoDocs'
$out = Join-Path $Work 'packages'
$compiler = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6/ISCC.exe'
if (!(Test-Path $compiler)) { $compiler = (Get-Command ISCC.exe -ErrorAction Stop).Source }
$options = @(if ($Release) { "/DRelease" })
& $compiler /Qp @options "/DAppDir=$app" "/O$out" "$PSScriptRoot\installer.iss"
Push-Location $Work
try { 7z a -tzip "-mx=$($Release ? 7 : 1)" "$out\MoDocs-portable-x64.zip" MoDocs -bso0 -bsp0 }
finally { Pop-Location }
Get-ChildItem $out -File | ForEach-Object { "$((Get-FileHash $_.FullName).Hash.ToLower())  $($_.Name)" } |
    Set-Content -Encoding ascii "$Work\SHA256SUMS"
Copy-Item "$Work\SHA256SUMS" $out
Get-Content "$Work\SHA256SUMS"
if (Test-Path "$Work\gui") { Copy-Item "$Work\SHA256SUMS" "$Work\gui" }
if (Test-Path "$Work/gui") {
    Get-AuthenticodeSignature -LiteralPath "$out/MoDocs-setup-x64.exe","$app/MoDocs.exe","$app/controller/pypdfium2_raw/pdfium.dll" |
        Select-Object @{n='File';e={Split-Path $_.Path -Leaf}},Status,@{n='Signer';e={$_.SignerCertificate.Subject}} |
        ConvertTo-Json > "$Work/gui/signatures.json"
    Get-ChildItem $app -Recurse -File | Where-Object { $_.Name -match '(?i)license|copying|notice|copyright' } |
        ForEach-Object { [pscustomobject]@{Path=[IO.Path]::GetRelativePath($app,$_.FullName); SHA256=(Get-FileHash -LiteralPath $_.FullName).Hash} } |
        Export-Csv -NoTypeInformation "$Work/gui/third-party-notices.csv"
}
