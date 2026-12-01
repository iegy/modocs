// PIPELINE PROBE ONLY. Writes a marker proving packaged execution and per-user data location; no document features.
var dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs");
Directory.CreateDirectory(dir);
File.WriteAllText(Path.Combine(dir, "probe.txt"),
    $"launched {DateTime.UtcNow:o}\nargs: {string.Join(' ', args)}\nbase: {AppContext.BaseDirectory}\n");
