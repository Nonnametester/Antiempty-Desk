using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;

[assembly: AssemblyTitle("Antiempty Desk")]
[assembly: AssemblyDescription("Antiempty Desk")]
[assembly: AssemblyProduct("Antiempty Desk")]
[assembly: AssemblyCompany("Antiempty Desk")]
[assembly: AssemblyCopyright("Antiempty Desk (AGPL-3.0)")]
[assembly: AssemblyVersion("1.2.6.0")]
[assembly: AssemblyFileVersion("1.2.6.0")]

internal static class Program
{
    private static string QuoteArg(string arg)
    {
        if (string.IsNullOrEmpty(arg))
        {
            return "\"\"";
        }
        bool needQuote = false;
        for (int i = 0; i < arg.Length; i++)
        {
            char c = arg[i];
            if (char.IsWhiteSpace(c) || c == '"')
            {
                needQuote = true;
                break;
            }
        }
        if (!needQuote)
        {
            return arg;
        }
        var sb = new StringBuilder();
        sb.Append('"');
        int backslashes = 0;
        for (int i = 0; i < arg.Length; i++)
        {
            char c = arg[i];
            if (c == '\\')
            {
                backslashes++;
            }
            else if (c == '"')
            {
                sb.Append('\\', backslashes * 2 + 1);
                sb.Append('"');
                backslashes = 0;
            }
            else
            {
                if (backslashes > 0)
                {
                    sb.Append('\\', backslashes);
                    backslashes = 0;
                }
                sb.Append(c);
            }
        }
        if (backslashes > 0)
        {
            sb.Append('\\', backslashes * 2);
        }
        sb.Append('"');
        return sb.ToString();
    }

    [STAThread]
    private static int Main(string[] args)
    {
        string appDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        string runtimeDir = Path.Combine(appDir, "runtime");
        string dataDir = Path.Combine(appDir, "data");
        string engine = Path.Combine(runtimeDir, "AntiemptyDesk.exe");
        if (!File.Exists(engine))
        {
            engine = Path.Combine(runtimeDir, "anki.exe");
        }
        if (!File.Exists(engine))
        {
            return 1;
        }

        var sb = new StringBuilder();
        sb.Append("-b ");
        sb.Append(QuoteArg(dataDir));
        if (args != null)
        {
            for (int i = 0; i < args.Length; i++)
            {
                sb.Append(' ');
                sb.Append(QuoteArg(args[i]));
            }
        }

        var psi = new ProcessStartInfo
        {
            FileName = engine,
            Arguments = sb.ToString(),
            WorkingDirectory = runtimeDir,
            UseShellExecute = false,
        };
        string existingFlags = Environment.GetEnvironmentVariable("QTWEBENGINE_CHROMIUM_FLAGS") ?? "";
        string srgbFlags = "--force-color-profile=srgb --disable-features=HdrColorSpace";
        if (existingFlags.IndexOf("--force-color-profile=", StringComparison.OrdinalIgnoreCase) < 0)
        {
            psi.EnvironmentVariables["QTWEBENGINE_CHROMIUM_FLAGS"] = string.IsNullOrWhiteSpace(existingFlags)
                ? srgbFlags
                : (existingFlags.Trim() + " " + srgbFlags);
        }
        using (Process proc = Process.Start(psi))
        {
            if (proc == null)
            {
                return 1;
            }
            return 0;
        }
    }
}
