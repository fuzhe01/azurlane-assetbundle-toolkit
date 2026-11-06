#!/usr/bin/env python3
"""§335b 按**行号**插入 `:567 _Resume` 重排（CRLF/缩进用脚本算，不硬写）。

定位：含 `_lastT=tm.elapsed;` 且前面 2 行含 `_pauseAt=null` 的那一处（= 暂停结束分支）。
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

INSERT = [
    "            /* 🔴 2026-11-06（§335）**暂停恢复后重排 30s** —— 真源 `mainbasepainting.lua:567 _Resume`",
    "               ## 行为差异（审核给的）",
    "               ```",
    "               不补 ⇒ 暂停很久再恢复 ⇒ 30s 早就过期 ⇒ **恢复瞬间就播**",
    "               真源语义 = 恢复后重新数 30 秒",
    "               ```",
    "               ⚠️ 只补 :506/:567 两处，**不补 :208/:224** ——",
    "                  审核明确指出那两处补了会造成「重复排程」 */",
    "            try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§335' in text:
        print('⊘ 已补')
        return 0
    lines = text.split('\n')

    # 找 `_lastT=tm.elapsed;` 且前面 1-3 行含 `_pauseAt=null`
    tgt = None
    for i, l in enumerate(lines):
        if '_lastT=tm.elapsed;' in l:
            ctx = ''.join(lines[max(0, i - 3):i])
            if '_pauseAt=null' in ctx:
                tgt = i
                break
    if tgt is None:
        print('✗ 找不到暂停恢复分支')
        return 1
    ind = len(lines[tgt]) - len(lines[tgt].lstrip())
    print(f'插入点: L{tgt+1}（缩进 {ind}）')

    tail = lines[tgt][len(lines[tgt].rstrip('\r')):]
    new = [(' ' * ind + s.lstrip() + tail) if s.strip() else (s + tail)
           for s in INSERT]
    # 保持与目标行同缩进
    new = []
    for s in INSERT:
        new.append((' ' * ind + s.strip()) + tail)

    lines[tgt + 1:tgt + 1] = new
    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已插入 {len(new)} 行  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())