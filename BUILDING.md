# Build an installer

Run the matching command from this directory. The scripts fetch their build
dependencies and write to `dist/` by default. Each accepts `--out`.

| Target | Requirements | Command | Output |
| --- | --- | --- | --- |
| Windows x64 | x64 Windows, Python 3.11 or newer, .NET Framework C# compiler | `py -3.11 installers/build_windows.py` | `HylianSurvivors-Setup.exe` |
| Python installer | Python 3.11 or newer on the build machine | `python3 installers/build_python.py` | `HylianSurvivors-install.zip` |
| Linux x86-64 | x86-64 Linux, Python 3.12 or newer | `python3 installers/build_linux.py` | `HylianSurvivors-Setup-linux-x86_64.AppImage` |
| macOS | Apple Silicon or Intel Mac, Python 3.13, Xcode command-line tools | `python3.13 installers/build_macos.py` | `HylianSurvivors-Setup.app` |

The Python ZIP uses the user's installed Python and includes manual instructions
and a Windows PowerShell bootstrapper. The other installers bundle their Python
runtime. The macOS builder ad-hoc signs its .app without notarizing it.

Building the installer does not require game files. Installing the mod requires
the player's complete, unmodified `romfs` with Product.111 actor tables and the
original `WarpEvent` and `Dm_SY_Ocarina` event flows. No stock ROMFS or generated
mod overlay is included in this repository. All four installers write the same
`mods/HylianSurvivors` folder.

`installers/` contains the platform entry points and shared installer templates.
`mod-source/` contains the generators and configuration they package. The
bundled format tools retain their original notices beside their source.
