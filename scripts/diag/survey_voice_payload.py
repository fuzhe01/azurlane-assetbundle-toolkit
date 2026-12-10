"""只读：盘点语音点击 L2869 的可观测载荷（用于补运行时判据）。

## 背景
D18 主路径已有 __l2ClickRule.isClick 判据（6/6 PASS）。
语音点击 L2869（mountSkinVoice 的 clickEl）已修，但没有运行时判据。
审核 audit-d18-exec 建议：读音频请求 URL / audio.currentSrc / 字幕正文 / tap key，
不要读"函数存在"。

## 本脚本只读盘点
1. 找 playTap 的实现与它的可观测副作用
2. 找 voice map / 字幕出口
3. 找现有音频相关诊断出口
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=== playTap 定义 ===')
for fn in os.listdir(os.path.join(ROOT, 'gallery_src')):
    if not fn.endswith(('.js', '.html')):
        continue
    p = os.path.join(ROOT, 'gallery_src', fn)
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    for i, l in enumerate(lines, 1):
        if re.search(r'(const|function)\s+playTap|playTap\s*=\s*\(', l):
            print('  %s L%d: %s' % (fn, i, l.strip()[:110]))
            for j in range(i, min(i + 18, len(lines))):
                if re.search(r'audio|\.src|play\(|__l2|tap', lines[j]):
                    print('      %4d| %s' % (j + 1, lines[j].strip()[:100]))

print()
print('=== 音频/语音相关 window 出口 ===')
for fn in os.listdir(os.path.join(ROOT, 'gallery_src')):
    if not fn.endswith(('.js', '.html')):
        continue
    p = os.path.join(ROOT, 'gallery_src', fn)
    try:
        s = io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        continue
    for i, l in enumerate(s.split('\n'), 1):
        if re.search(r'window\.__l2(Voice|Tap|Audio|Subtitle|Word)', l):
            print('  %s L%d: %s' % (fn, i, l.strip()[:100]))