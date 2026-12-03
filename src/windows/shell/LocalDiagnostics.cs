using System;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows.Forms;

internal sealed partial class Shell
{
    void RecordError(Exception error) {
        string code = error.GetType().Name;
        if (error is IOException && Regex.IsMatch(error.Message, @"\A[A-Za-z0-9_.]{1,100}@[A-Za-z0-9_]+\.py/[0-9]{1,6}\z"))
            code = error.Message;
        journal.Write("error " + code);
    }

    void ExportErrorLog() {

        using (var dialog = new SaveFileDialog { Filter = "Log|*.log", FileName = "MoDocs-errors.log" }) {
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            try { using (var stream = new FileStream(dialog.FileName, FileMode.CreateNew, FileAccess.Write))
                using (var writer = new StreamWriter(stream)) writer.Write(journal.Report()); }
            catch (IOException) { message.Text = L("Choose a new writable file.", "اختر ملفًا جديدًا قابلاً للكتابة."); }
            catch (UnauthorizedAccessException) { message.Text = L("Access denied.", "رُفض الوصول."); }
        }
    }
}
