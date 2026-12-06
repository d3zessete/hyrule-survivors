#Requires -Version 5.1
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-PythonPath {
    param([string]$Exe, [string[]]$LauncherArgs = @())

    # Pass an ASCII result through the Windows PowerShell native-output code page.
    $probe = "import base64, ensurepip, struct, sys, venv; sys.exit(1) if sys.implementation.name != 'cpython' or not (3, 12) <= sys.version_info[:2] <= (3, 13) or struct.calcsize('P') != 8 else print(base64.b64encode(sys.executable.encode('utf-8')).decode('ascii'))"
    try {
        $result = & $Exe @LauncherArgs -I -c $probe 2>$null
        if ($LASTEXITCODE -eq 0 -and $result) {
            $path = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($result))
            if (Test-Path -LiteralPath $path -PathType Leaf) {
                return $path
            }
        }
    } catch {
        # An entry can point at a removed or incomplete Python installation.
    }
}

function Find-CompatiblePython {
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($launcher) {
        foreach ($version in @('-3.13', '-3.12')) {
            $found = Get-PythonPath -Exe $launcher.Path -LauncherArgs @($version)
            if ($found) {
                return $found
            }
        }
    }

    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'HylianSurvivors/Python313/python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs/Python/Python313/python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs/Python/Python312/python.exe')
    )
    $candidates += @(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -notlike '*\Microsoft\WindowsApps\*' } | ForEach-Object { $_.Path })
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $found = Get-PythonPath -Exe $candidate
            if ($found) {
                return $found
            }
        }
    }
}

function Install-UserPython {
    param([string]$Scratch)

    $cpu = $env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) {
        $cpu = $env:PROCESSOR_ARCHITEW6432
    }
    $downloads = @{
        AMD64 = @{
            Arch = 'amd64'
            SHA256 = 'fb4f9f5d438b2396da0086dc70b935c530cb578e37adc6d354f7ad2037fee83b'
        }
        ARM64 = @{
            Arch = 'arm64'
            SHA256 = '696e2226062c6ec3622c13f143d28336a856968518e49cb4f4c62513215a4f5d'
        }
    }
    if (!$downloads.ContainsKey($cpu)) {
        throw 'The automatic Python installer requires x64 or ARM64 Windows.'
    }

    $version = '3.13.16'
    $download = $downloads[$cpu]
    $name = "python-$version-$($download.Arch).exe"
    $setup = Join-Path $Scratch $name
    Write-Host "Downloading Python $version from python.org for the current user."
    Invoke-WebRequest -UseBasicParsing -Uri "https://www.python.org/ftp/python/$version/$name" -OutFile $setup
    if ((Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash -ne $download.SHA256) {
        throw 'The Python download failed its integrity check. Please try again.'
    }

    $target = Join-Path $env:LOCALAPPDATA 'HylianSurvivors/Python313'
    $options = @(
        '/quiet', 'InstallAllUsers=0', ('TargetDir="{0}"' -f $target),
        'PrependPath=0', 'Include_launcher=0', 'Include_pip=1',
        'Include_test=0', 'Include_doc=0', 'Include_tcltk=0'
    )
    $process = Start-Process -FilePath $setup -ArgumentList $options -Wait -PassThru
    $python = Join-Path $target 'python.exe'
    if ($process.ExitCode -notin @(0, 3010) -or !(Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Python setup failed (exit code $($process.ExitCode)). Install 64-bit Python 3.13 from python.org and run this script again."
    }
    return $python
}

function Invoke-Python {
    param([string]$Exe, [string[]]$Arguments)

    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Python exited with code $LASTEXITCODE. Review the error above."
    }
}

$scratch = $null
$previousTemp = $env:TEMP
$previousTmp = $env:TMP
$previousTmpDir = $env:TMPDIR
try {
    if ($env:OS -ne 'Windows_NT') {
        throw 'Run install-win.ps1 on Windows.'
    }
    $installerRoot = $PSScriptRoot
    if ((Split-Path -Leaf $installerRoot) -eq 'install-scripts') {
        $installerRoot = Split-Path -Parent $installerRoot
    }
    $mods = Get-Item -LiteralPath (Split-Path -Parent $installerRoot)
    $romfs = Join-Path $mods.Parent.FullName 'romfs'
    if ($mods.Name -ne 'mods' -or !(Test-Path -LiteralPath $romfs -PathType Container)) {
        throw 'Put the entire installer folder inside mods. The game romfs folder must be next to mods.'
    }
    foreach ($file in @('Pack/ZsDic.pack.zs', 'RSDB/ActorInfo.Product.111.rstbl.byml.zs',
        'RSDB/GameActorInfo.Product.111.rstbl.byml.zs', 'GameData/GameDataList.Product.110.byml.zs',
        'System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs')) {
        if (!(Test-Path -LiteralPath (Join-Path $romfs $file) -PathType Leaf)) {
            throw "Missing $file in $romfs. Use the complete game romfs with Product.111 actor tables."
        }
    }
    $warp = Join-Path $romfs 'Event/EventFlow/WarpEvent.bfevfl'
    if (!(Test-Path -LiteralPath "$warp.zs" -PathType Leaf) -and !(Test-Path -LiteralPath $warp -PathType Leaf)) {
        throw 'The stock WarpEvent is missing from romfs/Event/EventFlow. Use the complete, unmodified game romfs.'
    }
    foreach ($file in @('install.py', 'requirements.txt', 'third-party/AINB/ainb/__init__.py')) {
        if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $file) -PathType Leaf)) {
            throw 'The installer is incomplete. Extract the entire installer folder before running it.'
        }
    }

    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $scratch = Join-Path $mods.FullName ('.hs-setup-' + [Guid]::NewGuid().ToString('N').Substring(0, 12))
    [void][IO.Directory]::CreateDirectory($scratch)
    $env:TEMP = $scratch
    $env:TMP = $scratch
    $env:TMPDIR = $scratch
    $python = Find-CompatiblePython
    if (!$python) {
        $python = Install-UserPython -Scratch $scratch
    }

    Write-Host "Using Python at $python"
    $venv = Join-Path $scratch 'venv'
    Invoke-Python -Exe $python -Arguments @('-I', '-X', 'utf8', '-m', 'venv', $venv)
    $isolated = Join-Path $venv 'Scripts/python.exe'
    $requirements = Join-Path $PSScriptRoot 'requirements.txt'
    Invoke-Python -Exe $isolated -Arguments @('-I', '-m', 'pip', '--isolated', 'install',
        '--only-binary=:all:', '--no-input', '--disable-pip-version-check', '-r', $requirements)
    Invoke-Python -Exe $isolated -Arguments @('-I', '-X', 'utf8', '-B', (Join-Path $PSScriptRoot 'install.py'))
    Write-Host 'Installed HylianSurvivors. Start Longshot to play.'
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
    $env:TMPDIR = $previousTmpDir
    if ($scratch -and (Test-Path -LiteralPath $scratch)) {
        Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
    }
}
