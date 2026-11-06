#!/usr/bin/env python3
"""§370 按审核清单精准修 27 处：给「会被脱离启动」的 subprocess 调用加 NO_WINDOW。

## 为什么只修 27 处（审核的决定性实验）
```
用 GetConsoleWindow() 在**子进程内部**探测：
  场景 A：父进程 = pwsh（有控制台 hwnd=27592144）
     子进程不带 flags  → CHILD hwnd=**27592144**（与父相同）⇒ **继承，不新建 ⇒ 不闪**
  场景 B：父进程 = DETACHED 启动的 python（无控制台 hwnd=0）
     子进程不带 flags  → CHILD hwnd=**5181444** ⇒ **新建窗口 ⇒ 会闪** ⚠️
     子进程带 NO_WINDOW → CHILD hwnd=0 ⇒ 无窗口
```

**⇒ 会闪的必要条件 =「运行时父进程无控制台」AND「该调用不带 flags」**

```
父进程有无控制台取决于**脚本怎么被启动**：
  `py -3 xxx.py`（从 pwsh 跑）    ⇒ 有控制台 ⇒ **不闪**（哪怕不带 flags）
  DETACHED / pythonw / 脱离 Job 起 ⇒ 无控制台 ⇒ **会闪**
```

## 全库统计（审核扫 1169 个 .py / 732 处调用）
```
已带 creationflags/NO_WINDOW : 12
缺 flags                     : 720
  按「是否会被脱离启动」分类：
    A 长跑批处理脚本内        : **13 处**  ← 必须修
    B scripts/diag 一次性探针 : 693 处    ← 父有控制台 ⇒ **不闪**（改了纯浪费 + 改错风险）
    C 其它 scripts 顶层       : **14 处**  ← 大部分必须修
    D 目标为 GUI 程序         :   3 处    ← 不用改
```

## 本脚本做法
```
按 (文件, 行号) 精准处理，只动 A 类 + C 类 —— **不做全库批量插入**
每处：在该调用的右括号前插 `creationflags=P.NO_WINDOW`
若该文件没有 `import paths as P`，改成直接写 `0x08000000`（避免 NameError，
  因为 py_compile 只验语法、验不出 NameError —— 审核指出的关键点）
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPTS = os.path.join(ROOT, 'scripts')

# 审核给的清单：(相对路径, 期望行号, 说明)
TARGETS = [
    # A 类：长跑批处理（必须修）
    ('bootstrap_rebuild.py', 75, 'command 执行'),
    ('bootstrap_rebuild.py', 97, 'pip install'),
    ('bootstrap_rebuild.py', 112, 'argv 执行'),
    ('build_gallery_index.py', 774, '调 build_motion_chain_map --write'),
    ('rebuild_live2d_full.py', 25, '调子脚本'),
    ('transcode_bgm.py', 50, 'FFPROBE'),
    ('transcode_bgm.py', 103, 'FFMPEG 时长探测'),
    ('transcode_bgm.py', 170, 'FFMPEG 转码'),
    ('transcode_bgm.py', 216, 'FFMPEG 转码'),
    ('update_pipeline.py', 71, 'taskkill'),
    ('update_pipeline.py', 81, '-'),
    ('update_pipeline.py', 84, '-'),
    ('update_pipeline.py', 87, '-'),
    # C 类：其它 scripts 顶层（大部分必须修）
    ('build_bgm_index.py', 229, 'ffprobe'),
    ('export_cue_audio.py', 53, 'VGMSTREAM'),
    ('export_cue_audio.py', 61, 'FFMPEG'),
    ('extract_live2d_voice.py', 115, 'VGMSTREAM'),
    ('extract_live2d_voice.py', 125, 'FFMPEG'),
    ('extract_cpk.py', 85, '解包'),
    ('extract_cpk.py', 127, '解包'),
    ('deploy_gallery.py', 40, 'git diff（每次 DoD 收尾都跑）'),
    ('install_git_hooks.py', 31, 'git rev-parse'),
    ('mumu_adb.py', 39, 'adb'),
    ('mumu_sync.py', 69, 'MuMu 管理器'),
    ('mumu_sync.py', 100, 'MuMu 管理器'),
]

PAT = re.compile(r'subprocess\.(run|Popen|call|check_output|check_call)\s*\(')
FLAGS = '0x08000000'          # CREATE_NO_WINDOW 字面量（避开 import 依赖）


def find_call_end(lines, start):
    """从 start 行起找配对右括号所在行。"""
    depth = 0
    started = False
    for k in range(start, min(start + 14, len(lines))):
        for ch in lines[k]:
            if ch == '(':
                depth += 1
                started = True
            elif ch == ')':
                depth -= 1
        if started and depth <= 0:
            return k
    return None


def main():
    dry = '--apply' not in sys.argv
    done = skip = err = 0
    notes = []

    for rel, want_line, desc in TARGETS:
        fp = os.path.join(SCRIPTS, rel)
        if not os.path.isfile(fp):
            notes.append(f'  ✗ {rel}: 文件不存在')
            err += 1
            continue
        text = io.open(fp, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in text else '\n'
        lines = text.replace('\r\n', '\n').split('\n')

        # 行号可能漂移：以期望行为起点，向上/下各找 3 行内的 subprocess 调用
        idx = None
        for delta in (0, -1, 1, -2, 2, -3, 3):
            k = want_line - 1 + delta
            if 0 <= k < len(lines) and PAT.search(lines[k]):
                idx = k
                break
        if idx is None:
            notes.append(f'  ✗ {rel}:L{want_line} 附近找不到 subprocess 调用（{desc}）')
            err += 1
            continue

        end = find_call_end(lines, idx)
        if end is None:
            notes.append(f'  ✗ {rel}:L{want_line} 找不到配对右括号')
            err += 1
            continue

        body = '\n'.join(lines[idx:end + 1])
        if 'creationflags' in body:
            skip += 1
            notes.append(f'  ⊘ {rel}:L{idx+1} 已有 creationflags')
            continue

        ln = lines[end]
        pos = ln.rfind(')')
        if pos < 0:
            notes.append(f'  ✗ {rel}:L{end+1} 行内没有 )')
            err += 1
            continue

        if dry:
            notes.append(f'  · {rel}:L{idx+1}(结束 L{end+1}) 将插入 creationflags={FLAGS}  [{desc}]')
        else:
            # 🔴 §370b **插入必须先判分隔符**（我第一版直接拼，把
            #    ufsize=1) 变成 ufsize=1creationflags=... ⇒ 13 个文件全部语法错）
            #    ## 判据
            #    `
            #    ln[:pos].rstrip() 以 , 或 ( 结尾 ⇒ 已有分隔，直接插  creationflags=X, 
            #    否则                            ⇒ **先补一个逗号** , creationflags=X
            #    `
            before = ln[:pos].rstrip()
            if not before:
                # ) **单独成行** ⇒ 参数在上一行，不能在这里加前导逗号
                prev = lines[end - 1].rstrip() if end > 0 else ''
                if not prev.endswith(','):
                    lines[end - 1] = lines[end - 1].rstrip() + ','
                ins = f' creationflags={FLAGS}'
            elif before.endswith(',') or before.endswith('('):
                ins = f' creationflags={FLAGS}, '
            else:
                ins = f', creationflags={FLAGS}'
            lines[end] = ln[:pos] + ins + ln[pos:]
            io.open(fp, 'w', encoding='utf-8', newline='').write(nl.join(lines))
            notes.append(f'  ✅ {rel}:L{idx+1}(结束 L{end+1}) 已插入  [{desc}]')
        done += 1

    print('=' * 78)
    print(f'{"[dry-run]" if dry else "[apply]"} 精准修 NO_WINDOW（审核清单 A+C 类）')
    print('=' * 78)
    for n in notes:
        print(n)
    print(f'\n  处理 {done}，跳过 {skip}，失败 {err}')
    if dry:
        print('\n加 --apply 实际写盘')
    return 0 if err == 0 else 1


if __name__ == '__main__':
    sys.exit(main())