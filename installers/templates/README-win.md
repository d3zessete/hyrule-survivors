# Hyrule Survivors setup

*The Village and the Temple*

Extract the entire installer before running it. Close the game first.

## Longshot 4

Double-click **Install for Longshot.cmd**.

- **Automatic** finds your Ocarina `.nup` and installs the mod into a Longshot
  profile. Put this installer folder beside `LongshotLauncher-data` and keep
  the `.nup` in the same parent folder or an immediate subfolder.
- **Manual** lets you select an existing `romfs` or a `.nup`. When setup
  finishes, select the generated `HyruleSurvivors` folder in
  **Longshot Launcher → Mods → Add mods → Add a folder**.

Allow about **5 minutes** to build the mod. If RomFS extraction from a `.nup`
is needed, allow about **5 extra minutes** and **25 GB of temporary free space**
on the output drive.

## Older versions and tools

Use this option if your setup uses sibling `romfs` and `mods` folders.
Place the entire `HyruleSurvivors-install` folder inside `mods`. Open
PowerShell in the installer folder and run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\install-scripts\install-win.ps1"
```

The generated `HylianSurvivors` folder goes directly into `mods`.
You can remove the installer folder after the build finishes.

[About Hyrule Survivors on GameBanana](https://gamebanana.com/mods/743269)
