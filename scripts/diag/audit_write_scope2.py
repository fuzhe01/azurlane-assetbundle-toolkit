# S442 fix the enclosing-scope search: paramExec spans L8160..~8390 (commit inside it),
# so a 500-line upward window was too small for L8342. Use the real boundaries:
#   paramExec block = from `const paramExec=(()=>{` to the matching close
# Also classify the rest by semantic role (each layer's own priority), listing them
# explicitly so the whitelist can be frozen in-repo.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# 语义白名单（每类都要有理由；行号仅用于报告，判据按"所属函数"匹配）
SEMANTIC = [
    ('commit 内（唯一裁决点）', 'paramExec-commit'),
    ('装扮 pin 层（c2/core2/pins，走 __l2PinsSkipIdleCurve 让路）', 'pins-layer'),
    ('视线跟随 _lookWrite（有 __l2ParamExecPut 优先分支）', 'look-layer'),
    ('装扮 toggle tween 插值（过渡过程本身要压过曲线）', 'tween'),
    ('滑块拖动（连续调节，无过渡语义）', 'slider'),
    ('状态开关立即写（真源 setParameterValue 等价）', 'state-now'),
    ('physics 覆盖（§334 已加 isFinite 守卫）', 'physics'),
    ('初始化清零（一次性）', 'init'),
    ('诊断 census 回显', 'diag'),
]


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    # 找 paramExec 块边界
    start = None
    for i, l in enumerate(lines):
        if l.strip().startswith('const paramExec='):
            start = i
            break
    end = None
    if start is not None:
        depth = 0
        started = False
        for k in range(start, min(start + 400, len(lines))):
            for ch in lines[k]:
                if ch == '{':
                    depth += 1
                    started = True
                elif ch == '}':
                    depth -= 1
            if started and depth <= 0:
                end = k
                break

    print('=' * 78)
    print('S442 paramExec block: L%s..L%s'
          % (start + 1 if start else '?', end + 1 if end else '?'))
    print('=' * 78)

    # 重新统计全部 setParameterValueById
    hits = []
    for i, l in enumerate(lines):
        if 'setParameterValueById' not in l:
            continue
        s = l.strip()
        if s.startswith('*') or s.startswith('//') or s.startswith('/*') or s.startswith('*/'):
            continue
        if 'indexOf' in s or 'REPLACE' in s or '曾是' in s:
            continue
        in_pe = (start is not None and end is not None and start <= i <= end)
        # 语义归类
        key = None
        ctx = '\n'.join(lines[max(0, i - 6):i + 2])
        if in_pe and 'commit' in ctx:
            key = 'paramExec-commit'
        elif re.search(r'\bc2\.|\bcore2\.|\bpins\b', ctx):
            key = 'pins-layer'
        elif '_lookWrite' in ctx or '_lookViaPE' in ctx:
            key = 'look-layer'
        elif re.search(r'l2dRevert|t\.from|del\s*\[', ctx):
            key = 'tween'
        elif re.search(r'sliderMove|grab|drag', ctx):
            key = 'slider'
        elif '_pendMap' in ctx or '立刻写' in ctx:
            key = 'state-now'
        elif 'PhysOver' in ctx or 'rv-cur' in ctx:
            key = 'physics'
        elif re.search(r'for\s*\(.*of\s+\[', ctx) or '清零' in ctx:
            key = 'init'
        hits.append((i + 1, key or 'UNCLASSIFIED', s[:80], in_pe))

    import collections
    c = collections.Counter(k for _, k, _, _ in hits)
    print('分类统计（非注释）:')
    for k, n in sorted(c.items(), key=lambda x: -x[1]):
        print('  %-22s %d' % (k, n))

    unc = [x for x in hits if x[1] == 'UNCLASSIFIED']
    print('')
    if unc:
        print('未分类 %d 处（需人工给语义）:' % len(unc))
        for ln, _, t, ipe in unc:
            print('  L%-6d inParamExec=%-5s %s' % (ln, ipe, t))
    else:
        print('OK 全部已归类')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())