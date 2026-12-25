using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

// A failure explained by the tool itself, in both interface languages.
internal sealed class ToolFailure : Exception
{
    internal readonly string English, Arabic;
    internal readonly bool Cancelled;
    internal ToolFailure(string english, string arabic, bool cancelled = false) : base(english) {
        English = english; Arabic = arabic; Cancelled = cancelled;
    }
}

// Reads the loosely typed replies of the local tool service.
internal static class Reply
{
    internal static Dictionary<string, object> Map(object value) { return value as Dictionary<string, object> ?? new Dictionary<string, object>(); }
    internal static List<Dictionary<string, object>> Rows(object value) {
        var list = value as IEnumerable;
        return list == null || value is string ? new List<Dictionary<string, object>>() : list.Cast<object>().Select(Map).ToList();
    }
    internal static List<string> Words(object value) {
        var list = value as IEnumerable;
        return list == null || value is string ? new List<string>() : list.Cast<object>().Select(Convert.ToString).ToList();
    }
    internal static object Get(this Dictionary<string, object> map, string key) { object value; return map.TryGetValue(key, out value) ? value : null; }
    internal static string Text(this Dictionary<string, object> map, string key) { return Convert.ToString(map.Get(key)) ?? ""; }
    internal static bool Flag(this Dictionary<string, object> map, string key) { return map.Get(key) is bool && (bool)map.Get(key); }
    internal static long Number(this Dictionary<string, object> map, string key) { var value = map.Get(key); return value == null ? 0 : Convert.ToInt64(value); }
    // Every bilingual record uses the same two keys.
    internal static string Label(this Dictionary<string, object> map, bool arabic, string prefix = "") { return map.Text(prefix + (arabic ? "ar" : "en")); }
}

// One tool service per workspace, started on first use and restarted if it stops.
internal sealed class ToolClient : IDisposable
{
    EditorBridge bridge;
    Dictionary<string, object> manifest;
    bool disposed;

    EditorBridge Bridge() {
        if (disposed) throw new ObjectDisposedException("ToolClient");
        if (bridge != null && bridge.IsDisconnected) {
            var lost = bridge;
            bridge = null;
            Task.Run((Action)lost.Dispose);
        }
        return bridge ?? (bridge = new EditorBridge("tool_service.py", null, "toolbox"));
    }
    internal string Session { get { return bridge == null ? null : bridge.Session; } }
    internal bool Started { get { return bridge != null && !bridge.IsDisconnected; } }

    internal async Task<Dictionary<string, object>> Manifest() {
        return manifest ?? (manifest = await Bridge().Call(new { cmd = "manifest" }));
    }

    internal async Task<List<Dictionary<string, object>>> Run(string tool, IEnumerable<string> inputs, string folder,
        Dictionary<string, object> options, Action<double, string> progress, CancellationToken cancel) {
        var value = await Work(new { cmd = "start", kind = "tool", name = tool, inputs = inputs.ToArray(), folder, @params = options }, progress, cancel);
        return Reply.Rows(value.Get("records"));
    }

    internal Task<Dictionary<string, object>> Api(string name, object arguments = null, Action<double, string> progress = null,
        CancellationToken cancel = default(CancellationToken)) {
        return Work(new { cmd = "start", kind = "api", name, args = arguments ?? new Dictionary<string, object>() }, progress, cancel);
    }

    async Task<Dictionary<string, object>> Work(object request, Action<double, string> progress, CancellationToken cancel) {
        var service = Bridge();
        string id = (string)(await service.Call(request))["id"];
        bool stopping = false;
        for (int wait = 15; ; wait = Math.Min(150, wait * 2)) {
            await Task.Delay(wait);
            if (cancel.IsCancellationRequested && !stopping) {
                stopping = true;
                await service.Call(new { cmd = "cancel", id });
            }
            var state = await service.Call(new { cmd = "status", id });
            if (!(bool)state["done"]) {
                if (progress != null) progress(Convert.ToDouble(state["fraction"]), Convert.ToString(state["note"]));
                continue;
            }
            var result = Reply.Map(state["result"]);
            if (!result.Flag("ok")) throw new ToolFailure(result.Text("en"), result.Text("ar"), result.Flag("cancelled"));
            return Reply.Map(result.Get("value"));
        }
    }

    // Frees the service's memory. It starts again on the next call.
    internal void Rest() {
        var spare = bridge;
        bridge = null;
        if (spare != null) Task.Run((Action)spare.Dispose);
    }

    public void Dispose() {
        disposed = true;
        if (bridge != null) bridge.Dispose();
        bridge = null;
    }
}
