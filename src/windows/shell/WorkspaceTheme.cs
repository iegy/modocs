using System;
using System.Drawing;
using Microsoft.Win32;

internal sealed class WorkspaceTheme
{
    internal static readonly WorkspaceTheme[] Choices = {
        new WorkspaceTheme("ocean", "Mo Ocean", "مو أوشن", 0x15243B, 0x347BD5, 0xE9EDF3),
        new WorkspaceTheme("graphite", "Mo Graphite", "مو غرافيت", 0x20292F, 0x0D9488, 0xE5E7EB),
        new WorkspaceTheme("violet", "Mo Violet", "مو بنفسجي", 0x29213F, 0x8B5CF6, 0xF0EBFA),
        new WorkspaceTheme("amber", "Mo Amber", "مو كهرماني", 0x30343B, 0xEA8A32, 0xF1F2F4)
    };

    internal readonly string Id, EnglishName, ArabicName;
    internal readonly Color Primary, Accent, LightWorkspace;

    WorkspaceTheme(string id, string english, string arabic, int primary, int accent, int lightWorkspace)
    {
        Id = id;
        EnglishName = english;
        ArabicName = arabic;
        Primary = Rgb(primary);
        Accent = Rgb(accent);
        LightWorkspace = Rgb(lightWorkspace);
    }

    static Color Rgb(int rgb) { return Color.FromArgb(unchecked((int)0xff000000) | rgb); }

    internal static WorkspaceTheme Find(string id)
    {
        return Array.Find(Choices, choice => choice.Id == id) ?? Choices[0];
    }

    internal static string NormalizeMode(string mode)
    {
        return mode == "light" || mode == "dark" ? mode : "auto";
    }

    internal static bool IsDark(string mode)
    {
        if (mode != "auto") return mode == "dark";
        return Object.Equals(Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            "AppsUseLightTheme", 1), 0);
    }

    internal Color Canvas(bool dark)
    {
        return dark ? Blend(Primary, Color.Black, 0.22) : LightWorkspace;
    }

    internal Color Card(bool dark)
    {
        return dark ? Blend(Primary, Color.White, 0.06) : Color.White;
    }

    internal Color AccentText(Color background)
    {
        var target = Contrast(Color.Black, background) > Contrast(Color.White, background) ? Color.Black : Color.White;
        for (int percent = 0; percent < 100; percent += 5) {
            var candidate = Blend(Accent, target, percent / 100.0);
            if (Contrast(candidate, background) >= 4.5) return candidate;
        }
        return target;
    }

    internal static double Contrast(Color first, Color second)
    {
        double a = Luminance(first), b = Luminance(second);
        return (Math.Max(a, b) + 0.05) / (Math.Min(a, b) + 0.05);
    }

    static double Luminance(Color color)
    {
        return 0.2126 * Linear(color.R) + 0.7152 * Linear(color.G) + 0.0722 * Linear(color.B);
    }

    static double Linear(byte channel)
    {
        double value = channel / 255.0;
        return value <= 0.04045 ? value / 12.92 : Math.Pow((value + 0.055) / 1.055, 2.4);
    }

    static Color Blend(Color start, Color end, double ratio)
    {
        return Color.FromArgb(
            (int)Math.Round(start.R + (end.R - start.R) * ratio),
            (int)Math.Round(start.G + (end.G - start.G) * ratio),
            (int)Math.Round(start.B + (end.B - start.B) * ratio));
    }
}
