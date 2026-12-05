using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class Setup : Form
{
    private readonly TextBox romfs = new TextBox { Dock = DockStyle.Fill, AccessibleName = "ROMFS folder" };
    private readonly TextBox mods = new TextBox { Dock = DockStyle.Fill, AccessibleName = "Mods folder" };
    private readonly TextBox log = new TextBox
    {
        Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical,
        AccessibleName = "Installation progress", TabStop = false
    };
    private readonly Button browseRomfs = new Button { Text = "Browse…", AutoSize = true, AccessibleName = "Browse for ROMFS" };
    private readonly Button browseMods = new Button { Text = "Browse…", AutoSize = true, AccessibleName = "Browse for mods" };
    private readonly Button install = new Button { Text = "&Install", AutoSize = true };
    private readonly Button done = new Button { Text = "&Done", AutoSize = true, Enabled = false };
    private bool installing;

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Setup());
    }

    private Setup()
    {
        Text = "Hylian Survivors Setup";
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(660, 370);
        MinimumSize = new Size(525, 265);
        AutoScaleMode = AutoScaleMode.Font;
        Font = SystemFonts.MessageBoxFont;

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, Padding = new Padding(14), ColumnCount = 2, RowCount = 6
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        for (int row = 0; row < 4; row++)
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        AddFolderRow(layout, 0, @"romfs folder (e.g. \LongshotLauncher-data\builds\rc\romfs)", romfs, browseRomfs);
        AddFolderRow(layout, 2, @"mods folder (e.g. \LongshotLauncher-data\builds\rc\mods)" + Environment.NewLine
            + "You can create it there if it does not exist.", mods, browseMods);
        layout.Controls.Add(log, 0, 4);
        layout.SetColumnSpan(log, 2);
        var buttons = new FlowLayoutPanel
        {
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            Anchor = AnchorStyles.Right, WrapContents = false
        };
        buttons.Controls.Add(install);
        buttons.Controls.Add(done);
        layout.Controls.Add(buttons, 0, 5);
        layout.SetColumnSpan(buttons, 2);
        Controls.Add(layout);
        AcceptButton = install;
        browseRomfs.Click += (sender, args) => BrowseFolder(romfs, "Select the complete Longshot romfs folder", false);
        browseMods.Click += (sender, args) => BrowseFolder(mods, "Select the Longshot mods folder", true);
        install.Click += InstallClicked;
        done.Click += (sender, args) => Close();
        AppendLog("Close Longshot and choose both folders. Setup installs HylianSurvivors and backs up the old split folders.");
    }

    private static void AddFolderRow(TableLayoutPanel layout, int row, string title, TextBox path, Button browse)
    {
        var label = new Label { Text = title, AutoSize = true };
        layout.Controls.Add(label, 0, row);
        layout.SetColumnSpan(label, 2);
        layout.Controls.Add(path, 0, row + 1);
        layout.Controls.Add(browse, 1, row + 1);
    }

    private void BrowseFolder(TextBox path, string description, bool allowCreate)
    {
        using (var picker = new FolderBrowserDialog())
        {
            picker.Description = description;
            picker.ShowNewFolderButton = allowCreate;
            if (Directory.Exists(path.Text))
                picker.SelectedPath = path.Text;
            if (picker.ShowDialog(this) == DialogResult.OK)
                path.Text = picker.SelectedPath;
        }
    }

    private bool ReadFolder(TextBox field, string name, out string folder)
    {
        folder = field.Text.Trim().Trim('"');
        Uri link;
        if (folder.StartsWith("file:", StringComparison.OrdinalIgnoreCase)
            && Uri.TryCreate(folder, UriKind.Absolute, out link) && link.IsFile)
            folder = link.LocalPath;
        if (Directory.Exists(folder))
            return true;
        log.Clear();
        AppendLog("Choose an existing " + name + " folder.");
        field.Focus();
        return false;
    }

    private async void InstallClicked(object sender, EventArgs args)
    {
        string romfsPath, modsPath;
        if (!ReadFolder(romfs, "ROMFS", out romfsPath) || !ReadFolder(mods, "mods", out modsPath))
            return;
        installing = true;
        install.Enabled = browseRomfs.Enabled = browseMods.Enabled = romfs.Enabled = mods.Enabled = false;
        log.Clear();
        AppendLog("Preparing the installer…");
        var progress = new Progress<string>(AppendLog);
        bool succeeded = false;
        try
        {
            int exitCode = await Task.Run(() => RunInstaller(Path.GetFullPath(romfsPath), Path.GetFullPath(modsPath), progress));
            succeeded = exitCode == 0;
            AppendLog(succeeded
                ? "Installed HylianSurvivors. You can start your game/launcher (e.g. Longshot)."
                : "Installation stopped. Review the error above and try again.");
        }
        catch (Exception error)
        {
            AppendLog(error.Message);
        }
        finally
        {
            installing = false;
            install.Enabled = browseRomfs.Enabled = browseMods.Enabled = romfs.Enabled = mods.Enabled = !succeeded;
            if (succeeded)
            {
                done.Enabled = true;
                AcceptButton = done;
                done.Focus();
            }
        }
    }

    private void AppendLog(string line)
    {
        log.AppendText(line + Environment.NewLine);
    }

    protected override void OnFormClosing(FormClosingEventArgs args)
    {
        if (installing)
            args.Cancel = true;
        base.OnFormClosing(args);
    }

    private static int RunInstaller(string romfsPath, string modsPath, IProgress<string> progress)
    {
        string work = Path.Combine(Path.GetTempPath(), "HylianSurvivors-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(work);
        try
        {
            string archive = Path.Combine(work, "HylianSurvivors.zip");
            using (Stream bundle = Assembly.GetExecutingAssembly().GetManifestResourceStream("HylianSurvivors.zip"))
            {
                if (bundle == null)
                    throw new InvalidDataException("The installer bundle is missing.");
                using (FileStream file = File.Create(archive))
                    bundle.CopyTo(file);
            }
            ZipFile.ExtractToDirectory(archive, work);
            File.Delete(archive);

            var start = new ProcessStartInfo
            {
                FileName = Path.Combine(work, "python", "python.exe"),
                Arguments = "-u -X utf8 -B " + QuotePath(Path.Combine(work, "install.py"))
                            + " --romfs " + QuotePath(romfsPath) + " --mods " + QuotePath(modsPath),
                WorkingDirectory = work,
                UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8
            };
            using (var process = new Process { StartInfo = start })
            {
                DataReceivedEventHandler readLine = (sender, args) =>
                {
                    if (args.Data != null)
                        progress.Report(args.Data);
                };
                process.OutputDataReceived += readLine;
                process.ErrorDataReceived += readLine;
                process.Start();
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                process.WaitForExit();
                return process.ExitCode;
            }
        }
        finally
        {
            try
            {
                Directory.Delete(work, true);
            }
            catch (IOException)
            {
                progress.Report("Temporary setup files remain at " + work);
            }
            catch (UnauthorizedAccessException)
            {
                progress.Report("Temporary setup files remain at " + work);
            }
        }
    }

    private static string QuotePath(string path)
    {
        // Quote an absolute Windows path for CreateProcess, including trailing backslashes.
        string stem = path.TrimEnd('\\');
        return "\"" + stem + new string('\\', 2 * (path.Length - stem.Length)) + "\"";
    }
}
