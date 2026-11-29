"""把 l2d_settings.json 里 global 的 listener.change 从嵌套数组
   [[2,["touch_idle11"],12], [2,["touch_idle24"],0]]
展开成 Unity JsonUtility 能反序列化的对象数组：
   [{"op":2,"actions":["touch_idle11"],"value":12}, ...]

原位修改（保留其它字段）。
"""
import json

P = r'.diag\unity_l2d\Assets\Models\ougen_8\l2d_settings.json'
d = json.load(open(P, encoding='utf-8'))
n = 0
for g in d.get('global', []):
    ls = g.get('listener')
    if not isinstance(ls, dict) or not isinstance(ls.get('change'), list):
        continue
    new_change = []
    for item in ls['change']:
        if isinstance(item, list) and len(item) >= 3:
            new_change.append({
                'op': int(item[0]),
                'actions': list(item[1]) if isinstance(item[1], list) else [str(item[1])],
                'value': float(item[2]),
            })
            n += 1
        else:
            new_change.append(item)  # 已是对象则保留
    ls['change'] = new_change

json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('展开 change 项:', n)
for g in d['global']:
    if g.get('parameter') in ('ButtHeart1', 'KissShow'):
        print(' ', g['parameter'], '→', json.dumps(g['listener']['change'], ensure_ascii=False))
