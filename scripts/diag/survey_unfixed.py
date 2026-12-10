"""盘点所有历史记录里提到的未修项，逐项实测状态。

## 来源
1. 本会话各 docs/*.md 的「未修 / 待办 / 遗留」段
2. TODO / FIXME 注释
3. verify_pipeline_sync 的报红项
4. 之前审核员指出但我可能没修完的
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def read(p):
    try:
        return io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        return None


print('=' * 78)
print('① 本会话文档里标记为「未修 / 待办 / 遗留」的条目')
print('=' * 78)

DOCS = [
    'docs/AUDIT_REJECT_FIX_zerocdp.md',
    'docs/FIX_audit_final3.md',
    'docs/FIX_bak_dupstate_orphans.md',
    'docs/FIX_gpi_and_getmodelref.md',
    'docs/FIX_hud_panel_summaryfn.md',
    'docs/FIX_view_set_tdz.md',
    'docs/BATCH15_module_ownership_split.md',
    'docs/STATUS_zero_cdp_selftest.md',
    'docs/MODULE_OWNERSHIP.md',
]

KEY = re.compile(r'(未修|待修|未完成|遗留|待办|⏳|❌|TODO|FIXME)')
for d in DOCS:
    s = read(os.path.join(ROOT, d))
    if not s:
        continue
    hits = []
    for i, l in enumerate(s.split('\n'), 1):
        t = l.strip()
        if KEY.search(t) and len(t) > 10 and not t.startswith('```'):
            hits.append((i, t[:110]))
    if hits:
        print()
        print('--- %s (%d 条) ---' % (d, len(hits)))
        for i, t in hits[:8]:
            print('  L%-4d %s' % (i, t))
        if len(hits) > 8:
            print('  ...（还有 %d 条）' % (len(hits) - 8))

print()
print('=' * 78)
print('② 源码里的 TODO / FIXME / XXX')
print('=' * 78)
n = 0
for base in ['gallery_src', 'scripts']:
    d = os.path.join(ROOT, base)
    for root, dirs, files in os.walk(d):
        if '.git' in root or '__pycache__' in root:
            continue
        for fn in files:
            if not fn.endswith(('.js', '.py', '.html')):
                continue
            p = os.path.join(root, fn)
            try:
                lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
            except OSError:
                continue
            for i, l in enumerate(lines, 1):
                if re.search(r'\b(TODO|FIXME|XXX|HACK)\b', l) and not l.strip().startswith('*'):
                    rel = os.path.relpath(p, ROOT)
                    print('  %-46s L%-5d %s' % (rel, i, l.strip()[:70]))
                    n += 1
                    if n >= 25:
                        break
            if n >= 25:
                break
        if n >= 25:
            break
    if n >= 25:
        break
print('  共 %d 条（上限 25）' % n)