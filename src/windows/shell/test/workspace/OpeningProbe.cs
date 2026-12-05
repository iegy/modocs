using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class OpeningProbe
{
    static void Require(bool condition, string stage)
    {
        if (!condition) throw new InvalidOperationException(stage);
    }

    static async Task Until(Func<bool> condition, string stage)
    {
        var clock = Stopwatch.StartNew();
        while (!condition() && clock.ElapsedMilliseconds < 10000)
            await Task.Delay(15);
        Require(condition(), stage);
    }

    static void Key(ushort key, bool control = false)
    {
        if (control)
            NativeKeyboard.Send(new NativeKeyboard.KeyStroke { VirtualKey = 0x11 },
                new NativeKeyboard.KeyStroke { VirtualKey = key },
                new NativeKeyboard.KeyStroke { VirtualKey = key, Flags = 2 },
                new NativeKeyboard.KeyStroke { VirtualKey = 0x11, Flags = 2 });
        else
            NativeKeyboard.Send(new NativeKeyboard.KeyStroke { VirtualKey = key },
                new NativeKeyboard.KeyStroke { VirtualKey = key, Flags = 2 });
    }

    static async Task Open(Shell shell, string fixture, string template, string format,
        string mode, string output, int ordinal)
    {
        string source = mode == "saved" ? fixture : null;
        var clock = Stopwatch.StartNew();
        long attached = -1, focused = -1;
        using (var watch = new Timer { Interval = 15 }) {
            watch.Tick += delegate {
                var page = shell.Current;
                if (page == null || page.Child == IntPtr.Zero) return;
                if (attached < 0) attached = clock.ElapsedMilliseconds;
                if (focused < 0 && NativeKeyboard.EditorFocused(page)) focused = clock.ElapsedMilliseconds;
            };
            watch.Start();
            Require(await shell.OpenDocument(source, template), "Open " + format + " " + shell.LastError);
            var tab = shell.Current;
            long opened = clock.ElapsedMilliseconds;
            Require(tab != null && tab.Editor != null && Shell.IsChild(tab.Surface.Handle, tab.Child),
                "The document has an embedded Office window");
            if (attached < 0) attached = opened;
            await Until(() => NativeKeyboard.EditorFocused(tab), "Focus the embedded " + format + " editor");
            if (focused < 0) focused = clock.ElapsedMilliseconds;
            watch.Stop();
            if (mode == "seed") {
                Require(await shell.SaveDocument(tab, fixture), "Save the native blank fixture " + format);
                Require(await shell.CloseDocument(tab), "Close the seed document");
                return;
            }
            Require(!tab.Dirty && !tab.Busy, "The open document starts clean");
            long inputSent = clock.ElapsedMilliseconds;
            if (format == "pptx") {
                // Ctrl+M inserts a slide through Impress's normal interactive path.
                Key(0x4d, true);
            } else {
                await NativeKeyboard.TypeText("x", 0);
                if (format == "xlsx") Key(0x0d);
            }
            await Until(() => tab.Dirty, "First edit in " + format);
            long edited = clock.ElapsedMilliseconds;
            Require(tab.OpeningTimes != null, "Open stage timings");
            string stages = tab.OpeningTimes;
            if (stages.Split(',').Length == 7) stages += ",,,,";
            Require(stages.Split(',').Length == 11, "Open stage timing columns");
            File.AppendAllText(output, String.Format(CultureInfo.InvariantCulture,
                "{0},{1},{2},{3},{4},{5},{6},{7},{8}{9}", format, mode, ordinal == 0 ? "first" : "next",
                opened, attached, focused, inputSent, edited, stages, Environment.NewLine));
            string copy = Path.Combine(Path.GetDirectoryName(output), "edited-" + mode + "-" + ordinal + "." + format);
            if (File.Exists(copy)) File.Delete(copy);
            Require(await shell.SaveDocument(tab, copy), "Save the edited probe " + format);
            Require(await shell.CloseDocument(tab), "Close the edited probe " + format);
            if (File.Exists(copy)) File.Delete(copy);
        }
    }

    [STAThread]
    static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        WorkspaceSettings.Write("Language", "ar");
        var shell = new Shell(uri => {}, args[4]);
        int exit = 0;
        shell.Shown += async delegate {
            try {
                string template = args[0] == "docx" ? "blank" : args[0] == "xlsx" ? "sheet" : "presentation";
                string fixture = Path.Combine(args[2], "blank." + args[0]);
                var original = args[1] == "saved" ? File.ReadAllBytes(fixture) : null;
                int rounds = args[1] == "seed" ? 1 : 2;
                for (int ordinal = 0; ordinal < rounds; ordinal++)
                    await Open(shell, fixture, template, args[0], args[1], args[3], ordinal);
                Require(original == null || original.SequenceEqual(File.ReadAllBytes(fixture)), "Original blank fixture bytes");
            } catch (Exception ex) {
                Console.Error.WriteLine(ex);
                exit = 1;
            } finally { shell.Close(); }
        };
        Application.Run(shell);
        return exit;
    }
}
