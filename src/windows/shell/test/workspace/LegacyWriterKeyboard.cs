using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading.Tasks;

internal sealed class LegacyWriterKeyboard {
    [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern IntPtr LoadKeyboardLayout(string layout,uint flags);
    [DllImport("user32.dll")] static extern IntPtr GetKeyboardLayout(uint thread);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint pid);
    [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern bool PostMessage(IntPtr window,uint message,IntPtr wParam,IntPtr lParam);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]
    static extern short VkKeyScanEx(char character,IntPtr layout);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]
    static extern uint MapVirtualKeyEx(uint key,uint mapping,IntPtr layout);

    readonly IntPtr english, arabic;

    // Drive Windows keyboard layouts through scan codes so Writer receives the
    // same key messages as hardware instead of SendInput's Unicode packet keys.
    internal LegacyWriterKeyboard() {
        const uint doNotNotifyShell = 0x80;
        english=LoadKeyboardLayout("00000409",doNotNotifyShell);
        arabic=LoadKeyboardLayout("00000401",doNotNotifyShell);
        if (english==IntPtr.Zero || arabic==IntPtr.Zero)
            throw new InvalidOperationException("Load the Windows US English and Arabic (101) keyboard layouts");
    }

    internal async Task TypeText(DocumentTab tab,string text) {
        bool useArabic=false;
        foreach (char character in text) useArabic |= character >= '\u0600' && character <= '\u06ff';
        IntPtr layout=useArabic ? arabic : english;
        IntPtr window=NativeKeyboard.FocusedWindow();
        uint pid;
        uint thread=GetWindowThreadProcessId(window,out pid);
        if (thread==0 || !NativeKeyboard.EditorFocused(tab))
            throw new InvalidOperationException("Native Writer must own the keyboard");
        IntPtr original=GetKeyboardLayout(thread);
        try {
            if (GetKeyboardLayout(thread)!=layout) {
                RequestLayout(window,layout);
                await WaitForLayout(thread,layout);
            }
            foreach (char character in text) {
                if (!NativeKeyboard.EditorFocused(tab) || GetKeyboardLayout(thread)!=layout)
                    throw new InvalidOperationException("Writer lost the expected keyboard layout or focus");
                SendCharacter(character,layout);
                await Task.Delay(35);
            }
        } finally {
            if (GetKeyboardLayout(thread)!=original) RequestLayout(window,original);
        }
        await WaitForLayout(thread,original);
    }

    static void RequestLayout(IntPtr window,IntPtr layout) {
        const uint inputLanguageChangeRequest = 0x0050;
        if (!PostMessage(window,inputLanguageChangeRequest,IntPtr.Zero,layout))
            throw new InvalidOperationException("Request the native Writer keyboard layout");
    }

    static async Task WaitForLayout(uint thread,IntPtr layout) {
        for (int attempt=0;attempt<100;attempt++) {
            if (GetKeyboardLayout(thread)==layout) return;
            await Task.Delay(20);
        }
        throw new InvalidOperationException("Native Writer did not activate the requested keyboard layout");
    }

    static void SendCharacter(char character,IntPtr layout) {
        const uint scanCode=8, keyUp=2;
        short mapping=VkKeyScanEx(character,layout);
        int modifiers=mapping >> 8;
        if (mapping==-1 || (modifiers!=0 && modifiers!=1))
            throw new InvalidOperationException("The Windows layout cannot type U+"+((int)character).ToString("X4"));
        uint key=MapVirtualKeyEx((uint)(mapping & 0xff),0,layout);
        if (key==0 || key>0xff) throw new InvalidOperationException("Expected a Windows character scan code");
        var strokes=new List<NativeKeyboard.KeyStroke>();
        if (modifiers==1) strokes.Add(new NativeKeyboard.KeyStroke {Scan=0x2a,Flags=scanCode});
        strokes.Add(new NativeKeyboard.KeyStroke {Scan=(ushort)key,Flags=scanCode});
        strokes.Add(new NativeKeyboard.KeyStroke {Scan=(ushort)key,Flags=scanCode|keyUp});
        if (modifiers==1) strokes.Add(new NativeKeyboard.KeyStroke {Scan=0x2a,Flags=scanCode|keyUp});
        NativeKeyboard.Send(strokes.ToArray());
    }
}
