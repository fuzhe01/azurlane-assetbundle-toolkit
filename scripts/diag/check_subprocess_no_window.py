#!/usr/bin/env python3
"""§368 全库扫描：哪些 `subprocess` 调用**没传 `creationflags=NO_WINDOW`**（会弹控制台窗）。

## 事故（用户直接投诉，DSH 因此重启）
```
脚本用 `subprocess.run()` 调 vgmstream / ffmpeg 时没传 creationflags
⇒ Windows 给每个子进程**分配一个新的控制台窗口**，用完就关
⇒ 全量音频导出（2795 包 × 每包 1 次 vgmstream + 每 cue 1 次 ffmpeg）
⇒ **几万个窗口闪烁** ⇒ 用户无法忍受，重启了 DSH
```

## 判据
```
凡是 `subprocess.run / Popen / call / check_output / check_call` 调**控制台程序**，
一律传 `creationflags=NO_WINDOW`（`paths.NO_WINDOW`，值 0x08000000 = CREATE_NO_WINDOW）
⇒ 例外（必须显式白名单，不许默认放过）：
   · 调 `powershell.exe` 且需要读 stdout —— **仍然需要 NO_WINDOW**
   · 启动 Chrome 时若用了 `chrome_tree.launch`（它自己处理）—— 走 launch 的调用点
   · `Start-Process` 之类的 PowerShell 内部调用（不经 Python subprocess）
```

## 用法
```
py -3 scripts/diag/check_subprocess_no_window.py            # 只报告
py -3 scripts/diag/check_subprocess_no_window.py --apply    # 自动插入 creationflags
```
"""
import argparse
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPTS = os.path.join(ROOT, 'scripts')

PAT = re.compile(r'subprocess\.(run|Popen|call|check_output|check_call)\s*\(')
# 已经带了 creationflags 的（同一次调用内）
HAVE_FLAGS = re.compile(r'creationflags\s*=')

# 白名单：这些文件里的调用点已知安全（走 chrome_tree / 不经控制台）
SKIP_FILES = {
    'paths.py',
    'chrome_tree.py',
}


def scan_file(fp):
    """返回 [行号, 该调用是否跨行, 是否有 creationflags] 列表。"""
    try:
        text = io.open(fp, encoding='utf-8', errors='ignore').read()
    except Exception:
        return []
    lines = text.split('\n')
    hits = []
    for i, l in enumerate(lines):
        m = PAT.search(l)
        if not m:
            continue
        # 把这次调用的括号内容收全（最多看 12 行）
        depth = 0
        started = False
        chunk = []
        for k in range(i, min(i + 12, len(lines))):
            chunk.append(lines[k])
            for ch in lines[k]:
                if ch == '(':
                    depth += 1
                    started = True
                elif ch == ')':
                    depth -= 1
            if started and depth <= 0:
                break
        body = '\n'.join(chunk)
        hits.append({
            'line': i + 1,
            'has_flags': bool(HAVE_FLAGS.search(body)),
            'snippet': l.strip()[:90],
        })
    return hits


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('check_subprocess_no_window'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='自动插入 creationflags=P.NO_WINDOW')
    a = ap.parse_args()

    bad = []
    total = 0
    for dirpath, dirnames, filenames in os.walk(SCRIPTS):
        dirnames[:] = [d for d in dirnames if d not in ('__pycache__', '_archive')]
        for fn in filenames:
            if not fn.endswith('.py'):
                continue
            if fn in SKIP_FILES:
                continue
            fp = os.path.join(dirpath, fn)
            for h in scan_file(fp):
                total += 1
                if not h['has_flags']:
                    bad.append((os.path.relpath(fp, ROOT), h))

    print('=' * 78)
    print('subprocess 调用审计：缺 creationflags=NO_WINDOW')
    print('=' * 78)
    print(f'  总调用点 {total}，**缺 NO_WINDOW {len(bad)}**')
    if not bad:
        print('\n✅ 全部调用点都带了 creationflags')
        return 0

    by_file = {}
    for fp, h in bad:
        by_file.setdefault(fp, []).append(h)
    for fp in sorted(by_file):
        print(f'\n  {fp}  ({len(by_file[fp])} 处)')
        for h in by_file[fp][:8]:
            print(f'    L{h["line"]}: {h["snippet"]}')
        if len(by_file[fp]) > 8:
            print(f'    ... 另有 {len(by_file[fp])-8} 处')

    print('\n' + '=' * 78)
    print('判据：调用控制台程序必须 creationflags=paths.NO_WINDOW（0x08000000）')
    print('     否则 Windows 给每个子进程分配新控制台窗口 ⇒ 满屏闪窗 ⇒ 用户被迫打断长跑')
    print('=' * 78)

    if not a.apply:
        return 1

    # 自动插入：在 subprocess.xxx(...) 的右括号前插 `creationflags=P.NO_WINDOW,`
    fixed = 0
    for fp, hs in by_file.items():
        full = os.path.join(ROOT, fp)
        text = io.open(full, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in text else '\n'
        lines = text.replace('\r\n', '\n').split('\n')
        # 从后往前改，避免行号漂移
        for h in sorted(hs, key=lambda x: -x['line']):
            i = h['line'] - 1
            depth = 0
            started = False
            end = None
            for k in range(i, min(i + 12, len(lines))):
                for ch in lines[k]:
                    if ch == '(':
                        depth += 1
                        started = True
                    elif ch == ')':
                        depth -= 1
                if started and depth <= 0:
                    end = k
                    break
            if end is None:
                continue
            ln = lines[end]
            # 在最后一个 `)` 前插入
            pos = ln.rfind(')')
            if pos < 0:
                continue
            ind = ' ' * (len(ln) - len(ln.lstrip()) + 4)
            lines[end] = ln[:pos] + 'creationflags=P.NO_WINDOW, ' + ln[pos:]
            fixed += 1
        out = nl.join(lines)
        io.open(full, 'w', encoding='utf-8', newline='').write(out)

    print(f'\n✅ 已插入 {fixed} 处（需人工复核 + 确认各文件已 `import paths as P`）')
    return 0


if __name__ == '__main__':
    sys.exit(main())