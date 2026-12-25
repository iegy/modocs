using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;

// Mo Automation: pick files, say or pick the steps, press Start. Recipes are data, never scripts.
internal sealed class AutomationPage : ToolPage
{
    readonly List<string> files = new List<string>();
    List<Dictionary<string, object>> tools = new List<Dictionary<string, object>>(), saved = new List<Dictionary<string, object>>(), ready = new List<Dictionary<string, object>>(),
        history = new List<Dictionary<string, object>>(), watching = new List<Dictionary<string, object>>(), rows;
    readonly List<Dictionary<string, object>> steps = new List<Dictionary<string, object>>();
    List<string> phrases = new List<string>();
    string sentence = "", output, recipeId, recipeName = "";
    int opened = -1;

    internal AutomationPage(IToolHost host, string[] start) : base(host) { files.AddRange(start); }
    internal override string Title { get { return T("Mo Automation", "أتمتة مو"); } }
    internal override bool Take(string[] more) { files.AddRange(more.Where(m => File.Exists(m) && !files.Contains(m))); rows = null; Rebuild(); return true; }
    internal override async void Start() { await Load(); }

    async Task Load() {
        await Work(T("Preparing…", "جارٍ التجهيز…"), async (p, c) => {
            tools = Reply.Rows((await host.Tools.Manifest())["tools"]);
            Recipes(await host.Tools.Api("auto.recipes"));
            phrases = Reply.Words((await host.Tools.Api("auto.phrases")).Get(host.Arabic ? "ar" : "en"));
            history = Reply.Rows((await host.Tools.Api("auto.history")).Get("items"));
            watching = Reply.Rows((await host.Tools.Api("auto.watch")).Get("items"));
        });
        if (!IsDisposed) Rebuild();
    }
    void Recipes(Dictionary<string, object> reply) { saved = Reply.Rows(reply.Get("items")); ready = Reply.Rows(reply.Get("ready")); }
    Dictionary<string, object> Tool(string key) { return tools.FirstOrDefault(t => t.Text("key") == key) ?? new Dictionary<string, object>(); }

    void Use(IEnumerable<Dictionary<string, object>> list, string id, string name) {
        steps.Clear(); rows = null; opened = -1; recipeId = id; recipeName = name;
        foreach (var step in list) { var copy = new Dictionary<string, object>(step); if (step.ContainsKey("params")) copy["params"] = new Dictionary<string, object>(Reply.Map(step["params"])); steps.Add(copy); }
        Rebuild();
    }

    object Recipe() {
        var recipe = new Dictionary<string, object> { { "name", recipeName == "" ? Title : recipeName }, { "steps", steps } };
        if (recipeId != null) recipe["id"] = recipeId;
        return recipe;
    }

