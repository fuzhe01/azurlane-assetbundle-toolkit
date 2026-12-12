# 读 SELFTEST 窗口标题（零 CDP）
#
# 用法:
#   .\scripts\diag\read_selftest_title.ps1              # 输出所有 SELFTEST 窗口（带 PID）
#   .\scripts\diag\read_selftest_title.ps1 -ProcId 12345  # 只输出该进程 PID 的
#
# ⚠️ 2026-12-12 踩坑（务必读）：
#   页面上可能同时存在**多个** SELFTEST 窗口 —— 别的会话 / 审核子代理起的 Edge 不会自清，
#   它们的窗口标题里同样含 "SELFTEST"，且带的是**旧脚本**的标题。
#   ⇒ 用 `Select-Object -Last 1` 取「最后一行」会随机读到别人的旧窗口，
#     一度误判成「浏览器加载的是旧代码 / 缓存没刷新」（为此白加了 buildTag 排查）。
#   ⇒ 正确做法：**先按自己的 profile 清理所有 SELFTEST 窗口**，再跑，再读；
#     或用 -ProcId 精确指定本次实例的进程 PID。
#
# ⚠️ 参数名**不能**叫 `$Pid` —— 那是 PowerShell 内置只读变量（$PID = 当前进程号）。
param(
  [int]$ProcId = 0,
  [switch]$All
)

Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class SelfTestTitle2 {
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc f, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    public static string Get(int wantPid) {
        var o = new StringBuilder();
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (wantPid > 0 && pid != (uint)wantPid) return true;
            var sb = new StringBuilder(4096);
            GetWindowTextW(h, sb, 4096);
            var t = sb.ToString();
            if (t.Contains("SELFTEST")) o.AppendLine("PID=" + pid + "\t" + t);
            return true;
        }, IntPtr.Zero);
        return o.ToString();
    }
}
'@ -ErrorAction SilentlyContinue

if ($All) { $ProcId = 0 }
[SelfTestTitle2]::Get($ProcId)
