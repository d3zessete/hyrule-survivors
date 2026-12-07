# The interactive Longshot 4 setup only. The older install-win.ps1 does not use this file.

$script:SetupExtractionMinutes = 5
$script:SetupBuildMinutes = 5

function Write-SetupSection {
    param([string]$Title)
    Write-Host ''
    Write-Host $Title -ForegroundColor Cyan
    Write-Host ('-' * $Title.Length)
}

function Write-SetupDetail {
    param([string]$Label, [string]$Value)
    Write-Host ('  {0,-20} {1}' -f $Label, $Value)
}

function Get-SetupItem {
    param([string]$Path)
    if (!$Path) { return }
    $Path = $Path.Trim()
    if ($Path.Length -ge 2 -and $Path[0] -eq $Path[$Path.Length - 1] -and $Path[0] -in @('"', "'")) {
        $Path = $Path.Substring(1, $Path.Length - 2)
    }
    if ($Path -match '^%[^%]+%') { $Path = [Environment]::ExpandEnvironmentVariables($Path) }
    $item = Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue
    if ($item -and $item.PSProvider.Name -eq 'FileSystem') { return $item }
}

function Get-ChildFolders {
    param([string]$Folder)
    Get-ChildItem -LiteralPath $Folder -Directory -ErrorAction SilentlyContinue |
        Where-Object { !$_.Name.StartsWith('.') -and !($_.Attributes -band [IO.FileAttributes]::ReparsePoint) } |
        Sort-Object Name
}

function Find-PortableLongshotData {
    param([string]$Folder)
    $item = Get-SetupItem $Folder
    if (!$item -or !$item.PSIsContainer) { return }
    $candidates = @()
    if ($item.Name -in @('LongshotLauncher-data', 'data')) { $candidates += $item.FullName }
    foreach ($layout in @('LongshotLauncher-data', 'data', 'Longshot/data', 'Longshot/LongshotLauncher-data')) {
        $candidates += Join-Path $item.FullName $layout
    }
    foreach ($candidate in $candidates) {
        if ((Test-Path -LiteralPath (Join-Path $candidate 'versions') -PathType Container) -and
            (Test-Path -LiteralPath (Join-Path $candidate 'profiles') -PathType Container)) {
            return $candidate
        }
    }
}

function Get-PortableLongshotGameFolders {
    param([string]$DataFolder)
    if (!$DataFolder) { return }
    $launcher = Split-Path -Parent $DataFolder
    if (!$launcher) { return }
    $launcher
    if ((Split-Path -Leaf $DataFolder) -eq 'data' -and (Split-Path -Leaf $launcher) -eq 'Longshot') {
        $outer = Split-Path -Parent $launcher
        if ($outer) { $outer }
    }
}

function Get-SetupFolders {
    param([string]$Output, [string]$Installer)
    $nearby = @($Output, $Installer, (Split-Path -Parent $Installer))
    $personal = [Environment]::GetFolderPath('MyDocuments')
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    if ($env:USERPROFILE) { $nearby += Join-Path $env:USERPROFILE 'Downloads' }
    @($nearby + @($desktop, $personal) | Where-Object { $_ } | Select-Object -Unique)
}

function Read-SetupJson {
    param([string]$Path)
    try {
        $item = Get-SetupItem $Path
        if ($item -and !$item.PSIsContainer) { Get-Content -LiteralPath $item.FullName -Raw | ConvertFrom-Json }
    } catch {
        # An absent or older launcher settings file is not required for setup.
    }
}

function Get-SetupJsonString {
    param($Document, [string]$Name)
    if ($Document) {
        $field = $Document.PSObject.Properties[$Name]
        if ($field -and $field.Value -is [string]) { return $field.Value }
    }
}

