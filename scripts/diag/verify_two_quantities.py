"""验证真源审核员的决定性发现：两个量分别绑在两条 listener 行上。

判据：
D1 我们的 ship_l2d.json 里 40314397 存在，parameter=touch_drag26，listener 两个都 +1
D2 40314396 的 listener 是 +1/-1（画面位置）
D3 画廊运行时 __l2Rows() 里两行都在、listener 字段完整
D4 手动触发 listener 后：touch_drag26 +1（左右都加）、touch_drag27 按符号变
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ---------- D1/D2: 静态数据 ----------
print('=== D1/D2 数据层两条 listener 行 ===')
d = json.load(open(R + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
for rid in ('40314396', '40314397'):
    row = d.get(rid)
    if not row:
        print(f'  🔴 {rid} 不存在')
        continue
    print(f'  {rid}: param={row.get("parameter")!r} range={row.get("range")} '
          f'drag_direct={row.get("drag_direct")} type={(row.get("action_trigger") or {}).get("type")}')
    print(f'       listener={json.dumps(row.get("listener_data"), ensure_ascii=False)}')

ok = True
r26 = d.get('40314397') or {}
r27 = d.get('40314396') or {}
ld26 = r26.get('listener_data') or {}
ld27 = r27.get('listener_data') or {}

# touch_drag26 应该是两个 +1
ch26 = ld26.get('change') if isinstance(ld26, dict) else None
d1 = False
if ch26:
    deltas = [c[2] for c in ch26 if isinstance(c, list) and len(c) >= 3]
    d1 = (deltas[:2] == [1, 1])
    print(f'  D1 touch_drag26 的 delta: {deltas[:2]}  期望 [1,1]  -> '
          f"{'PASS' if d1 else 'FAIL'}")
else:
    print('  D1 FAIL: 40314397 无 listener_data.change')
if not d1:
    ok = False

ch27 = ld27.get('change') if isinstance(ld27, dict) else None
d2 = False
if ch27:
    deltas = [c[2] for c in ch27 if isinstance(c, list) and len(c) >= 3]
    d2 = (deltas[:2] == [1, -1])
    print(f'  D2 touch_drag27 的 delta: {deltas[:2]}  期望 [1,-1] -> '
          f"{'PASS' if d2 else 'FAIL'}")
else:
    print('  D2 FAIL: 40314396 无 listener_data.change')
if not d2:
    ok = False

print()
print('结论(D1/D2):', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)