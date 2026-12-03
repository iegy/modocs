using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static partial class HybridAcceptance
{
    const string SkippedRestore = "تعذرت استعادة بعض الملفات.";

    [STAThread] static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var scenario=args[0];
        var evidence=args[1];
        var fixtures=args[2];
        if(scenario=="localized-setup") {
            CheckLocalizedSetup(evidence,fixtures);
            return 0;
        }
        WorkspaceSettings.Write("Language","ar");
        WorkspaceSettings.Write("TabLayout","horizontal");
        WorkspaceSettings.Write("NavigationPanel","off");
        WorkspaceSettings.Write("PropertiesPanel","off");
        WorkspaceSettings.Write("RememberWorkspace","off");
        if(scenario=="protected-restore") PrepareProtectedRestore(evidence,fixtures);
        using(var shell=new Shell(uri=>{},"low")) {
            int result=0;
            shell.Shown+=async delegate {
                try {
                    if(scenario=="protected-restore") await CheckProtectedRestore(shell,evidence);
                    else if(scenario=="hybrid-layout") await CheckHybridLayout(shell,evidence,fixtures);
                    else throw new ArgumentException(scenario);
                } catch(Exception error) {
                    Console.Error.WriteLine(error);
                    Capture(shell,evidence,scenario+"-failure");
                    result=1;
                }
                shell.Close();
            };
            Application.Run(shell);
            return result;
        }
    }

    static IEnumerable<Control> Children(Control parent) {
        return parent.Controls.Cast<Control>().SelectMany(child=>new[]{child}.Concat(Children(child)));
    }

    static void Require(bool condition,string reason) {
        if(!condition) throw new InvalidOperationException(reason);
    }

    static async Task Wait(Func<bool> condition,string reason,int milliseconds=10000) {
        var timer=Stopwatch.StartNew();
        while(!condition() && timer.ElapsedMilliseconds<milliseconds) await Task.Delay(40);
        Require(condition(),reason);
    }

    static void Capture(Form window,string evidence,string name) {
        using(var bitmap=new Bitmap(window.Width,window.Height))
        using(var canvas=Graphics.FromImage(bitmap)) {
            canvas.CopyFromScreen(window.Location,Point.Empty,bitmap.Size);
            bitmap.Save(Path.Combine(evidence,name+".png"));
        }
    }

    static void TabMenu(Shell shell,string action) {
        var menu=Menu(shell,"التبويبات");
        menu.ShowDropDown();
        var item=menu.DropDownItems.Find(action,false).Single();
        Require(item.Enabled,"Available tab action "+action);
        item.PerformClick();
        menu.HideDropDown();
    }

    [DllImport("user32.dll")] static extern void keybd_event(byte key,byte scan,uint flags,UIntPtr extra);

    static void PrepareProtectedRestore(string evidence,string fixtures)
    {
        var safe = Path.Combine(evidence,"محضر مختلط 01.docx");
        var active = Path.Combine(evidence,"active-content.docx");
        var fixture = Path.Combine(fixtures,"writer.docx");
        File.Copy(fixture,safe);
        File.Copy(fixture,active);
        using (var archive = ZipFile.Open(active,ZipArchiveMode.Update))
        using (var entry = archive.CreateEntry("word/vbaProject.bin").Open()) entry.WriteByte(0);
        var linked = Path.Combine(evidence,"redirected","writer.docx");
        Require(File.Exists(linked) && (File.GetAttributes(Path.GetDirectoryName(linked)) & FileAttributes.ReparsePoint)!=0,
            "Restore fixture must include an existing DOCX behind a junction");
        WorkspaceSettings.Write("History","off");
        WorkspaceSettings.Write("RememberWorkspace","on");
        WorkspaceSettings.WritePaths("WorkspaceTabs",new[] {
            "--"+Path.Combine(evidence,"missing.docx"), "--"+linked, "--"+active,
            @"--\\192.0.2.1\synthetic\remote.docx", "+*"+safe
        });
    }

    static async Task CheckProtectedRestore(Shell shell,string evidence)
    {
        var host = Children(shell).OfType<DocumentHost>().Single();
        string safe = Path.Combine(evidence,"محضر مختلط 01.docx");
        string active = Path.Combine(evidence,"active-content.docx");
        string linked = Path.Combine(evidence,"redirected","writer.docx");
        byte[] original = File.ReadAllBytes(safe), protectedBytes = File.ReadAllBytes(active), redirected = File.ReadAllBytes(linked);
        Require(host.Pages.Count==0,"Protected workspace file paths are not automatically opened");
        TabMenu(shell,"restoreTabs");
        var status = Children(shell).OfType<StatusStrip>().Single();
        await Wait(()=>status.Items.Cast<ToolStripItem>().Any(item=>item.Text==SkippedRestore),"Localized skipped-restore status",45000);
        Require(host.Pages.Count==1 && shell.Current.FilePath==safe && host.IsPinned(shell.Current) && !shell.Current.ReadOnly,
            "Restore exactly the pinned local document and skip missing, redirected, active-content and remote paths");
        Require(original.SequenceEqual(File.ReadAllBytes(safe)) && protectedBytes.SequenceEqual(File.ReadAllBytes(active))
            && redirected.SequenceEqual(File.ReadAllBytes(linked)),"Restoration leaves source bytes untouched");
        Capture(shell,evidence,"ar-protected-restore");
        Console.WriteLine("PASS explicit protected restoration, Arabic skip status, source bytes and pinned active file.");
    }

    [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr window);

    static ToolStripDropDownButton Menu(Shell shell,string label)
    {
        return Children(shell).OfType<ToolStrip>().SelectMany(strip=>strip.Items.OfType<ToolStripDropDownButton>())
            .Single(item=>item.Text==label);
    }

    static async Task CheckHybridLayout(Shell shell,string evidence,string fixtures)
    {
        var monitor = Screen.FromHandle(shell.Handle).WorkingArea;
        Console.WriteLine("Desktop work area {0}; window DPI {1}",monitor,GetDpiForWindow(shell.Handle));
        shell.Bounds=new Rectangle(monitor.Left,monitor.Top,Math.Min(1000,monitor.Width),Math.Min(700,monitor.Height));
        Require(await shell.OpenDocument(Path.Combine(fixtures,"writer.docx")),"Open Arabic Writer for responsive tests");
        Require(await shell.OpenDocument(Path.Combine(fixtures,"calc.xlsx")),"Open Arabic Calc for tab directions");
        var host=Children(shell).OfType<DocumentHost>().Single();
        var strip=Children(host).OfType<ToolStrip>().Single(item=>item.AccessibleRole==AccessibleRole.PageTabList);
        var first=strip.Items.Cast<ToolStripItem>().Single(item=>item.Text==host.Pages[0].Text);
        var second=strip.Items.Cast<ToolStripItem>().Single(item=>item.Text==host.Pages[1].Text);
        Require(strip.RightToLeft==RightToLeft.Yes && strip.Dock==DockStyle.Top && first.Bounds.Left>second.Bounds.Left,
            "Arabic horizontal tabs start from the right");
        var editor=shell.Current;
        var handle=editor.Child;
        shell.WorkspaceViewCommand("navigationPanel");
        shell.WorkspaceViewCommand("propertiesPanel");
        TabMenu(shell,"vertical");
        var list=Children(shell).OfType<ListBox>().Single(control=>control.AccessibleName=="التنقل في المستندات المفتوحة");
        var path=Children(shell).OfType<TextBox>().Single(control=>control.AccessibleName=="مسار المستند");
        Require(strip.Dock==DockStyle.Right && first.Bounds.Top<second.Bounds.Top && list.RightToLeft==RightToLeft.Yes
            && list.Parent.Dock==DockStyle.Right && path.Parent.Dock==DockStyle.Left && path.RightToLeft==RightToLeft.No
            && path.Text==editor.FilePath,"Arabic vertical navigation and LTR path islands");
        foreach(var label in new[]{"التبويبات","عرض"}) {
            var menu=Menu(shell,label);
            menu.ShowDropDown();
            Require(menu.DropDown.RightToLeft==RightToLeft.Yes && menu.DropDownItems.Cast<ToolStripItem>()
                .Where(item=>item is ToolStripMenuItem).All(item=>item.AccessibleName==item.Text),"Arabic menu direction and accessibility for "+label);
            menu.HideDropDown();
        }
        await Task.Delay(180);
        Capture(shell,evidence,"ar-vertical-panels");
        await CheckCompactWorkspace(shell,evidence,host,strip,editor,handle);
        TabMenu(shell,"horizontal");
        Require(strip.Dock==DockStyle.Top && first.Bounds.Left>second.Bounds.Left,"Return to RTL horizontal layout");
        Console.WriteLine("PASS Arabic horizontal/vertical tab geometry, menus, panels and compact workspace.");
    }

    static async Task CheckCompactWorkspace(Shell shell,string evidence,DocumentHost host,ToolStrip strip,DocumentTab editor,IntPtr handle)
    {
        shell.Size=new Size(Math.Max(shell.MinimumSize.Width,640),Math.Max(shell.MinimumSize.Height,420));
        await Task.Delay(180);
        Capture(shell,evidence,"ar-compact-vertical");
        Require(editor.Surface.ClientSize.Width>=220 && editor.Surface.ClientSize.Height>=200,
            "Compact workspace preserves a usable viewport with both panels requested: "+editor.Surface.ClientSize);
        Require(editor.Child==handle && Shell.IsChild(host.Handle,handle) && strip.Visible,"Compact layout preserves native attachment and tab access");
        var settings=Children(shell).OfType<ToolStrip>().SelectMany(bar=>bar.Items.OfType<ToolStripButton>())
            .Single(item=>item.Text=="الإعدادات");
        shell.BeginInvoke((Action)(()=>settings.PerformClick()));
        await Wait(()=>Application.OpenForms["WorkspaceSettings"]!=null,"Open Arabic settings");
        var dialog=Application.OpenForms["WorkspaceSettings"];
        Require(dialog.RightToLeft==RightToLeft.Yes && dialog.RightToLeftLayout && Screen.FromHandle(dialog.Handle).WorkingArea.Contains(dialog.Bounds),
            "Arabic settings fits its screen and mirrors its layout");
        Capture(dialog,evidence,"ar-compact-settings");
        keybd_event((byte)Keys.Escape,0,0,UIntPtr.Zero);
        keybd_event((byte)Keys.Escape,0,2,UIntPtr.Zero);
        await Wait(()=>Application.OpenForms["WorkspaceSettings"]==null,"Close compact settings with Escape");
    }
}
