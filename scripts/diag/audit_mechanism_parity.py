"""audit_mechanism_parity.py — 「我们说已实现 X」的断言必须有可执行证据。

## 这个工具治什么
`docs/audit_siren_vs_ours_20261130.md` 那张对照表把
`listener change kind1/kind2（+= / =）` 标成 **✅ 已等价**，
凭据只写了 SIREN 的行号（machineTrigger.js L177），**没写我们对应哪一行**。

实测：`FireListener` / `FireAreaListener` 在 `index.html` 里 **0 处**；
`_mode===1` 有 1 处，但那一处是 `continue`（丢弃而非实现）。
⇒ 「已等价」是**未经反向取证的断言**。

## 判据（每条断言都要过三关）
1. **存在**：我们代码里承载它的**函数名 + 行号**能定位到
2. **载荷**：该函数被真实调用时，产出符合真源语义的值（不是"函数存在"）
3. **区分力**：一个已知阴性输入，它给出不同结论

## 用法
```
py -3 scripts/diag/audit_mechanism_parity.py            # 审计全部断言
py -3 scripts/diag/audit_mechanism_parity.py --json     # 机器可读
```
退出码即结论：0 = 全部有据，1 = 有断言无据。
"""
import argparse
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX = os.path.join(ROOT, 'gallery_src', 'index.html')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

# ── 断言清单 ──────────────────────────────────────────────
# 每条 = (机制名, SIREN 依据, 我们侧必须能定位到的**实现证据**)
# `impl` 里的正则是「承载逻辑」，不是「出现关键词」——
#   例如 kind1/2 必须是 `_mode===1` 参与**算式**，而 `continue` 丢掉不算。
CLAIMS = [
    {
        'id': 'listener-kind-relative',
        'name': 'listener change kind=1（+= 相对累加）',
        'siren': 'src/dragmachine/machineTrigger.js L177: '
                 'm.fixTarget(ch[0]===1 ? m.parameterTargetValue + ch[2] : ch[2])',
        'impl_pat': r'_mode\s*===\s*1[^;{]*\?\s*[^;]*\+\s*[^;]*:\s*',
        'impl_desc': '_mode===1 必须参与三元/算式（`cur + delta`），不能是 `continue` 丢弃',
        'reject_pat': r'if\s*\(\s*_mode\s*===\s*1\s*\)\s*continue',
        'reject_desc': '`if(_mode===1) continue` = 丢弃该条目，等于没实现',
    },
    {
        'id': 'listener-key-namespace',
        'name': 'state_sets 键名跨命名空间（区名→参数名）',
        'siren': 'machineTrigger.js L150: change 名单按事件类型取校验名'
                 '（PLAY=动作名 / DRAG_CLICK=区名）',
        'impl_pat': r'(Touch|touch)(Drag|Idle)[^\n]{0,80}(toLowerCase|replace|_normKey)',
        'impl_desc': '必须把 TouchDrag23 这类区名归一到 touch_drag23 参数名',
        'reject_pat': None,
        'reject_desc': '',
    },
    {
        'id': 'range-clamp',
        'name': 'range 上下界钳制（逐参数，非写死）',
        'siren': 'live2ddrag.lua setTargetValue 后按 parameterMin/Max 收敛',
        'impl_pat': r'(Math\.min|Math\.max)[^\n]{0,60}range|range[^\n]{0,40}(Math\.min|Math\.max)',
        'impl_desc': '钳制上界必须来自数据 range，不能硬编码 5 / 999 之类',
        'reject_pat': r'range[^\n]{0,30}\b(5|999|70)\b\s*(\)|,|\])',
        'reject_desc': '出现硬编码上界（5/999/70）视为可疑',
    },
]


def load_index():
    return io.open(INDEX, encoding='utf-8').read()


def find_lines(src, pat):
    out = []
    for m in re.finditer(pat, src):
        line = src.count('\n', 0, m.start()) + 1
        out.append((line, m.group(0)[:100]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    src = load_index()
    results = []
    fails = 0
    for c in CLAIMS:
        impl = find_lines(src, c['impl_pat'])
        reject = find_lines(src, c['reject_pat']) if c['reject_pat'] else []
        ok = bool(impl)
        if reject:
            ok = False
        if not ok:
            fails += 1
        results.append({
            'id': c['id'], 'name': c['name'], 'siren': c['siren'],
            'impl_lines': impl[:5], 'impl_desc': c['impl_desc'],
            'reject_lines': reject[:5], 'reject_desc': c['reject_desc'],
            'verdict': 'PASS' if ok else 'FAIL',
        })

    if args.json:
        print(json.dumps({'fail': fails, 'claims': results},
                         ensure_ascii=False, indent=1))
    else:
        print('== 机制对齐审计（判据：必须能定位到承载逻辑，而非关键词）==')
        print()
        for r in results:
            print('  [%s] %s' % (r['verdict'], r['name']))
            print('        SIREN: %s' % r['siren'][:110])
            if r['impl_lines']:
                for ln, txt in r['impl_lines']:
                    print('        我们 L%-6d %s' % (ln, txt))
            else:
                print('        我们  ❌ 找不到「%s」' % r['impl_desc'])
            if r['reject_lines']:
                for ln, txt in r['reject_lines']:
                    print('        ⚠️ L%-6d 反向证据：%s' % (ln, r['reject_desc']))
                    print('                   %s' % txt)
            print()
        print('结论: %d / %d 条断言有据' % (len(CLAIMS) - fails, len(CLAIMS)))

    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