function Get-LongshotLocations {
    param([string[]]$Folders)
    $homes = @()
    $data = @()
    if ($env:LOCALAPPDATA) {
        $homes += Join-Path $env:LOCALAPPDATA 'LongshotLauncher'
        $data += Join-Path $env:LOCALAPPDATA 'Longshot/data'
    }
    if ($env:LONGSHOT_LAUNCHER_HOME) { $homes += $env:LONGSHOT_LAUNCHER_HOME }
    foreach ($folder in $Folders) {
        # Detect a nearby portable launcher without running an executable next to a ROM dump.
        foreach ($candidate in @($folder) + @(Get-ChildFolders $folder | Select-Object -First 48 -ExpandProperty FullName)) {
            foreach ($portableLayout in @('LongshotLauncher-data', 'Longshot/data')) {
                $portable = Join-Path $candidate $portableLayout
                if (Test-Path -LiteralPath (Join-Path $portable 'versions') -PathType Container) {
                    $homes += $portable
                    $data += $portable
                }
            }
        }
    }

    $versionRoots = @()
    $gamePaths = @()
    foreach ($homeFolder in ($homes | Select-Object -Unique)) {
        $settings = Read-SetupJson (Join-Path $homeFolder 'launcher-settings.json')
        $customData = Get-SetupJsonString $settings 'dataFolder'
        $customVersions = Get-SetupJsonString $settings 'buildsFolder'
        if ($customData) { $data += $customData }
        if ($customVersions) { $versionRoots += $customVersions }
        $profileId = Get-SetupJsonString $settings 'currentProfile'
        if ($profileId -match '^[A-Za-z0-9_-]+$') {
            $profileRoots = @()
            if ($customData) { $profileRoots += $customData }
            $profileRoots += @($homeFolder) + $data
            foreach ($dataRoot in ($profileRoots | Select-Object -Unique)) {
                $profileFolder = Join-Path $dataRoot "profiles/$profileId"
                $profileDocument = Read-SetupJson (Join-Path $profileFolder 'profile.json')
                $game = Get-SetupJsonString $profileDocument 'game'
                if ($game) {
                    if (![IO.Path]::IsPathRooted($game)) { $game = Join-Path $profileFolder $game }
                    $gamePaths += $game
                }
            }
        }
        foreach ($key in @('nup', 'romfs')) {
            $game = Get-SetupJsonString $settings $key
            if ($game) { $gamePaths += $game }
        }
    }
    foreach ($dataRoot in ($data | Select-Object -Unique)) { $versionRoots += Join-Path $dataRoot 'versions' }
    [pscustomobject]@{
        VersionRoots = @($versionRoots | Select-Object -Unique)
        GamePaths = @($gamePaths | Select-Object -Unique)
    }
}

function Test-NupImage {
    param($Item)
    if (!$Item -or $Item.PSIsContainer -or $Item.Extension -ne '.nup') { return $false }
    try {
        $stream = [IO.File]::Open($Item.FullName, 'Open', 'Read', 'ReadWrite')
        try {
            return ($stream.ReadByte() -eq 78 -and $stream.ReadByte() -eq 85 -and
                $stream.ReadByte() -eq 80 -and $stream.ReadByte() -eq 1)
        } finally { $stream.Dispose() }
    } catch { return $false }
}

function Find-GameImage {
    param([string[]]$Folders, [switch]$AnyName)
    foreach ($folder in $Folders) {
        $images = Get-ChildItem -LiteralPath $folder -File -Filter '*.nup' -ErrorAction SilentlyContinue |
            Where-Object { ($AnyName -or $_.Name -like '*ocarina*.nup') -and (Test-NupImage $_) } |
            Sort-Object Name
        $first = $images | Select-Object -First 1
        if ($first) { return $first.FullName }
    }
}

function Find-RomfsFolder {
    param([string]$Path)
    $item = Get-SetupItem $Path
    if (!$item -or !$item.PSIsContainer) { return }
    foreach ($folder in @($item.FullName, (Join-Path $item.FullName 'romfs'))) {
        $missing = @(
            foreach ($rel in @('Pack/ZsDic.pack.zs', 'RSDB/ActorInfo.Product.111.rstbl.byml.zs',
                'RSDB/GameActorInfo.Product.111.rstbl.byml.zs', 'GameData/GameDataList.Product.110.byml.zs',
                'System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs')) {
                if (!(Test-Path -LiteralPath (Join-Path $folder $rel) -PathType Leaf)) { $rel }
            }
            foreach ($name in @('WarpEvent', 'Dm_SY_Ocarina')) {
                $eventFile = Join-Path $folder "Event/EventFlow/$name.bfevfl"
                if (!(Test-Path -LiteralPath $eventFile -PathType Leaf) -and
                    !(Test-Path -LiteralPath "$eventFile.zs" -PathType Leaf)) { $name }
            }
        )
        if (!$missing.Count) {
            return $folder
        }
    }
}

