using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Microsoft.Win32;

internal static partial class HybridAcceptance
{
    delegate bool EnumWindow(IntPtr window,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindow callback,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr owner,EnumWindow callback,IntPtr data);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr window);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint flags,uint x,uint y,uint data,UIntPtr extra);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr window,StringBuilder name,int capacity);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr window,uint message,
        IntPtr wParam,StringBuilder text,uint flags,uint milliseconds,out IntPtr length);
    [StructLayout(LayoutKind.Sequential)] struct WindowRect { public int Left,Top,Right,Bottom; }
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr window,out WindowRect rect);

    static Rectangle WindowBounds(IntPtr window) {
        WindowRect rect;
        Require(GetWindowRect(window,out rect),"Query native window bounds");
        return Rectangle.FromLTRB(rect.Left,rect.Top,rect.Right,rect.Bottom);
    }

    static string WindowText(IntPtr window) {
        var text=new StringBuilder(512);
        IntPtr length;
        SendMessageTimeout(window,0x000D,new IntPtr(text.Capacity),text,2,200,out length);
        return text.ToString().Replace("&","").Trim(' ','<','>','\u200e','\u200f');
    }

    static IntPtr WizardWindow() {
        IntPtr result=IntPtr.Zero;
        EnumWindows(delegate(IntPtr window,IntPtr data) {
            if(!IsWindowVisible(window)) return true;
            var cls=new StringBuilder(128);
            GetClassName(window,cls,cls.Capacity);
            if(cls.ToString()!="TWizardForm") return true;
            result=window;
            return false;
        },IntPtr.Zero);
        return result;
    }

    static List<IntPtr> VisibleChildren(IntPtr window) {
        var children=new List<IntPtr>();
        EnumChildWindows(window,delegate(IntPtr child,IntPtr data) {
            if(IsWindowVisible(child)) children.Add(child);
            return true;
        },IntPtr.Zero);
        return children;
    }

    static void SaveScreen(Rectangle region,string file) {
        using(var bitmap=new Bitmap(region.Width,region.Height))
        using(var canvas=Graphics.FromImage(bitmap)) {
            canvas.CopyFromScreen(region.Location,Point.Empty,bitmap.Size);
            bitmap.Save(file);
        }
    }

    static void ClickWindow(IntPtr window) {
        var bounds=WindowBounds(window);
        Require(SetCursorPos(bounds.Left+bounds.Width/2,bounds.Top+bounds.Height/2),"Move real pointer to wizard button");
        mouse_event(2,0,0,0,UIntPtr.Zero);
        mouse_event(4,0,0,0,UIntPtr.Zero);
    }

    const string Associations=@"HKEY_CURRENT_USER\Software\iegy\MoDocs\Capabilities";
    const string UserChoice=@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.docx\UserChoice";

    static void CheckLocalizedSetup(string evidence,string package)
    {
        string destination=Path.Combine(Path.GetDirectoryName(Path.GetDirectoryName(evidence)),"localized-install");
        string log=Path.Combine(evidence,"setup-ar.log");
        var previous=Registry.GetValue(UserChoice,"ProgId",null);
        bool rtlSeen=false, installedPage=false, finishedPage=false;
        using(var setup=Process.Start(package,"/LANG=arabic /NORESTART /TASKS=associations /DIR=\""+destination+"\" /LOG=\""+log+"\"")) {
            var clock=Stopwatch.StartNew();
            try {
                while(!setup.HasExited && clock.Elapsed<TimeSpan.FromMinutes(3)) {
                    IntPtr wizard=WizardWindow();
                    if(wizard==IntPtr.Zero) { Thread.Sleep(200);continue; }
                    var visible=VisibleChildren(wizard);
                    var controls=visible.GroupBy(WindowText,StringComparer.Ordinal).ToDictionary(group=>group.Key,group=>group.First());
                    IntPtr next,cancel,credit;
                    if(!rtlSeen && controls.TryGetValue("التالي",out next) && controls.TryGetValue("إلغاء الأمر",out cancel)
                        && controls.TryGetValue("Mohammed Hussein | iegy.net",out credit)) {
                        Thread.Sleep(500);
                        SaveScreen(WindowBounds(wizard),Path.Combine(evidence,"ar-setup-navigation.png"));
                        Console.WriteLine("Arabic setup bounds: cancel={0} next={1} credit={2}",WindowBounds(cancel),WindowBounds(next),WindowBounds(credit));
                        Require(WindowBounds(cancel).Left<WindowBounds(next).Left && WindowBounds(credit).Left>WindowBounds(next).Right,
                            "Arabic wizard mirrors navigation and keeps credit on the right");
                        rtlSeen=true;
                    }
                    if(controls.TryGetValue("تثبيت",out next) && IsWindowEnabled(next)) {
                        SaveScreen(WindowBounds(wizard),Path.Combine(evidence,"ar-setup-confirm.png"));
                        installedPage=true;
                        ClickWindow(next);
                    } else if(controls.TryGetValue("إنهاء",out next) && IsWindowEnabled(next)) {
                        SaveScreen(WindowBounds(wizard),Path.Combine(evidence,"ar-setup-finished.png"));
                        finishedPage=true;
                        ClickWindow(next);
                    } else if(controls.TryGetValue("التالي",out next) && IsWindowEnabled(next)) {
                        ClickWindow(next);
                    }
                    Thread.Sleep(400);
                }
                Require(setup.HasExited && setup.ExitCode==0 && rtlSeen && installedPage && finishedPage,
                    "Interactive Arabic Setup completed all wizard stages");
                Require(File.Exists(Path.Combine(destination,"MoDocs.exe")),"Setup wrote its executable");
                Require((string)Registry.GetValue(Associations,"ApplicationDescription",null)=="مساحة MoDocs للعمل على المستندات دون اتصال",
                    "Arabic Setup writes localized app registration");
                Require(Object.Equals(previous,Registry.GetValue(UserChoice,"ProgId",null)),"Installation preserves Windows default-app choice");
            } finally {
                var wizard=WizardWindow();
                if(!setup.HasExited && wizard!=IntPtr.Zero) SaveScreen(WindowBounds(wizard),Path.Combine(evidence,"ar-setup-failure.png"));
            }
        }
        using(var uninstall=Process.Start(Path.Combine(destination,"unins000.exe"),"/VERYSILENT /SUPPRESSMSGBOXES /NORESTART")) {
            Require(uninstall.WaitForExit(90000) && uninstall.ExitCode==0 && !File.Exists(Path.Combine(destination,"MoDocs.exe"))
                && Registry.GetValue(Associations,"ApplicationDescription",null)==null,"Arabic Setup uninstalls cleanly");
        }
        Console.WriteLine("PASS Arabic wizard pointer navigation, mirrored controls, localized registration, unchanged default choice and uninstall.");
    }
}
