#!/usr/bin/env python3
"""关键验收闸门化：把本轮最该有断言的 3 个脚本改成真闸门。

## 优先级（按「这条结论支撑了多少后续判断」排）
```
① verify_truth_param.py   —— 支撑「state_sets 生效」的核心结论（§290/§292）
② verify_stopdrag_pos.py  —— 支撑「isApplyStopDrag 生效」的结论（§294）
③ verify_fixed_target.py  —— 已有纯函数 7/7（已能失败，无需改）
```
本脚本只做 ①②，其余留给后续轮次（一次改太多又会失控）。
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

D = r'D:\azurlane-assetbundle-toolkit\scripts\diag'

# ① 给 verify_truth_param.py 加断言
TRUTH_ADD = '''
    # ═══ 🔴 2026-11-06（§298）**闸门化**：原版只 print，无条件 return 0 ═══
    from assertkit import Assert as _A
    _a = _A('truth_param')
    try:
        _t1 = json.loads(t1) if isinstance(t1, str) else {}
    except Exception:
        _t1 = {}
    _a.check(f'阳性：__l2TruthFor({trgKey!r}) 必须含目标参数 {r0["param"]}',
             _t1, ok=(r0['param'] in _t1))
    _a.check(f'阳性值必须等于 state_sets 的值 {r0["ss"][trgKey]}',
             _t1, ok=(_t1.get(r0['param']) == r0['ss'][trgKey]))
    try:
        _t2 = json.loads(t2) if isinstance(t2, str) else {}
    except Exception:
        _t2 = {}
    _a.check('阴性（有区分力）：动作名**不许**混进 pins',
             _t2, ok=len(_t2.get('leakedIntoPins') or []) == 0)
    try:
        _cm = json.loads(cm) if isinstance(cm, str) else {}
    except Exception:
        _cm = {}
    _a.check('产品路径：commit 必须读到该参数被写入',
             _cm, ok=(r0['param'] in (_cm or {})))
    _a.finish()
'''

# ② 给 verify_stopdrag_pos.py 加断言
STOPDRAG_ADD = '''
    # ═══ 🔴 2026-11-06（§298）**闸门化** ═══
    from assertkit import Assert as _A
    _a = _A('stopdrag_pos')
    def _j(s):
        try:
            return json.loads(s) if isinstance(s, str) else {}
        except Exception:
            return {}
    _i = _j(inj)
    _s3 = _j(st3b)
    _s2 = _j(st2)
    _a.check('① 注入成功 且 hasDragDown=true',
             _i, ok=bool((_i.get('state') or {}).get('hasDragDown')))
    _a.check('③ 对照：不播动作时 hasDragDown 仍为 true（收尾不是自动的）',
             _s3, ok=bool((_s3.get('state') or {}).get('hasDragDown'))
             and (_s3.get('count') == 0))
    _a.check('② 拖动中播动作 ⇒ hasDragDown 变 false',
             _s2, ok=not bool((_s2.get('state') or {}).get('hasDragDown')))
    _a.check('② 且收尾计数 = 1（只收一次）',
             _s2, ok=(_s2.get('count') == 1))
    _a.finish()
'''


def patch(fname, marker, add_code):
    p = os.path.join(D, fname)
    if not os.path.isfile(p):
        print(f'  ✗ {fname} 不存在')
        return False
    raw = io.open(p, encoding='utf-8', newline='').read()
    if 'assertkit' in raw:
        print(f'  ⊘ {fname} 已有断言，跳过')
        return False
    if marker not in raw:
        print(f'  ✗ {fname} 锚点未找到（{marker[:40]}）')
        return False
    raw = raw.replace(marker, add_code + '\n' + marker, 1)
    io.open(p, 'w', encoding='utf-8', newline='').write(raw)
    print(f'  ✅ {fname} 已加断言')
    return True


def main():
    print('=' * 88)
    print('关键验收闸门化')
    print('=' * 88)

    # verify_truth_param.py：在 ws.close() 之前插入断言
    patch('verify_truth_param.py', "    ws.close()", TRUTH_ADD)
    # verify_stopdrag_pos.py：同
    patch('verify_stopdrag_pos.py', "    ws.close()", STOPDRAG_ADD)

    print()
    print('语法检查:')
    import ast
    for f in ('verify_truth_param.py', 'verify_stopdrag_pos.py'):
        p = os.path.join(D, f)
        try:
            ast.parse(open(p, encoding='utf-8').read())
            print(f'  ✅ {f} 语法OK')
        except SyntaxError as e:
            print(f'  ❌ {f} 语法错误: {e}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
