#Requires -Version 5.1
param([string]$LongshotBuilder, [string]$OutputFolder, [switch]$OpenOutput)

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
        throw 'Run install-win-longshot.ps1 on Windows.'
    }
    $location = Get-Location
    if (!$OutputFolder -and $location.Provider.Name -eq 'FileSystem') {
        $OutputFolder = $location.ProviderPath
    }
    $outputItem = if ($OutputFolder) { Get-Item -LiteralPath $OutputFolder -ErrorAction SilentlyContinue }
    if (!$outputItem -or !$outputItem.PSIsContainer -or $outputItem.PSProvider.Name -ne 'FileSystem') {
        throw 'Open PowerShell in the folder where you want the mod, or double-click Install for Longshot.cmd.'
    }
    $output = $outputItem.FullName
    foreach ($file in @('install.py', 'longshot-setup-ui.ps1', 'requirements.txt', 'third-party/AINB/ainb/__init__.py')) {
        if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $file) -PathType Leaf)) {
            throw 'Extract the whole HyruleSurvivors-install folder before starting. Do not run the script inside the ZIP.'
        }
    }
    . (Join-Path $PSScriptRoot 'longshot-setup-ui.ps1')
    $installerRoot = $PSScriptRoot
    if ((Split-Path -Leaf $installerRoot) -eq 'install-scripts') {
        $installerRoot = Split-Path -Parent $installerRoot
    }

    Write-SetupSection 'Hyrule Survivors | Longshot 4 Setup'
    Write-Host 'Close the game and Longshot Launcher before installing.'
    Write-SetupDetail 'Mod build' "Approx. $script:SetupBuildMinutes minutes to build the mod"
    Write-SetupDetail 'RomFS extraction' "If needed, allow approx. $script:SetupExtractionMinutes extra minutes and 25 GB of temporary free space."
    Write-Host 'Times vary by drive speed. First-time Python setup may take additional time.'
    $automatic = $null
    while ($true) {
        $installMode = Read-InstallMode
        if (!$installMode) { Write-Host 'Setup cancelled. No files were built.'; exit 0 }
        if ($installMode -eq 'manual') {
            $manualOutput = $output
            if ((Split-Path -Leaf $manualOutput) -eq 'HyruleSurvivors-mod') {
                $manualOutput = Split-Path -Parent $manualOutput
            }
            $manual = Read-ManualPlan -Output $manualOutput -Installer $installerRoot -ExplicitBuilder $LongshotBuilder
            if ($manual -eq 'back') { continue }
            if (!$manual) { Write-Host 'Setup cancelled. No files were built.'; exit 0 }
            $output = $manualOutput
            $sourceArgs = $manual.Source
            $builder = $manual.Builder
            break
        }
        $automatic = Read-AutomaticPlan -Installer $installerRoot
        if (!$automatic) { continue }
        $automaticOutput = Split-Path -Parent $installerRoot
        if (!(Test-SetupExtractionSpace $automaticOutput)) { $automatic = $null; continue }
        $output = $automaticOutput
        $builder = $automatic.Builder
        $sourceArgs = @('--nup', $automatic.Nup, '--longshot-profile', $automatic.Profile)
        break
    }

    $modName = if ($automatic) { 'HyruleSurvivors' } else { 'HyruleSurvivors-mod' }
    $mod = Join-Path $output $modName
    Write-SetupSection 'Build summary'
    Write-SetupDetail 'Game source' $sourceArgs[1]
    Write-SetupDetail 'Output folder' $mod
    if ($automatic) {
        Write-SetupDetail 'Profile mods' $automatic.Mods
    }
    if ($sourceArgs[0] -eq '--nup') {
        $extraction = Join-Path $output ('HyruleSurvivors-RomFS-temp-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
        Write-SetupDetail 'Temporary RomFS' (Join-Path $extraction 'romfs')
        Write-SetupDetail 'Longshot builder' $builder
        Write-Host 'Setup removes the temporary RomFS when it ends. The .nup remains unchanged.'
        $sourceArgs += @('--longshot-builder', $builder, '--extract-dir', $extraction)
    } else {
        Write-Host 'Setup reads the existing RomFS in place. No extraction is needed.'
    }
    Write-Host ''
    $setupClock = [Diagnostics.Stopwatch]::StartNew()
    Write-Progress -Id 70 -Activity 'Preparing the build tools' -Status 'Finding Python'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $scratch = Join-Path ([IO.Path]::GetTempPath()) ('.hs-setup-' + [Guid]::NewGuid().ToString('N').Substring(0, 12))
    [void][IO.Directory]::CreateDirectory($scratch)
    $env:TEMP = $scratch
    $env:TMP = $scratch
    $env:TMPDIR = $scratch
    $python = Find-CompatiblePython
    if (!$python) {
        $python = Install-UserPython -Scratch $scratch
    }

    $venv = Join-Path $scratch 'venv'
    Write-Progress -Id 70 -Activity 'Preparing the build tools' -Status 'Preparing a temporary Python environment'
    Invoke-Python -Exe $python -Arguments @('-I', '-X', 'utf8', '-m', 'venv', $venv)
    $isolated = Join-Path $venv 'Scripts/python.exe'
    $requirements = Join-Path $PSScriptRoot 'requirements.txt'
    Write-Progress -Id 70 -Activity 'Preparing the build tools' -Status 'Installing the mod build dependencies'
    Invoke-Python -Exe $isolated -Arguments @('-I', '-m', 'pip', '--isolated', 'install',
        '--only-binary=:all:', '--no-input', '--disable-pip-version-check', '--quiet', '-r', $requirements)
    Write-Progress -Id 70 -Activity 'Preparing the build tools' -Completed
    $buildArgs = @('-I', '-X', 'utf8', '-B', (Join-Path $PSScriptRoot 'install.py'), '--output-dir', $output, '--output-name', $modName)
    Invoke-SetupBuild -Python $isolated -Arguments ($buildArgs + $sourceArgs) -Log (Join-Path $scratch 'build.log') -OutputFolder $output
    Write-SetupSection 'Setup complete'
    Write-SetupDetail 'Mod folder' $mod
    Write-SetupDetail 'Elapsed time' (Format-SetupTime ([int]$setupClock.Elapsed.TotalSeconds))
    if ($automatic) {
        Write-Host 'The mod is enabled. Open Longshot Launcher and play with the selected profile.' -ForegroundColor Green
    } else {
        Write-Host "In Longshot Launcher, choose Mods > Add mods > Add a folder and select $modName."
        Write-Host 'Disable any older copy in the same profile to avoid loading both.'
    }
    if ($OpenOutput) {
        try { Invoke-Item -LiteralPath $output } catch { Write-Host "Open this folder in File Explorer: $output" }
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    Write-Progress -Id 70 -Activity 'Preparing the build tools' -Completed
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
    $env:TMPDIR = $previousTmpDir
    if ($scratch -and (Test-Path -LiteralPath $scratch)) {
        Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
    }
}
