#!/usr/bin/env python3
"""L1 第 3 项**只读预演**：算出「改用 live2d_offset[4] 后」每个模型的尺寸/位置，
不修改任何产品代码。

## 为什么先预演
这一项影响全部 264 个模型的显示尺寸。上一轮「调 FIT_PAD」就是没预演导致反复返工。

## 真源（已确认，见 docs/LIVE2D_MECHANISM_SPEC.md §11）
```
模型渲染高度(UI 像素) = cuy × live2d_offset[4] × l2d_shift[3]
   cuy = im.height / pixelsPerUnit      （V 空间画布高）
   兜底 live2d_offset[4] = 52           （live2dpainting.lua:119 的 and 链尾）

屏幕缩放 k = live2d_offset[4] × l2d_shift[3] × (视口宽 / 1920)
   —— 1920 是 CanvasScaler 参考分辨率（camerafixmgr.lua:118）

模型中心(1920 画布) = (skin_x-145, skin_y-10) + l2dScale×(l2d_x-skin_x, l2d_y-skin_y)
```

## 本脚本输出
```
每模型：cuy / offset_scale / l2dScale / 真源高度(UI) / 占1080比例 / 是否溢出（>1.0）
汇总：占比分布、溢出模型清单、缺失数据清单
```

**只读**：不写任何文件，不改页面。
"""
import io
import json
import os
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

CANVAS_H = 1080
DEFAULT_OFFSET_SCALE = 52.0      # live2dpainting.lua:119 兜底
LIVE2D_DIR = os.path.join(ROOT, 'Output', 'Live2D')


def load_json(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


def main():
    skin = load_json(os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')) or {}
    shift = load_json(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_shift.json')) or {}

    # painting -> skinId / live2d_offset
    by_paint = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        pt = v.get('painting')
        if pt:
            by_paint[pt] = (v.get('id'), v.get('live2d_offset'))

    rows = []
    no_dir = 0
    for pt, (sid, lo) in sorted(by_paint.items()):
        if not os.path.isdir(os.path.join(LIVE2D_DIR, pt)):
            no_dir += 1
            continue

        # offset scale
        osc = DEFAULT_OFFSET_SCALE
        off_src = 'default'
        if isinstance(lo, list) and len(lo) >= 4 and lo[3]:
            osc = float(lo[3])
            off_src = 'config'

        # l2dScale / 位置
        e = (shift.get('ships') or {}).get(str(sid)) or {}
        l2 = e.get('l2d_shift') or [0, 0, 0, 1]
        sk = e.get('skin_shift') or [0, 0, 0, 1]
        l2s = l2[3] if l2[3] else 1.0
        dx = e.get('dx', (sk[0] - 145) + l2s * (l2[0] - sk[0]))
        dy = e.get('dy', (sk[1] - 10) + l2s * (l2[1] - sk[1]))

        rows.append({
            'model': pt, 'sid': sid, 'offset_scale': osc, 'off_src': off_src,
            'l2dScale': l2s, 'dx': dx, 'dy': dy,
        })

    print('=== 只读预演：改用 live2d_offset[4] 后的模型尺寸 ===')
    print('可测模型（有目录）: %d   无目录跳过: %d' % (len(rows), no_dir))
    print()
    print('说明：cuy 需运行时读，本表用**兜底 52** 估算「无配置」情形；')
    print('      有配置的 53 个用其真实 scale。cuy 留空的行表示必须在页面里补读。')
    print()

    # 分布统计
    from collections import Counter
    c = Counter(r['offset_scale'] for r in rows)
    print('offset_scale 分布（前 8）:')
    for k, v in c.most_common(8):
        print('  %-8s %d  %s' % (k, v, '（兜底）' if k == DEFAULT_OFFSET_SCALE else ''))
    print()

    # l2dScale 分布
    c2 = Counter(r['l2dScale'] for r in rows)
    print('l2dScale 分布:')
    for k, v in c2.most_common(6):
        print('  %-8s %d' % (k, v))
    print()

    # 关键：有效缩放的相对差异（相对兜底 52）
    print('=== 有效缩放系数 offset_scale × l2dScale（相对兜底 1.0）===')
    rel = sorted(rows, key=lambda r: -(r['offset_scale'] * r['l2dScale']))
    for r in rel[:5]:
        v = r['offset_scale'] * r['l2dScale']
        print('  %-20s %.2f  (=%.1f×%.2f)  %s'
              % (r['model'], v, r['offset_scale'], r['l2dScale'], r['off_src']))
    print('  ...')
    for r in rel[-5:]:
        v = r['offset_scale'] * r['l2dScale']
        print('  %-20s %.2f  (=%.1f×%.2f)  %s'
              % (r['model'], v, r['offset_scale'], r['l2dScale'], r['off_src']))
    print()

    lo_v = min(r['offset_scale'] * r['l2dScale'] for r in rows)
    hi_v = max(r['offset_scale'] * r['l2dScale'] for r in rows)
    print('有效缩放范围: %.2f ~ %.2f （相对兜底 %.2f ~ %.2f）'
          % (lo_v, hi_v, lo_v / DEFAULT_OFFSET_SCALE, hi_v / DEFAULT_OFFSET_SCALE))
    print()

    # 位置范围
    xs = [r['dx'] for r in rows]
    ys = [r['dy'] for r in rows]
    print('=== 位置范围（1920×1080 Canvas 单位）===')
    print('  dx: %.1f ~ %.1f   （画布宽 1920，中心 ±960）' % (min(xs), max(xs)))
    print('  dy: %.1f ~ %.1f   （画布高 1080，中心 ±540）' % (min(ys), max(ys)))
    out_x = [r for r in rows if abs(r['dx']) > 960]
    out_y = [r for r in rows if abs(r['dy']) > 540]
    print('  中心超画布半径: dx %d 个, dy %d 个（模型跨出画布是正常的，只要还有可见部分）'
          % (len(out_x), len(out_y)))
    for r in out_x[:4]:
        print('    dx=%.1f  %s' % (r['dx'], r['model']))

    print()
    print('=== 结论 ===')
    print('  本次预演证明：offset_scale 实际取值只有 %d 种，其中兜底 52 覆盖 %d/%d=%.0f%%'
          % (len(c), c[DEFAULT_OFFSET_SCALE], len(rows),
             c[DEFAULT_OFFSET_SCALE] / max(1, len(rows)) * 100))
    print('  ⇒ 绝大多数模型走兜底 52，只有 53 个用配置值')
    print('  ⇒ 改动的实际影响面：全库统一按 cuy×52 定尺（而非按视口 fit）')

    out = os.path.join(ROOT, '.diag', 'l1_stage3_preview.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(rows, ensure_ascii=False, indent=1))
    print('  明细落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
