#!/usr/bin/env python3
"""S753 落地 S745-S752 文档（服务器根因 + 稳定性实测）。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
SK = os.path.join(ROOT, '.agents', 'skills', 'live2d-web-runtime-integration',
                  'SKILL.md')

TD_LINES = [
    '',
    '## S745-S752. 🔴 服务器崩溃才是 WF-16 中断的真根因（非单线程）2026-11-08',
    '',
    '### 一、审核判「单线程是假红制造者」—— 我实测否定，并找到真根因',
    '',
    '```',
    'S745 实测服务器并发能力：',
    '  大文件(38.5MB motion_curve_sets.json) 0.11s  +  小文件 0.0s',
    '  并发总耗时 = 0.11s = **max**(而非 sum)',
    '  ⇒ **已是多线程**（Python 3.15 的 `-m http.server` 默认 ThreadingHTTPServer）',
    '  ⇒ 改 ThreadingHTTPServer **无效**',
    '',
    'S749 从服务器日志找到真根因：',
    '  ConnectionResetError: [WinError 10054] 远程主机强迫关闭了一个现有的连接',
    '    File "http/server.py", line 976, in copyfile',
    '      shutil.copyfileobj(source, outputfile)',
    '    File "socketserver.py", line 842, in write',
    '      self._sock.sendall(b)',
    '  ⇒ **Chrome 传大文件时断连 ⇒ 裸 http.server 未捕获 ⇒ 进程退出**',
    '  ⇒ 后续步骤全部 chrome-error ⇒ 这是三次中断的直接成因',
    '```',
    '',
    '而项目自己的 `_gallery_server.py` **早有这个处理**（L171-188：`handle_error`',
    '忽略 `ConnectionResetError`/`ConnectionAbortedError`）⇒ 问题在于 8778 跑的',
    '是**裸** `python -m http.server`。',
    '',
    '### 二、修复链（四步，每步都有实测依据）',
    '',
    '```',
    '① S749 写 scripts/diag/serve_robust.py（复用项目 handle_error 语义）',
    '     · daemon_threads / allow_reuse_address',
    '     · 忽略 ConnectionReset/Aborted/BrokenPipe（其余照报）',
    '     · log_message 静默（19 步日志会撑爆）',
    '② 但 Start-Process 启的服务器跑 WF-16 时"又退出"且 stderr 空',
    '   ⇒ **被父进程生命周期带走**（PowerShell 退出 ⇒ 附着子进程被终止）',
    '③ S750 改为 **wf16_regression.py 在本进程内 Popen 拉起**（同生命周期）',
    '④ 位置必须**最靠前**（在 server_precheck 之前）',
    '   我插错两次：一次插进 server_precheck 的 for 循环内（缩进错）',
    '   一次插在预检之后（预检先 SystemExit）',
    '   修的过程还误删了 server_precheck 的 `t0 = time.time()`（NameError）',
    '```',
    '',
    '### 三、🔴 WF-16 稳定性实测：**1/3 全绿**（审核判据要求连续 3 次）',
    '',
    '```',
    '第1次（s752）: **18 步完整跑完，失败 0 ⇒ 全绿，rc=0** ✅',
    '  通过: 1,2,3,**4 交互五项**,6,7,8,**9 像素级**,10,11,12,13,14,**15 心形**,16,17,18,19',
    '  环境跳过: 1（参考库零覆盖）；六件套全部通过',
    '',
    '第2次（run2）: 18 步完整跑完，**失败 1 ⇒ 第 4 步交互五项** ❌',
    '第3次（run3）: **7 步就中断** ❌',
    '',
    '⇒ **1/3 全绿 ⇒ 稳定性未达成**',
    '⇒ 第 2 次的失败正是第 4 步（headClick）⇒ **它仍间歇**',
    '⇒ 如实报出，不重犯"用单次样本宣称全绿"的错（审核上轮已批评过一次）',
    '```',
    '',
    '### 四、⇒ 判据（三条）',
    '',
    '```',
    '① **"改成 X 就好"类建议必须先实测 X 是否是当前瓶颈**',
    '   审核假设单线程 ⇒ 实测 0.11s = max ⇒ 已是多线程 ⇒ 改它无效',
    '',
    '② **"服务器莫名退出且 stderr 空"先查请求处理异常**，不是先怀疑资源或单线程',
    '   日志里的 `ConnectionResetError 10054` + `sendall` 直接指向它',
    '',
    '③ **本地服务器必须与测试同生命周期**',
    '   `Start-Process` 启的进程会随父进程退出被带走（stderr 空是特征）',
    '   ⇒ 让**被测框架自己 Popen 拉起依赖服务**，并 atexit 关闭',
    '```',
    '',
]

SK_ADD = '''
### 28.13 本地服务器类故障的三条判据（2026-11-08）

```
① **"改成 X 就好"类建议，必须先实测 X 是否是当前瓶颈**
   审核判 `_gallery_server.py` 是单线程、建议改 `ThreadingHTTPServer`
   ⇒ 实测并发：大文件 0.11s + 小文件 0.0s，总耗时 **0.11s = max（非 sum）**
   ⇒ **已是多线程**（Python 3.15 的 `-m http.server` 默认 ThreadingHTTPServer）
   ⇒ 改它无效

② **"服务器莫名退出且 stderr 空" ⇒ 先查请求处理异常**
   真根因在服务器日志里：
     ConnectionResetError: [WinError 10054]
       shutil.copyfileobj → socketserver.write → self._sock.sendall(b)
   ⇒ **Chrome 传 38MB 大文件时断连 ⇒ 裸 http.server 未捕获 ⇒ 进程退出**
   ⇒ 后续步骤全部 chrome-error
   修法：自定义 Handler + Server，把 ConnectionReset/Aborted/BrokenPipe 忽略

③ **本地服务器必须与测试同生命周期**
   `Start-Process` 启的进程会**随父进程退出被带走**（特征是 stderr 为空）
   ⇒ 正确做法：让**被测框架自己 Popen 拉起依赖服务**并 atexit 关闭
   ⚠️ 调用位置必须**在任何服务器预检之前**（插错两次都会导致预检先失败）
```

**稳定性判据（审核给）**：`全绿` = **连续 3 次完整跑完且 rc=0**；
中断记 `INCOMPLETE`（不是通过也不是失败），且必须报「完整次数/尝试次数」。
**WF-16 实测 1/3**（第1次全绿 / 第2次第4步失败 / 第3次7步中断）⇒ 稳定性未达成。
'''

def main():
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S745-S752' in t:
        print('TROUBLESHOOTING 已存在')
    else:
        t = t.rstrip('\n') + '\n' + '\n'.join(TD_LINES)
        io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 S745-S752')

    st = io.open(SK, encoding='utf-8', newline='').read()
    snl = '\r\n' if '\r\n' in st else '\n'
    ss = st.replace('\r\n', '\n')
    if '28.13 本地服务器类故障' in ss:
        print('技能已存在 28.13')
    else:
        m = re.search(r'version:\s*([\d.]+)', ss)
        if m:
            old = m.group(1)
            parts = old.split('.')
            parts[-1] = str(int(parts[-1]) + 1)
            ss = ss.replace('version: %s' % old,
                            'version: %s' % '.'.join(parts), 1)
            print('技能 version %s -> %s' % (old, '.'.join(parts)))
        ss = ss.rstrip('\n') + '\n' + SK_ADD
        io.open(SK, 'w', encoding='utf-8', newline='').write(ss.replace('\n', snl))
        print('已追加 28.13')
    return 0


if __name__ == '__main__':
    sys.exit(main())