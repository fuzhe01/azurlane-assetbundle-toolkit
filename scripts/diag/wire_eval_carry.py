#!/usr/bin/env python3
"""S571 在派发点传 carry：同一 (model, source_row_id, param) 的 state_set 按序连做。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S571' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """            try:
                if s['type'] in ('state_set', 'no_param_write'):
                    r = fn(ob, s, idle_set, a.state_wait, a.state_timeout)
                else:
                    r = fn(ob, s, idle_set)"""
    NEW = """            try:
                if s['type'] in ('state_set', 'no_param_write'):
                    # ═══ 🔴 S571 同一 (model,row,param) 的 state_set **按序连做** ═══
                    # ## 为什么（决定性实测）
                    # ```
                    # 真源相对语义 = `parameterTargetValue + delta`，而 parameterTargetValue
                    # 是**上一条动作留下的目标值**（玩家先点 A 再点 B）。
                    # eval 每条都 goto_idle 归 0 ⇒ baseline 恒 0 ⇒ 期望算错。
                    #
                    # 实测 beilaosenlin_2/dxbz4 change=[[touch_drag3,+1],[touch_idle18,-1]]：
                    #   touch_drag3  v 0→1  got=1  ✅
                    #   touch_idle18 v 1→0  got=0  ✅  ← **依赖上一条刚写的 1**
                    #   而 eval 归零后 want=abs(0-1)=1 ⇒ 报 FAIL，**但产品是对的**
                    # ```
                    # ⇒ 后续触发组沿用上一条的 after 作为 baseline
                    _ck = None
                    if s['type'] == 'state_set':
                        _i567 = s.get('input') or {}
                        _ck = (str(s.get('model') or ''),
                               str(s.get('source_row_id') or ''),
                               str(_i567.get('param') or ''))
                    _carry = _s571_carry.get(_ck) if _ck else None
                    r = fn(ob, s, idle_set, a.state_wait, a.state_timeout,
                           carry=_carry)
                    if _ck and r.get('verdict') not in ('ERROR',):
                        _aft = (r.get('observed') or {}).get('after')
                        if _aft is not None:
                            _s571_carry[_ck] = _aft
                else:
                    r = fn(ob, s, idle_set)"""

    if OLD not in t:
        print('FAIL: dispatch anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 在 results 初始化之前加 _s571_carry
    OLD2 = """        results = []
        print('\\n[规格判决]')"""
    NEW2 = """        results = []
        # S571 carry 表：同一 (model,row,param) 的 state_set 连做时沿用上一条 after
        _s571_carry = {}
        print('\\n[规格判决]')"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: results 锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())