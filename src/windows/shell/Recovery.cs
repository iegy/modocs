using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed partial class Shell
{
    static readonly string recoveryRoot = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs", "Recovery");
    readonly Timer recoveryTimer = new Timer { Interval = 30000 };
    bool recovering;

    internal async Task CheckpointEdits() {
        if (recovering || closing) return;
        recovering = true;
        try {
            foreach (var tab in tabs.Pages.ToArray()) {
                if (closing || tab.IsDisposed || !tab.Dirty || tab.Busy || tab.Editor == null || tab.Editor.IsDisconnected) continue;
                tab.Busy = true;
                try {
                    var reply = await tab.Editor.Call(new { cmd = "recovery", tab = tab.Id });
                    string staged = Path.Combine(tab.Editor.Session, tab.Id.ToString(), "recovery" + tab.Extension);
                    if ((bool)reply["changed"]) await Task.Run(delegate {
                        Directory.CreateDirectory(recoveryRoot);
                        string target = Path.Combine(recoveryRoot, tab.RecoveryId + tab.Extension + ".recovery");
                        string next = target + ".new";
                        try {
                            byte[] encrypted = ProtectedData.Protect(File.ReadAllBytes(staged), null, DataProtectionScope.CurrentUser);
                            using (var output = new FileStream(next, FileMode.Create, FileAccess.Write, FileShare.None)) {
                                output.Write(encrypted, 0, encrypted.Length);
                                output.Flush(true);
                            }
                            if (File.Exists(target)) File.Replace(next, target, null); else File.Move(next, target);
                        } finally { File.Delete(next); File.Delete(staged); }
                    });
                } catch (Exception) {
                    message.Text = L("Recovery copy unavailable. Save a copy now.", "تعذر إنشاء نسخة استرداد. احفظ نسخة الآن.");
                } finally { tab.Busy = false; }
            }
        } finally { recovering = false; }
    }

    async Task RestoreCopy() {
        if (!Directory.Exists(recoveryRoot) || Directory.GetFiles(recoveryRoot, "*.recovery").Length == 0) {
            message.Text = L("No recovery copies available.", "لا توجد نسخ للاسترداد."); return;
        }
        using (var source = new OpenFileDialog { InitialDirectory = recoveryRoot, Filter = "MoDocs|*.recovery" }) {
            if (source.ShowDialog(this) != DialogResult.OK) return;
            string ext = Path.GetExtension(Path.GetFileNameWithoutExtension(source.FileName));
            if (!new[] { ".docx", ".xlsx", ".pptx", ".txt" }.Contains(ext)) return;
            using (var output = new SaveFileDialog { Title = L("Restore to a new file", "استرداد في ملف جديد"), Filter = "*" + ext + "|*" + ext, DefaultExt = ext.Substring(1) }) {
                if (output.ShowDialog(this) != DialogResult.OK) return;
                string selected = source.FileName, dest = output.FileName;
                try {
                    await Task.Run(delegate {
                        if (new FileInfo(selected).Length > 101L * 1024 * 1024) throw new IOException();
                        byte[] plain = ProtectedData.Unprotect(File.ReadAllBytes(selected), null, DataProtectionScope.CurrentUser);
                        string temp = Path.Combine(Path.GetDirectoryName(dest), Guid.NewGuid().ToString("N") + ".tmp");
                        try {
                            using (var file = new FileStream(temp, FileMode.CreateNew)) { file.Write(plain, 0, plain.Length); file.Flush(true); }
                            File.Move(temp, dest);
                        } finally { File.Delete(temp); }
                    });
                    await OpenDocument(dest);
                } catch (Exception) { message.Text = L("Could not restore to that file.", "تعذر الاسترداد إلى ذلك الملف."); }
            }
        }
    }
}