function Select-SetupPath {
    param([string]$Title, [string]$Start, [string]$Filter)
    try {
        Add-Type -AssemblyName System.Windows.Forms
        if ($Filter) {
            $dialog = New-Object System.Windows.Forms.OpenFileDialog
            try {
                $dialog.Title = $Title
                $dialog.Filter = $Filter
                $dialog.InitialDirectory = $Start
                if ($dialog.ShowDialog() -eq 'OK') { return $dialog.FileName }
            } finally { $dialog.Dispose() }
        } else {
            $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
            try {
                $dialog.Description = $Title
                $dialog.SelectedPath = $Start
                $dialog.ShowNewFolderButton = $false
                if ($dialog.ShowDialog() -eq 'OK') { return $dialog.SelectedPath }
            } finally { $dialog.Dispose() }
        }
    } catch {
        Write-Host 'The Windows picker could not open. You can paste a folder path instead.'
        return ([string](Read-Host 'Paste the folder path, or press Enter to go back')).Trim()
    }
}

function Get-SourceFromPath {
    param([string]$Path, [ValidateSet('romfs', 'nup', 'either')][string]$Mode = 'either')
    $item = Get-SetupItem $Path
    if (!$item) { return }
    if ($Mode -ne 'romfs' -and (Test-NupImage $item)) { return @('--nup', $item.FullName) }
    if ($item.PSIsContainer) {
        if ($Mode -ne 'nup') {
            $romfs = Find-RomfsFolder $item.FullName
            if ($romfs) { return @('--romfs', $romfs) }
        }
        if ($Mode -ne 'romfs') {
            $image = Find-GameImage @($item.FullName)
            if (!$image) { $image = Find-GameImage @($item.FullName) -AnyName }
            if ($image) { return @('--nup', $image) }
        }
    }
}

function Read-SetupMode {
    Write-SetupSection 'Manual setup'
    Write-Host 'Do you already have an extracted RomFS folder?'
    Write-Host "  [1] Use an existing RomFS folder (approx. $script:SetupBuildMinutes minutes to build)"
    Write-Host "  [2] Extract RomFS from a .nup (approx. $script:SetupExtractionMinutes extra minutes and 25 GB of temporary free space)"
    Write-Host '  [B] Back to setup modes'
    Write-Host '  [Q] Exit setup'
    while ($true) {
        $answer = Read-Host 'Choose an option'
        if ($null -eq $answer) { return }
        switch ($answer.Trim()) {
            '1' { return 'romfs' }
            '2' { return 'nup' }
            'b' { return 'back' }
            'q' { return }
            default { Write-Host 'Enter 1, 2, B, or Q.' -ForegroundColor Yellow }
        }
    }
}

function Read-InstallMode {
    Write-SetupSection 'Setup mode'
    Write-Host '  [1] Automatic   Find the game image and install the mod into a Longshot profile'
    Write-Host '  [2] Manual      Choose your files and build a mod folder to import'
    Write-Host '  [Q] Exit setup'
    while ($true) {
        $answer = Read-Host 'Choose an option'
        if ($null -eq $answer) { return }
        switch ($answer.Trim()) {
            '1' { return 'automatic' }
            '2' { return 'manual' }
            'q' { return }
            default { Write-Host 'Enter 1, 2, or Q.' -ForegroundColor Yellow }
        }
    }
}

