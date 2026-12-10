"""批17 判据质量审计：12 项"真页面验证"里，哪些只有常量断言（状态标签）？

背景：
  BATCH17_EXIT_SURVEY.md 标 12 项"真页面验证通过"
  但判据表里 D4/D18 写的是「断言 === 0.05/30」
  ⇒ 需要核实：是否有载荷验证配套？还是只有常量断言？

本脚本只读，逐项扫探针里的断言形态：
  · 常量断言（eq(X.CONST, value)）     → 状态标签，弱
  · 行为断言（调函数看返回值/副作用） → 载荷，强
  · 阴性对照（关参数后必须不变）      → 区分力
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PROBES = os.path.join(ROOT, 'scripts', 'diag', 'probes')

items = {
    'D4':  ('VALUE_EPS', 'stepSmooth'),
    'D18': ('CLICK_RADIUS', 'checkClick'),
    'D19': ('_type3', 'type3'),
    'D20': ('type8', 'charge'),
    'D21': ('const_fit', 'FIT'),
    'D24': ('type13', 'parameterMove'),
    'D27': ('getChangeCheckName', 'change'),
    'D30': ('ListenerApply', 'listener'),
    'D32': ('actionListIndex', 'rotate'),
    'D33': ('stopDrag', 'StopDrag'),
    'D35': ('gate', 'Gate'),
    'L1':  ('computeFraming', 'framing'),
}

all_txt = ''
for fn in os.listdir(PROBES):
    if fn.endswith('.js'):
        try:
            all_txt += io.open(os.path.join(PROBES, fn),
                               encoding='utf-8', errors='replace').read() + '\n'
        except OSError:
            pass

print('%-5s %-24s %-8s %-8s %-8s' % ('项', '关键词', '常量断言', '行为断言', '阴性对照'))
print('-' * 70)
for k, (kw, behavior) in items.items():
    n_const = len(re.findall(r'eq\([^,]*' + re.escape(kw) + r'[^,]*,\s*[\d.]+\)', all_txt))
    n_behav = len(re.findall(r'\b' + re.escape(behavior) + r'\b', all_txt))
    n_neg = len(re.findall(r'阴性|NEG|negative|WRONG', all_txt))
    print('%-5s %-24s %-8d %-8d %-8d' % (k, kw[:22], n_const, n_behav, n_neg))

print()
print('=== D18 CLICK_RADIUS 的全部断言上下文 ===')
for fn in os.listdir(PROBES):
    if not fn.endswith('.js'):
        continue
    p = os.path.join(PROBES, fn)
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    for i, l in enumerate(lines, 1):
        if 'CLICK_RADIUS' in l and re.search(r'eq\(|near\(|assert', l):
            print('  %s L%d: %s' % (fn, i, l.strip()[:90]))
            for j in range(i - 1, min(i + 3, len(lines))):
                print('        %s' % lines[j].strip()[:88])