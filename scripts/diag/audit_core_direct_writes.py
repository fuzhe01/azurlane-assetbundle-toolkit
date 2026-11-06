# S440 sealed-core criterion 3 (auditor's): enumerate every `core.setParameterValueById`
# call in product code, classify it into
#   COMMIT      - the single arbitration point (paramExec.commit)
#   WHITELIST   - legitimately outside the arbitration chain (mouth/tween/init/diag)
#   VIOLATION   - direct write that bypasses arbitration => must be 0
# The auditor's rule: 白名单外的产品直写点数量必须为 0，且白名单登记在案.
# This script prints the classification so the whitelist can be frozen in-repo.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# 白名单：语义上不属于「参数裁决链」的写入（每一条都要有理由）
WL_PATTERNS = [
    # 口型（音频驱动，不与姿态竞争）
    (r'ParamMouthOpen', 'mouth'),
    (r'ParamMouthForm', 'mouth'),
    # 初始化清零（一次性）
    (r'for\s*\(.*\bof\s+\[', 'init-loop'),
    # 诊断 census 包装
    (r'_origSet', 'census-echo'),
]


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S440 sealed-core criterion 3: direct-write census')
    print('=' * 78)

    hits = []
    for i, l in enumerate(lines):
        if 'setParameterValueById' not in l:
            continue
        s = l.strip()
        # 跳过注释
        if s.startswith('*') or s.startswith('//') or s.startswith('/*') or s.startswith('*/'):
            hits.append((i + 1, 'COMMENT', s[:90]))
            continue
        # 收集上下文 3 行
        ctx = '\n'.join(lines[max(0, i - 3):i + 3])
        if 'paramExec.commit' in ctx or 'const core=paramExec' in ctx:
            hits.append((i + 1, 'COMMIT', s[:90]))
            continue
        kind = None
        for pat, name in WL_PATTERNS:
            if re.search(pat, ctx) or re.search(pat, l):
                kind = 'WHITELIST:' + name
                break
        if kind is None:
            hits.append((i + 1, 'VIOLATION?', s[:90]))
        else:
            hits.append((i + 1, kind, s[:90]))

    import collections
    c = collections.Counter(k for _, k, _ in hits)
    print('\n分类统计（含注释行）:')
    for k, n in sorted(c.items()):
        print('  %-20s %d' % (k, n))

    print('\n明细（非注释）:')
    for ln, k, t in hits:
        if k == 'COMMENT':
            continue
        print('  L%-6d %-18s %s' % (ln, k, t))

    viol = [x for x in hits if x[1] == 'VIOLATION?']
    print('')
    print('=' * 78)
    if viol:
        print('需人工确认 %d 处（可能是合规但模式未覆盖）:' % len(viol))
        for ln, _, t in viol:
            print('  L%-6d %s' % (ln, t))
    else:
        print('OK 白名单外无未分类直写点')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())