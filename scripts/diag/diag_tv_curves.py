"""诊断：touch_drag27 / touch_drag26 在各动作曲线里的实际取值。

## 为什么查这个
实测：touch_drag27 = 0/1/2/3 四档下，判定区几何**完全不动**
⇒ "更大判定区覆盖"不是几何移动造成的
⇒ touch_drag27 的摆动（1-3-2-1-3-2）必然来自**动作曲线**或**其它行的 state_sets**

## 本探针
① idle1.motion3.json 里 touch_drag27 / touch_drag26 的曲线段（原值）
② 全部动作组里这两个参数的曲线首末值（看谁会把它们拉回去）
③ ship_l2d_map 里除 touch_drag23/24 外，还有谁在 state_sets 里写 touch_drag27
"""
import glob
import json
import os

ROOT = r'D:\azurlane-assetbundle-toolkit'
MODEL = os.environ.get('SHIP', 'feiteliekaer_4')
MP = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion')


def curve_of(path, pid):
    try:
        j = json.load(open(path, encoding='utf-8'))
    except Exception:
        return None
    for c in (j.get('Curves') or []):
        if c.get('Id') == pid:
            return c.get('Segments') or []
    return None


print('=== ① idle1 里 touch_drag27 / 26 的曲线 ===')
p = os.path.join(MP, 'idle1.motion3.json')
print('  文件存在:', os.path.isfile(p))
for pid in ('touch_drag27', 'touch_drag26'):
    segs = curve_of(p, pid)
    print('  %-14s %s' % (pid, segs))

print()
print('=== ② 全部动作里这两个参数有曲线的（首值/末值）===')
hit = {}
for f in sorted(glob.glob(os.path.join(MP, '*.motion3.json'))):
    nm = os.path.basename(f).replace('.motion3.json', '')
    for pid in ('touch_drag27', 'touch_drag26'):
        segs = curve_of(f, pid)
        if segs:
            hit.setdefault(pid, []).append((nm, segs[1] if len(segs) > 1 else None,
                                            segs[-1] if segs else None))
for pid, lst in hit.items():
    print('  %s 出现在 %d 个动作:' % (pid, len(lst)))
    for nm, first, last in lst[:12]:
        print('     %-16s 首=%s 末=%s' % (nm, first, last))

print()
print('=== ③ ship_l2d_map 里谁在 state_sets 写 touch_drag27/26 ===')
MAP = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                  'ship_l2d_map.json'), encoding='utf-8'))
rows = MAP.get(MODEL) or []
for r in rows:
    ss = r.get('state_sets') or {}
    if not ss:
        continue
    for k, v in ss.items():
        if ('drag27' in str(k).lower() or 'drag26' in str(k).lower()
                or k in ('touch_drag27', 'touch_drag26')):
            print('  param=%-16s state_sets[%s] = %s' % (r.get('param'), k, v))
print()
print('=== ④ 谁的行 param 是 touch_drag27/26（它们自己的配置）===')
for r in rows:
    if r.get('param') in ('touch_drag27', 'touch_drag26'):
        keep = {k: r.get(k) for k in ('range', 'range_abs', 'drag_direct', 'revert',
                                      'mode', 'start_value', 'at', 'listener_data')
                if r.get(k) is not None}
        print('  %-14s %s' % (r.get('param'), json.dumps(keep, ensure_ascii=False)))
