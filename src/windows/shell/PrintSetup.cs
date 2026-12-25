using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Printing;
using System.Linq;
using System.Text.RegularExpressions;
using System.Windows.Forms;

// Page choices such as “2,5-7”, in the order they are written. Arabic digits and commas work too.
internal static class PageChoice
{
    internal static int[] Parse(string text, int count) {
        var western = new string((text ?? "").Select(c => c >= '٠' && c <= '٩' ? (char)(c - '٠' + '0') : c == '،' || c == '؛' || c == ';' ? ',' : c == '–' ? '-' : c)
            .Where(c => c != '\u200e' && c != '\u200f').ToArray());
        var pages = new List<int>();
        foreach (string part in western.Split(',')) {
            var match = Regex.Match(part, @"^\s*(\d{1,6})\s*(?:-\s*(\d{1,6})\s*)?$");
            if (!match.Success) return null;
            int first = Int32.Parse(match.Groups[1].Value), last = match.Groups[2].Success ? Int32.Parse(match.Groups[2].Value) : first;
            if (first < 1 || last < first || last > count) return null;
            pages.AddRange(Enumerable.Range(first - 1, last - first + 1));
        }
        return pages.ToArray();
    }
}

// Printer, copies and pages in one small window in the interface language.
internal static class PrintSetup
{
    internal static bool Ask(PdfPrintDocument document, IWin32Window owner, Func<string, string> label, bool rtl, Color canvas, Color card, Color ink) {
        using (var box = new Form { Name = "MoDocsPrint", Text = label("Print"), Font = new Font("Segoe UI", 10), FormBorderStyle = FormBorderStyle.FixedDialog, MinimizeBox = false, MaximizeBox = false,
            StartPosition = owner == null ? FormStartPosition.CenterScreen : FormStartPosition.CenterParent, ShowInTaskbar = owner == null, BackColor = canvas, ForeColor = ink, RightToLeft = rtl ? RightToLeft.Yes : RightToLeft.No,
            RightToLeftLayout = rtl, AutoScaleMode = AutoScaleMode.Dpi, AutoScaleDimensions = new SizeF(96, 96), ClientSize = new Size(470, 316) }) {
            var grid = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(16), ColumnCount = 2 };
            grid.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize)); grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            Func<string, Label> text = key => new Label { Text = label(key), AutoSize = true, Anchor = AnchorStyles.Left, Margin = new Padding(3, 8, 10, 3) };
            var printer = new ComboBox { Name = "printer", AccessibleName = label("Printer"), DropDownStyle = ComboBoxStyle.DropDownList, Dock = DockStyle.Fill, BackColor = card, ForeColor = ink, Margin = new Padding(3, 5, 3, 5) };
            foreach (string name in PrinterSettings.InstalledPrinters) printer.Items.Add(name);
            printer.SelectedItem = document.PrinterSettings.PrinterName;
            var copies = new NumericUpDown { Name = "copies", AccessibleName = label("Copies"), Minimum = 1, Maximum = 999, Value = Math.Max((short)1, document.PrinterSettings.Copies), Width = 80, BackColor = card, ForeColor = ink };
            var all = new RadioButton { Name = "allPages", Text = String.Format(label("All pages ({0})"), document.PageCount), Checked = true, AutoSize = true };
            var some = new RadioButton { Name = "somePages", Text = label("Only these pages"), AutoSize = true };
            var range = new TextBox { Name = "pageRange", AccessibleName = label("Only these pages"), Dock = DockStyle.Fill, BackColor = card, ForeColor = ink };
            range.TextChanged += delegate { if (range.TextLength > 0) some.Checked = true; };
            var problem = new Label { Name = "rangeProblem", AutoSize = true, MaximumSize = new Size(430, 0), Text = label("For example 3-7 or 2,5-7"), Margin = new Padding(3, 4, 3, 8) };
            var print = Command(label("Print"), "printNow", card, ink); var cancel = Command(label("Cancel"), "cancelPrint", card, ink); cancel.DialogResult = DialogResult.Cancel;
            var more = Command(label("Printer options…"), "printerOptions", card, ink);
            more.Click += delegate {
                if (printer.SelectedItem != null) document.PrinterSettings.PrinterName = (string)printer.SelectedItem;
                document.PrinterSettings.Copies = (short)copies.Value;
                using (var native = new PrintDialog { Document = document, UseEXDialog = true })
                    if (native.ShowDialog(box) == DialogResult.OK) { printer.SelectedItem = document.PrinterSettings.PrinterName; copies.Value = Math.Max((short)1, document.PrinterSettings.Copies); }
            };
            print.Click += delegate {
                int[] pages = some.Checked ? PageChoice.Parse(range.Text, document.PageCount) : Enumerable.Range(0, document.PageCount).ToArray();
                if (pages == null) {
                    problem.Text = problem.AccessibleName = String.Format(label("Write pages between 1 and {0}, for example 3-7 or 2,5-7."), document.PageCount);
                    problem.ForeColor = SystemInformation.HighContrast ? ink : WorkspaceTheme.ReadableAccent(Color.Firebrick, canvas);
                    range.Focus(); range.SelectAll();
                    return;
                }
                document.PrinterSettings.PrinterName = Convert.ToString(printer.SelectedItem);
                if (!document.PrinterSettings.IsValid) { problem.Text = label("No printer is available. Check Windows printer settings."); return; }
                document.PrinterSettings.Copies = (short)copies.Value;
                document.Selection = pages;
                box.DialogResult = DialogResult.OK;
            };
            grid.Controls.Add(text("Printer"), 0, 0); grid.Controls.Add(printer, 1, 0);
            grid.Controls.Add(text("Copies"), 0, 1); grid.Controls.Add(copies, 1, 1);
            grid.Controls.Add(all, 0, 2); grid.SetColumnSpan(all, 2);
            grid.Controls.Add(some, 0, 3); grid.Controls.Add(range, 1, 3);
            grid.Controls.Add(problem, 0, 4); grid.SetColumnSpan(problem, 2);
            var actions = new FlowLayoutPanel { AutoSize = true, Dock = DockStyle.Fill, WrapContents = false };
            actions.Controls.AddRange(new Control[] { print, cancel, more });
            grid.Controls.Add(actions, 0, 5); grid.SetColumnSpan(actions, 2);
            box.Controls.Add(grid);
            box.AcceptButton = print; box.CancelButton = cancel;
            return box.ShowDialog(owner) == DialogResult.OK;
        }
    }

    static Button Command(string text, string name, Color card, Color ink) {
        return new Button { Text = text, AccessibleName = text, Name = name, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, FlatStyle = FlatStyle.Flat, BackColor = card, ForeColor = ink, Padding = new Padding(12, 5, 12, 5) };
    }
}
