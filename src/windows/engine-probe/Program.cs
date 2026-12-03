using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

var proof = Path.Combine(AppContext.BaseDirectory, "engine-proof");
var settings = File.ReadAllLines(Path.Combine(proof, "test-settings.txt"));
var work = settings[4];
Directory.CreateDirectory(work);
var log = Path.Combine(work, "packaged-engine.log");
var failureMarker = Path.Combine(work, "roundtrips.failed");

try
{
    uint length = 0;
    GetCurrentPackageFullName(ref length, null);
    var identity = new StringBuilder((int)length);
    if (length == 0 || GetCurrentPackageFullName(ref length, identity) != 0)
        throw new InvalidOperationException("The engine probe must run with MSIX package identity.");

    File.WriteAllText(log, $"Running in package {identity}{Environment.NewLine}");
    var installed = Path.Combine(AppContext.BaseDirectory, "runtime");
    var writable = Path.Combine(work, "writable-runtime");
    VerifyRuntimeCopies(installed, writable, settings[0]);

    var results = new[]
    {
        await RunTrial("windowsapps", installed),
        await RunTrial("writable", writable),
    };
    File.WriteAllText(Path.Combine(work, "outcomes.json"), JsonSerializer.Serialize(results));
    if (results.Any(result => !result.Passed))
        throw new InvalidOperationException("At least one packaged round trip failed. See outcomes and startup logs.");

    File.WriteAllText(Path.Combine(Path.GetDirectoryName(work)!, "probe.txt"), "Both MSIX engine round trips passed");
    return 0;

    async Task<TrialResult> RunTrial(string name, string runtime)
    {
        var trial = Path.Combine(work, name);
        var program = Path.Combine(runtime, "program");
        var inputs = Path.Combine(trial, "fixtures");
        Directory.CreateDirectory(inputs);
        foreach (var fixture in Directory.EnumerateFiles(Path.Combine(proof, "fixtures")))
            File.Copy(fixture, Path.Combine(inputs, Path.GetFileName(fixture)));

        File.AppendAllText(log, $"=== {name}: {runtime}{Environment.NewLine}");
        try
        {
            await RunPython("network", settings[1], "blocked");
            try
            {
                await RunPython("roundtrip", program, inputs, Path.Combine(trial, "documents"),
                    "--version", settings[2], "--executable", "soffice.bin", "--report-package");
            }
            finally
            {
                await RunPython("network", settings[1], "blocked");
            }
            return new TrialResult(name, true);
        }
        catch (Exception error)
        {
            File.AppendAllText(log, error + Environment.NewLine);
            return new TrialResult(name, false);
        }

        async Task RunPython(params string[] args)
        {
            var start = new ProcessStartInfo(Path.Combine(runtime, settings[0]))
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
            start.Environment["SAL_LOG"] = "+WARN";
            start.Environment["SAL_LOG_FILE"] = Path.Combine(trial, "startup.log");
            start.ArgumentList.Add(Path.Combine(proof, "roundtrip.py"));
            foreach (var arg in args) start.ArgumentList.Add(arg);

            File.AppendAllText(log, $"Starting {name}/{args[0]}{Environment.NewLine}");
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
                throw new TimeoutException($"{name}/{args[0]} did not exit within 60 seconds.");
            }
            finally
            {
                File.AppendAllText(log, await stdout + await stderr);
            }
            if (process.ExitCode != 0)
                throw new InvalidOperationException($"{name}/{args[0]} failed with exit code {process.ExitCode}.");
        }
    }

    void VerifyRuntimeCopies(string installedRuntime, string writableRuntime, string interpreter)
    {
        foreach (var relative in new[] { interpreter, "program/soffice.bin", "program/fundamental.ini", "program/mergedlo.dll" })
        {
            using var installedFile = File.OpenRead(Path.Combine(installedRuntime, relative));
            using var writableFile = File.OpenRead(Path.Combine(writableRuntime, relative));
            var digest = SHA256.HashData(installedFile);
            if (!digest.AsSpan().SequenceEqual(SHA256.HashData(writableFile)))
                throw new InvalidDataException($"Runtime digest mismatch for {relative}");
            File.AppendAllText(log, $"Identical {relative} SHA-256 {Convert.ToHexString(digest)}{Environment.NewLine}");
        }

        var probe = Path.Combine(writableRuntime, "program", $"write-{Guid.NewGuid():N}");
        using (File.Open(probe, FileMode.CreateNew, FileAccess.Write)) { }
        File.Delete(probe);
        File.AppendAllText(log, $"Writable program directory confirmed at {writableRuntime}{Environment.NewLine}");
    }
}
catch (Exception error)
{
    File.AppendAllText(log, error + Environment.NewLine);
    File.WriteAllText(failureMarker, error.Message);
    return 1;
}

[DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
static extern int GetCurrentPackageFullName(ref uint length, StringBuilder? packageFullName);

record TrialResult(string Location, bool Passed);
