"""批17 功能判据盘点：12 项各自的**功能载荷判据**现状（不是诊断出口）。

## 方法论依据
用户铁律：判据不许读状态标签（出口存在/常量值），要读载荷（参数前后差/动作真的播/状态真的迁移）。
本脚本只读扫 scripts/diag/probes/* 与相关验证脚本，判断每项是否已有功能载荷判据。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SCAN_DIRS = [os.path.join(ROOT, 'scripts', 'diag'),
             os.path.join(ROOT, 'scripts', 'diag', 'probes')]

# 每项：功能载荷判据关键词（动作真的发生 / 参数真的变化 / 状态真的迁移）
ITEMS = {
    'D4':  ['stepSmooth', 'done', '到位'],
    'D18': ['checkClick', 'click_cd', 'CLICK_RADIUS'],
    'D19': ['type3Hold', '连播', 'heldMs', 'actionListIndex'],
    'D20': ['type8', 'charge', '充能'],
    'D21': ['const_fit', 'FIT', '定值'],
    'D24': ['type13', 'parameterMove', 'moveCheckStep'],
    'D27': ['getChangeCheckName', 'hasAbsChange', '边沿'],
    'D30': ['listenerApply', 'listener', 'change'],
    'D32': ['actionListIndex', '轮转', 'rotate'],
    'D33': ['stopDrag', 'StopDrag', 'dragging'],
    'D35': ['gate', 'idleSet', '门控'],
    'L1':  ['computeFraming', 'framing', '构图'],
}

texts = {}
for d in SCAN_DIRS:
    if not os.path.isdir(d):
        continue
    for fn in os.listdir(d):
        if fn.endswith(('.js', '.py')):
            p = os.path.join(d, fn)
            try:
                texts[fn] = io.open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                pass

print('%-5s %-24s %-10s %s' % ('项', '功能关键词', '命中脚本数', '判据形态判断'))
print('-' * 78)
for k, kws in ITEMS.items():
    hits = []
    has_behavior = False
    has_negative = False
    for fn, txt in texts.items():
        n = sum(1 for kw in kws if kw in txt)
        if n:
            hits.append(fn)
        # 行为判据形态：断言返回值变化 / 前后差
        if re.search(r'before.*after|前后|diff|变化|> 0|!==|!=', txt) and n:
            has_behavior = True
        if re.search(r'阴性|NEG|negative|关掉|消融', txt) and n:
            has_negative = True
    shape = []
    if has_behavior:
        shape.append('载荷')
    if has_negative:
        shape.append('阴性')
    if not shape:
        shape = ['仅常量/存在']
    print('%-5s %-24s %-10d %s' % (k, ','.join(kws)[:22], len(hits),
                                    '+'.join(shape)))

print()
print('=== D18 专项：现有全部 CLICK_RADIUS 相关断言 ===')
for fn, txt in texts.items():
    for i, l in enumerate(txt.split('\n'), 1):
        if 'CLICK_RADIUS' in l and re.search(r'eq\(|near\(|assert|expect', l):
            print('  %s L%d: %s' % (fn, i, l.strip()[:90]))
