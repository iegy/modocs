using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

// What a tool page needs from the workspace. The shell implements it; so does the preview used in development.
internal interface IToolHost
{
    bool Arabic { get; }
    bool HighContrast { get; }
    Color Canvas { get; }
    Color Card { get; }
    Color Ink { get; }
    Color Accent { get; }
    Color Outline { get; }
    Color Selection { get; }
    ToolClient Tools { get; }
    Task OpenFile(string path);
    bool CanOpen(string path);
    void Reveal(string path);
    void ShowPage(string name, string[] files);
}

// Base of every tool page that lives in a workspace tab: one heading, one column, large plain controls.
internal abstract class ToolPage : Panel
{
    protected readonly IToolHost host;
    protected readonly Panel body = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(26, 16, 26, 20) };
    readonly Label status = new Label { Dock = DockStyle.Fill, AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft, UseMnemonic = false };
    readonly ProgressBar bar = new ProgressBar { Dock = DockStyle.Fill, Maximum = 1000, Margin = new Padding(3, 8, 3, 8) };
    readonly TableLayoutPanel footer = new TableLayoutPanel { Dock = DockStyle.Bottom, ColumnCount = 3, RowCount = 1, AutoSize = true, Visible = false, Padding = new Padding(20, 4, 20, 4) };
    readonly ToolTip tips = new ToolTip { AutoPopDelay = 15000 };
    Button stop;
    CancellationTokenSource running;
    bool failed;

    protected ToolPage(IToolHost host) {
        this.host = host;
        Dock = DockStyle.Fill;
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 65));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 35));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        Controls.Add(body); Controls.Add(footer);
    }

    internal abstract string Title { get; }
    internal virtual bool Dirty { get { return false; } }
    internal virtual bool Working { get { return running != null; } }
    // Called for files dropped on the page or sent to it from another tab. False means the shell should open them.
    internal virtual bool Take(string[] files) { return false; }
    internal virtual Task<bool> Leave() { if (running != null) running.Cancel(); return Task.FromResult(true); }
    protected abstract void Build(TableLayoutPanel page);
    // First load of data after the page is on screen.
    internal virtual void Start() { }

    protected string T(string english, string arabic) { return host.Arabic ? arabic : english; }
    protected int Px(int value) { return (int)Math.Round(value * DeviceDpi / 96f); }

    // Theme, language and page changes all rebuild the page from its own state.
    internal void Rebuild() {
        SuspendLayout(); body.SuspendLayout();
        var scroll = body.AutoScrollPosition;
        while (body.Controls.Count > 0) body.Controls[0].Dispose();
        RightToLeft = host.Arabic ? RightToLeft.Yes : RightToLeft.No;
        BackColor = body.BackColor = host.Canvas; ForeColor = host.Ink;
        footer.BackColor = host.Card;
        bar.RightToLeftLayout = host.Arabic;
        footer.Controls.Clear();
        if (stop != null) stop.Dispose();
        stop = Button(T("Stop", "إيقاف"), delegate { if (running != null) running.Cancel(); }, "stop");
        stop.Visible = running != null;
        footer.Controls.Add(status, 0, 0); footer.Controls.Add(bar, 1, 0); footer.Controls.Add(stop, 2, 0);
        var page = Stack();
        page.Dock = DockStyle.Top;
        // One layout at the end instead of one for every control that is added.
        page.SuspendLayout();
        Build(page);
        page.ResumeLayout(false);
        body.Controls.Add(page);
        body.AutoScrollPosition = new Point(-scroll.X, -scroll.Y);
        body.ResumeLayout(true); ResumeLayout(true);
    }

    // Runs one operation at a time with progress, Stop and a plain message when it fails.
    protected async Task<bool> Work(string title, Func<Action<double, string>, CancellationToken, Task> work) {
        if (running != null) return false;
        running = new CancellationTokenSource();
        Say(title, false);
        bar.Value = 0; ShowBar(true);
        try {
            await work(delegate(double fraction, string note) {
                if (IsDisposed) return;
                bar.Value = Math.Max(0, Math.Min(1000, (int)(fraction * 1000)));
                Say(String.IsNullOrEmpty(note) ? title : title + "  " + note, false);
            }, running.Token);
            if (!IsDisposed && !failed) Say("", false);
            return true;
        }
        catch (ToolFailure failure) { Say(host.Arabic ? failure.Arabic : failure.English, !failure.Cancelled); }
        catch (IOException) { Say(T("The tool stopped unexpectedly. Your files were not changed. Try again.", "توقفت الأداة فجأة. ملفاتك لم تتغير. حاول مرة أخرى."), true); }
        catch (ObjectDisposedException) { }
        finally {
            running.Dispose(); running = null;
            if (!IsDisposed) { ShowBar(false); footer.Visible = status.Text.Length > 0; }
        }
        return false;
    }

    void ShowBar(bool visible) {
        bar.Visible = stop.Visible = visible;
        footer.ColumnStyles[0].Width = visible ? 65 : 100;
        footer.ColumnStyles[1].Width = visible ? 35 : 0;
    }

    protected void Say(string text, bool problem) {
        if (IsDisposed) return;
        failed = problem;
        status.Text = status.AccessibleName = text;
        status.ForeColor = problem && !host.HighContrast ? WorkspaceTheme.ReadableAccent(Color.Firebrick, host.Card) : host.Ink;
        footer.Visible = text.Length > 0 || running != null;
        tips.SetToolTip(status, text);
    }

    // ----- small building blocks -----
    protected static TableLayoutPanel Stack() {
        var stack = new TableLayoutPanel { AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, ColumnCount = 1, Dock = DockStyle.Fill,
            GrowStyle = TableLayoutPanelGrowStyle.AddRows, Margin = Padding.Empty };
        stack.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        return stack;
    }

    protected static FlowLayoutPanel Row(params Control[] items) {
        var row = new FlowLayoutPanel { AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Dock = DockStyle.Fill, WrapContents = true, Margin = new Padding(0, 2, 0, 4) };
        row.Controls.AddRange(items);
        return row;
    }

    // Gives one control all the height the rows above it leave free. The page itself does not scroll.
    protected void FillHeight(TableLayoutPanel stack, Control main, Action after, params Control[] above) {
        Action fit = delegate {
            if (main.IsDisposed) return;
            int height = Math.Max(Px(220), body.ClientSize.Height - above.Sum(c => c.Height + c.Margin.Vertical) - body.Padding.Vertical - Px(10));
            if (main.Height != height) { main.Height = height; stack.PerformLayout(); }
            if (after != null) after();
        };
        // The rows above wrap when the window narrows, so measure after each layout has settled.
        EventHandler sized = delegate { if (IsHandleCreated) BeginInvoke(fit); };
        body.SizeChanged += sized;
        foreach (var row in above) row.SizeChanged += sized;
        main.Disposed += delegate { body.SizeChanged -= sized; };
        fit(); sized(null, null);
    }

    protected Label Text(string text, float size = 0, bool bold = false, Color? color = null) {
        var label = new WrapLabel { Text = text, Dock = DockStyle.Top, Margin = new Padding(3, 3, 3, 3), UseMnemonic = false,
            ForeColor = color ?? host.Ink, TextAlign = ContentAlignment.MiddleLeft }; // Windows mirrors this for Arabic.
        if (size > 0 || bold) label.Font = new Font("Segoe UI", size > 0 ? size : 10, bold ? FontStyle.Bold : FontStyle.Regular);
        return label;
    }

    protected Label Heading(string text) {
        var label = Text(text, 12.5f, true);
        label.Margin = new Padding(3, 14, 3, 4);
        label.AccessibleRole = AccessibleRole.StaticText;
        return label;
    }

    protected Label Inline(string text) {
        return new Label { Text = text, AutoSize = true, UseMnemonic = false, Anchor = AnchorStyles.Left | AnchorStyles.Right, Margin = new Padding(3, 8, 6, 3), ForeColor = host.Ink };
    }

    protected Button Button(string text, EventHandler click, string name = null, bool primary = false, string tip = null) {
        var button = new Button { Text = text, Name = name ?? "", AccessibleName = text, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, UseMnemonic = false,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(3), Padding = primary ? new Padding(22, 7, 22, 7) : new Padding(12, 5, 12, 5),
            BackColor = primary && !host.HighContrast ? host.Accent : host.Card, ForeColor = primary && !host.HighContrast ? Readable(host.Accent) : host.Ink };
        if (primary) button.Font = new Font("Segoe UI", 11, FontStyle.Bold);
        button.FlatAppearance.BorderColor = primary ? host.Accent : host.Outline;
        if (tip != null) { tips.SetToolTip(button, tip); button.AccessibleDescription = tip; }
        if (click != null) button.Click += click;
        return button;
    }

    static Color Readable(Color background) {
        return WorkspaceTheme.Contrast(Color.White, background) >= 4 ? Color.White : Color.Black;
    }

    protected TextBox Input(string text, string label, int width = 300, bool secret = false) {
        return new TextBox { Text = text, AccessibleName = label, Width = Px(width), BackColor = host.Card, ForeColor = host.Ink, BorderStyle = BorderStyle.FixedSingle,
            UseSystemPasswordChar = secret, Margin = new Padding(3, 5, 3, 5) };
    }

    protected ComboBox Choice(string label, IEnumerable<string> items, int selected, int width = 300) {
        var box = new ComboBox { AccessibleName = label, DropDownStyle = ComboBoxStyle.DropDownList, Width = Px(width), BackColor = host.Card, ForeColor = host.Ink,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(3, 5, 3, 5) };
        box.Items.AddRange(items.Cast<object>().ToArray());
        if (box.Items.Count > 0) box.SelectedIndex = Math.Max(0, Math.Min(selected, box.Items.Count - 1));
        return box;
    }

    protected CheckBox Check(string text, bool value) {
        return new CheckBox { Text = text, Checked = value, AutoSize = true, ForeColor = host.Ink, UseMnemonic = false, Margin = new Padding(3, 5, 3, 5) };
    }

    protected ListView List(int height, params object[] columns) {
        var list = new ListView { View = View.Details, FullRowSelect = true, HideSelection = false, Dock = DockStyle.Top, Height = Px(height), BackColor = host.Card,
            ForeColor = host.Ink, BorderStyle = BorderStyle.FixedSingle, RightToLeftLayout = host.Arabic, ShowItemToolTips = true, Margin = new Padding(3), HeaderStyle = ColumnHeaderStyle.Nonclickable };
        for (int i = 0; i < columns.Length; i += 2) list.Columns.Add((string)columns[i], 100);
        if (host.Card.GetBrightness() < 0.5 && !host.HighContrast) {
            // Windows always draws a white header.
            list.OwnerDraw = true;
            list.DrawItem += delegate(object sender, DrawListViewItemEventArgs e) { e.DrawDefault = true; };
            list.DrawSubItem += delegate(object sender, DrawListViewSubItemEventArgs e) { e.DrawDefault = true; };
            list.DrawColumnHeader += delegate(object sender, DrawListViewColumnHeaderEventArgs e) {
                using (var fill = new SolidBrush(host.Canvas)) e.Graphics.FillRectangle(fill, e.Bounds);
                using (var pen = new Pen(host.Outline)) e.Graphics.DrawLine(pen, e.Bounds.Left, e.Bounds.Bottom - 1, e.Bounds.Right, e.Bounds.Bottom - 1);
                TextRenderer.DrawText(e.Graphics, e.Header.Text, list.Font, Rectangle.Inflate(e.Bounds, -6, 0), host.Ink, TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            };
        }
        Action fit = delegate {
            int room = list.ClientSize.Width - 4;
            for (int i = 0; i < list.Columns.Count; i++) list.Columns[i].Width = Math.Max(40, room * (int)columns[i * 2 + 1] / 100);
        };
        list.SizeChanged += delegate { fit(); };
        list.HandleCreated += delegate { fit(); };
        return list;
    }

    protected Panel DropBox(string text, EventHandler click, int height = 96) {
        var box = new Panel { Dock = DockStyle.Top, Height = Px(height), BackColor = host.Card, Margin = new Padding(3), Cursor = Cursors.Hand, TabStop = false };
        box.Paint += delegate(object sender, PaintEventArgs e) {
            using (var pen = new Pen(host.Accent, 1.6f) { DashStyle = System.Drawing.Drawing2D.DashStyle.Dash })
                e.Graphics.DrawRectangle(pen, 3, 3, box.Width - 7, box.Height - 7);
            TextRenderer.DrawText(e.Graphics, text, Font, new Rectangle(12, 8, box.Width - 24, box.Height - 16), host.Ink,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix |
                (host.Arabic ? TextFormatFlags.RightToLeft : 0));
        };
        box.Resize += delegate { box.Invalidate(); };
        box.Click += click;
        return box;
    }

    // Asks for one line or a short text. Null means the person changed their mind.
    protected string Ask(string title, string label, string text = "", bool multiline = false, bool secret = false) {
        using (var box = new Form { Text = title, Font = Font, StartPosition = FormStartPosition.CenterParent, BackColor = host.Canvas, ForeColor = host.Ink, ShowInTaskbar = false,
            RightToLeft = RightToLeft, RightToLeftLayout = host.Arabic, MinimizeBox = false, MaximizeBox = false, FormBorderStyle = FormBorderStyle.FixedDialog, ClientSize = new Size(Px(430), Px(multiline ? 240 : 160)) }) {
            var layout = Stack(); layout.Dock = DockStyle.Fill; layout.Padding = new Padding(14); layout.AutoSize = false;
            var field = Input(text, label, 390, secret); field.Dock = DockStyle.Top; field.Name = "answer";
            if (multiline) { field.Multiline = true; field.AcceptsReturn = true; field.Height = Px(104); field.ScrollBars = ScrollBars.Vertical; }
            var ok = Button(T("OK", "موافق"), null, "ok"); ok.DialogResult = DialogResult.OK;
            var cancel = Button(T("Cancel", "إلغاء"), null, "cancel"); cancel.DialogResult = DialogResult.Cancel;
            layout.Controls.Add(Text(label)); layout.Controls.Add(field); layout.Controls.Add(Row(ok, cancel));
            box.Controls.Add(layout); if (!multiline) box.AcceptButton = ok; box.CancelButton = cancel;
            box.Shown += delegate { field.Focus(); };
            return box.ShowDialog(FindForm()) == DialogResult.OK ? field.Text : null;
        }
    }

    // One labelled control for one declared tool option, kept in step with the values map.
    protected Control Field(Dictionary<string, object> option, Dictionary<string, object> values) {
        string name = option.Text("name"), label = option.Label(host.Arabic);
        object value = values.Get(name);
        switch (option.Text("type")) {
            case "bool":
                var check = Check(label, value is bool && (bool)value); check.Name = name;
                check.CheckedChanged += delegate { values[name] = check.Checked; };
                return Row(check);
            case "choice":
                var choices = ((System.Collections.IEnumerable)option["choices"]).Cast<object>().Select(Reply.Words).ToList();
                var box = Choice(label, choices.Select(c => c[host.Arabic ? 2 : 1]), choices.FindIndex(c => c[0] == Convert.ToString(value)), 260); box.Name = name;
                box.SelectedIndexChanged += delegate { values[name] = choices[box.SelectedIndex][0]; };
                return Row(Inline(label), box);
            case "int":
                var number = new NumericUpDown { Name = name, AccessibleName = label, Minimum = option.Get("min") == null ? 0 : Convert.ToDecimal(option["min"]),
                    Maximum = option.Get("max") == null ? 100000 : Convert.ToDecimal(option["max"]), Width = Px(90), BackColor = host.Card, ForeColor = host.Ink, Margin = new Padding(3, 5, 3, 5) };
                number.Value = Math.Max(number.Minimum, Math.Min(number.Maximum, Convert.ToDecimal(value)));
                number.ValueChanged += delegate { values[name] = (int)number.Value; };
                return Row(Inline(label), number);
            case "color":
                var swatch = Button(Convert.ToString(value), null, name);
                swatch.AccessibleName = label; swatch.BackColor = ColorTranslator.FromHtml(Convert.ToString(value)); swatch.ForeColor = swatch.BackColor.GetBrightness() > 0.55 ? Color.Black : Color.White;
                swatch.Click += delegate {
                    using (var dialog = new ColorDialog { Color = swatch.BackColor, FullOpen = true }) {
                        if (dialog.ShowDialog(FindForm()) != DialogResult.OK) return;
                        swatch.BackColor = dialog.Color; swatch.ForeColor = dialog.Color.GetBrightness() > 0.55 ? Color.Black : Color.White;
                        values[name] = swatch.Text = String.Format("#{0:X2}{1:X2}{2:X2}", dialog.Color.R, dialog.Color.G, dialog.Color.B);
                    }
                };
                return Row(Inline(label), swatch);
            case "file":
            case "folder":
                bool folder = option.Text("type") == "folder";
                var chosen = Inline(String.IsNullOrEmpty(Convert.ToString(value)) ? T("None chosen", "لم يتم الاختيار") : Path.GetFileName(Convert.ToString(value)));
                return Row(Inline(label), Button(T("Choose…", "اختر…"), delegate {
                    string path = folder ? PickFolder(label) : PickFiles(Reply.Words(option.Get("filter")), false, label).FirstOrDefault();
                    if (path == null) return;
                    values[name] = path; chosen.Text = Path.GetFileName(path);
                }, name), chosen);
            default:
                bool lines = option.Text("type") == "lines";
                var input = Input(Convert.ToString(value), label, option.Text("type") == "pages" ? 180 : 320, option.Text("type") == "password"); input.Name = name;
                if (lines) { input.Multiline = true; input.AcceptsReturn = true; input.Height = Px(74); input.ScrollBars = ScrollBars.Vertical; input.Text = Convert.ToString(value).Replace("\n", Environment.NewLine); }
                input.TextChanged += delegate { values[name] = input.Text; };
                var row = Row(Inline(label), input);
                if (option.Text("type") == "pages")
                    row.Controls.Add(Inline(option.Flag("required") ? T("for example 1-3, 7", "مثال: ‎1-3, 7‎") : T("for example 1-3, 7 — empty means all", "مثال: ‎1-3, 7‎ — اتركها فارغة لكل الصفحات")));
                return row;
        }
    }

    // The acceptance test answers a file dialog here. Windows' own dialogs do not take text from another program reliably.
    internal static string Prepared;
    protected static bool Answered(out string path) { path = Prepared; Prepared = null; return path != null; }

    protected string[] PickFiles(IEnumerable<string> extensions, bool many = true, string title = null) {
        string ready; if (Answered(out ready)) return new[] { ready };
        var masks = extensions == null ? new string[0] : extensions.Where(e => e != "*").Select(e => "*" + e).ToArray();
        using (var dialog = new OpenFileDialog { Multiselect = many, Title = title ?? T("Choose files", "اختر الملفات"),
            Filter = masks.Length == 0 ? T("All files", "كل الملفات") + "|*.*" : T("Suitable files", "الملفات المناسبة") + "|" + String.Join(";", masks) })
            return dialog.ShowDialog(FindForm()) == DialogResult.OK ? dialog.FileNames : new string[0];
    }

    protected string PickFolder(string title) {
        string ready; if (Answered(out ready)) return ready;
        using (var dialog = new FolderBrowserDialog { Description = title })
            return dialog.ShowDialog(FindForm()) == DialogResult.OK ? dialog.SelectedPath : null;
    }

    protected string PickTarget(string name, string extension) {
        string ready; if (Answered(out ready)) return ready;
        using (var dialog = new SaveFileDialog { FileName = name, DefaultExt = extension.TrimStart('.'), Filter = "*" + extension + "|*" + extension, OverwritePrompt = false }) {
            dialog.FileOk += delegate(object sender, System.ComponentModel.CancelEventArgs e) {
                if (!File.Exists(dialog.FileName)) return;
                e.Cancel = true;
                MessageBox.Show(FindForm(), T("Choose a new name, so the existing file stays as it is.", "اختر اسمًا جديدًا ليبقى الملف الموجود كما هو."), "MoDocs", MessageBoxButtons.OK,
                    MessageBoxIcon.Information, MessageBoxDefaultButton.Button1, host.Arabic ? MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign : 0);
            };
            return dialog.ShowDialog(FindForm()) == DialogResult.OK ? dialog.FileName : null;
        }
    }

    protected bool Confirm(string question) {
        return MessageBox.Show(FindForm(), question, "MoDocs", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2,
            host.Arabic ? MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign : 0) == DialogResult.Yes;
    }

    protected static string Size(long bytes, bool arabic) {
        return bytes >= 1L << 20 ? (bytes / 1048576.0).ToString("0.#") + (arabic ? " م.ب" : " MB") : Math.Max(1, bytes / 1024) + (arabic ? " ك.ب" : " KB");
    }

    protected override void Dispose(bool disposing) {
        if (disposing) { if (running != null) running.Cancel(); tips.Dispose(); }
        base.Dispose(disposing);
    }
}

