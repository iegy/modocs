using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

// TMO Studio, the owner's own editor for .tmo documents, in a workspace tab.
// It runs from files installed with MoDocs and cannot reach the network. Reading, converting
// and locking TMO files does not need it: those use the native viewer and tools.
internal sealed class TmoStudio : ToolPage
{
    const string Site = "https://studio.modocs.invalid/";
    static readonly string Folder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "studio");
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = Int32.MaxValue };
    readonly List<string> pending = new List<string>(), allowed = new List<string>(), saved = new List<string>();
    readonly string start;
    WebView2 view;
    bool missing, ready;

    internal TmoStudio(IToolHost host, string[] files) : base(host) {
        body.AutoScroll = false; body.Padding = Padding.Empty;
        foreach (string file in files.Where(IsTmo)) { pending.Add(file); allowed.Add(file); }
        start = pending.Count > 0 ? "view.html" : "create.html";
    }
    internal override string Title { get { return "TMO Studio"; } }
    internal static bool Installed { get { return Directory.Exists(Folder); } }
    internal CoreWebView2 Core { get { return ready ? view.CoreWebView2 : null; } }
    static bool IsTmo(string path) { return path.EndsWith(".tmo", StringComparison.OrdinalIgnoreCase); }

    internal override bool Take(string[] files) {
        var good = files.Where(IsTmo).ToList();
        if (good.Count == 0) return false;
        pending.AddRange(good); allowed.AddRange(good);
        if (ready) view.CoreWebView2.PostWebMessageAsJson("{\"event\":\"tmo-open\"}");
        return true;
    }

    protected override void Build(TableLayoutPanel page) {
        if (view != null || !missing) return;
        page.Padding = new Padding(26, 16, 26, 16);
        page.Controls.Add(Text(Title, 19, true));
        page.Controls.Add(Text(T("Editing TMO documents needs Microsoft's WebView2, which is part of Windows 11 and of most Windows 10 PCs. It is missing here. You can still open, convert, lock and create TMO files from Mo Tools.",
            "تحرير مستندات TMO يحتاج مكوّن WebView2 من مايكروسوفت، وهو موجود في ويندوز 11 ومعظم أجهزة ويندوز 10، لكنه غير موجود على هذا الجهاز. ما زال بإمكانك فتح ملفات TMO وتحويلها وقفلها وإنشاؤها من أدوات مو.")));
    }

    internal override async void Start() {
        try {
            CoreWebView2Environment.GetAvailableBrowserVersionString();
            var options = new CoreWebView2EnvironmentOptions("--disable-background-networking --disable-component-update --disable-domain-reliability --disable-features=msSmartScreenProtection");
            string data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs", "Studio");
            var environment = await CoreWebView2Environment.CreateAsync(null, data, options);
            if (IsDisposed) return;
            view = new WebView2 { Dock = DockStyle.Fill, Name = "tmoStudio", AccessibleName = Title, RightToLeft = RightToLeft.No };
            body.Controls.Clear(); Controls.Add(view); view.BringToFront();
            await view.EnsureCoreWebView2Async(environment);
            if (IsDisposed) return;
            var core = view.CoreWebView2;
            core.Settings.AreDevToolsEnabled = core.Settings.AreHostObjectsAllowed = core.Settings.IsGeneralAutofillEnabled = core.Settings.IsPasswordAutosaveEnabled = core.Settings.IsStatusBarEnabled = false;
            core.SetVirtualHostNameToFolderMapping("studio.modocs.invalid", Folder, CoreWebView2HostResourceAccessKind.Deny);
            // Everything the Studio needs is installed with it. Any other address is refused.
            core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
            core.WebResourceRequested += delegate(object sender, CoreWebView2WebResourceRequestedEventArgs e) {
                if (!Local(e.Request.Uri)) e.Response = environment.CreateWebResourceResponse(null, 403, "Offline", "");
            };
            core.NavigationStarting += delegate(object sender, CoreWebView2NavigationStartingEventArgs e) { if (!Local(e.Uri)) e.Cancel = true; };
            core.NewWindowRequested += delegate(object sender, CoreWebView2NewWindowRequestedEventArgs e) { e.Handled = true; if (!Local(e.Uri)) OpenLink(e.Uri); };
            core.PermissionRequested += delegate(object sender, CoreWebView2PermissionRequestedEventArgs e) { if (e.PermissionKind != CoreWebView2PermissionKind.ClipboardRead) e.State = CoreWebView2PermissionState.Deny; };
            core.WebMessageReceived += Received;
            core.ProcessFailed += delegate { Say(T("TMO Studio stopped. Close this tab and open it again.", "توقف TMO Studio. أغلق هذا التبويب وافتحه مرة أخرى."), true); };
            await core.AddScriptToExecuteOnDocumentCreatedAsync(Bridge);
            core.Navigate(Site + start);
            ready = true;
        }
        catch (WebView2RuntimeNotFoundException) { missing = true; Rebuild(); }
        catch (ObjectDisposedException) { }
        catch (Exception ex) {
            if (!(ex is System.Runtime.InteropServices.COMException) && !(ex is IOException) && !(ex is InvalidOperationException) && !(ex is UnauthorizedAccessException)) throw;
            Say(T("TMO Studio could not start.", "تعذر تشغيل TMO Studio."), true);
        }
    }

    static bool Local(string uri) {
        return uri.StartsWith(Site, StringComparison.OrdinalIgnoreCase) || uri.StartsWith("blob:" + Site, StringComparison.OrdinalIgnoreCase) || uri.StartsWith("data:", StringComparison.OrdinalIgnoreCase) || uri == "about:blank";
    }

    internal override async Task<bool> Leave() {
        if (ready) {
            string free = "true";
            try { free = await view.CoreWebView2.ExecuteScriptAsync("window.dispatchEvent(new Event('beforeunload',{cancelable:true}))"); }
            catch (InvalidOperationException) { }
            if (free == "false" && !Confirm(T("This TMO document has changes that were not saved. Close it anyway?", "في مستند TMO تعديلات لم تُحفظ. هل تريد إغلاقه؟"))) return false;
        }
        return await base.Leave();
    }

    // The same small set of host functions the TMO desktop app gives these pages.
    const string Bridge = @"(()=>{
