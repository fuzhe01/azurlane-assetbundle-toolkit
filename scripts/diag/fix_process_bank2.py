#!/usr/bin/env python3
"""§376b 按**行号**改 `process_bank`：加 `fill_missing` 参数（避免字符串锚点失配）。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\extract_cv_voice.py'

NEW_BODY = [
    'def process_bank(cv, acb, out_audio, skip_done=False, fill_missing=False):',
    '    """解一个语音包 → 写 ogg。',
    '',
    '    ## 🔴 2026-11-07（§376）**修 skip_done 的「整包复用」永久漏导**',
    '    ```',
    '    原逻辑：目录里有 1 个 ogg ⇒ **整包复用**',
    '    ⇒ 之前部分失败的包（cv-80201 只导出 35/83、cv-79902 40/78、cv-70502 58/79）',
    '      **永远补不全** ⇒ 实测缺 52 条，全部是「源包里有但我们漏了」⇒ 真缺陷',
    '    ```',
    '    ## `fill_missing=True` 的语义',
    '    ```',
    '    每个包都**解包**（vgmstream 快），但只对**缺失的 cue** 跑 ffmpeg 转码',
    '    ⇒ 已有且 size>=1024 的跳过转码（省 ffmpeg 的慢步骤）',
    '    ```',
    '    """',
    "    dst_dir = os.path.join(out_audio, 'cv-%d' % cv)",
    '    have = set()',
    '    if os.path.isdir(dst_dir):',
    "        have = {os.path.splitext(f)[0] for f in os.listdir(dst_dir)",
    "                if f.endswith('.ogg')",
    "                and os.path.getsize(os.path.join(dst_dir, f)) >= 1024}",
    '',
    '    if skip_done and not fill_missing and have:',
    '        # 纯增量模式：整包已解过就复用（保留原行为，全量重跑时它是对的）',
    '        return cv, sorted(have)',
    '',
    '    with tempfile.TemporaryDirectory(dir=DIAG) as tmp:',
    '        names = decode_bank(acb, tmp)',
    '        keep = [n for n in names if not SONG.match(n)]',
    '        wrote = 0',
    '        for n in keep:',
    '            if fill_missing and n in have:',
    '                continue          # ★ 补缺模式：已有的不重复转码',
    "            to_ogg(names[n], os.path.join(dst_dir, n + '.ogg'))",
    '            wrote += 1',
    '        if fill_missing and wrote:',
    "            print('  cv-%d 补转 %d 个（原有 %d / 共 %d）'",
    '                  % (cv, wrote, len(have), len(keep)), flush=True)',
    '        return cv, sorted(keep)',
]


def main():
    before = hashlib.md5(io.open(P, 'rb').read()).hexdigest()
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'fill_missing' in text:
        print('⊘ 已修')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找 `def process_bank(` 起始，到 `return cv, sorted(keep)`
    si = ei = None
    for i, l in enumerate(lines):
        if l.startswith('def process_bank('):
            si = i
            break
    if si is None:
        print('✗ 找不到 process_bank')
        return 1
    for k in range(si, min(si + 20, len(lines))):
        if 'return cv, sorted(keep)' in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到函数结束')
        return 1
    print(f'替换 L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    lines[si:ei + 1] = NEW_BODY

    out = nl.join(lines)
    if hashlib.md5(io.open(P, 'rb').read()).hexdigest() != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('✅ 已改 process_bank')
    print('   ⚠️ 还需把 fill_missing 从 CLI 透传到 run() → process_bank')
    return 0


if __name__ == '__main__':
    sys.exit(main())