function Write-AutomaticLayoutHelp {
    param([string]$Parent)
    Write-SetupSection 'Automatic setup layout'
    Write-SetupDetail 'Folder searched' $Parent
    Write-Host 'Place the extracted installer and your Ocarina .nup in either of the two folders below.'
    Write-Host 'Setup also checks the parent folder and one level of subfolders for the .nup.'
    Write-Host ''
    Write-Host 'Example folder structure'
    Write-Host '  D:\Games\OoT Longshot\    (installer and .nup can go here)'
    Write-Host '    Longshot\              (or here)'
    Write-Host '      data\'
    Write-Host '        versions\<id>\Longshot.exe'
    Write-Host '        profiles\<id>\profile.json'
    Write-Host 'Older LongshotLauncher-data folders also work.'
    Write-Host ''
    Write-Host 'Move the files and try Automatic again, or choose Manual for a different layout.'
}

function Select-AutomaticFolder {
    param([object[]]$Candidates, [string]$Prompt, [switch]$ConfirmSingle)
    if (!$Candidates.Count) { return }
    if ($Candidates.Count -eq 1 -and !$ConfirmSingle) { return $Candidates[0] }
    Write-SetupSection $Prompt
    for ($i = 0; $i -lt $Candidates.Count; $i++) {
        $choice = $Candidates[$i]
        Write-Host ('  [{0}] {1}  |  Modified {2:yyyy-MM-dd HH:mm}{3}' -f
            ($i + 1), $choice.Label, $choice.Changed, $choice.Note)
    }
    Write-Host '  [B] Back to setup modes'
    while ($true) {
        $answer = Read-Host 'Choose a number or B'
        if ($null -eq $answer -or $answer.Trim() -in @('b', 'q')) { return }
        $number = 0
        if ([int]::TryParse($answer, [ref]$number) -and $number -ge 1 -and $number -le $Candidates.Count) {
            return $Candidates[$number - 1]
        }
        Write-Host "Enter a number from 1 to $($Candidates.Count), or B." -ForegroundColor Yellow
    }
}

