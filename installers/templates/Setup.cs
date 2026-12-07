using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using System.Threading.Tasks;

internal sealed class Setup : Form
{
    private static readonly Color Ink = Color.FromArgb(26, 42, 37);
    private static readonly Color Muted = Color.FromArgb(59, 75, 69);
    private static readonly Color Accent = Color.FromArgb(31, 92, 70);
    private static readonly Color Paper = Color.FromArgb(245, 248, 246);
    private static readonly Color Warning = Color.FromArgb(136, 66, 24);

    private readonly string executableFolder = AppDomain.CurrentDomain.BaseDirectory;
    private readonly TabControl modes = new TabControl { Dock = DockStyle.Fill, Padding = new Point(18, 8), AccessibleName = "Setup mode" };
    private readonly TextBox automaticRoot = PathBox("Longshot library folder");
    private readonly Timer automaticScanTimer = new Timer { Interval = 300 };
    private readonly TextBox automaticImage = PathBox("Detected game image", true);
    private readonly ComboBox versions = ChoiceBox("Longshot version");
    private readonly ComboBox profiles = ChoiceBox("Longshot profile");
    private readonly Label automaticStatus = Caption("");
    private readonly ComboBox sourceKind = ChoiceBox("Game source type");
    private readonly TextBox manualSource = PathBox("Game source");
    private readonly TextBox manualBuilder = PathBox("Longshot builder or version folder");
    private readonly TextBox manualOutput = PathBox("Mod output folder");
    private readonly TextBox legacyRomfs = PathBox("Legacy RomFS folder");
    private readonly TextBox legacyMods = PathBox("Legacy mods folder");
    private readonly Button imagePicker = Secondary("Choose .nup…");
    private readonly Button builderPicker = Secondary("Browse…");
    private readonly Button builderDetect = Secondary("Detect");
    private readonly Button start = Primary("Build && install");
    private readonly Button openResult = Secondary("Open mod folder");
    private readonly Button openLog = Secondary("Open error log");
    private readonly Button close = Secondary("Close");
    private readonly Label activity = Caption("Ready to set up");
    private readonly ProgressBar bar = new ProgressBar { Dock = DockStyle.Fill, Height = 14, AccessibleName = "Setup progress" };
    private readonly TextBox details = new TextBox
    {
        Dock = DockStyle.Fill, Height = 68, Multiline = true, ScrollBars = ScrollBars.Vertical,
        ReadOnly = true, TabStop = false, AccessibleName = "Setup status and paths"
    };

