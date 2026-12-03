using System;
using System.ComponentModel;
using System.Runtime.InteropServices;

// Windows runner only. Measure the launched shell's DPI separately because a
// successful display configuration call cannot establish the shell's DPI.
public static class DisplayScale
{
    [StructLayout(LayoutKind.Sequential)] struct Adapter { public uint Low; public int High; }
    [StructLayout(LayoutKind.Sequential)] struct Source { public Adapter AdapterId; public uint Id, ModeIndex, Status; }
    [StructLayout(LayoutKind.Explicit,Size=72)] struct PathInfo { [FieldOffset(0)] public Source Source; }
    [StructLayout(LayoutKind.Sequential,Size=64)] struct ModeInfo { public uint Type; }
    [StructLayout(LayoutKind.Sequential)] struct Header { public int Type; public uint Size; public Adapter AdapterId; public uint Id; }
    [StructLayout(LayoutKind.Sequential)] struct ScaleInfo { public Header Header; public int Min,Current,Max; }
    [StructLayout(LayoutKind.Sequential)] struct ScaleRequest { public Header Header; public int Requested; }

    [DllImport("user32.dll")] static extern int GetDisplayConfigBufferSizes(uint flags,out uint paths,out uint modes);
    [DllImport("user32.dll")] static extern int QueryDisplayConfig(uint flags,ref uint paths,[Out] PathInfo[] pathInfo,
        ref uint modes,[Out] ModeInfo[] modeInfo,IntPtr topology);
    [DllImport("user32.dll")] static extern int DisplayConfigGetDeviceInfo(ref ScaleInfo settings);
    [DllImport("user32.dll")] static extern int DisplayConfigSetDeviceInfo(ref ScaleRequest settings);

    static void Check(int status) { if(status!=0) throw new Win32Exception(status); }

    static Source SingleDisplay() {
        const uint activePaths=2;
        uint paths,modes;
        Check(GetDisplayConfigBufferSizes(activePaths,out paths,out modes));
        var output=new PathInfo[paths];
        Check(QueryDisplayConfig(activePaths,ref paths,output,ref modes,new ModeInfo[modes],IntPtr.Zero));
        if(paths!=1) throw new InvalidOperationException("DPI acceptance requires one active Windows test display");
        return output[0].Source;
    }

    static Header At(Source source,int type,int size) {
        return new Header { Type=type,Size=(uint)size,AdapterId=source.AdapterId,Id=source.Id };
    }

    static ScaleInfo Read(Source source) {
        var settings=new ScaleInfo { Header=At(source,-3,Marshal.SizeOf(typeof(ScaleInfo))) };
        Check(DisplayConfigGetDeviceInfo(ref settings));
        return settings;
    }

    public static int Get() { return Read(SingleDisplay()).Current; }

    public static void Increase() {
        var settings=Read(SingleDisplay());
        if(settings.Current>=settings.Max) throw new InvalidOperationException("Display driver does not offer a larger scale");
        Set(settings.Current+1);
    }

    public static void Set(int scale) {
        var request=new ScaleRequest { Header=At(SingleDisplay(),-4,Marshal.SizeOf(typeof(ScaleRequest))), Requested=scale };
        Check(DisplayConfigSetDeviceInfo(ref request));
    }
}