function Read-AutomaticPlan {
    param([string]$Installer)
    $parent = Split-Path -Parent $Installer
    $outer = if ($parent) { Split-Path -Parent $parent }
    $dataFolder = Find-PortableLongshotData $parent
    if (!$dataFolder -and $outer -and (Split-Path -Leaf $parent) -eq 'Longshot') {
        $dataFolder = Find-PortableLongshotData $outer
    }
    $roots = @(@($Installer, $parent) + @(Get-PortableLongshotGameFolders $dataFolder) + @($outer) |
        Where-Object { $_ } | Select-Object -Unique)
    $subfolders = @(foreach ($root in $roots) { Get-ChildFolders $root | Select-Object -ExpandProperty FullName })
    $image = Find-GameImage @($roots + $subfolders | Select-Object -Unique)
    if (!$image -or !$dataFolder) {
        Write-Host ''
        if (!$image) { Write-Host 'No readable *ocarina*.nup was found in the nearby folders or their immediate subfolders.' -ForegroundColor Yellow }
        if (!$dataFolder) { Write-Host 'No Longshot data folder with profiles and versions was found near the installer.' -ForegroundColor Yellow }
        Write-AutomaticLayoutHelp $parent
        return
    }
    $versions = @(foreach ($versionFolder in (Get-ChildFolders (Join-Path $dataFolder 'versions') |
            Sort-Object LastWriteTime -Descending)) {
        $exe = Join-Path $versionFolder.FullName 'Longshot.exe'
        if (Test-Path -LiteralPath $exe -PathType Leaf) {
            $record = Read-SetupJson (Join-Path $versionFolder.FullName 'version.json')
            $tag = Get-SetupJsonString $record 'version'
            $label = if ($tag) { "$tag  ($($versionFolder.Name))" } else { $versionFolder.Name }
            [pscustomobject]@{ Label = $label; Builder = $exe; Changed = $versionFolder.LastWriteTime; Note = '' }
        }
    })
    if (!$versions.Count) {
        Write-Host "No installed version with Longshot.exe was found under $dataFolder\versions."
        Write-Host 'Install a Longshot 4 version in the Launcher, then try again, or use Manual.'
        return
    }
    $selectedVersion = Select-AutomaticFolder -Candidates $versions -Prompt 'Select a Longshot version'
    if (!$selectedVersion) { return }

    $profiles = @(foreach ($profileDir in (Get-ChildFolders (Join-Path $dataFolder 'profiles') |
            Sort-Object LastWriteTime -Descending)) {
        $record = Read-SetupJson (Join-Path $profileDir.FullName 'profile.json')
        $mods = Join-Path $profileDir.FullName 'mods'
        if ($record -and !(Test-Path -LiteralPath $mods -PathType Leaf)) {
            $name = Get-SetupJsonString $record 'name'
            $label = if ($name) { "$name  ($($profileDir.Name))" } else { $profileDir.Name }
            $hasMods = Test-Path -LiteralPath $mods -PathType Container
            $note = if ($hasMods) { '  |  Mods folder ready' } else { '  |  Creates a mods folder' }
            [pscustomobject]@{
                Label = $label; Folder = $profileDir.FullName; Mods = $mods; HasMods = $hasMods
                Changed = $profileDir.LastWriteTime; Note = $note
            }
        }
    })
    if (!$profiles.Count) {
        Write-Host "No usable Longshot profile found under $dataFolder\profiles."
        Write-Host 'Open the Launcher and create or select a profile first, or use Manual to build without installing.'
        return
    }
    $selectedProfile = Select-AutomaticFolder -Candidates $profiles -Prompt 'Select the destination profile' `
        -ConfirmSingle:(!$profiles[0].HasMods)
    if (!$selectedProfile) { return }
    [pscustomobject]@{
        Nup = $image; Builder = $selectedVersion.Builder; Profile = $selectedProfile.Folder; Mods = $selectedProfile.Mods
    }
}

function Format-SetupTime {
    param([int]$Seconds)
    if ($Seconds -lt 60) { return "${Seconds}s" }
    return ('{0}m {1:00}s' -f [Math]::Floor($Seconds / 60), ($Seconds % 60))
}

function Invoke-SetupBuild {
    param([string]$Python, [string[]]$Arguments, [string]$Log, [string]$OutputFolder)
    $activities = @{
        extract = 'Extracting game files'
        build = 'Creating the HyruleSurvivors mod'
        install = 'Installing the mod into Longshot'
    }
    $progressIds = @{ extract = 71; build = 72; install = 73 }
    $prefix = 'HS_SETUP '
    $failure = $null
    try {
        # Windows PowerShell can turn redirected native stderr into ErrorRecords.
        # The exit code (and the structured error text) determines success below.
        $ErrorActionPreference = 'Continue'
        & $Python @Arguments --setup-log $Log 2>&1 | ForEach-Object {
            $line = [string]$_
            if ($line.StartsWith($prefix, [StringComparison]::Ordinal)) {
                $event = $line.Substring($prefix.Length) | ConvertFrom-Json
                switch ($event.type) {
                    'progress' {
                        $percent = if ($null -eq $event.percent) { -1 } else { [int]$event.percent }
                        $status = '{0}  |  Elapsed {1}' -f $event.text, (Format-SetupTime $event.seconds)
                        Write-Progress -Id $progressIds[$event.phase] -Activity $activities[$event.phase] `
                            -Status $status -PercentComplete $percent
                    }
                    'complete' {
                        Write-Progress -Id $progressIds[$event.phase] -Activity $activities[$event.phase] -Completed
                        Write-Host ('{0} in {1}.' -f $event.text, (Format-SetupTime $event.seconds))
                    }
                    'warning' { Write-Warning $event.text }
                    'error' { $failure = $event.text }
                }
            } elseif ($line.Trim()) {
                # Only used if Python could not start the progress protocol.
                $failure = $line.Trim()
            }
        }
        $code = $LASTEXITCODE
    } finally {
        foreach ($phase in $activities.Keys) {
            Write-Progress -Id $progressIds[$phase] -Activity $activities[$phase] -Completed
        }
    }
    if ($code -ne 0) {
        if (Test-Path -LiteralPath $Log -PathType Leaf) {
            $name = 'HyruleSurvivors-setup-error-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + "-$PID.log"
            $savedLog = Join-Path $OutputFolder $name
            try {
                Copy-Item -LiteralPath $Log -Destination $savedLog -ErrorAction Stop
                Write-Host "Troubleshooting log: $savedLog"
            } catch {
                Write-Warning "Could not save the troubleshooting log in $OutputFolder."
            }
        }
        if (!$failure) { $failure = "The build stopped (exit code $code). Check the troubleshooting log if one was saved." }
        throw $failure
    }
}