    private AutomaticLayout automatic;
    private bool busy, completed;
    private int previousSource;
    private readonly string[] manualSources = new string[2];
    private string resultFolder, resultLog;

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Setup());
    }

    private Setup()
    {
        Text = "Hyrule Survivors Setup";
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.Font;
        Font = SystemFonts.MessageBoxFont;
        ClientSize = new Size(840, 720);
        MinimumSize = new Size(700, 635);
        BackColor = Paper;
        ForeColor = Ink;

        var root = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 4,
            Padding = new Padding(18, 10, 18, 12)
        };
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        root.RowStyles.Add(new RowStyle(SizeType.AutoSize));

        var header = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.TopDown, WrapContents = false, Dock = DockStyle.Fill };
        var title = Caption("Hyrule Survivors");
        title.Font = new Font(Font.FontFamily, 21, FontStyle.Bold);
        title.ForeColor = Ink;
        header.Controls.Add(title);
        header.Controls.Add(Caption("THE VILLAGE AND THE TEMPLE  /  WINDOWS SETUP"));
        header.Controls.Add(Caption("Approx. 5 minutes to build the mod." + Environment.NewLine
            + "If RomFS extraction is needed, allow approx. 5 extra minutes and 25 GB of temporary free space."));
        header.Margin = new Padding(2, 0, 0, 12);
        root.Controls.Add(header, 0, 0);

        modes.TabPages.Add(AutomaticPage());
        modes.TabPages.Add(ManualPage());
        modes.TabPages.Add(LegacyPage());
        root.Controls.Add(modes, 0, 1);

        var progressPanel = new TableLayoutPanel { AutoSize = true, Dock = DockStyle.Fill, ColumnCount = 1, Padding = new Padding(3, 5, 3, 3) };
        activity.Font = new Font(Font, FontStyle.Bold);
        activity.ForeColor = Ink;
        progressPanel.Controls.Add(activity);
        progressPanel.Controls.Add(bar);
        progressPanel.Controls.Add(details);
        root.Controls.Add(progressPanel, 0, 2);

        var footer = new FlowLayoutPanel
        {
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft, WrapContents = false
        };
        footer.Controls.Add(start);
        footer.Controls.Add(close);
        footer.Controls.Add(openResult);
        footer.Controls.Add(openLog);
        root.Controls.Add(footer, 0, 3);
        Controls.Add(root);

        start.Click += Build;
        close.Click += (sender, e) => Close();
        openResult.Click += (sender, e) => Open(resultFolder);
        openLog.Click += (sender, e) => Open(resultLog);
        modes.SelectedIndexChanged += (sender, e) =>
        {
            if (completed) return;
            ResetStatus("Ready to set up", modes.SelectedIndex == 0
                ? "Check the detected game image, version, and profile before starting."
                : "Close the game and Longshot Launcher before building.");
            if (modes.SelectedIndex == 1 && String.IsNullOrWhiteSpace(manualSource.Text)) DetectManualSource(false);
            UpdateActions();
        };
        automaticScanTimer.Tick += (sender, e) => ScanAutomatic();
        FormClosed += (sender, e) => automaticScanTimer.Dispose();

        string library = SetupPaths.DefaultLibrary(executableFolder);
        automaticRoot.Text = library;
        manualOutput.Text = SetupPaths.ManualModFolder(library);
        ResetStatus("Ready to set up", "Close the game and Longshot Launcher. Choose a setup mode to begin.");
        Shown += (sender, e) => ScanAutomatic();
    }

    private TabPage AutomaticPage()
    {
        var page = new TabPage("Automatic (Longshot 4)") { BackColor = Color.White };
        var fields = PageFields(page);
        AddSection(fields, "Find and install",
            "Use the portable Longshot 4 layout. Setup finds your game image and installs the mod into the selected profile.");
        var example = Caption("Example  D:\\Games\\OoT Longshot\\" + Environment.NewLine
            + "  Longshot\\data\\   (profiles and versions)" + Environment.NewLine
            + "  Put Setup.exe and the Ocarina .nup here or in Longshot\\." + Environment.NewLine
            + "  Older LongshotLauncher-data folders also work.");
        example.Font = new Font(FontFamily.GenericMonospace, 9);
        example.BackColor = Paper;
        example.Padding = new Padding(8, 6, 8, 6);
        AddFullRow(fields, example);

        var browse = Secondary("Browse…");
        var scan = Secondary("Scan");
        AddField(fields, "Portable Longshot folder or its parent", automaticRoot, browse, scan);
        AddField(fields, "Detected Ocarina game image", automaticImage);
        AddField(fields, "Longshot version", versions);
        AddField(fields, "Destination profile", profiles);
        AddFullRow(fields, automaticStatus);

        browse.Click += (sender, e) =>
        {
            if (BrowseFolder(automaticRoot, "Choose the portable Longshot folder or its parent", false))
                ScanAutomatic();
        };
        scan.Click += (sender, e) => ScanAutomatic();
        automaticRoot.TextChanged += (sender, e) =>
        {
            automaticScanTimer.Stop();
            automatic = null;
            automaticImage.Clear();
            versions.Items.Clear();
            profiles.Items.Clear();
            automaticStatus.Text = "Checking the selected folder…";
            UpdateActions();
            if (!busy && !completed) automaticScanTimer.Start();
        };
        versions.SelectedIndexChanged += (sender, e) => UpdateAutomaticSelection();
        profiles.SelectedIndexChanged += (sender, e) => UpdateAutomaticSelection();
        return page;
    }

    private TabPage ManualPage()
    {
        var page = new TabPage("Manual") { BackColor = Color.White };
        var fields = PageFields(page);
        AddSection(fields, "Build a mod folder",
            "Choose an extracted RomFS or a .nup. Import the finished folder through Longshot Launcher > Mods.");
        sourceKind.Items.AddRange(new[] { "Extracted RomFS folder", "Game image (.nup)" });
        sourceKind.SelectedIndex = 0;
        var sourceDetect = Secondary("Find nearby");
        AddField(fields, "Game source type", sourceKind, sourceDetect);
        sourceDetect.Click += (sender, e) => DetectManualSource(true);
        var sourceBrowse = Secondary("Browse folder…");
        AddField(fields, "Game source path", manualSource, sourceBrowse, imagePicker);
        AddField(fields, "Longshot builder (for .nup only)", manualBuilder, builderPicker, builderDetect);
        AddFullRow(fields, Caption(@"Portable builder  Longshot\data\versions\<id>\Longshot.exe (or under LongshotLauncher-data)"));
        var outputBrowse = Secondary("Browse…");
        AddField(fields, "Mod folder that will be created", manualOutput, outputBrowse);

        sourceKind.SelectedIndexChanged += (sender, e) =>
        {
            manualSources[previousSource] = manualSource.Text;
            previousSource = sourceKind.SelectedIndex;
            manualSource.Text = manualSources[previousSource] ?? "";
            ShowSourceTools();
            if (previousSource == 1 && String.IsNullOrWhiteSpace(manualBuilder.Text))
                manualBuilder.Text = SetupPaths.DetectBuilder(executableFolder) ?? "";
            if (String.IsNullOrWhiteSpace(manualSource.Text)) DetectManualSource(false);
        };
        sourceBrowse.Click += (sender, e) =>
        {
            bool nup = sourceKind.SelectedIndex == 1;
            if (BrowseFolder(manualSource, nup ? "Choose the folder containing your .nup" : "Choose the RomFS or its parent folder", false))
            {
                string chosen = SourceFrom(manualSource.Text, nup);
                if (chosen != null) manualSource.Text = chosen;
            }
        };
        imagePicker.Click += (sender, e) =>
        {
            using (var picker = new OpenFileDialog { Filter = "Game image (*.nup)|*.nup", Title = "Choose your Ocarina of Time .nup" })
            {
                string current = SetupPaths.Clean(manualSource.Text);
                if (File.Exists(current)) picker.InitialDirectory = Path.GetDirectoryName(current);
                if (picker.ShowDialog(this) == DialogResult.OK) manualSource.Text = picker.FileName;
            }
        };
        builderPicker.Click += (sender, e) =>
        {
            if (BrowseFolder(manualBuilder, "Choose the installed version folder containing Longshot.exe", false))
                manualBuilder.Text = SetupPaths.FindBuilder(SetupPaths.Clean(manualBuilder.Text)) ?? manualBuilder.Text;
        };
        builderDetect.Click += (sender, e) =>
        {
            string detected = SetupPaths.DetectBuilder(executableFolder);
            if (detected != null) manualBuilder.Text = detected;
            else ResetStatus("Builder not found", "Open the version folder in Longshot Launcher > Versions, then choose that folder here.");
        };
        outputBrowse.Click += (sender, e) =>
        {
            if (BrowseFolder(manualOutput, "Choose the parent folder for HyruleSurvivors-mod", true, true))
                manualOutput.Text = SetupPaths.ManualModFolder(manualOutput.Text);
        };
        manualOutput.Leave += (sender, e) => manualOutput.Text = SetupPaths.ManualModFolder(manualOutput.Text) ?? manualOutput.Text;
        ShowSourceTools();
        return page;
    }

    private TabPage LegacyPage()
    {
        var page = new TabPage("Other programs (not Longshot)") { BackColor = Color.White };
        var fields = PageFields(page);
        AddSection(fields, "Install into a mods folder",
            "Use this for older Longshot versions or other tools that load RomFS overlays directly.");
        AddFullRow(fields, Caption("Choose the complete, unmodified RomFS and the mods folder your tool uses."));
        var romfsBrowse = Secondary("Browse…");
        var modsBrowse = Secondary("Browse…");
        AddField(fields, "RomFS folder or its parent", legacyRomfs, romfsBrowse);
        AddField(fields, "Destination mods folder", legacyMods, modsBrowse);
        AddFullRow(fields, Caption("Setup can create the mods folder if its parent exists. Unrelated mods stay in place."));
        romfsBrowse.Click += (sender, e) => BrowseFolder(legacyRomfs, "Choose the RomFS or its parent folder", false);
        modsBrowse.Click += (sender, e) => BrowseFolder(legacyMods, "Choose the mods folder", true);
        return page;
    }

    private static TableLayoutPanel PageFields(TabPage page)
    {
        page.AutoScroll = true;
        var panel = new TableLayoutPanel
        {
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Dock = DockStyle.Top,
            ColumnCount = 3, Padding = new Padding(16, 10, 16, 12), GrowStyle = TableLayoutPanelGrowStyle.AddRows
        };
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        page.Controls.Add(panel);
        return panel;
    }

    private static void AddSection(TableLayoutPanel panel, string title, string help)
    {
        var heading = Caption(title);
        heading.Font = new Font(SystemFonts.MessageBoxFont.FontFamily, 13, FontStyle.Bold);
        heading.ForeColor = Ink;
        AddFullRow(panel, heading);
        AddFullRow(panel, Caption(help));
    }

    private static int NewRow(TableLayoutPanel panel)
    {
        int row = panel.RowCount++;
        panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        return row;
    }

    private static void AddFullRow(TableLayoutPanel panel, Control control)
    {
        if (control is Label)
        {
            EventHandler reflow = (sender, e) => control.MaximumSize = new Size(Math.Max(300, panel.ClientSize.Width - 48), 0);
            panel.SizeChanged += reflow;
            reflow(panel, EventArgs.Empty);
        }
        panel.Controls.Add(control, 0, NewRow(panel));
        panel.SetColumnSpan(control, 3);
    }

    private static void AddField(TableLayoutPanel panel, string name, Control field, params Button[] tools)
    {
        var label = Caption(name);
        label.ForeColor = Ink;
        AddFullRow(panel, label);
        int row = NewRow(panel);
        panel.Controls.Add(field, 0, row);
        if (tools.Length == 0) panel.SetColumnSpan(field, 3);
        else if (tools.Length == 1) panel.SetColumnSpan(field, 2);
        for (int i = 0; i < tools.Length; i++)
            panel.Controls.Add(tools[i], 3 - tools.Length + i, row);
    }

    private static Label Caption(string text)
    {
        return new Label { Text = text, AutoSize = true, ForeColor = Muted, Margin = new Padding(3, 5, 3, 3) };
    }

    private static TextBox PathBox(string name, bool readOnly = false)
    {
        return new TextBox { Dock = DockStyle.Fill, AccessibleName = name, ReadOnly = readOnly, Margin = new Padding(3, 5, 6, 5) };
    }

    private static ComboBox ChoiceBox(string name)
    {
        return new ComboBox { Dock = DockStyle.Fill, DropDownStyle = ComboBoxStyle.DropDownList, AccessibleName = name,
                              Margin = new Padding(3, 5, 6, 5), DropDownWidth = 500 };
    }

    private static Button Secondary(string label)
    {
        return new Button { Text = label, AutoSize = true, MinimumSize = new Size(86, 28), Margin = new Padding(4, 3, 2, 3) };
    }

    private sealed class PrimaryActionButton : Button
    {
        private static readonly Color DisabledAccent = Color.FromArgb(78, 105, 93);

        protected override void OnPaint(PaintEventArgs e)
        {
            if (Enabled)
            {
                base.OnPaint(e);
                return;
            }

            // WinForms substitutes a system text color for disabled buttons. Keep this label readable
            // over a muted green background without making the action clickable.
            e.Graphics.Clear(DisabledAccent);
            TextRenderer.DrawText(e.Graphics, Text, Font, ClientRectangle, Color.White,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.HidePrefix);
        }
    }

    private static Button Primary(string label)
    {
        var button = new PrimaryActionButton { Text = label, AutoSize = true, Margin = new Padding(4, 3, 2, 3) };
        StylePrimary(button);
        return button;
    }

    private static void StylePrimary(Button button)
    {
        button.MinimumSize = new Size(136, 34);
        button.FlatStyle = FlatStyle.Flat;
        button.FlatAppearance.BorderColor = Accent;
        button.BackColor = Accent;
        button.ForeColor = Color.White;
        button.UseVisualStyleBackColor = false;
    }

    private bool BrowseFolder(TextBox field, string description, bool create, bool parentOfManualMod = false)
    {
        using (var picker = new FolderBrowserDialog { Description = description, ShowNewFolderButton = create })
        {
            string current = SetupPaths.Clean(field.Text);
            if (parentOfManualMod && current != null) current = Path.GetDirectoryName(SetupPaths.ManualModFolder(current));
            if (File.Exists(current)) current = Path.GetDirectoryName(current);
            if (Directory.Exists(current)) picker.SelectedPath = current;
            if (picker.ShowDialog(this) != DialogResult.OK) return false;
            field.Text = picker.SelectedPath;
            return true;
        }
    }

    private void ShowSourceTools()
    {
        bool nup = sourceKind.SelectedIndex == 1;
        imagePicker.Enabled = builderPicker.Enabled = builderDetect.Enabled = manualBuilder.Enabled = nup;
    }

    private void DetectManualSource(bool reportMissing)
    {
        string detected = SetupPaths.DetectSource(executableFolder, sourceKind.SelectedIndex == 1);
        if (detected != null) manualSource.Text = detected;
        else if (reportMissing) ResetStatus("Game source not found", "Browse for the source or paste its containing folder.");
    }

    private void ScanAutomatic()
    {
        automaticScanTimer.Stop();
        if (busy || completed) return;
        string root = SetupPaths.Clean(automaticRoot.Text);
        if (!Directory.Exists(root))
        {
            automatic = null;
            automaticStatus.ForeColor = Warning;
            automaticStatus.Text = "Choose an existing folder to scan.";
            UpdateActions();
            return;
        }
        try
        {
            automatic = SetupPaths.Scan(root, executableFolder);
            automaticImage.Text = automatic.Image ?? "";
            versions.Items.Clear();
            profiles.Items.Clear();
            versions.Items.AddRange(automatic.Versions.ToArray());
            profiles.Items.AddRange(automatic.Profiles.ToArray());
            if (versions.Items.Count == 1) versions.SelectedIndex = 0;
            if (automatic.Profiles.Count == 1 && automatic.Profiles[0].HasMods) profiles.SelectedIndex = 0;
            UpdateAutomaticSelection();
        }
        catch (Exception error)
        {
            automatic = null;
            automaticStatus.ForeColor = Warning;
            automaticStatus.Text = error.Message;
            UpdateActions();
        }
    }

    private void UpdateAutomaticSelection()
    {
        if (automatic == null) return;
        if (automatic.Missing.Count > 0)
        {
            automaticStatus.ForeColor = Warning;
            automaticStatus.Text = String.Join(Environment.NewLine, automatic.Missing);
        }
        else
        {
            SetupChoice profile = profiles.SelectedItem as SetupChoice;
            automaticStatus.ForeColor = Accent;
            automaticStatus.Text = versions.SelectedItem == null ? "Choose the Longshot version to use."
                : profile == null ? "Choose a destination profile."
                : profile.HasMods ? "Ready. The mod will be built here and enabled in the selected profile."
                : "Ready. Setup will create the selected profile’s mods folder.";
        }
        UpdateActions();
    }

    private void UpdateActions()
    {
        bool manual = modes.SelectedIndex == 1;
        start.Text = manual ? "Build &mod" : "Build && &install";
        start.Visible = !completed;
        start.Enabled = !busy && !completed && (modes.SelectedIndex != 0 ||
            (automatic != null && automatic.Missing.Count == 0 && versions.SelectedItem != null && profiles.SelectedItem != null));
        close.Enabled = !busy;
        AcceptButton = completed ? close : start.Enabled ? start : null;
        openResult.Visible = !busy && Directory.Exists(resultFolder);
        openLog.Visible = !busy && File.Exists(resultLog);
    }

    private static string SourceFrom(string typed, bool nup)
    {
        string path = SetupPaths.Clean(typed);
        return nup ? SetupPaths.FindImage(path, false) ?? SetupPaths.FindImage(path, true) : SetupPaths.FindRomfs(path);
    }

    private BuildPlan SelectedPlan()
    {
        var plan = new BuildPlan { Mode = (SetupMode)modes.SelectedIndex };
        switch (plan.Mode)
        {
            case SetupMode.Automatic:
                plan.Source = automatic.Image;
                plan.Builder = ((SetupChoice)versions.SelectedItem).Builder;
                plan.Profile = ((SetupChoice)profiles.SelectedItem).Folder;
                plan.Output = automatic.Output;
                break;
            case SetupMode.Manual:
                bool nup = sourceKind.SelectedIndex == 1;
                plan.Source = SourceFrom(manualSource.Text, nup);
                if (nup)
                {
                    if (plan.Source == null) throw new InvalidOperationException("Choose a readable .nup image or its containing folder.");
                    plan.Builder = SetupPaths.FindBuilder(SetupPaths.Clean(manualBuilder.Text));
                    if (plan.Builder == null) throw new InvalidOperationException("Choose the Longshot version folder that contains Longshot.exe.");
                }
                string manualFolder = SetupPaths.ManualModFolder(manualOutput.Text);
                plan.Output = manualFolder == null ? null : Path.GetDirectoryName(manualFolder);
                break;
            case SetupMode.Legacy:
                plan.Source = SourceFrom(legacyRomfs.Text, false);
                plan.Output = SetupPaths.Clean(legacyMods.Text);
                break;
        }
        plan.Validate();
        if (plan.Builder != null)
            plan.ScratchRomfs = Path.Combine(plan.Output, "HyruleSurvivors-RomFS-temp-" + Guid.NewGuid().ToString("N").Substring(0, 8));
        return plan;
    }

    private async void Build(object sender, EventArgs args)
    {
        if (busy || completed) return;
        BuildPlan plan;
        try { plan = SelectedPlan(); }
        catch (Exception error)
        {
            ResetStatus("Check your selection", error.Message);
            return;
        }
        string summary = "Game source  " + plan.Source + Environment.NewLine + "Mod folder  " + plan.ModFolder;
        if (plan.Builder != null)
            summary += Environment.NewLine + "Temporary RomFS  " + Path.Combine(plan.ScratchRomfs, "romfs")
                + Environment.NewLine + "Longshot builder  " + plan.Builder;
        if (plan.ProfileModsFolder != null) summary += Environment.NewLine + "Profile mods  " + plan.ProfileModsFolder;
        if (!Review(plan, summary)) return;

        resultFolder = resultLog = null;
        openResult.Text = "Open mod folder";
        busy = true;
        modes.Enabled = false;
        UpdateActions();
        ResetStatus("Preparing setup", summary);
        bar.Style = ProgressBarStyle.Marquee;
        var elapsed = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var progress = new Progress<SetupUpdate>(update =>
            {
                if (busy && !completed) ShowProgress(update, summary);
            });
            SetupResult result = await Task.Run(() => SetupRunner.Run(plan, progress));
            resultFolder = (result.Success || result.Built) && Directory.Exists(plan.ModFolder) ? plan.ModFolder : null;
            resultLog = result.Log;
            if (!result.Success)
            {
                ResetStatus("Setup stopped", result.Error + (resultLog == null ? "" : Environment.NewLine + "Error log  " + resultLog));
                return;
            }
            ShowSuccess(plan, (int)elapsed.Elapsed.TotalSeconds);
            completed = true;
            StylePrimary(close);
        }
        catch (Exception error) { ResetStatus("Setup stopped", error.Message); }
        finally
        {
            busy = false;
            modes.Enabled = !completed;
            UpdateActions();
            if (completed) close.Focus();
        }
    }

    private void ShowSuccess(BuildPlan plan, int seconds)
    {
        string line = Environment.NewLine;
        string receipt;
        if (plan.Mode == SetupMode.Automatic)
        {
            string installed = plan.FindInstalledModFolder();
            resultFolder = installed ?? plan.ProfileModsFolder;
            openResult.Text = installed == null ? "Open profile Mods folder" : "Open installed mod";
            details.Height = 120;
            receipt = "Hyrule Survivors is enabled. Select this profile in Longshot Launcher and play."
                + line + line + (installed == null ? "Profile Mods folder" : "Installed mod")
                + line + resultFolder
                + line + line + "Standalone copy (kept separately)" + line + plan.ModFolder;
        }
        else
        {
            string next = plan.Mode == SetupMode.Manual
                ? "In Longshot Launcher, choose Mods > Add mods > Add a folder, then select this folder."
                : "Open your launcher or game using the mods folder you selected.";
            receipt = plan.ModFolder + line + next;
        }
        ResetStatus(plan.Mode == SetupMode.Manual ? "Mod ready  |  " + SetupRunner.DisplayTime(seconds)
            : "Installation complete  |  " + SetupRunner.DisplayTime(seconds), receipt);
        bar.Value = 100;
        activity.ForeColor = Accent;
        details.Select(0, 0);
        details.ScrollToCaret();
    }

    private bool Review(BuildPlan plan, string paths)
    {
        using (var dialog = new Form
        {
            Text = "Review setup", StartPosition = FormStartPosition.CenterParent, ShowInTaskbar = false,
            MinimizeBox = false, MaximizeBox = false, ClientSize = new Size(630, 290),
            MinimumSize = new Size(485, 275), Font = Font, AutoScaleMode = AutoScaleMode.Font, BackColor = Paper
        })
        {
            var layout = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3, Padding = new Padding(14) };
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.Controls.Add(Caption(plan.Builder == null
                ? "Setup reads your RomFS in place. Close the game and Launcher before you start."
                : "Setup leaves your .nup unchanged and removes the temporary RomFS when finished."), 0, 0);
            layout.Controls.Add(new TextBox
            {
                Text = paths, ReadOnly = true, Dock = DockStyle.Fill,
                Multiline = true, ScrollBars = ScrollBars.Vertical, AccessibleName = "Paths selected for this build"
            }, 0, 1);
            var actions = new FlowLayoutPanel { AutoSize = true, FlowDirection = FlowDirection.RightToLeft, Dock = DockStyle.Fill };
            var apply = Primary(plan.Mode == SetupMode.Manual ? "Build &mod" : "Build && &install");
            var back = Secondary("&Back");
            apply.DialogResult = DialogResult.OK;
            back.DialogResult = DialogResult.Cancel;
            actions.Controls.Add(apply);
            actions.Controls.Add(back);
            layout.Controls.Add(actions, 0, 2);
            dialog.Controls.Add(layout);
            dialog.AcceptButton = apply;
            dialog.CancelButton = back;
            return dialog.ShowDialog(this) == DialogResult.OK;
        }
    }

    private void ShowProgress(SetupUpdate update, string paths)
    {
        activity.Text = update.Text + (update.Seconds < 0 ? "" : "  |  Elapsed " + SetupRunner.DisplayTime(update.Seconds));
        string text = paths + (String.IsNullOrEmpty(update.Warning) ? "" : Environment.NewLine + update.Warning);
        if (details.Text != text) details.Text = text;
        if (update.Percent.HasValue)
        {
            bar.Style = ProgressBarStyle.Continuous;
            bar.Value = Math.Max(0, Math.Min(100, update.Percent.Value));
        }
        else { bar.Style = ProgressBarStyle.Marquee; }
    }

    private void ResetStatus(string title, string text)
    {
        activity.ForeColor = title == "Setup stopped" || title == "Check your selection" ? Warning : Ink;
        activity.Text = title;
        details.Text = text;
        bar.Style = ProgressBarStyle.Continuous;
        bar.Value = 0;
    }

    private void Open(string path)
    {
        if (String.IsNullOrWhiteSpace(path)) return;
        try { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(path) { UseShellExecute = true }); }
        catch (Exception error)
        {
            MessageBox.Show(this, path + Environment.NewLine + error.Message, "Could not open this path",
                MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs args)
    {
        if (busy) args.Cancel = true;
        base.OnFormClosing(args);
    }
}
