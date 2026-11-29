"""导出任意 skin 的 ship_l2d 配置 → Unity 可读 l2d_settings.json（可复用）。

用法：py -3 scripts/diag/export_l2d_settings.py <skin_id> <model_dir>
例：  py -3 scripts/diag/export_l2d_settings.py 403143 feiteliekaer_4

关键（都踩过坑）：
  ① listener.change 从嵌套数组 [[op,[动作],值],...] 展开成对象数组
     （JsonUtility 不能把数组映射成对象字段，否则 op/value/actions 全 0）
  ② 导出 shipId(ship_group) 供存档键 l2d_drag_<id>_<skin>_<ship>_target 用
  ③ 保留 smooth/revert/revert_smooth/parts/dragDirect/rangeAbs 等全部真源字段
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SKIN = int(sys.argv[1]) if len(sys.argv) > 1 else 403037
MODEL = sys.argv[2] if len(sys.argv) > 2 else 'ougen_8'

SHIP_L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN_TPL = os.path.join(ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json')
OUT = os.path.join(ROOT, '.diag', 'unity_l2d', 'Assets', 'Models', MODEL, 'l2d_settings.json')

src = json.load(open(SHIP_L2D, encoding='utf-8'))
tpl = json.load(open(SKIN_TPL, encoding='utf-8'))
rows = [(k, v) for k, v in src.items() if v.get('ship_skin_id') == SKIN]
ship_id = tpl.get(str(SKIN), {}).get('ship_group', 0)
print('skin=%d model=%s ship_group=%d 记录=%d' % (SKIN, MODEL, ship_id, len(rows)))


def rng(v):
    if isinstance(v, list) and len(v) == 2:
        try:
            return float(v[0]), float(v[1])
        except Exception:
            pass
    return 0.0, 1.0


def num(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d


def expand_listener(ld):
    if not isinstance(ld, dict):
        return None
    out = {'type': int(ld.get('type') or 0), 'change': []}
    for item in ld.get('change') or []:
        if isinstance(item, list) and len(item) >= 3:
            out['change'].append({
                'op': int(item[0]),
                'actions': list(item[1]) if isinstance(item[1], list) else [str(item[1])],
                'value': float(item[2]),
            })
    return out


out = {'skin': SKIN, 'model': MODEL, 'shipId': int(ship_id), 'areas': [], 'global': []}
for k, v in rows:
    at = v.get('action_trigger') if isinstance(v.get('action_trigger'), dict) else {}
    ata = v.get('action_trigger_active') if isinstance(v.get('action_trigger_active'), dict) else {}
    lo, hi = rng(v.get('range'))
    param = v.get('parameter') or ''
    if param == 'empty':
        param = ''
    pd = v.get('parts_data') if isinstance(v.get('parts_data'), dict) else None
    rec = {
        'id': int(k),
        'drawable': v.get('draw_able_name') or '',
        'action': at.get('action') or '',
        'type': at.get('type') or 0,
        'circle': bool(at.get('circle', False)),
        'hasTarget': 'target' in at,
        'target': num(at.get('target')),
        'down': num(at.get('down')),
        'focus': num(at.get('focus')),
        'revertIdle': (','.join(str(int(x)) for x in ata['idle']) if isinstance(ata.get('idle'), list)
                       else (str(int(ata['idle'])) if ata.get('idle') not in ('', None) else '')),
        'enable': ata.get('enable') if isinstance(ata.get('enable'), list) else [],
        'ignore': ata.get('ignore') if isinstance(ata.get('ignore'), list) else [],
        'listener': expand_listener(v.get('listener_data')),
        'mode': int(v.get('mode') or 0),
        'parameter': param,
        'startValue': num(v.get('start_value')),
        'rangeMin': lo, 'rangeMax': hi,
        'rangeAbs': int(v.get('range_abs') or 0),
        'offsetX': num(v.get('offset_x')), 'offsetY': num(v.get('offset_y')),
        'smooth': num(v.get('smooth'), 100.0),
        'revert': num(v.get('revert'), -1.0),
        'revertSmooth': num(v.get('revert_smooth'), 100.0),
        'limitTime': num(v.get('limit_time')),
        'ignoreAction': int(v.get('ignore_action') or 0),
        'ignoreReact': int(v.get('ignore_react') or 0),
        'saveParameter': int(v.get('save_parameter') or 0),
        'dragDirect': int(v.get('drag_direct') or 0),
        'parts': (pd.get('parts') if pd and isinstance(pd.get('parts'), list) else None),
        'relationParameter': v.get('relation_parameter') or '',
        'reactCondition': v.get('react_condition') if v.get('react_condition') not in ('', None) else None,
        'gyro': int(v.get('gyro') or 0),
        # 回落机制②③（真源 live2ddrag.lua:1354-1381 + Ctor L71-77）：
        #   revert_idle_index 的 Lua 解析：
        #     table → 直接用（idle 号列表）
        #     tonumber>=0 → tonumber==1 则 true（任意待机切换都重置），否则 false
        #   实测值多为字符串 '1' ⇒ 等价 bool true
        'revertIdleIndexBool': (1 if (
            (isinstance(v.get('revert_idle_index'), str) and v.get('revert_idle_index').isdigit()
             and int(v.get('revert_idle_index')) == 1)
            or v.get('revert_idle_index') is True) else 0),
        'revertIdleIndexList': (v.get('revert_idle_index') if isinstance(v.get('revert_idle_index'), list) else None),
        'revertActionIndexBool': 1 if v.get('revert_action_index') in (1, True, '1') else 0,
    }
    (out['areas'] if rec['drawable'] else out['global']).append(rec)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
na = sum(1 for a in out['areas'] if a['action'])
nl = sum(1 for g in out['global'] if g['listener'])
print('导出: areas=%d (动作%d) global=%d (listener%d) → %s'
      % (len(out['areas']), na, len(out['global']), nl, OUT))