function Get-SetupFreeSpace {
    param([string]$Output)
    try {
        $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Output))
        return $drive.AvailableFreeSpace
    } catch {
        # Some network drives do not report available space this way.
    }
}

function Test-SetupExtractionSpace {
    param([string]$Output)
    $available = Get-SetupFreeSpace $Output
    if ($null -eq $available -or $available -ge 25000000000) { return $true }
    $availableGB = '{0:N1}' -f ($available / 1000000000)
    Write-Host "There is $availableGB GB free at $Output. Extraction needs 25 GB free." -ForegroundColor Yellow
    Write-Host 'Free up space, move the installer to a larger drive, or use Manual with an existing romfs.'
    return $false
}

function Read-GameSource {
    param([string[]]$Nearby, [string[]]$SavedGamePaths, [ValidateSet('romfs', 'nup')][string]$Mode)
    Write-SetupSection 'Game source'
    if ($Mode -eq 'nup') {
        Write-Host 'Checking nearby folders and Longshot settings for an Ocarina .nup...'
    } else {
        Write-Host 'Checking nearby folders and Longshot settings for an extracted RomFS...'
    }
    $source = @()
    # Search nearby first so an image placed beside the installer wins.
    if ($Mode -eq 'nup') {
        $image = Find-GameImage $Nearby
        if ($image) { $source = @('--nup', $image) }
    }
    if (!$source.Count) {
        foreach ($path in $SavedGamePaths) {
            $source = @(Get-SourceFromPath -Path $path -Mode $Mode)
            if ($source.Count) { break }
        }
    }
    if (!$source.Count -and $Mode -eq 'nup') {
        $children = @(foreach ($folder in $Nearby) { Get-ChildFolders $folder | Select-Object -First 48 -ExpandProperty FullName })
        $image = Find-GameImage $children
        if ($image) { $source = @('--nup', $image) }
    }
    if (!$source.Count -and $Mode -eq 'romfs') {
        foreach ($folder in $Nearby) {
            $romfs = Find-RomfsFolder $folder
            if ($romfs) { $source = @('--romfs', $romfs); break }
        }
    }

    while ($true) {
        Write-Host ''
        if ($source.Count) {
            Write-SetupDetail 'Detected source' $source[1]
            Write-Host '  [Enter] Use the detected source'
        } else {
            Write-Host 'No matching source was found. Browse to it or paste the folder path.'
        }
        if ($Mode -eq 'romfs') {
            Write-Host '  [1] Browse for the RomFS folder or its parent'
        } else {
            Write-Host '  [1] Browse for the folder containing the .nup'
            Write-Host '  [2] Browse for a .nup file'
        }
        Write-Host '  [P] Paste a folder path'
        Write-Host '  [B] Back to source type'
        Write-Host '  [Q] Exit setup'
        $choice = Read-Host 'Choose an option'
        if ($null -eq $choice) { return }
        $choice = $choice.Trim()
        $path = $null
        switch ($choice) {
            '' { if ($source.Count) { return $source } }
            '1' { $path = Select-SetupPath 'Choose the folder containing your game' $Nearby[0] }
            '2' {
                if ($Mode -eq 'nup') {
                    $path = Select-SetupPath 'Choose your Ocarina of Time .nup image' $Nearby[0] 'Game image (*.nup)|*.nup'
                }
            }
            { $_ -in @('p', '3') } { $path = ([string](Read-Host 'Paste the folder path')).Trim() }
            'b' { return 'back' }
            'q' { return }
        }
        if ($path) {
            $picked = @(Get-SourceFromPath -Path $path -Mode $Mode)
            if ($picked.Count) { return $picked }
            if ($Mode -eq 'romfs') {
                Write-Host 'A complete RomFS was not found there. Choose the RomFS folder or its parent.' -ForegroundColor Yellow
            } else {
                Write-Host 'A readable .nup was not found there. Choose its folder or select the file directly.' -ForegroundColor Yellow
            }
        }
    }
}