if(location.origin!=='https://studio.modocs.invalid')return;
const wait=new Map(),heard={};let last=0;
const pack=v=>{const a=ArrayBuffer.isView(v)?new Uint8Array(v.buffer,v.byteOffset,v.byteLength):new Uint8Array(v);let s='';for(let i=0;i<a.length;i+=32768)s+=String.fromCharCode.apply(null,a.subarray(i,i+32768));return btoa(s)};
const unpack=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer;
chrome.webview.addEventListener('message',e=>{const m=e.data;if(m.event){(heard[m.event]||[]).forEach(f=>f({event:m.event}));return}
const p=wait.get(m.id);if(!p)return;wait.delete(m.id);m.ok?p[0](m.bytes!==undefined?unpack(m.bytes):m.value):p[1](new Error(m.error))});
const invoke=(command,data,options)=>new Promise((yes,no)=>{const id=++last;wait.set(id,[yes,no]);const raw=data instanceof ArrayBuffer||ArrayBuffer.isView(data);
chrome.webview.postMessage({id,command,bytes:raw?pack(data):null,args:raw?null:(data||{}),headers:(options&&options.headers)||{}})});
window.__TAURI__={core:{invoke},event:{listen:async(name,f)=>{(heard[name]=heard[name]||[]).push(f);return()=>{heard[name]=heard[name].filter(x=>x!==f)}}}};
})();";

    void Received(object sender, CoreWebView2WebMessageReceivedEventArgs e) {
        if (!Local(e.Source)) return;
        var request = Json.Deserialize<Dictionary<string, object>>(e.WebMessageAsJson);
        // File dialogs must not run inside the browser's own callback.
        BeginInvoke((Action)delegate {
            var reply = new Dictionary<string, object> { { "id", request.Get("id") }, { "ok", true } };
            try { Answer(request, reply); }
            catch (Exception ex) {
                if (!(ex is IOException) && !(ex is UnauthorizedAccessException) && !(ex is ArgumentException) && !(ex is FormatException)) throw;
                reply["ok"] = false; reply["error"] = T("The file could not be read or saved.", "تعذرت قراءة الملف أو حفظه.");
            }
            if (!IsDisposed && ready) view.CoreWebView2.PostWebMessageAsJson(Json.Serialize(reply));
        });
    }

    void Answer(Dictionary<string, object> request, Dictionary<string, object> reply) {
        var headers = Reply.Map(request.Get("headers"));
        var args = Reply.Map(request.Get("args"));
        switch (request.Text("command")) {
            case "take_pending":
                reply["value"] = pending.ToArray(); pending.Clear();
                break;
            case "read_file":
                string file = args.Text("path");
                if (!allowed.Contains(file, StringComparer.OrdinalIgnoreCase)) throw new UnauthorizedAccessException();
                reply["bytes"] = Convert.ToBase64String(File.ReadAllBytes(file));
                break;
            case "save_file":
                string name = Uri.UnescapeDataString(headers.Text("x-file-name")), kind = Path.GetExtension(name);
                if (kind == "") kind = ".tmo";
                string chosen;
                if (!Answered(out chosen))
                    using (var dialog = new SaveFileDialog { FileName = String.Join("_", name.Split(Path.GetInvalidFileNameChars())), DefaultExt = kind.TrimStart('.'), Filter = "*" + kind + "|*" + kind, OverwritePrompt = true })
                        chosen = dialog.ShowDialog(FindForm()) == DialogResult.OK ? dialog.FileName : null;
                if (chosen == null) { reply["value"] = null; return; }
                Write(chosen, Convert.FromBase64String(request.Text("bytes")));
                saved.Add(chosen);
                reply["value"] = saved.Count - 1;
                break;
            case "save_again":
                int number;
                if (!Int32.TryParse(headers.Text("x-file"), out number) || number < 0 || number >= saved.Count) throw new ArgumentException("x-file");
                Write(saved[number], Convert.FromBase64String(request.Text("bytes")));
                reply["value"] = null;
                break;
            case "open_link": OpenLink(args.Text("url")); reply["value"] = null; break;
            default: throw new ArgumentException("command");
        }
    }

    // A complete new file first, then a swap that keeps the earlier one beside it.
    static void Write(string path, byte[] data) {
        string stage = Path.Combine(Path.GetDirectoryName(path), ".modocs-" + Guid.NewGuid().ToString("N"));
        try {
            using (var output = new FileStream(stage, FileMode.CreateNew, FileAccess.Write)) { output.Write(data, 0, data.Length); output.Flush(true); }
            if (File.Exists(path)) File.Replace(stage, path, Path.Combine(Path.GetDirectoryName(path), Path.GetFileNameWithoutExtension(path) + ".previous" + Path.GetExtension(path)), true);
            else File.Move(stage, path);
        }
        finally { if (File.Exists(stage)) File.Delete(stage); }
    }

    static void OpenLink(string link) {
        Uri uri;
        if (!Uri.TryCreate(link, UriKind.Absolute, out uri) || (uri.Scheme != "https" && uri.Scheme != "http" && uri.Scheme != "mailto")) return;
        try { Process.Start(new ProcessStartInfo(uri.AbsoluteUri) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception) { }
    }

    protected override void Dispose(bool disposing) { ready = false; base.Dispose(disposing); }
}
