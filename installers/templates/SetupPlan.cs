using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

internal enum SetupMode { Automatic, Manual, Legacy }

internal sealed class SetupChoice
{
    internal string Folder, Caption, Builder;
    internal DateTime Modified;
    internal bool HasMods;

    public override string ToString()
    {
        return Caption + "  |  " + Modified.ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture)
            + (Builder == null ? (HasMods ? "  |  Mods folder ready" : "  |  Creates a mods folder") : "");
    }
}

internal sealed class AutomaticLayout
{
    internal string Image, Output;
    internal readonly List<SetupChoice> Versions = new List<SetupChoice>();
    internal readonly List<SetupChoice> Profiles = new List<SetupChoice>();
    internal readonly List<string> Missing = new List<string>();
}

internal sealed class BuildPlan
{
    internal const string ManualFolderName = "HyruleSurvivors-mod";
    internal SetupMode Mode;
    internal string Source, Builder, Output, Profile, ScratchRomfs;

    private string OutputName
    {
        get { return Mode == SetupMode.Legacy ? "HylianSurvivors" : Mode == SetupMode.Manual ? ManualFolderName : "HyruleSurvivors"; }
    }

    internal string ModFolder
    {
        get { return Path.Combine(Output, OutputName); }
    }

    internal string ProfileModsFolder
    {
        get { return Profile == null ? null : Path.Combine(Profile, "mods"); }
    }

    internal string FindInstalledModFolder()
    {
        if (ProfileModsFolder == null) return null;
        // Longshot 4 copies the mod by ID. Allow both the owner/name and flat layouts.
        return new[]
        {
            Path.Combine(ProfileModsFolder, "local", "hyrulesurvivors"),
            Path.Combine(ProfileModsFolder, "local~hyrulesurvivors")
        }.FirstOrDefault(folder => File.Exists(Path.Combine(folder, "mod.toml")));
    }

    internal IEnumerable<string> Arguments()
    {
        yield return Builder == null ? "--romfs" : "--nup";
        yield return Source;
        if (Mode == SetupMode.Legacy)
        {
            yield return "--mods";
            yield return Output;
            yield return "--create-mods";
            yield break;
        }
        yield return "--output-dir";
        yield return Output;
        yield return "--output-name";
        yield return OutputName;
        if (Builder != null)
        {
            yield return "--longshot-builder";
            yield return Builder;
            yield return "--extract-dir";
            yield return ScratchRomfs;
        }
        if (Profile != null)
        {
            yield return "--longshot-profile";
            yield return Profile;
        }
    }

    internal void Validate()
    {
        if (Builder == null && Source == null)
            throw new InvalidOperationException("Choose a complete RomFS folder or its parent.");
        if (Mode == SetupMode.Automatic && Profile == null)
            throw new InvalidOperationException("Choose the Longshot profile that should receive the mod.");
        if (Output == null || (!Directory.Exists(Output) &&
            (Mode != SetupMode.Legacy || File.Exists(Output) || !Directory.Exists(Path.GetDirectoryName(Output)))))
            throw new InvalidOperationException("Choose an existing output folder. For an older setup, the mods folder can also be created inside an existing folder.");
        if (File.Exists(ModFolder))
            throw new InvalidOperationException("A file already uses the mod folder name. Choose a different destination or move the file first.");
        if (SetupPaths.Contains(ModFolder, Source) || (Builder == null && SetupPaths.Contains(Source, Output)))
            throw new InvalidOperationException("Choose an output folder separate from the source game files.");
        if (Builder != null)
        {
            if (!SetupPaths.IsGameImage(Source))
                throw new InvalidOperationException("Choose a readable .nup image or its containing folder.");
            if (!File.Exists(Builder))
                throw new InvalidOperationException("Choose the Longshot version folder that contains Longshot.exe.");
            long? free = SetupPaths.AvailableBytes(Output);
            if (free.HasValue && free.Value < 25000000000L)
                throw new InvalidOperationException("Temporary extraction needs 25 GB free on the output drive. Free some space, change the output folder, or use an extracted RomFS.");
        }
    }
}

internal static class SetupPaths
{
    private static readonly string[] RequiredFiles =
    {
        "Pack/ZsDic.pack.zs",
        "RSDB/ActorInfo.Product.111.rstbl.byml.zs",
        "RSDB/GameActorInfo.Product.111.rstbl.byml.zs",
        "GameData/GameDataList.Product.110.byml.zs",
        "System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs"
    };

