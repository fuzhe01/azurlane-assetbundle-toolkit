"""定位：ship_l2d_map 里 touch_drag26/27 那些字段，源包里到底属于哪一行？

## 现象
产物 map：param=touch_drag27  at={type:7}  listener_data={change:[[1,["TouchDrag23"],1],...]}
源包原行：TouchDrag27     parameter=empty  at={circle:true,target:2,type:2}  无 listener

⇒ 产物里的 touch_drag27 行**不是**源包的 TouchDrag27 行。

## 假设
源包里**另有** parameter='touch_drag27' 的行（draw_able_name 是别的名字），
产物按 parameter 归组，就把两批数据混在一起了。

## 做法
在源包里按 parameter 搜 touch_drag26 / touch_drag27，看它们各自的 draw_able_name。
"""
import json
import os

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                  'ship_l2d.json'), encoding='utf-8'))
SKIN = 403143

print('=' * 76)
print('源包里 parameter == touch_drag26 / 27 的全部行（不管 draw 名）')
print('=' * 76)
for target in ('touch_drag26', 'touch_drag27'):
    print('\n── parameter == %s ──' % target)
    n = 0
    for k, v in RAW.items():
        if v.get('ship_skin_id') != SKIN:
            continue
        if str(v.get('parameter') or '') != target:
            continue
        n += 1
        print('  id=%-12s draw_able_name=%-16s list_type=%s' % (
            v.get('id'), v.get('draw_able_name'),
            (v.get('listener_data') or {}).get('type')))
        at = v.get('action_trigger')
        if at:
            print('     action_trigger=%s' % json.dumps(at, ensure_ascii=False))
        ld = v.get('listener_data')
        if ld:
            print('     listener_data=%s' % json.dumps(ld, ensure_ascii=False))
        for kk in ('range', 'range_abs', 'drag_direct', 'mode', 'revert',
                   'start_value', 'ignore_action', 'limit_time'):
            if v.get(kk) is not None:
                print('     %-14s %s' % (kk, json.dumps(v[kk], ensure_ascii=False) if not isinstance(v[kk], str) else v[kk]))
    print('  共 %d 行' % n)

print()
print('=' * 76)
print('该皮肤「有 listener_data」的全部行（这才是被 TouchDrag23/24 驱动的）')
print('=' * 76)
n = 0
for k, v in RAW.items():
    if v.get('ship_skin_id') != SKIN:
        continue
    ld = v.get('listener_data')
    if not ld or not ld.get('change'):
        continue
    chs = ld['change']
    flat = json.dumps(chs, ensure_ascii=False)
    if 'TouchDrag23' not in flat and 'TouchDrag24' not in flat:
        continue
    n += 1
    print('  id=%-12s draw=%-16s param=%-16s' % (
        v.get('id'), v.get('draw_able_name'), v.get('parameter')))
    print('     type=%s' % ld.get('type'))
    for ch in chs:
        print('       mode=%s names=%s val=%s%s'
              % (ch[0], ch[1], ch[2],
                 (' 第4元=%s' % ch[3]) if len(ch) >= 4 else ''))
print('  共 %d 行' % n)
