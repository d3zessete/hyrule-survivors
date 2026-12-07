# Build an installer

Run the matching command from the repository root. The builders download their
dependencies and write to `dist/` unless you pass `--out`.

| Target | Requirements | Command | Output |
| --- | --- | --- | --- |
| Windows x64 executable | x64 Windows, Python 3.11 or newer, .NET Framework C# compiler | `py -3.11 installers/build_windows.py` | `HylianSurvivors-Setup.exe` |
| Script installer ZIP | Python 3.11 or newer on the build machine | `python3 installers/build_python.py` | `HyruleSurvivors-install.zip` |
| Linux x86-64 | x86-64 Linux, Python 3.12 or newer | `python3 installers/build_linux.py` | `HylianSurvivors-Setup-linux-x86_64.AppImage` |
| macOS | Apple Silicon or Intel Mac, Python 3.13, Xcode command-line tools | `python3.13 installers/build_macos.py` | `HylianSurvivors-Setup.app` |

## Windows setup choices

Extract the script ZIP and double-click **Install for Longshot.cmd**, or run
the x64 EXE. Automatic Longshot 4 setup looks for a local Ocarina `.nup` and
the portable `LongshotLauncher-data` folder, then installs into a selected
profile. Manual Longshot 4 setup accepts a `.nup` or existing `romfs` and
creates a `HyruleSurvivors` folder to add in the launcher. See the included
README for placement instructions. Allow about 5 minutes to build the mod.
If RomFS extraction from a `.nup` is needed, allow about 5 extra minutes and
25 GB of temporary free space on the output drive.

Older tools and versions can use the EXE's **Older versions and tools**
option or the ZIP's `install-scripts/install-win.ps1`. Both build from a
local `romfs` and install as `HylianSurvivors` in the legacy `mods` folder.

## Python and native installers

The script ZIP uses the user's installed Python. To use its command-line
installer directly, open `install-scripts/` with a Python 3.12 or 3.13 virtual
environment and run:

```sh
python -m pip install -r requirements.txt
python install.py --romfs "/path/to/romfs" --mods "/path/to/mods"
```

Add `--create-mods` if the destination `mods` folder does not exist. The EXE,
AppImage and macOS app bundle Python. The macOS builder ad-hoc signs its
app without notarizing it.

Building an installer needs no game data. Each installer generates the mod
locally from the user's own compatible game files. No ROM image, stock RomFS
or generated mod overlay is included in this repository. The Python
generators and configuration are in `mod-source/`. Bundled format tools
retain their original notices.