    protected override void Build(TableLayoutPanel page) {
        page.Controls.Add(Text(Title, 19, true));
        page.Controls.Add(Heading("1. " + T("Files", "الملفات")));
        page.Controls.Add(Row(Inline(files.Count == 0 ? T("None chosen", "لم يتم الاختيار") : files.Count == 1 ? Path.GetFileName(files[0]) : T(files.Count + " files", "عدد الملفات: " + files.Count)),
            Button(T("Add files…", "إضافة ملفات…"), delegate { Take(PickFiles(null)); }, "autoAdd"), Button(T("Clear", "مسح"), delegate { files.Clear(); rows = null; Rebuild(); }, "autoClear")));

        page.Controls.Add(Heading("2. " + T("What should happen?", "ماذا تريد أن يحدث؟")));
        var field = Input(sentence, T("Describe it", "اكتبه بكلماتك"), 520); field.Name = "autoSentence"; field.TextChanged += delegate { sentence = field.Text; };
        EventHandler understand = async delegate { await Understand(); };
        field.KeyDown += delegate(object sender, KeyEventArgs e) { if (e.KeyCode == Keys.Enter) { e.SuppressKeyPress = true; understand(sender, e); } };
        page.Controls.Add(Row(field, Button(T("Make the steps", "جهّز الخطوات"), understand, "autoUnderstand")));
        if (phrases.Count > 0) page.Controls.Add(Text(T("For example: ", "مثال: ") + phrases[0]));
        var choices = Row(Inline(T("Or start from:", "أو ابدأ من:")));
        foreach (var recipe in saved) {
            var item = recipe;
            choices.Controls.Add(Button("★ " + item.Text("name"), delegate { Use(Reply.Rows(item["steps"]), item.Text("id"), item.Text("name")); }));
        }
        foreach (var recipe in ready) {
            var item = recipe;
            choices.Controls.Add(Button(item.Label(host.Arabic), delegate { Use(Reply.Rows(item["steps"]), null, item.Label(host.Arabic)); }, "ready." + item.Text("key")));
        }
        page.Controls.Add(choices);
        BuildSteps(page);

        page.Controls.Add(Heading("3. " + T("Save the results in", "حفظ النتائج في")));
        page.Controls.Add(Row(Inline(output ?? T("A new “MoDocs results” folder beside the first file", "مجلد جديد باسم «MoDocs results» بجانب أول ملف")),
            Button(T("Choose a folder…", "اختر مجلدًا…"), delegate { output = PickFolder(T("Results", "النتائج")) ?? output; Rebuild(); }, "autoOutput")));
        page.Controls.Add(Row(Button(T("Start", "ابدأ"), async delegate { await Run(null); }, "autoRun", true),
            Button(T("Preview first", "معاينة أولًا"), async delegate { await Preview(); }, "autoPreview"),
            Button(T("Save this recipe…", "احفظ هذه الوصفة…"), async delegate { await Save(); }, "autoSave"),
            Button(T("Run by itself on a folder…", "شغّلها تلقائيًا على مجلد…"), async delegate { await Watch(); }, "autoWatch")));
        if (rows != null) {
            var list = List(240, T("File", "الملف"), 40, T("Result", "النتيجة"), 60); list.Name = "autoRows"; list.AccessibleName = T("Results", "النتائج");
            foreach (var row in rows.Take(5000)) {
                bool bad = row.Text("en") != "";
                var made = Reply.Words(row.Get("outputs"));
                list.Items.Add(new ListViewItem(new[] { Path.GetFileName(row.Text("file")), bad ? "!  " + row.Label(host.Arabic) : made.Count > 0 ? "✓  " + String.Join("، ", made.Select(Path.GetFileName)) : row.Text("result") }) { Tag = made.FirstOrDefault() });
            }
            page.Controls.Add(list);
            page.Controls.Add(Row(Button(T("Show in folder", "إظهار في المجلد"), delegate {
                string first = rows.SelectMany(r => Reply.Words(r.Get("outputs"))).FirstOrDefault(); if (first != null) host.Reveal(first); }, "autoReveal")));
        }
        BuildWatching(page);
        var open = history.Where(h => h.Text("state") == "interrupted" || h.Text("state") == "partly" || h.Text("state") == "cancelled").Take(5).ToList();
        if (open.Count > 0) page.Controls.Add(Heading(T("Not finished", "لم تكتمل")));
        foreach (var item in open) {
            var run = item;
            page.Controls.Add(Row(Inline(run.Text("name") + "  " + run.Number("done") + " / " + run.Number("total")), Button(T("Continue", "أكمل"), async delegate { await Run(run.Text("id")); })));
        }
    }

