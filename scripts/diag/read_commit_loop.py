#!/usr/bin/env python3
"""S712 读 paramExec.commit 的写入循环（找影子层插入点）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    lines = io.open(P, encoding='utf-8', errors='ignore').read().split('\n')
    si = None
    for i, l in enumerate(lines):
        if 'const commit=(core)=>' in l:
            si = i
            break
    if si is None:
        print('FAIL: commit 未找到')
        return 1
    print('commit 起始 L%d' % (si + 1))
    skip = ('//', '*', '/*', '`')
    n = 0
    for k in range(si, min(si + 260, len(lines))):
        s = lines[k]
        st = s.strip()
        if not st:
            continue
        if st.startswith(skip):
            continue
        # 只打印代码行（含关键字）
        if any(t in s for t in ('setParameterValue', 'getParameterIndex', 'for(',
                                'for ', 'if(', 'const ', 'let ', 'varb',
                                'BLEND', 'return', 'cells', 'lastSnap')):
            print('  %5d | %s' % (k + 1, s[:100]))
            n += 1
            if n > 42:
                break
    return 0


if __name__ == '__main__':
    sys.exit(main())