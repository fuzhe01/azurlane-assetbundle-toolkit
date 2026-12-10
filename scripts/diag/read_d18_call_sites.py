"""只读：逐处读 5 处硬编码 6 的上下文，判断点击 vs 拖拽语义。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
lines = io.open(r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html',
                encoding='utf-8', errors='replace').read().split('\n')

for ln in [2869, 19377, 19391, 19409, 19416]:
    print('=' * 80)
    print('=== L%d ===' % ln)
    for j in range(max(0, ln - 8), min(ln + 7, len(lines))):
        mark = '  ←★' if j + 1 == ln else ''
        print('%5d| %s%s' % (j + 1, lines[j][:98], mark))