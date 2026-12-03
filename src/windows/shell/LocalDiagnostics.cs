using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows.Forms;

internal sealed partial class Shell
{
    static readonly string errorLog = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MoDocs", "errors.log");
    void RecordError(Exception error) {
        string code = error.GetType().Name;
        if (error is IOException && Regex.IsMatch(error.Message, @"\A[A-Za-z0-9_.]{1,100}@[A-Za-z0-9_]+\.py/[0-9]{1,6}\z"))
            code = error.Message;
        try {
            Directory.CreateDirectory(Path.GetDirectoryName(errorLog));
            if (File.Exists(errorLog) && new FileInfo(errorLog).Length >= 65536) File.Delete(errorLog);
            File.AppendAllText(errorLog, DateTime.UtcNow.ToString("O") + " " + code + Environment.NewLine);
        } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    void ExportErrorLog() {
        if (!File.Exists(errorLog)) { message.Text = L("No errors recorded.", "لم تسجل أخطاء."); return; }
        using (var dialog = new SaveFileDialog { Filter = "Log|*.log", FileName = "MoDocs-errors.log" }) {
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            try { File.Copy(errorLog, dialog.FileName, false); }
            catch (IOException) { message.Text = L("Choose a new writable file.", "اختر ملفًا جديدًا قابلاً للكتابة."); }
            catch (UnauthorizedAccessException) { message.Text = L("Access denied.", "رُفض الوصول."); }
        }
    }
}
