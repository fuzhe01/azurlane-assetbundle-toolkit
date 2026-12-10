"""只读：找「点击判定区→fireTrigger」的实际入口与位移判定。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

# 找 onUp 里所有调用的 fireTrigger / play(hit) 附近，以及 heldMs / moved
for i, l in enumerate(lines):
    if re.search(r'(fireTrigger\(|play\(hit\)|localHitAll\()', l) and i > 19000:
        # 打印前后 6 行
        print('=' * 76)
        print('命中 L%d: %s' % (i + 1, l.strip()[:90]))
        for j in range(max(0, i - 5), min(i + 4, len(lines))):
            mark = ' ←' if j == i else ''
            print('  %5d| %s%s' % (j + 1, lines[j][:92], mark))