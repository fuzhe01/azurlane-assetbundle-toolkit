"""补 ship_l2d_map.json 的 state_sets：把动作末值写进页面真正读的字段。

## 根因链（完整，本轮闭合）
```
① interaction.json 精确记录符纸末值
     touch_drag6: Param163 末值 1
     touch_drag7: Param162/163 末值 1
     touch_drag8: Param162/163/164 末值 1
② 页面 _truthStateFor(g)（L4602）读的是：
     const rows = KEY2ROWS_CACHE[sk.key];    // ← 来自 ship_l2d_map.json
     for(const e of rows){ const ss = e.state_sets; ... }
③ 实测 ship_l2d_map.json 的 feiteliekaer_4：
     字段列表 = [draw, kind, type, react, at, action, down, focus, range, mode,
                smooth, revert, revert_smooth, ignore_react, limit_time,
                start_value, id, drag_direct, range_abs]
     **没有 state_sets 字段**（不是 null，是没这个键）
     ⇒ e.state_sets === undefined ⇒ _truthStateFor 返回空 ⇒ 不写 pin
④ 动作播完回落 idle21 ⇒ idle21 曲线把 Param162/163/164 写成 0 ⇒ 符纸消失

## 修法
给 touch_drag6/7/8 行补 `state_sets`，值来自 interaction.json 的 state 末值。
⚠️ 只补 state_params 白名单里的参数（防把普通动画参数也钉住）。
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
GAL = os.path.join(ROOT, 'Output', 'gallery_v2')
MAP_P = os.path.join(GAL, 'ship_l2d_map.json')
ICD = os.path.join(GAL, 'interaction')
MCP = os.path.join(GAL, 'motion_chain.json')


def main():
    args = sys.argv[1:]
    apply = '--apply' in args
    names = [a for a in args if not a.startswith('--')]
    mp = json.load(io.open(MAP_P, encoding='utf-8'))
    mcp = json.load(io.open(MCP, encoding='utf-8'))
    if not names:
        names = [k for k in mp if os.path.isfile(os.path.join(ICD, k + '.interaction.json'))]
    print(f'待处理: {len(names)} 个模型')

    n_rows = n_models = 0
    for name in names:
        ip = os.path.join(ICD, name + '.interaction.json')
        if not os.path.isfile(ip):
            continue
        # state_params 白名单
        m = (mcp.get('models') or {}).get(name) or {}
        allow = set((m.get('state_params') or {}).keys())
        if not allow:
            continue
        ic = json.load(io.open(ip, encoding='utf-8'))
        clips = ic.get('clips') or {}
        rows = mp.get(name)
        if not isinstance(rows, list):
            continue
        changed = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            g = str(r.get('action') or '')
            if not g:
                continue
            c = clips.get(g)
            if not c:
                continue
            st = c.get('state') or {}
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
                if abs(end) > 1e-6:
                    vals[p] = round(end, 4)
            if not vals:
                continue
            cur = r.get('state_sets')
            if isinstance(cur, dict):
                merged = dict(cur)
                merged.update(vals)
            else:
                merged = vals
            if merged != cur:
                r['state_sets'] = merged
                changed += 1
                n_rows += 1
        if changed:
            n_models += 1
            if n_models <= 8:
                # 只对符纸模型详细打印
                fp = [r for r in rows
                      if str(r.get('action') or '') in ('touch_drag6', 'touch_drag7', 'touch_drag8')]
                if fp:
                    print(f'  {name}: 补 {changed} 行')
                    for r in fp:
                        print(f"    {r.get('action'):14s} state_sets={json.dumps(r.get('state_sets'), ensure_ascii=False)}")

    print(f'\n共补 {n_rows} 行 / {n_models} 个模型')
    if apply:
        io.open(MAP_P, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(mp, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {MAP_P}  ({os.path.getsize(MAP_P)//1024} KB)')
    else:
        print('（预览，加 --apply 写盘）')


if __name__ == '__main__':
    main()
