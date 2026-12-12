# Windows PowerShell 5.1; install a pinned official CPython release.
# Only called when the shared CMD launcher did not find a compatible Python.
# No admin elevation, no third-party packages, no permanent policy changes.
$ErrorActionPreference = 'Stop'
$version = '3.14.11'
$target = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314'
$python = Join-Path $target 'python.exe'
$probe = 'import sys, argparse, csv, hashlib, json, pathlib, struct; sys.exit(0 if sys.version_info.major == 3 and sys.version_info[:2] >= (3,8) and sys.version_info.releaselevel == 'final' else 1)'
$temp = $null

function Test-LocalPython {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { return $false }
    try {
        $null = & $python -I -c $probe 2>&1
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

try {
    if (Test-LocalPython) {
        Write-Host 'Zgodny Python jest juz zainstalowany.'
        exit 0
    }

    # Use the native OS architecture, even under a 32-bit shell.
    $arch = $env:PROCESSOR_ARCHITEW6432
    if ([string]::IsNullOrWhiteSpace($arch)) { $arch = $env:PROCESSOR_ARCHITECTURE }
    switch ($arch.ToUpperInvariant()) {
        'AMD64' {
            $name = 'python-3.14.11-amd64.exe'
            $expected = '6151191bc5710e215e92edd214056313415330105e563c8028b78054539dabae'
        }
        'X86' {
            $name = 'python-3.14.11.exe'
            $expected = 'b25337568e107d111c8129b66fb1fb2f264e45149dc4979da00c3212eb670577'
        }
        'ARM64' {
            $name = 'python-3.14.11-arm64.exe'
            $expected = '8cdefcf24ce2315a4c36d39a635fa89662d361abcf8a4f9409b45643d5e2742e'
        }
        default { throw "Nieobslugiwana architektura systemu: $arch" }
    }
    # Official release page lists all three URLs and SHA-256 values:
    # https://www.python.org/downloads/release/python-31411/
    $url = 'https://www.python.org/ftp/python/' + $version + '/' + $name
    if ((Test-Path -LiteralPath $target) -and
        ((-not (Test-Path -LiteralPath $target -PathType Container)) -or
         @(Get-ChildItem -LiteralPath $target -Force).Count -gt 0)) {
        throw "Katalog $target juz istnieje, ale nie zawiera sprawnego Pythona. Nie nadpisano go. Napraw poprzednia instalacje lub przenies ten katalog."
    }

    Write-Host ''
    Write-Host "Brak zgodnego Pythona 3.8+."
    Write-Host "Pobierzemy oficjalny Python $version ($arch) z python.org."
    Write-Host "Instalacja tylko dla biezacego uzytkownika: $target"
    Write-Host 'Python zostanie dodany do PATH uzytkownika; nie zmieniamy PATH systemowego.'
    Write-Host 'Nie usuwamy poprzednich wersji ani nie instalujemy dodatkowych pakietow.'
    if ((Read-Host 'Zainstalowac Pythona? [T/N]').Trim().ToUpperInvariant() -notin @('T','TAK','Y','YES')) {
        Write-Host 'Anulowano. Nie zainstalowano Pythona.'
        exit 2
    }

    # Unique temporary folder avoids using a cached or pre-planted installer.
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('GK2-Python-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($temp)
    $installer = Join-Path $temp $name
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Write-Host 'Pobieranie oficjalnego instalatora...'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $installer -MaximumRedirection 0 -TimeoutSec 300

    $actual = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
    if ($actual -ne $expected) {
        throw 'Niezgodna suma SHA-256. Instalator nie zostanie uruchomiony.'
    }
    $signature = Get-AuthenticodeSignature -FilePath $installer
    if ($signature.Status -ne 'Valid' -or $null -eq $signature.SignerCertificate) {
        throw ('Nie mozna potwierdzic podpisu cyfrowego: ' + $signature.Status)
    }
    $publisher = $signature.SignerCertificate.GetNameInfo(
        [Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
    if ($publisher -ne 'Python Software Foundation') {
        throw "Nieoczekiwany wydawca: $publisher"
    }
    Write-Host 'SHA-256 i podpis Python Software Foundation: OK.' -ForegroundColor Green

    # Recheck the intended destination before launching the installer.
    if (Test-LocalPython) {
        Write-Host 'Zgodny Python jest juz zainstalowany.'
        exit 0
    }
    if ((Test-Path -LiteralPath $target) -and
        ((-not (Test-Path -LiteralPath $target -PathType Container)) -or
         @(Get-ChildItem -LiteralPath $target -Force).Count -gt 0)) {
        throw 'Katalog instalacji zmienil sie podczas pobierania. Nie nadpisano go.'
    }

    $arguments = @(
        '/passive', 'InstallAllUsers=0', 'InstallLauncherAllUsers=0',
        'Include_launcher=0', 'AssociateFiles=0', 'PrependPath=1',
        'Include_test=0', ('TargetDir="' + $target + '"')
    )
    Write-Host 'Instalowanie Pythona...'
    $process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru
    if ($process.ExitCode -notin @(0,3010)) {
        throw "Oficjalny instalator zakonczyl sie kodem $($process.ExitCode)."
    }
    # PATH in the already-running CMD will not refresh, so verify and use
    # the explicit installation path, not an old PATH or Store alias.
    if (-not (Test-LocalPython)) {
        if ($process.ExitCode -eq 3010) {
            throw 'Instalator wymaga ponownego uruchomienia Windows. Po restarcie uruchom Sprawdz-mody.cmd.'
        }
        throw 'Instalacja nie udostepnila zgodnego interpretera. Sprawdz komunikaty instalatora.'
    }
    & $python --version
    Write-Host 'Python gotowy do uzycia.' -ForegroundColor Green
    exit 0
} catch {
    Write-Host ('BLAD: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
} finally {
    if ($temp -and (Test-Path -LiteralPath $temp)) {
        Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
