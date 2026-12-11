# 读 SELFTEST 窗口标题（零 CDP）
# 用法: .\scripts\diag\read_selftest_title.ps1
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class SelfTestTitle {
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc f, IntPtr l);
    delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    public static string Get() {
        var o = new StringBuilder();
        EnumWindows((h, l) => {
            var sb = new StringBuilder(4096);
            GetWindowTextW(h, sb, 4096);
            var t = sb.ToString();
            if (t.Contains("SELFTEST")) o.AppendLine(t);
            return true;
        }, IntPtr.Zero);
        return o.ToString();
    }
}
'@ -ErrorAction SilentlyContinue
[SelfTestTitle]::Get()