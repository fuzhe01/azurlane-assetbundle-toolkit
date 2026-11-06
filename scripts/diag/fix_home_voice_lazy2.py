#!/usr/bin/env python3
"""§382b 在 `openShip(s,from)` 里挂预热调用（上一版锚点写成 `openShip(s)` 没匹配到）。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
ANCHOR = 'function openShip(s,from){'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2WarmVoice&&window.__l2WarmVoice' in text:
        print('⊘ 已挂')
        return 0
    if ANCHOR not in text:
        print(f'✗ 找不到 {ANCHOR}')
        return 1
    nl = '\r\n' if '\r\n' in text else '\n'
    ins = (nl +
           "  /* 🔴 2026-11-07（§382）**进详情页才预热语音两表**（首页不付 11.2MB）" + nl +
           "     实测首页无条件加载 skin_voice 5.5MB + skin_words 5.9MB = 11.2MB / 914ms" + nl +
           "     而首页只显示 170 张卡片，这两张表完全用不到" + nl +
           "     ⇒ 预热移到此处：进详情立即预热（原收益不变），首页 0 KB" + nl +
           "     ⚠️ 不要改成 requestIdleCallback：首页照样会跑，仍然付 11.2MB 只是延后 */" + nl +
           "  try{ window.__l2WarmVoice&&window.__l2WarmVoice(); }catch(e){}" + nl)
    text = text.replace(ANCHOR, ANCHOR + ins, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已挂  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())