    internal static string Clean(string text)
    {
        if (String.IsNullOrWhiteSpace(text)) return null;
        text = Environment.ExpandEnvironmentVariables(text.Trim().Trim('"'));
        Uri item;
        if (text.StartsWith("file:", StringComparison.OrdinalIgnoreCase) && Uri.TryCreate(text, UriKind.Absolute, out item) && item.IsFile)
            text = item.LocalPath;
        try { return Path.GetFullPath(text); }
        catch (Exception error)
        {
            if (error is ArgumentException || error is NotSupportedException || error is IOException) return null;
            throw;
        }
    }

    internal static string DefaultLibrary(string executableFolder)
    {
        executableFolder = Path.GetFullPath(Path.Combine(executableFolder, "."));
        var parent = Directory.GetParent(executableFolder);
        if (PortableData(executableFolder) == null && parent != null && PortableData(parent.FullName) != null)
            return parent.FullName;
        return executableFolder;
    }

    internal static string ManualModFolder(string selection)
    {
        string folder = Clean(selection);
        if (folder == null) return null;
        folder = Path.GetFullPath(Path.Combine(folder, "."));
        return String.Equals(Path.GetFileName(folder), BuildPlan.ManualFolderName, StringComparison.OrdinalIgnoreCase)
            ? Path.Combine(Path.GetDirectoryName(folder), BuildPlan.ManualFolderName)
            : Path.Combine(folder, BuildPlan.ManualFolderName);
    }

    private static string PortableData(string folder)
    {
        if (!Directory.Exists(folder)) return null;
        folder = Path.GetFullPath(Path.Combine(folder, "."));
        string name = Path.GetFileName(folder);
        var candidates = new List<string>();
        if (String.Equals(name, "data", StringComparison.OrdinalIgnoreCase) ||
            String.Equals(name, "LongshotLauncher-data", StringComparison.OrdinalIgnoreCase)) candidates.Add(folder);
        candidates.Add(Path.Combine(folder, "LongshotLauncher-data"));
        candidates.Add(Path.Combine(folder, "data"));
        candidates.Add(Path.Combine(folder, "Longshot", "data"));
        candidates.Add(Path.Combine(folder, "Longshot", "LongshotLauncher-data"));
        return candidates.FirstOrDefault(p => Directory.Exists(Path.Combine(p, "versions")) &&
                                              Directory.Exists(Path.Combine(p, "profiles")));
    }

    private static IEnumerable<string> PortableGameFolders(string data)
    {
        if (data == null) yield break;
        string host = Path.GetDirectoryName(data);
        if (host == null) yield break;
        yield return host;
        if (!String.Equals(Path.GetFileName(data), "data", StringComparison.OrdinalIgnoreCase) ||
            !String.Equals(Path.GetFileName(host), "Longshot", StringComparison.OrdinalIgnoreCase)) yield break;
        string parent = Path.GetDirectoryName(host);
        if (parent != null) yield return parent;
    }

