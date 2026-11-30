# Run from a fresh PowerShell 7 process. Use -DirectNetwork if a configured proxy is unavailable.
[CmdletBinding()]
param(
    [string]$StageRoot = (Join-Path $env:USERPROFILE '.local/share/heartstone-stage-a'),
    [switch]$DirectNetwork,
    [switch]$TestUpstreams
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if ($PSVersionTable.PSVersion -lt [version]'7.4') { throw 'Use PowerShell 7.4 or later.' }
foreach ($tool in 'git', 'uv', 'curl.exe') { Get-Command $tool -ErrorAction Stop | Out-Null }
$StageRoot = [IO.Path]::GetFullPath($StageRoot)
New-Item -ItemType Directory -Force $StageRoot | Out-Null
$engineCommit = 'fb61201a557ddd36a411cf44aac51ce4d9b606ce'
$trainerCommit = 'e7a747f3b997ca88fa02670a591339ff91904f9d'
$engine = Join-Path $StageRoot 'AutoTavern'
$trainer = Join-Path $StageRoot 'bg-tavern-agent'
$venv = Join-Path $StageRoot '.venv'
$python = Join-Path $venv 'Scripts/python.exe'
$cargoRoot = Join-Path $StageRoot '.cargo'
$rustRoot = Join-Path $StageRoot '.rustup'
$rustup = Join-Path $cargoRoot 'bin/rustup.exe'
$rustHost = 'x86_64-pc-windows-gnu'
$rustToolchain = "1.98.1-$rustHost"
$networkArgs = @()
$gitArgs = @()
if ($DirectNetwork) {
    $networkArgs = @('--noproxy', '*')
    $gitArgs = @('-c', 'http.proxy=')
    $env:NO_PROXY = '*'
    $env:GIT_CONFIG_GLOBAL = 'NUL'
}

function Open-PinnedRepository($Url, $Dir, $Commit) {
    if (!(Test-Path -LiteralPath $Dir)) {
        git @gitArgs clone --no-checkout $Url $Dir
        git -C $Dir -c advice.detachedHead=false checkout --detach $Commit
    }
    $head = git -C $Dir rev-parse --verify HEAD
    if ($head -ne $Commit) { throw "Expected $Commit at $Dir, found $head" }
    if (git -C $Dir status --porcelain --untracked-files=no) {
        throw "Tracked sources were modified in $Dir. Use another StageRoot for a clean build."
    }
}

Open-PinnedRepository 'https://github.com/MCG-NJU/AutoTavern.git' $engine $engineCommit
Open-PinnedRepository 'https://github.com/oversized93/bg-tavern-agent.git' $trainer $trainerCommit
if (!(Test-Path -LiteralPath $python)) { uv venv --python 3.13 $venv }
$env:CARGO_HOME = $cargoRoot
$env:RUSTUP_HOME = $rustRoot
$env:RUSTUP_TOOLCHAIN = $rustToolchain
$env:CARGO_TARGET_DIR = Join-Path $StageRoot 'target'

if (!(Test-Path -LiteralPath $rustup)) {
    $installer = Join-Path $StageRoot 'rustup-init.exe'
    $url = 'https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe'
    curl.exe @networkArgs --fail --silent --show-error --location $url --output $installer
    $sum = curl.exe @networkArgs --fail --silent --show-error --location "$url.sha256"
    if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash -ne (($sum -split '\s+')[0])) {
        throw 'Rustup checksum mismatch.'
    }
    & $installer -y --default-host $rustHost --default-toolchain none --profile minimal --no-modify-path
}
& $rustup toolchain install $rustToolchain --profile minimal --component llvm-tools
$llvmBin = Join-Path $rustRoot "toolchains/$rustToolchain/lib/rustlib/$rustHost/bin"
$dllTools = Join-Path $StageRoot 'dlltool'
New-Item -ItemType Directory -Force $dllTools | Out-Null
Copy-Item -LiteralPath (Join-Path $llvmBin 'llvm-ar.exe') -Destination (Join-Path $dllTools 'dlltool.exe') -Force
foreach ($dll in 'libgcc_s_seh-1.dll', 'libwinpthread-1.dll') {
    Copy-Item -LiteralPath (Join-Path $llvmBin $dll) -Destination $dllTools -Force
}
$env:PATH = "$dllTools;$cargoRoot\bin;$env:PATH"

uv pip install --python $python --index https://download.pytorch.org/whl/cu130 --default-index https://pypi.org/simple 'torch==2.14.1+cu130'
uv pip install --python $python 'maturin==1.16.0' numpy tensorboard pytest orjson 'hearthstone>=9.22' lxml matplotlib
$wheelDir = Join-Path $StageRoot 'wheels'
Push-Location $engine
try {
    & (Join-Path $venv 'Scripts/maturin.exe') build --locked --release -i $python --out $wheelDir
} finally { Pop-Location }
$wheel = @(Get-ChildItem -LiteralPath $wheelDir -Filter 'taverngym-1.0.0-*-win_amd64.whl')
if ($wheel.Count -ne 1) { throw "Expected one TavernGym 1.0.0 wheel in $wheelDir" }
uv pip install --python $python --reinstall-package taverngym --no-deps $wheel[0].FullName
uv pip install --python $python --no-deps -e $trainer
& $python -c "import sys, torch, taverngym; assert taverngym.build_is_current(sys.argv[1]); assert torch.cuda.is_available(); print(torch.__version__, torch.cuda.get_device_name(), taverngym.version(), taverngym.game_version())" $engine
if ($TestUpstreams) {
    # The engine's source-provenance tests import the package from its checkout.
    $nativeExtension = & $python -c 'from taverngym import _core; print(_core.__file__)'
    Copy-Item -LiteralPath $nativeExtension -Destination (Join-Path $engine 'python/taverngym/_core.pyd') -Force
    $env:PYTHONUTF8 = '1'
    $env:OMP_NUM_THREADS = '2'
    $env:CUDA_VISIBLE_DEVICES = '-1'
    $env:TAVERNBENCH_DIR = Join-Path $engine 'tavernbench'
    & $python -m pytest -q (Join-Path $engine 'tests')
    & $python -m pytest -q (Join-Path $trainer 'tests')
}
Write-Output "Python: $python"
