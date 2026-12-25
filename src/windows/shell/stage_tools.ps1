# Stages the tool service beside the application: project code, locked Python packages, TMO, 7-Zip and Tesseract.
param([Parameter(Mandatory)][string]$App, [Parameter(Mandatory)][string]$Repo, [Parameter(Mandatory)][string]$Work, [string]$Tmo = $env:MODOCS_TMO, [string]$Python)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$box = Join-Path $App 'toolbox'
$cache = $env:MODOCS_DOWNLOADS ? $env:MODOCS_DOWNLOADS : (Join-Path $Work 'downloads')
New-Item -ItemType Directory -Force $box, $cache | Out-Null

function Get-Pinned([string]$Url, [string]$Name, [string]$Sha256) {
    $file = Join-Path $cache $Name
    if (!(Test-Path $file)) { curl.exe --fail --location --silent --show-error --retry 8 --retry-delay 10 --retry-all-errors --max-time 600 --output "$file.part" $Url; Move-Item "$file.part" $file }
    $found = (Get-FileHash $file).Hash
    if ($found -ne $Sha256) { throw "Unexpected digest for ${Name}: $found" }
    return $file
}

# Project code and its pages, icons and fonts.
Copy-Item "$Repo/src/tools/*.py", "$Repo/src/tools/fonts", "$Repo/src/tools/drop" $box -Recurse -Exclude '__pycache__'

# Python packages for the bundled interpreter, exactly as locked.
python -m pip install --quiet --disable-pip-version-check --no-deps --no-compile --require-hashes --only-binary=:all: --platform win_amd64 --python-version 3.13 --implementation cp --target $box -r "$Repo/src/tools/requirements-windows.txt"
if (Test-Path "$box/bin") { Remove-Item "$box/bin" -Recurse }

# TMO engine and Studio, built from the pinned commit.
if (!$Tmo) { $Tmo = Join-Path $Work 'tmo' }
& "$PSScriptRoot/stage_tmo.ps1" -Out $Tmo
$wheel = @(Get-ChildItem "$Tmo/wheel" -Filter '*win_amd64.whl')
if ($wheel.Count -ne 1) { throw 'Expected one TMO wheel' }
python -m pip install --quiet --disable-pip-version-check --no-deps --no-compile --no-index --only-binary=:all: --platform win_amd64 --python-version 3.13 --implementation cp --target $box $wheel[0].FullName
Copy-Item "$Tmo/studio" "$App/studio" -Recurse
Copy-Item "$Tmo/font-notices/*" "$App/studio" -Recurse -Force

# 7-Zip console program. The digest matches the one published in the winget repository.
$seven = Get-Pinned 'https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe' '7z2606-x64.exe' '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'
7z x $seven "-o$box/7zip" 7z.exe 7z.dll License.txt readme.txt -bso0 -bsp0

# Tesseract with only the libraries it loads, and the accurate Arabic and English models.
$ocr = Get-Pinned 'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe' 'tesseract-5.5.3.exe' 'bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4'
$parts = 'tesseract.exe', 'libLerc.dll', 'libarchive-13.dll', 'libb2-1.dll', 'libbrotlicommon.dll', 'libbrotlidec.dll', 'libbz2-1.dll', 'libcurl-4.dll', 'libdeflate.dll', 'libexpat-1.dll',
    'libgcc_s_seh-1.dll', 'libgif-7.dll', 'libiconv-2.dll', 'libidn2-0.dll', 'libintl-8.dll', 'libjbig-0.dll', 'libjpeg-8.dll', 'libleptonica-6.dll', 'liblz4.dll', 'liblzma-5.dll',
    'libopenjp2-7.dll', 'libpng16-16.dll', 'libpsl-5.dll', 'libsharpyuv-0.dll', 'libssh2-1.dll', 'libstdc++-6.dll', 'libtesseract-5.dll', 'libtiff-6.dll', 'libunistring-5.dll',
    'libwebp-7.dll', 'libwebpmux-3.dll', 'libwinpthread-1.dll', 'libzstd.dll', 'zlib1.dll', 'doc/LICENSE', 'doc/AUTHORS', 'tessdata/pdf.ttf'
7z x $ocr "-o$box/tesseract" $parts -bso0 -bsp0
foreach ($part in $parts) { if (!(Test-Path "$box/tesseract/$part")) { throw "Missing Tesseract part $part" } }
$models = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec'
Copy-Item (Get-Pinned "$models/ara.traineddata" 'ara.traineddata' 'ab9d157d8e38ca00e7e39c7d5363a5239e053f5b0dbdb3167dde9d8124335896') "$box/tesseract/tessdata"
Copy-Item (Get-Pinned "$models/eng.traineddata" 'eng.traineddata' '8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba') "$box/tesseract/tessdata"

# Compile with the interpreter that will run it, so start-up never compiles.
if (!$Python) {
    $program = Join-Path $App 'runtime/program'
    $core = @(Get-ChildItem $program -Filter 'python-core-*' -Directory)
    if ($core.Count -ne 1) { throw 'Expected the single bundled Python runtime' }
    $Python = Join-Path $core[0].FullName 'bin/python.exe'
    $saved = $env:PATH, $env:PYTHONHOME
    $env:PATH = "$program;$env:PATH"; $env:PYTHONHOME = $core[0].FullName
}
try {
    & $Python -s -m compileall -q -x olefile2 --invalidation-mode unchecked-hash $box
    foreach ($file in Get-ChildItem $box -File -Filter '*.py' | Where-Object { Test-Path "$Repo/src/tools/$($_.Name)" }) {
        & $Python -B -s -c 'import py_compile, sys; py_compile.compile(sys.argv[1], cfile=sys.argv[1]+"c", dfile=sys.argv[2], doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)' $file.FullName $file.Name
        Remove-Item -LiteralPath $file.FullName
        Remove-Item "$box/__pycache__/$($file.BaseName).*.pyc"
    }
} finally { if ($saved) { $env:PATH, $env:PYTHONHOME = $saved } }

Get-ChildItem $box -File -Recurse | Sort-Object FullName | ForEach-Object {
    "$((Get-FileHash -LiteralPath $_.FullName).Hash)  $([IO.Path]::GetRelativePath($box, $_.FullName))"
} | Set-Content -Encoding utf8NoBOM (Join-Path $App 'toolbox.sha256')
Write-Host "Tool service: $([math]::Round((Get-ChildItem $box -Recurse -File | Measure-Object Length -Sum).Sum / 1MB, 1)) MB"
