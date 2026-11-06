#!/usr/bin/env python3
"""§376c 透传 `fill_missing`：CLI → run() → process_bank。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\extract_cv_voice.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'fill_missing=a.fill_missing' in text:
        print('⊘ 已透传')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    n = 0

    # ① run() 签名加 fill_missing
    for i, l in enumerate(lines):
        if l.startswith('def run(') and 'fill_missing' not in l:
            lines[i] = l.replace('skip_done=False):', 'skip_done=False,\n        fill_missing=False):')
            n += 1
            break

    # ② ThreadPoolExecutor 的 submit 传 fill_missing
    for i, l in enumerate(lines):
        if 'ex.submit(process_bank' in l and 'fill_missing' not in l:
            lines[i] = l.replace('skip_done)', 'skip_done, fill_missing)')
            n += 1
            break

    # ③ probe/sample 路径的 process_bank 调用（若有）
    for i, l in enumerate(lines):
        if 'process_bank(cv, banks[cv]' in l and 'ex.submit' not in l and 'fill_missing' not in l:
            lines[i] = l.replace('skip_done)', 'skip_done, fill_missing)')
            n += 1

    # ④ argparse 加 --fill-missing
    for i, l in enumerate(lines):
        if "ap.add_argument('--skip-done'" in l:
            # 找到该 add_argument 块结束（右括号所在行）
            depth = 0
            end = None
            for k in range(i, min(i + 6, len(lines))):
                for ch in lines[k]:
                    if ch == '(':
                        depth += 1
                    elif ch == ')':
                        depth -= 1
                if depth <= 0:
                    end = k
                    break
            if end is not None:
                ind = ' ' * (len(lines[i]) - len(lines[i].lstrip()))
                lines[end + 1:end + 1] = [
                    ind + "# 🔴 §376：补缺模式 —— 解包后只转码缺失的 cue",
                    ind + "#   用于修「skip_done 整包复用导致半截包永远补不全」",
                    ind + "ap.add_argument('--fill-missing', action='store_true',",
                    ind + "                help='补缺模式：解包但只转码缺失的 cue（修半截包）')",
                ]
                n += 1
            break

    # ⑤ --all 分支传 fill_missing
    for i, l in enumerate(lines):
        if 'skip_done=a.skip_done))' in l:
            lines[i] = l.replace('skip_done=a.skip_done))',
                                 'skip_done=a.skip_done,\n                   fill_missing=a.fill_missing))')
            n += 1
            break

    if n == 0:
        print('✗ 未改任何处')
        return 1
    out = nl.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改 {n} 处')
    return 0


if __name__ == '__main__':
    sys.exit(main())