// A label that takes the width it is given and grows downwards.
internal sealed class WrapLabel : Label
{
    protected override void OnSizeChanged(EventArgs e) {
        base.OnSizeChanged(e);
        int height = TextRenderer.MeasureText(Text, Font, new Size(Math.Max(20, Width), 0), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix).Height + 4;
        if (Height != height) Height = height;
    }
}

// A tool on the start page: what it does, in one line of title and up to two lines of plain explanation.
internal sealed class ToolCard : Button
{
    readonly string detail;
    readonly IToolHost host;
    readonly Color accent;
    bool hover;

    internal ToolCard(IToolHost host, string title, string detail, Color accent, Size size) {
        this.host = host; this.detail = detail;
        this.accent = host.HighContrast ? host.Ink : WorkspaceTheme.ReadableAccent(accent, host.Card);
        Text = AccessibleName = title; AccessibleDescription = detail; Size = size; Margin = new Padding(4);
        BackColor = host.Card; ForeColor = host.Ink; FlatStyle = FlatStyle.Flat; UseMnemonic = false;
        SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint, true);
    }

    protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { hover = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
    protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }

    protected override void OnPaint(PaintEventArgs e) {
        var g = e.Graphics;
        float scale = DeviceDpi / 96f;
        bool rtl = host.Arabic;
        g.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
        g.Clear(Parent == null ? host.Canvas : Parent.BackColor);
        using (var shape = WorkspaceStripRenderer.Rounded(new Rectangle(1, 1, Width - 3, Height - 3), 7 * scale))
        using (var fill = new SolidBrush(hover || Focused ? host.Selection : host.Card))
        using (var pen = new Pen(Focused ? accent : host.Outline, Focused ? 2 : 1)) {
            g.FillPath(fill, shape); g.DrawPath(pen, shape);
        }
        int inset = (int)(12 * scale), mark = (int)(4 * scale);
        using (var brush = new SolidBrush(accent)) g.FillRectangle(brush, rtl ? Width - mark - 3 : 3, inset, mark, Height - 2 * inset);
        var flags = TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis | (rtl ? TextFormatFlags.RightToLeft | TextFormatFlags.Right : TextFormatFlags.Left);
        int top = (int)(9 * scale), width = Width - 2 * inset - mark;
        int left = rtl ? inset : inset + mark;
        using (var bold = new Font(Font, FontStyle.Bold)) {
            TextRenderer.DrawText(g, Text, bold, new Rectangle(left, top, width, bold.Height + 2), ForeColor, flags | TextFormatFlags.SingleLine);
            top += bold.Height + 4;
        }
        using (var small = new Font("Segoe UI", 8.75f))
            TextRenderer.DrawText(g, detail, small, new Rectangle(left, top, width, Height - top - 6), ForeColor, flags | TextFormatFlags.WordBreak | TextFormatFlags.TextBoxControl);
    }
}
