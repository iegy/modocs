using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

var appData = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs");
var work = Path.Combine(appData, "r02-engine");
Directory.CreateDirectory(work);
var log = Path.Combine(work, "packaged-engine.log");

try
{
    uint length = 0;
    GetCurrentPackageFullName(ref length, null);
    var identity = new StringBuilder((int)length);
    if (length == 0 || GetCurrentPackageFullName(ref length, identity) != 0)
        throw new InvalidOperationException("The engine probe must run with MSIX package identity.");

    File.WriteAllText(log, $"Running in package {identity}{Environment.NewLine}");
    var runtime = Path.Combine(AppContext.BaseDirectory, "runtime");
    var program = Path.Combine(runtime, "program");
    var proof = Path.Combine(AppContext.BaseDirectory, "engine-proof");
    var settings = File.ReadAllLines(Path.Combine(proof, "test-settings.txt"));
    var python = Path.Combine(runtime, settings[0]);
    var inputs = Path.Combine(work, "fixtures");
    Directory.CreateDirectory(inputs);
    foreach (var fixture in Directory.EnumerateFiles(Path.Combine(proof, "fixtures")))
        File.Copy(fixture, Path.Combine(inputs, Path.GetFileName(fixture)), overwrite: true);

    await RunPython("network", settings[1], "blocked");
    await RunPython("roundtrip", program, inputs, Path.Combine(work, "documents"),
        "--version", settings[2], "--executable", "soffice.bin");
    await RunPython("network", settings[1], "blocked");
    File.WriteAllText(Path.Combine(appData, "probe.txt"), "MSIX engine round trips passed");
    return 0;

    async Task RunPython(params string[] args)
    {
        var start = new ProcessStartInfo(python)
        {
            WorkingDirectory = program,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
        };
        start.Environment["PATH"] = program + Path.PathSeparator + Environment.GetEnvironmentVariable("PATH");
        start.Environment["PYTHONPATH"] = program;
        start.Environment["PYTHONHOME"] = Path.Combine(runtime, settings[3]);
        start.Environment["UNO_PATH"] = program;
        start.Environment["URE_BOOTSTRAP"] = "vnd.sun.star.pathname:" + Path.Combine(program, "fundamental.ini");
        start.Environment["PYTHONDONTWRITEBYTECODE"] = "1";
        start.ArgumentList.Add(Path.Combine(proof, "roundtrip.py"));
        foreach (var arg in args) start.ArgumentList.Add(arg);
        File.AppendAllText(log, $"Starting {args[0]} through {settings[0]}{Environment.NewLine}");
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start Python");
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        try
        {
            await process.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(60));
        }
        catch (TimeoutException)
        {
            process.Kill(entireProcessTree: true);
            await process.WaitForExitAsync();
            File.AppendAllText(log, await stdout + await stderr);
            throw new TimeoutException($"{args[0]} did not exit within 60 seconds.");
        }
        File.AppendAllText(log, await stdout + await stderr);
        if (process.ExitCode != 0)
            throw new InvalidOperationException($"{args[0]} failed with exit code {process.ExitCode}.");
    }
}
catch (Exception error)
{
    File.AppendAllText(log, error + Environment.NewLine);
    return 1;
}

[DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
static extern int GetCurrentPackageFullName(ref uint length, StringBuilder? packageFullName);