    void BuildSteps(TableLayoutPanel page) {
        for (int i = 0; i < steps.Count; i++) {
            int at = i;
            var step = steps[i];
            if (step.ContainsKey("if")) {
                page.Controls.Add(Row(Inline((i + 1) + ".  " + T("Only for some files (condition)", "لبعض الملفات فقط (شرط)")), Button(T("Remove", "إزالة"), delegate { steps.RemoveAt(at); Rebuild(); })));
                continue;
            }
            var tool = Tool(step.Text("op"));
            var options = Reply.Rows(tool.Get("params"));
            var row = Row(Inline((i + 1) + ".  " + tool.Label(host.Arabic)));
            if (options.Count > 0) row.Controls.Add(Button(opened == at ? T("Hide options", "إخفاء الخيارات") : T("Options", "الخيارات"), delegate { opened = opened == at ? -1 : at; Rebuild(); }, "stepOptions" + at));
            if (i > 0) row.Controls.Add(Button(T("Move up", "لأعلى"), delegate { steps.RemoveAt(at); steps.Insert(at - 1, step); opened = -1; Rebuild(); }));
            row.Controls.Add(Button(T("Remove", "إزالة"), delegate { steps.RemoveAt(at); opened = -1; Rebuild(); }, "stepRemove" + at));
            page.Controls.Add(row);
            if (opened != at) continue;
            if (!step.ContainsKey("params")) step["params"] = new Dictionary<string, object>();
            var values = Reply.Map(step["params"]);
            foreach (var option in options) {
                if (!values.ContainsKey(option.Text("name"))) values[option.Text("name")] = option.Get("default");
                page.Controls.Add(Field(option, values));
            }
        }
        var usable = tools.Where(t => t.Text("mode") != "report" && Reply.Words(t["inputs"]).Count > 0).ToList();
        if (usable.Count == 0) return;
        var add = Choice(T("Add a step", "أضف خطوة"), new[] { T("Add a step…", "أضف خطوة…") }.Concat(usable.Select(t => t.Label(host.Arabic))), 0, 320); add.Name = "autoStep";
        add.SelectionChangeCommitted += delegate { if (add.SelectedIndex > 0) { steps.Add(new Dictionary<string, object> { { "op", usable[add.SelectedIndex - 1].Text("key") } }); BeginInvoke((Action)Rebuild); } };
        page.Controls.Add(Row(add));
    }

    void BuildWatching(TableLayoutPanel page) {
        if (watching.Count == 0) return;
        page.Controls.Add(Heading(T("Working by themselves while MoDocs is open", "تعمل تلقائيًا أثناء فتح MoDocs")));
        foreach (var item in watching) {
            string id = item.Text("id");
            page.Controls.Add(Row(Inline(item.Text("name") + "  ←  " + item.Text("folder") + "  (✓ " + item.Number("done") + (item.Number("failed") > 0 ? "  ! " + item.Number("failed") : "") + ")"),
                Button(T("Stop", "إيقاف"), async delegate { await Work(T("Stopping…", "جارٍ الإيقاف…"), async (p, c) => { watching = Reply.Rows((await host.Tools.Api("auto.watch", new { stop = id }, p, c)).Get("items")); }); Rebuild(); })));
        }
    }

    async Task Understand() {
        var found = new Dictionary<string, object>();
        if (!await Work(T("Reading…", "جارٍ الفهم…"), async (p, c) => {
            found = await host.Tools.Api("auto.understand", new { text = sentence, kinds = files.Select(f => Path.GetExtension(f).ToLowerInvariant()).Distinct().ToArray() }, p, c); })) return;
        var unknown = Reply.Words(found.Get("unknown"));
        Use(Reply.Rows(found.Get("steps")), null, sentence.Length > 60 ? sentence.Substring(0, 60) : sentence);
        if (unknown.Count > 0) Say(T("Not understood, so left out: ", "لم أفهم هذا الجزء فتركته: ") + String.Join("، ", unknown), true);
    }

    string Place() {
        if (output != null) return output;
        return files.Count == 0 ? null : Path.Combine(Path.GetDirectoryName(files[0]), "MoDocs results");
    }

