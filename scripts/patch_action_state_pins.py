"""收窄：只补「末值非0的clip」与「真源播动作型判定区」对应的参数。

## 为什么收窄
上一版判据补了 10 个参数，其中 7 个（GL/JLF8/touch_drag36 等）虽符合
"只在 touch_* 末值非0"，但没有真源判定区证据，属猜测 ⇒ 不写。

## 收窄判据
参数 p 命中当且仅当：
  ① 末值非0的 clip 全部是 touch_drag* / touch_idle*
  ② 其中一个 clip 名**正好是**真源 ship_l2d 的 draw_able_name（去掉 Touch 前缀小写）
     ⇒ 该 clip 是判定区真正在播的动作，参数是其状态
  ③ 参数名不在运行时排除表

## 用法
py -3 scripts/patch_action_state_pins.py --name feiteliekaer_4
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
PV = os.path.join(ROOT, 'Output', 'Live2D')
MCP = os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json')
L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')

SKIP = re.compile(r'^(ParamEye|ParamMouth|ParamBreath|ParamAngle|ParamBody|'
                  r'ParamHair|Hair_physics|Physics)')


def true_action_draws(model):
    """从 ship_l2d 拿该模型所有 draw_able_name → 归一化的动作名集合。"""
    skin_ids = set()
    try:
        sk = json.load(io.open(os.path.join(ROOT, 'inputs', 'azdata',
                                           'ship_skin_template.json'), encoding='utf-8'))
        for k, v in sk.items():
            if isinstance(v, dict) and str(v.get('painting') or '') == model:
                skin_ids.add(int(k))
    except Exception:
        return set()
    out = set()
    rows = json.load(io.open(L2D, encoding='utf-8'))
    for r in (rows if isinstance(rows, list) else rows.values()):
        if not isinstance(r, dict):
            continue
        if skin_ids and r.get('ship_skin_id') not in skin_ids:
            continue
        dn = r.get('draw_able_name')
        if isinstance(dn, str) and dn:
            # TouchDrag6 → touch_drag6；TouchIdle23 → touch_idle23
            out.add(re.sub(r'(?<!^)(?=[A-Z])', '_', dn).lower())
    return out


def action_state_params(model):
    d = os.path.join(PV, model, 'motion')
    if not os.path.isdir(d):
        return {}
    draws = true_action_draws(model)
    hits = {}
    for f in os.listdir(d):
        if not f.endswith('.motion3.json'):
            continue
        group = f[:-len('.motion3.json')]
        try:
            m = json.load(io.open(os.path.join(d, f), encoding='utf-8'))
        except Exception:
            continue
        for c in m.get('Curves') or []:
            cid = c.get('Id')
            cid = cid.get('string') if isinstance(cid, dict) else cid
            if not cid or not isinstance(cid, str) or SKIP.match(cid):
                continue
            sg = c.get('Segments') or []
            if len(sg) < 2 or abs(float(sg[-1])) <= 0.5:
                continue
            hits.setdefault(cid, []).append((group, round(float(sg[-1]), 4)))

    out = {}
    for p, arr in hits.items():
        groups = [g for g, _ in arr]
        if not all(g.startswith(('touch_drag', 'touch_idle')) for g in groups):
            continue
        # 必须有一个 clip 名是真源判定区动作名
        if not any(g in draws for g in groups):
            continue
        out[p] = arr
    return out


def main():
    d = json.load(io.open(MCP, encoding='utf-8'))
    models = d.get('models') or {}
    args = sys.argv[1:]
    names = [args[args.index('--name') + 1]] if '--name' in args else list(models)
    apply = '--apply' in args
    total = 0
    for name in names:
        m = models.get(name)
        if not isinstance(m, dict):
            continue
        cand = action_state_params(name)
        if not cand:
            continue
        sp = m.setdefault('state_params', {})
        sw = m.setdefault('switch_params', {})
        chain = m.setdefault('chain', {})
        added = []
        for p, arr in sorted(cand.items()):
            if p in sp:
                continue
            sp[p] = {'kind': 'action_state', 'source': 'draw_action_end_nonzero'}
            added.append(p)
            sw.pop(p, None)
            for g, _ in arr:
                if g in chain and isinstance(chain[g], dict):
                    chain[g]['no_pose_keep'] = True
        if added:
            print(f'  {name}: +{len(added)} {added}')
            total += len(added)
    print(f'共 {total} 个')
    if apply:
        io.open(MCP, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False, separators=(',', ':')))
        print(f'[APPLY] {MCP}')
    else:
        print('（预览）')


if __name__ == '__main__':
    main()