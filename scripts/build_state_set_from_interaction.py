"""补 state_set_by_group：把 interaction.json 的动作末值写进 motion_chain。

## 根因链（本轮实测完整）
```
① interaction.json 精确记录了符纸末值：
     touch_drag6: Param163=1 Param162=0 Param164=0
     touch_drag7: Param162=1 Param163=1 Param164=0
     touch_drag8: Param164=1 Param163=1 Param162=1
② 但 motion_chain.state_set_by_group 里**没有这三个动作**
   （只有 2 组，都不含符纸）
③ 页面的 captureActionState 从 state_set_by_group 读 ⇒ 读不到 ⇒ 不写 pin
④ 动作播完回落 idle21 ⇒ idle21 曲线把 Param162/163/164 写成 0 ⇒ 符纸消失

## 修法
把 interaction.json 的 `state` 末值（非零的）写进 state_set_by_group。
只写「末值非零」的（零值不写，避免把'没设置'当成'设为0'）。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
MCP = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
ICD = os.path.join(ROOT, 'Output', 'gallery_v2', 'interaction')


def main():
    args = sys.argv[1:]
    name = args[args.index('--name') + 1] if '--name' in args else 'feiteliekaer_4'
    apply = '--apply' in args
    ip = os.path.join(ICD, name + '.interaction.json')
    if not os.path.isfile(ip):
        print('无 interaction:', ip)
        return
    ic = json.load(io.open(ip, encoding='utf-8'))
    clips = ic.get('clips') or {}
    d = json.load(io.open(MCP, encoding='utf-8'))
    m = (d.get('models') or {}).get(name)
    if not isinstance(m, dict):
        print('motion_chain 无该模型:', name)
        return
    sbg = m.setdefault('state_set_by_group', {})
    # ⚠️ 只补「已登记为 state_params 的参数」—— 那是经过真源判据筛过的跨动作状态量。
    # 直接补所有非零末值会把普通动画参数（idle21 的 Param68/200 等）也钉住 ⇒ 动画卡死。
    # 实测：不加这层过滤会补 110 个动作 × 数十参数，其中绝大多数是动画参数。
    sp = m.get('state_params') or {}
    allow = set(sp.keys())
    print(f'state_params 白名单: {len(allow)} 个参数')
    added = []
    for g, c in clips.items():
        st = (c or {}).get('state') or {}
        vals = {}
        for p, v in st.items():
            if p not in allow:
                continue
            if not isinstance(v, list) or len(v) < 2:
                continue
            try:
                end = float(v[1])
            except Exception:
                continue
            if abs(end) > 1e-6:          # 只写末值非零
                vals[p] = round(end, 4)
        if not vals:
            continue
        cur = sbg.get(g) or {}
        merged = dict(cur)
        merged.update(vals)
        if merged != cur:
            sbg[g] = merged
            added.append((g, len(vals)))
    print(f'{name}: 补 {len(added)} 个动作的 state_set')
    for g, n in added[:12]:
        print(f'  {g}: +{n}')
    print(f'state_set_by_group 总数: {len(sbg)}')
    if apply:
        io.open(MCP, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {MCP}')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()