    bool Ready() {
        if (files.Count == 0) { Say(T("Add at least one file.", "أضف ملفًا واحدًا على الأقل."), true); return false; }
        if (steps.Count == 0) { Say(T("Add at least one step.", "أضف خطوة واحدة على الأقل."), true); return false; }
        return true;
    }

    async Task Preview() {
        if (!Ready()) return;
        if (await Work(T("Checking…", "جارٍ الفحص…"), async (p, c) => { rows = Reply.Rows((await host.Tools.Api("auto.preview", new { recipe = Recipe(), files = files.ToArray(), output = Path.GetDirectoryName(files[0]) }, p, c)).Get("rows")); })) {
            Rebuild(); Say(T("Preview only. Nothing was written.", "معاينة فقط. لم يُكتب أي ملف."), false);
        }
    }

    internal async Task Run(string resume) {
        if (resume == null && !Ready()) return;
        var secrets = new Dictionary<string, object>();
        if (resume == null) foreach (var step in steps) {
            foreach (var option in Reply.Rows(Tool(step.Text("op")).Get("params")).Where(o => o.Text("name") == "password" && o.Flag("required"))) {
                if (Reply.Map(step.Get("params")).Text("password") != "") continue;
                string word = Ask(Title, Tool(step.Text("op")).Label(host.Arabic) + ": " + option.Label(host.Arabic), "", false, true);
                if (word == null) return;
                secrets[step.Text("op")] = new { password = word };
            }
        }
        Dictionary<string, object> report = null;
        bool done = await Work(T("Working…", "جارٍ التنفيذ…"), async (p, c) => {
            report = await (resume != null ? host.Tools.Api("auto.resume", new { id = resume }, p, c) :
                host.Tools.Api("auto.run", new { recipe = Recipe(), files = files.ToArray(), output = Place(), secrets }, p, c));
        });
        if (IsDisposed) return;
        if (done) rows = Reply.Rows(report.Get("rows"));
        try { history = Reply.Rows((await host.Tools.Api("auto.history")).Get("items")); } catch (IOException) { } catch (ToolFailure) { }
        Rebuild();
        if (!done) return; // stopped: the page now offers to continue
        var trouble = rows.FirstOrDefault(r => r.Text("en") != "");
        Say((trouble == null ? "" : trouble.Label(host.Arabic) + "  ") + T(report.Number("done") + " of " + report.Number("total") + " files finished.", "اكتمل " + report.Number("done") + " من " + report.Number("total") + " ملف."), report.Number("done") < report.Number("total"));
    }

    async Task Save() {
        if (steps.Count == 0) { Say(T("Add at least one step.", "أضف خطوة واحدة على الأقل."), true); return; }
        string name = Ask(Title, T("Name of the recipe", "اسم الوصفة"), recipeName);
        if (name == null) return;
        recipeName = name;
        if (!await Work(T("Saving…", "جارٍ الحفظ…"), async (p, c) => {
            recipeId = Reply.Map((await host.Tools.Api("auto.save", new { recipe = Recipe() }, p, c)).Get("recipe")).Text("id");
            Recipes(await host.Tools.Api("auto.recipes")); })) return;
        Rebuild(); Say(T("Saved. Passwords are never stored in a recipe.", "تم الحفظ. كلمات السر لا تُحفظ أبدًا داخل الوصفة."), false);
    }

    async Task Watch() {
        if (steps.Count == 0) { Say(T("Add at least one step.", "أضف خطوة واحدة على الأقل."), true); return; }
        string folder = PickFolder(T("Folder to watch for new files", "المجلد الذي ستُراقَب ملفاته الجديدة")); if (folder == null) return;
        string results = PickFolder(T("Folder for the results", "مجلد النتائج")); if (results == null) return;
        if (await Work(T("Starting…", "جارٍ البدء…"), async (p, c) => { watching = Reply.Rows((await host.Tools.Api("auto.watch", new { recipe = Recipe(), folder, output = results }, p, c)).Get("items")); })) Rebuild();
    }
}
