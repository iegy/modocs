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
        if (error is IOException || error is TimeoutException) {
            switch (error.Message) {
                case "PrinterUnavailable":
                case "PrinterFailed":
                case "PrintParentLost":
                case "PrintTimeout":
                case "EditorQueueTimeout":
                case "EngineTimeout":
                    code = error.Message;
                    break;
            }
        }
        journal.Write("error " + code);
    }

    internal void ExportDiagnosticReport(string destination) {
        using (var stream = new FileStream(destination, FileMode.CreateNew, FileAccess.Write))
        using (var writer = new StreamWriter(stream)) writer.Write(journal.Report());
    }

    void ExportErrorLog() {
        using (var dialog = new SaveFileDialog { Filter = "Log|*.log", FileName = "MoDocs-errors.log" }) {
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            try { ExportDiagnosticReport(dialog.FileName); }
            catch (IOException) { message.Text = L("Choose a new writable file.", "اختر ملفًا جديدًا قابلاً للكتابة."); }
            catch (UnauthorizedAccessException) { message.Text = L("Access denied.", "رُفض الوصول."); }
        }
    }
}
