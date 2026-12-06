using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

internal sealed class SetupUpdate
{
    internal string Text, Warning;
    internal int Seconds = -1;
    internal int? Percent;
}

internal sealed class SetupResult
{
    internal bool Success, Built;
    internal string Error, Log;
}

internal static class SetupRunner
{
    internal static string DisplayTime(int seconds)
    {
        if (seconds < 60) return seconds + "s";
        return String.Format(CultureInfo.InvariantCulture, "{0}m {1:00}s", seconds / 60, seconds % 60);
    }

    private static string Text(Dictionary<string, object> data, string key)
    {
        object value;
        return data.TryGetValue(key, out value) ? value as string : null;
    }

    private static int? Number(Dictionary<string, object> data, string key)
    {
        object value;
        int parsed;
        if (data.TryGetValue(key, out value) && value != null && Int32.TryParse(value.ToString(), out parsed))
            return parsed;
        return null;
    }

    internal static SetupResult Run(BuildPlan plan, IProgress<SetupUpdate> progress)
    {
        string work = Path.Combine(Path.GetTempPath(), "HyruleSurvivors-" + Guid.NewGuid().ToString("N"));
        string log = Path.Combine(work, "setup.log");
        Directory.CreateDirectory(work);
        try
        {
            progress.Report(new SetupUpdate { Text = "Preparing the build tools" });
            string archive = Path.Combine(work, "setup.zip");
            using (Stream bundle = Assembly.GetExecutingAssembly().GetManifestResourceStream("HylianSurvivors.zip"))
            {
                if (bundle == null) throw new InvalidDataException("This executable does not contain its setup files.");
                using (FileStream file = File.Create(archive)) bundle.CopyTo(file);
            }
            ZipFile.ExtractToDirectory(archive, work);
            File.Delete(archive);
            var arguments = new[] { "-u", "-X", "utf8", "-B", Path.Combine(work, "install.py") }
                .Concat(plan.Arguments()).Concat(new[] { "--setup-log", log });
            var start = new ProcessStartInfo
            {
                FileName = Path.Combine(work, "python", "python.exe"),
                Arguments = String.Join(" ", arguments.Select(SetupPaths.QuoteArgument)),
                WorkingDirectory = work,
                UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8
            };
            var serializer = new JavaScriptSerializer();
            string failure = null, fallback = null, warning = null;
            bool built = false;
            var gate = new object();
            int exit;
            using (var process = new Process { StartInfo = start })
            {
                process.OutputDataReceived += (sender, args) =>
                {
                    if (args.Data == null || args.Data.Trim().Length == 0) return;
                    const string prefix = "HS_SETUP ";
                    lock (gate)
                    {
                        if (!args.Data.StartsWith(prefix, StringComparison.Ordinal))
                        {
                            fallback = args.Data;
                            return;
                        }
                        Dictionary<string, object> data;
                        try { data = serializer.Deserialize<Dictionary<string, object>>(args.Data.Substring(prefix.Length)); }
                        catch (ArgumentException) { fallback = args.Data; return; }
                        catch (InvalidOperationException) { fallback = args.Data; return; }
                        if (data == null) return;
                        string kind = Text(data, "type");
                        string caption = Text(data, "text");
                        if (kind == "error") failure = caption;
                        else if (kind == "warning") warning = caption;
                        else if ((kind == "progress" || kind == "complete") && caption != null)
                        {
                            if (kind == "complete" && Text(data, "phase") == "build") built = true;
                            progress.Report(new SetupUpdate
                            {
                                Text = caption, Warning = warning, Seconds = Number(data, "seconds") ?? -1,
                                Percent = kind == "complete" ? 100 : Number(data, "percent")
                            });
                        }
                    }
                };
                process.ErrorDataReceived += (sender, args) =>
                {
                    if (String.IsNullOrWhiteSpace(args.Data)) return;
                    lock (gate) fallback = args.Data;
                };
                process.Start();
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                process.WaitForExit();
                exit = process.ExitCode;
            }
            return exit == 0 ? new SetupResult { Success = true } : new SetupResult
            {
                Built = built,
                Error = failure ?? fallback ?? ("Setup stopped with exit code " + exit + "."),
                Log = SaveLog(log, plan.Output)
            };
        }
        catch (Exception error)
        {
            return new SetupResult { Error = error.Message, Log = SaveLog(log, plan.Output) };
        }
        finally
        {
            try { Directory.Delete(work, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static string SaveLog(string log, string output)
    {
        if (!File.Exists(log)) return null;
        string folder = Directory.Exists(output) ? output : Path.GetDirectoryName(output);
        string name = "HyruleSurvivors-setup-error-" + DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + "-" +
            Guid.NewGuid().ToString("N").Substring(0, 6) + ".log";
        foreach (string parent in new[] { folder, Path.GetTempPath() })
        {
            if (parent == null) continue;
            try
            {
                string destination = Path.Combine(parent, name);
                File.Copy(log, destination);
                return destination;
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        return null;
    }
}
