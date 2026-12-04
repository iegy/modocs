using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal static partial class HybridAcceptance
{
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr window,IntPtr after,int x,int y,int cx,int cy,uint flags);
    [DllImport("user32.dll",EntryPoint="GetWindowLongW")] static extern int GetWindowLong(IntPtr window,int index);

    static Rectangle AccessibleBounds(Dictionary<string,object> entry) {
        return new Rectangle((int)entry["x"],(int)entry["y"],(int)entry["width"],(int)entry["height"]);
    }

    static HashSet<IntPtr> VisibleNativeWindows(uint pid) {
        var found=new HashSet<IntPtr>();
        EnumWindows(delegate(IntPtr window,IntPtr data) {
            uint owner;
            GetWindowThreadProcessId(window,out owner);
            if(owner==pid && IsWindowVisible(window)) found.Add(window);
            return true;
        },IntPtr.Zero);
        return found;
    }

    static async Task<Dictionary<string,object>[]> NativeToolbar(DocumentTab tab,string evidence,string script,string treeName = "native-toolbar")
    {
        var shared=await tab.SharedHost.Call(new { cmd="shared_start",ui_language=tab.SharedHost.OfficeLocale });
        string program=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"runtime","program");
        string core=Directory.GetDirectories(program,"python-core-*").Single();
        var start=new ProcessStartInfo(Path.Combine(core,"bin","python.exe"),"-B -s \""+script+"\" "+shared["pipe"]+" "+tab.Id) {
            UseShellExecute=false,WorkingDirectory=program,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true
        };
        start.EnvironmentVariables["PATH"]=program+";"+start.EnvironmentVariables["PATH"];
        start.EnvironmentVariables["PYTHONHOME"]=core;
        start.EnvironmentVariables["PYTHONPATH"]=start.EnvironmentVariables["UNO_PATH"]=program;
        start.EnvironmentVariables["URE_BOOTSTRAP"]="vnd.sun.star.pathname:"+Path.Combine(program,"fundamental.ini");
        start.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        using(var process=Process.Start(start)) {
            var stdout=process.StandardOutput.ReadToEndAsync();
            var stderr=process.StandardError.ReadToEndAsync();
            if(!await Task.Run(()=>process.WaitForExit(20000))) { process.Kill();throw new TimeoutException("Read native Writer toolbar"); }
            string data=await stdout,error=await stderr;
            File.WriteAllText(Path.Combine(evidence,treeName+".json"),data);
            Require(process.ExitCode==0,"Native Writer accessible controls: "+error);
            return new JavaScriptSerializer().Deserialize<Dictionary<string,object>[]>(data);
        }
    }

    static async Task CheckNativeHover(Shell shell,string evidence,string fixtures,string script,bool writerToolbar = false)
    {
        var screen=Screen.FromHandle(shell.Handle).Bounds;
        // The hosted desktop is only 1024 pixels wide. Bypass the normal window
        // tracking limit so VCL lays out the full toolbar at the original DPI.
        const uint noActivate=0x10,noZOrder=0x04,noSendChanging=0x0400;
        int width=Math.Max(1600,screen.Width);
        Require(SetWindowPos(shell.Handle,IntPtr.Zero,screen.Left,screen.Top,width,Math.Min(700,screen.Height),
            noActivate | noZOrder | noSendChanging),"Expose the full native toolbar in the test window");
        Require(WindowBounds(shell.Handle).Width>=width,"The native shell reached the requested test width");
        Require(await shell.OpenDocument(Path.Combine(fixtures,"writer.docx")),"Open real Arabic Writer for native hover");
        var document=shell.Current;
        var locale=await document.Editor.Call(new { cmd="ui_locale",tab=document.Id });
        const string expected="اضبط تباعد الأسطر";
        Require((string)locale["locale"]=="ar" && (string)locale["line_spacing_tooltip"]==expected,
            "Embedded Writer loaded Arabic Line Spacing tooltip");
        var entries=await NativeToolbar(document,evidence,script);
        if(writerToolbar) {
            await CaptureNativeTooltip(document,evidence,screen,entries,"البداية","حاذِ إلى البداية","ar-writer-align-start");
            await CaptureNativeTooltip(document,evidence,screen,entries,"النهاية","حاذِ إلى النهاية","ar-writer-align-end");
            await CaptureNativeTooltip(document,evidence,screen,entries,"تنسيق المخطط التفصيلي","جدد نسَق المخطط","ar-writer-outline");
            Require(SetWindowPos(shell.Handle,IntPtr.Zero,screen.Left-Math.Max(0,width-screen.Width),screen.Top,
                width,Math.Min(700,screen.Height),noActivate | noZOrder | noSendChanging),
                "Expose the other end of the native formatting toolbar");
            await Task.Delay(200);
            entries=await NativeToolbar(document,evidence,script,"native-toolbar-shifted");
            await CaptureNativeTooltip(document,evidence,screen,entries,"إنشاء طراز من التحديد","إنشاء طراز من التحديد","ar-writer-style-from-selection");
        } else {
            await CaptureNativeTooltip(document,evidence,screen,entries,"تباعد الأسطر",expected,"ar-native-line-spacing","ar-office");
        }
    }

    static async Task CaptureNativeTooltip(DocumentTab document,string evidence,Rectangle screen,
        Dictionary<string,object>[] entries,string label,string expected,string crop,string desktop = null)
    {
        var control=entries.SingleOrDefault(entry=>(string)entry["name"]==label);
        Require(control!=null,"Embedded formatting toolbar contains " + label);
        var toolbar=AccessibleBounds(entries[0]);
        var button=AccessibleBounds(control);
        Console.WriteLine("Input screen={0}, native toolbar={1}, logical button={2}",screen,toolbar,button);
        Require(button.Width>0 && button.Height>0 && toolbar.Contains(button),
            "Embedded formatting toolbar exposes the real control " + label);
        // VCL mirrors against the embedded frame. Its accessible coordinates
        // retain their original desktop origin when the frame is moved offscreen.
        // Measure the item relative to its toolbar and mirror that offset.
        var frame=WindowBounds(document.Child);
        int offset=button.Left-toolbar.Left+button.Width/2;
        var point=new Point(frame.Right-1-offset,button.Top+button.Height/2);
        Console.WriteLine("Native frame={0}, mirrored toolbar pointer target={1}",frame,point);
        Require(screen.Contains(point),"Real target is on the input desktop: "+label);
        uint pid,pointPid;
        GetWindowThreadProcessId(document.Child,out pid);
        GetWindowThreadProcessId(WindowFromPoint(point),out pointPid);
        Require(pid==pointPid && pid!=0,"Pointer target belongs to the embedded Office process");
        Require(SetCursorPos(point.X,point.Y+70),"Place pointer away from the requested toolbar item");
        await Task.Delay(200);
        if(desktop!=null) SaveScreen(screen,Path.Combine(evidence,desktop+"-before-hover.png"));
        var before=VisibleNativeWindows(pid);
        Require(SetCursorPos(point.X,point.Y),"Move the real pointer over "+label);
        Require(Cursor.Position==point,"Windows placed the cursor at the measured line-spacing hit point");
        Rectangle tooltip=Rectangle.Empty;
        IntPtr tooltipWindow=IntPtr.Zero;
        await Wait(()=> {
            foreach(var window in VisibleNativeWindows(pid).Except(before)) {
                var bounds=WindowBounds(window);
                // VCL creates a topmost floating window for actual quick help.
                if((GetWindowLong(window,-20) & 0x08)==0) continue;
                if(bounds.Width<35 || bounds.Width>450 || bounds.Height<12 || bounds.Height>110) continue;
                // VCL can move the quick-help window horizontally when the RTL
                // frame extends off-screen. It still appears by the toolbar row.
                if(!screen.Contains(bounds) || Math.Abs(bounds.Top-point.Y)>85) continue;
                tooltip=bounds;
                tooltipWindow=window;
                return true;
            }
            return false;
        },"Real pointer made a visible native Office tooltip appear",3500);
        SaveScreen(screen,Path.Combine(evidence,(desktop??crop)+"-hover-desktop.png"));
        SaveScreen(tooltip,Path.Combine(evidence,crop+"-tooltip.png"));
        Require(SetCursorPos(point.X,point.Y+70),"Move the pointer away from the native control");
        await Wait(()=>!IsWindowVisible(tooltipWindow),"Native Office tooltip disappears when the pointer leaves",1500);
        Console.WriteLine("PASS pointer hover displayed the native Office tooltip at {0}. Inspect the crop for '{1}'.",tooltip,expected);
    }
}