    internal static bool Contains(string folder, string path)
    {
        if (folder == null || path == null) return false;
        string stem = folder.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        return String.Equals(stem, path.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar), StringComparison.OrdinalIgnoreCase) ||
            path.StartsWith(stem + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase);
    }

    internal static long? AvailableBytes(string folder)
    {
        try { return new DriveInfo(Path.GetPathRoot(folder)).AvailableFreeSpace; }
        catch (Exception error)
        {
            if (error is IOException || error is ArgumentException || error is UnauthorizedAccessException) return null;
            throw;
        }
    }

    private static string[] Children(string folder, bool directories)
    {
        if (folder == null || !Directory.Exists(folder)) return new string[0];
        try
        {
            var entries = directories ? Directory.EnumerateDirectories(folder) : Directory.EnumerateFiles(folder);
            return entries.Where(p => !Path.GetFileName(p).StartsWith(".", StringComparison.Ordinal))
                .Where(p => !directories || (File.GetAttributes(p) & FileAttributes.ReparsePoint) == 0)
                .OrderBy(p => p, StringComparer.OrdinalIgnoreCase).ToArray();
        }
        catch (UnauthorizedAccessException) { return new string[0]; }
        catch (IOException) { return new string[0]; }
    }

    internal static bool IsGameImage(string path)
    {
        if (path == null || !Path.GetExtension(path).Equals(".nup", StringComparison.OrdinalIgnoreCase)) return false;
        try
        {
            using (var stream = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                return stream.ReadByte() == 'N' && stream.ReadByte() == 'U' && stream.ReadByte() == 'P' && stream.ReadByte() == 1;
        }
        catch (UnauthorizedAccessException) { return false; }
        catch (IOException) { return false; }
    }

    internal static string FindImage(string selection, bool anyName)
    {
        if (IsGameImage(selection)) return selection;
        return Children(selection, false).FirstOrDefault(p =>
            (anyName || Path.GetFileName(p).IndexOf("ocarina", StringComparison.OrdinalIgnoreCase) >= 0) && IsGameImage(p));
    }

    internal static string FindRomfs(string folder)
    {
        if (!Directory.Exists(folder)) return null;
        return new[] { folder, Path.Combine(folder, "romfs") }.FirstOrDefault(p =>
            RequiredFiles.All(f => File.Exists(Path.Combine(p, f))) &&
            new[] { "WarpEvent", "Dm_SY_Ocarina" }.All(name =>
            {
                string flow = Path.Combine(p, "Event", "EventFlow", name + ".bfevfl");
                return File.Exists(flow) || File.Exists(flow + ".zs");
            }));
    }

    internal static AutomaticLayout Scan(string root, string executableFolder)
    {
        root = Path.GetFullPath(Path.Combine(root, "."));
        string data = PortableData(root);
        var found = new AutomaticLayout { Output = String.Equals(root, data, StringComparison.OrdinalIgnoreCase)
            ? Path.GetDirectoryName(data) : root };
        var nearby = PortableGameFolders(data).ToArray();
        var search = new List<string>();
        if (Contains(found.Output, executableFolder) || nearby.Contains(executableFolder, StringComparer.OrdinalIgnoreCase))
            search.Add(executableFolder);
        search.Add(found.Output);
        search.AddRange(nearby);
        search.Add(Path.GetDirectoryName(found.Output));
        var roots = search.Where(p => p != null).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        search.AddRange(roots.SelectMany(p => Children(p, true)));
        found.Image = search.Distinct(StringComparer.OrdinalIgnoreCase).Select(p => FindImage(p, false))
            .FirstOrDefault(p => p != null);
        if (found.Image == null) found.Missing.Add("No readable *ocarina*.nup found in the nearby folders or their immediate subfolders.");
        if (data == null)
        {
            found.Missing.Add("No Longshot data folder with profiles and versions was found. Choose the folder above Longshot\\data, the Longshot folder itself, or the older LongshotLauncher-data layout.");
            return found;
        }

        foreach (string folder in Children(Path.Combine(data, "versions"), true))
        {
            string builder = Path.Combine(folder, "Longshot.exe");
            if (!File.Exists(builder)) continue;
            found.Versions.Add(Choice(folder, Value(ReadJson(Path.Combine(folder, "version.json")), "version"), builder, false));
        }
        foreach (string folder in Children(Path.Combine(data, "profiles"), true))
        {
            var profileData = ReadJson(Path.Combine(folder, "profile.json"));
            string mods = Path.Combine(folder, "mods");
            if (profileData == null || File.Exists(mods)) continue;
            found.Profiles.Add(Choice(folder, Value(profileData, "name"), null, Directory.Exists(mods)));
        }
        found.Versions.Sort((a, b) => b.Modified.CompareTo(a.Modified));
        found.Profiles.Sort((a, b) => b.Modified.CompareTo(a.Modified));
        if (found.Versions.Count == 0) found.Missing.Add("No installed Longshot version with Longshot.exe was found.");
        if (found.Profiles.Count == 0) found.Missing.Add("No usable Longshot profile was found. Create or select one in the Launcher first.");
        return found;
    }

    private static SetupChoice Choice(string folder, string name, string builder, bool mods)
    {
        var info = new DirectoryInfo(folder);
        return new SetupChoice { Folder = info.FullName, Caption = name == null ? info.Name : name + " (" + info.Name + ")",
                                 Modified = info.LastWriteTime, Builder = builder, HasMods = mods };
    }

    private static Dictionary<string, object> ReadJson(string path)
    {
        try { return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(path)); }
        catch (IOException) { return null; }
        catch (UnauthorizedAccessException) { return null; }
        catch (ArgumentException) { return null; }
        catch (InvalidOperationException) { return null; }
    }

    private static string Value(Dictionary<string, object> map, string key)
    {
        object value;
        return map != null && map.TryGetValue(key, out value) ? value as string : null;
    }

    internal static string FindBuilder(string selection)
    {
        if (File.Exists(selection) && Path.GetExtension(selection).Equals(".exe", StringComparison.OrdinalIgnoreCase)) return selection;
        if (!Directory.Exists(selection)) return null;
        foreach (var root in new[] { selection, Path.Combine(selection, "LongshotLauncher-data"),
                                      Path.Combine(selection, "Longshot", "data"), PortableData(selection) }
                                  .Where(p => p != null).Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var versions = Children(Path.Combine(root, "versions"), true)
                .OrderByDescending(p => Directory.GetLastWriteTimeUtc(p));
            foreach (string folder in new[] { root }.Concat(versions).Concat(Children(root, true)))
            {
                string builder = Path.Combine(folder, "Longshot.exe");
                if (File.Exists(builder)) return builder;
            }
        }
        return null;
    }

    internal static string DetectBuilder(string executableFolder)
    {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var guesses = new List<string>();
        foreach (string home in LauncherHomes(executableFolder))
        {
            var settings = ReadJson(Path.Combine(home, "launcher-settings.json"));
            foreach (string value in new[] { Value(settings, "dataFolder"), Value(settings, "buildsFolder"), home })
                if (!String.IsNullOrWhiteSpace(value)) guesses.Add(value);
        }
        if (!String.IsNullOrEmpty(local)) guesses.Add(Path.Combine(local, "Longshot", "data"));
        string library = DefaultLibrary(executableFolder);
        guesses.Add(Path.Combine(library, "LongshotLauncher-data"));
        guesses.Add(Path.Combine(library, "Longshot", "data"));
        return guesses.Select(FindBuilder).FirstOrDefault(p => p != null);
    }

    private static IEnumerable<string> LauncherHomes(string executableFolder)
    {
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string library = DefaultLibrary(executableFolder);
        return new[] { Environment.GetEnvironmentVariable("LONGSHOT_LAUNCHER_HOME"),
                       String.IsNullOrEmpty(local) ? null : Path.Combine(local, "LongshotLauncher"),
                       Path.Combine(library, "LongshotLauncher-data"), Path.Combine(library, "Longshot", "data"),
                       PortableData(library) }
            .Select(Clean).Where(p => p != null).Distinct(StringComparer.OrdinalIgnoreCase);
    }

    internal static string DetectSource(string executableFolder, bool image)
    {
        string library = DefaultLibrary(executableFolder);
        Func<string, string> trySource = p => image ? FindImage(p, false) : FindRomfs(p);
        foreach (string folder in new[] { executableFolder, library }.Concat(PortableGameFolders(PortableData(library)))
                                                                     .Distinct(StringComparer.OrdinalIgnoreCase))
        {
            string match = trySource(folder);
            if (match != null) return match;
        }
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        foreach (string home in LauncherHomes(executableFolder))
        {
            var settings = ReadJson(Path.Combine(home, "launcher-settings.json"));
            string profile = Value(settings, "currentProfile");
            if (!String.IsNullOrWhiteSpace(profile) && profile != "." && profile != ".." &&
                profile.IndexOfAny(Path.GetInvalidFileNameChars()) < 0 &&
                profile == Path.GetFileName(profile) && !Path.IsPathRooted(profile))
            {
                var roots = new[] { Clean(Value(settings, "dataFolder")), home,
                    String.IsNullOrEmpty(local) ? null : Path.Combine(local, "Longshot", "data") };
                foreach (string root in roots.Where(p => p != null).Distinct(StringComparer.OrdinalIgnoreCase))
                {
                    string folder = Path.Combine(root, "profiles", profile);
                    string game = Value(ReadJson(Path.Combine(folder, "profile.json")), "game");
                    if (String.IsNullOrWhiteSpace(game)) continue;
                    string path = Clean(Path.IsPathRooted(game) ? game : Path.Combine(folder, game));
                    string match = trySource(path);
                    if (match != null) return match;
                }
            }
            string saved = trySource(Clean(Value(settings, image ? "nup" : "romfs")));
            if (saved != null) return saved;
        }
        string homeDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        var nearby = new[] { library, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
            Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
            String.IsNullOrEmpty(homeDirectory) ? null : Path.Combine(homeDirectory, "Downloads") };
        return nearby.Where(p => !String.IsNullOrEmpty(p)).Distinct(StringComparer.OrdinalIgnoreCase)
            .SelectMany(p => new[] { p }.Concat(Children(p, true).Take(48)))
            .Select(trySource).FirstOrDefault(p => p != null);
    }

    internal static string QuoteArgument(string input)
    {
        // Windows CreateProcess quoting. Backslashes are doubled before a quote or the closing quote.
        var text = new StringBuilder("\"");
        int slash = 0;
        foreach (char ch in input)
        {
            if (ch == '\\') { slash++; continue; }
            text.Append('\\', ch == '"' ? slash * 2 + 1 : slash);
            text.Append(ch);
            slash = 0;
        }
        return text.Append('\\', slash * 2).Append('"').ToString();
    }
}
