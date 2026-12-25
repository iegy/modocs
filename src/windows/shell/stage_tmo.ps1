# Builds the pinned TMO engine and TMO Studio from source. A folder that already holds this commit is reused.
param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$commit = '97aed66b4dd176f6f51629d35f0e609404833b1b'
$Out = [IO.Path]::GetFullPath($Out)
$stamp = Join-Path $Out 'COMMIT'
if ((Test-Path $stamp) -and (Get-Content $stamp -Raw).Trim() -eq $commit) { Write-Host "TMO $commit already built"; return }
$source = Join-Path ([IO.Path]::GetTempPath()) "tmo-$PID"
git init -q $source
git -C $source fetch -q --depth 1 https://github.com/iegy/tmo $commit
git -C $source checkout -q FETCH_HEAD
if ((git -C $source rev-parse HEAD) -ne $commit) { throw 'Unexpected TMO commit' }
New-Item -ItemType Directory -Force $Out | Out-Null
Push-Location $source
try {
    python -m pip install --quiet 'maturin==1.17.0'
    python -m maturin build --release --locked --manifest-path packages/python/Cargo.toml --out "$Out/wheel"
    rustup target add wasm32-unknown-unknown
    $lock = Get-Content Cargo.lock -Raw
    if ($lock -notmatch 'name = "wasm-bindgen"\s+version = "([^"]+)"') { throw 'No wasm-bindgen version in Cargo.lock' }
    cargo install --quiet --locked wasm-bindgen-cli --version $Matches[1]
    foreach ($part in @(@('pkg'), @('pkg-create', '--features', 'create'), @('pkg-import', '--features', 'import'))) {
        $features = @($part | Select-Object -Skip 1)
        cargo build --quiet --locked --target wasm32-unknown-unknown -p tmo-wasm --profile wasm @features
        wasm-bindgen --target web --no-typescript --remove-name-section --remove-producers-section --out-dir "viewer/$($part[0])" target/wasm32-unknown-unknown/wasm/tmo_wasm.wasm
    }
    Copy-Item fonts/NotoNaskhArabic-Regular.ttf, fonts/Amiri-Regular.ttf, fonts/NotoKufiArabic-Regular.ttf, fonts/NotoSansArabic-Regular.ttf viewer/
    Copy-Item viewer "$Out/studio" -Recurse
    Remove-Item "$Out/studio/build.sh", "$Out/studio/check-i18n.py"
    Copy-Item LICENSE, NOTICE $Out
    Copy-Item LICENSE, NOTICE "$Out/studio"
    Copy-Item fonts "$Out/font-notices" -Recurse -Filter '*.txt'
} finally { Pop-Location }
Set-Content -Encoding ascii $stamp $commit