function Find-LongshotBuilder {
    param([string]$ExplicitPath, [string[]]$VersionRoots, [string]$Start)
    $candidateFolder = $null
    if ($ExplicitPath) {
        $item = Get-SetupItem $ExplicitPath
        if ($item -and !$item.PSIsContainer -and $item.Extension -eq '.exe') { return $item.FullName }
        # The override can be the executable or a folder to search below.
        if ($item -and $item.PSIsContainer) { $candidateFolder = $item.FullName }
    } else {
        foreach ($root in $VersionRoots) {
            $found = Get-ChildFolders $root | ForEach-Object {
                Get-SetupItem (Join-Path $_.FullName 'Longshot.exe')
            } | Where-Object { !$_.PSIsContainer } | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
            if ($found) { return $found.FullName }
        }
        $command = Get-Command longshot-builder.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($command) { return $command.Path }
    }
    while ($true) {
        if ($candidateFolder) {
            foreach ($folder in @($candidateFolder, (Join-Path $candidateFolder 'LongshotLauncher-data'),
                (Join-Path $candidateFolder 'Longshot/data'), (Join-Path $candidateFolder 'data'))) {
                $candidates = @($folder) + @(Get-ChildFolders (Join-Path $folder 'versions') | Select-Object -ExpandProperty FullName)
                $candidates += @(Get-ChildFolders $folder | Select-Object -First 48 -ExpandProperty FullName)
                foreach ($candidate in $candidates) {
                    $exe = Get-SetupItem (Join-Path $candidate 'Longshot.exe')
                    if ($exe -and !$exe.PSIsContainer) { return $exe.FullName }
                }
            }
            Write-Host "Longshot.exe was not found in $candidateFolder." -ForegroundColor Yellow
        }
        Write-SetupSection 'Longshot builder'
        Write-Host 'Select the folder opened by Longshot Launcher > Versions > Open folder.'
        Write-SetupDetail 'Portable location' 'LongshotLauncher-data\versions\<version-id>\Longshot.exe'
        Write-Host '  [Enter] Browse for the version folder'
        Write-Host '  [P]     Paste the version folder path'
        Write-Host '  [B]     Back to source type'
        Write-Host '  [Q]     Exit setup'
        $pickMethod = Read-Host 'Choose an option'
        if ($null -eq $pickMethod) { return }
        $picked = $null
        switch ($pickMethod.Trim()) {
            '' { $picked = Select-SetupPath 'Select the Longshot version folder' $Start }
            'p' { $picked = ([string](Read-Host 'Paste the version folder path')).Trim() }
            'b' { return 'back' }
            'q' { return }
        }
        $item = Get-SetupItem $picked
        $candidateFolder = $null
        if ($item -and $item.PSIsContainer) {
            $candidateFolder = $Start = $item.FullName
        }
    }
}

function Read-ManualPlan {
    param([string]$Output, [string]$Installer, [string]$ExplicitBuilder)
    while ($true) {
        $mode = Read-SetupMode
        if (!$mode -or $mode -eq 'back') { return $mode }
        if ($mode -eq 'nup' -and !(Test-SetupExtractionSpace $Output)) { continue }
        $nearby = @(Get-SetupFolders -Output $Output -Installer $Installer)
        $locations = Get-LongshotLocations $nearby
        $source = @(Read-GameSource -Nearby $nearby -SavedGamePaths $locations.GamePaths -Mode $mode)
        if (!$source.Count) { return }
        if ($source[0] -eq 'back') { continue }
        $builder = $null
        if ($source[0] -eq '--nup') {
            $builder = Find-LongshotBuilder -ExplicitPath $ExplicitBuilder -VersionRoots $locations.VersionRoots -Start $Output
            if ($builder -eq 'back') { continue }
            if (!$builder) { return }
        }
        return [pscustomobject]@{ Source = $source; Builder = $builder }
    }
}
