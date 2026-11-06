# S427 scan the frontend for model-name hardcodes (the auditor's real criterion for
# "ougen_8 special-case that must be globalised").
# The mechanism-coverage audit says: low coverage is fine (upstream data is sparse);
# the REAL defect is a code branch like `if(sk.key==='ougen_8')` or a table keyed by a
# single model name.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# 已知会被引用的模型名（用于区分"注释里的举例"与"代码里的判据"）
# S427b motion-group names are NOT model names. Verified false positive:
# `main_3` (L3955) is a motion GROUP fallback target mirroring upstream
# `string.find(slot1, "main_")` - it is what WF-16 step 12 verifies.
GROUP_PREFIX = ('main_', 'idle', 'touch_', 'touchidle', 'touchdrag',
                'complete', 'home', 'login', 'mission', 'wedding')
def _is_group_name(n):
    return any(n.startswith(p) for p in GROUP_PREFIX)
MODEL_LIKE = re.compile(r"'([a-z0-9_]+_\d{1,2})'")


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S427 model-name hardcode scan (code branch vs comment example)')
    print('=' * 78)

    hits = []
    for i, l in enumerate(lines):
        s = l.strip()
        # 跳过纯注释行
        if s.startswith('*') or s.startswith('//') or s.startswith('/*') or s.startswith('*/'):
            continue
        m = MODEL_LIKE.search(l)
        if not m:
            continue
        # 只看"判据型"用法：== / === / in / 作为对象键
        tail = l[:len(l) - len(l.lstrip())]
        around = l
        if ('===' in around and m.group(1) in around) or \
           ('==' in around and m.group(1) in around) or \
           (m.group(1) + ':') in around or \
           ('[' + "'" + m.group(1) + "'" + ']') in around:
            if _is_group_name(m.group(1)):
                continue
            hits.append((i + 1, m.group(1), s[:100]))

    print('代码型（非注释）命中 %d 处：\n' % len(hits))
    for ln, name, txt in hits[:30]:
        print('  L%-6d %-18s %s' % (ln, name, txt))

    print('')
    print('=' * 78)
    if not hits:
        print('OK 没有模型名硬编码判据（覆盖率差异全部来自真源数据稀疏）')
    else:
        print('WARN 有 %d 处模型名出现在代码判据里，需逐个确认是否为"单模型特例"' % len(hits))
    print('=' * 78)
    return 0 if not hits else 1


if __name__ == '__main__':
    sys.exit(main())