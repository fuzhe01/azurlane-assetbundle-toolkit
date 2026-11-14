#!/usr/bin/env python3
"""提取 `ship_skin_newmainui_shift.lua` 的 `l2d_shift` → `Output/gallery_v2/ship_l2d_shift.json`。

## 真源（2026-11-14 查证，此前完全未实现）
```
sharecfg/ship_skin_newmainui_shift.lua
  pg.ship_skin_newmainui_shift.all = { 403101, 206072, ... }      -- 236 个皮肤

  pg.base.ship_skin_newmainui_shift[<skinId>] = {
      skin = <skinId>,
      skin_shift                    = { x, y, z, scale },   -- 静态立绘
      l2d_shift                     = { x, y, z, scale },   -- ★ L2D 秘书舰构图
      spine_shift                   = { x, y, z, scale },
      battle_result_display_shift   = { x, y, z, scale },
      skin_shop_shift               = { x, y, z, scale },
      formation_shift               = { x, y, z, scale },
  }
```

## 为什么要提
`l2d_shift` 是**每张皮肤在秘书舰位显示时的额外偏移与缩放**。
实测 236 个条目里 **55 个非默认** `[0,0,0,1]`：
```
206072 (aerbien_3)   [-50, 0, 0, 1.0]     ← x 左偏 50
403101               [0, 0, 0, 1.3]       ← 放大 1.3
101451               [90, 20, 0, 0.85]    ← 右偏 90、下偏 20、缩小
406012               [0, 65, 0, 0.75]     ← 上偏 65、缩小
```
⇒ 画廊若用统一 fit 逻辑，这 55 张的入院构图与游戏**不一致**。

## 单位
真源是 Unity 世界单位。页面里模型单位与屏幕像素的比值是 `ppu`，
应用时乘 `ppu` 再转屏幕（与 `_relFix` 里的坐标同一坐标系）。
配置里存原始值，换算交给前端（保持数据保真）。
"""
import io
import json
import os
import re
import sys

LUA = r'D:\AzurLaneLuaScripts\CN'
ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(LUA, 'sharecfg', 'ship_skin_newmainui_shift.lua')
SKIN = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_shift.json')

KEYS = ('l2d_shift', 'skin_shift', 'spine_shift')


def _find_block(s, start):
    depth = 1
    i = start
    while i < len(s):
        if s[i] == '{':
            depth += 1
        elif s[i] == '}':
            depth -= 1
            if depth == 0:
                return s[start:i], i
        i += 1
    return None, len(s)


def _nums(body, key):
    m = re.search(re.escape(key) + r'\s*=\s*\{([^}]*)\}', body, re.S)
    if not m:
        return None
    vals = re.findall(r'-?\d+(?:\.\d+)?', m.group(1))
    return [float(v) for v in vals] if len(vals) == 4 else None


def main():
    s = io.open(SRC, encoding='utf-8', errors='replace').read()
    m = re.search(r'pg\.ship_skin_newmainui_shift\.all\s*=\s*\{(.*?)\}', s, re.S)
    all_ids = [int(x) for x in re.findall(r'(\d+)', m.group(1))] if m else []
    print('all 列表: %d 个皮肤' % len(all_ids))

    res = {'all': all_ids, 'ships': {}}
    for em in re.finditer(r'pg\.base\.ship_skin_newmainui_shift\[(\d+)\]\s*=\s*\{', s):
        sid = em.group(1)
        body, _ = _find_block(s, em.end())
        if body is None:
            continue
        e = {}
        for k in KEYS:
            v = _nums(body, k)
            if v:
                e[k] = v
        if not e:
            continue
        # ★ 应用值是**相对静态立绘的差值**，见 `newmainmellowtheme.lua:107-123 GetConfigShift`
        #   ```lua
        #   return { slot2[1], slot2[2],                 -- mesh x,y = skin_shift[1..2]
        #            slot3[1]-slot2[1], slot3[2]-slot2[2],-- ★ l2d x,y = l2d_shift - skin_shift
        #            slot6[1]-slot2[1], slot6[2]-slot2[2],-- spine x,y
        #            slot2[4],                          -- mesh scale = skin_shift[4]
        #            slot3[4],                          -- ★ l2dScale = l2d_shift[4]
        #            slot6[4] }                         -- spineScale
        #   ```
        #   消费点 `mainlive2dpainting.lua:176/185`：
        #   `live2dContainer.localPosition = l2dShift`  ⇒ **直接当 UI 像素偏移用**
        _sk = e.get('skin_shift') or [0, 0, 0, 1]
        _l2 = e.get('l2d_shift') or [0, 0, 0, 1]
        # ★★ 2026-11-14 第二版修正：**基准是 MESH_POSITION_X_OFFSET(145)，不是 skin_shift**
        #
        # ## 第一版错在哪（用户报「画面应该左移」）
        # 用了 `l2d_shift[0] - skin_shift[0]`（= 380.8 for 403143），
        # 但那是「L2D 相对**静态立绘**」的差值 —— 静态立绘自己的偏移（-190.4）
        # 也被叠了进去 ⇒ 过度右移，实测 208px，用户一眼看出偏右。
        #
        # ## 真源基准（`newmainmellowtheme.lua:93-103` 无配置分支）
        # ```lua
        # MainPaintingShift.New({ -145, -10,   -- mesh x,y
        #                          145,   0,   -- ★ l2d x,y **默认值**
        #                          145,   0, 1,1,1 })
        # ```
        # ⇒ 绝大多数皮肤（无配置）l2d 就在 **145** ⇒ 145 = 「居中基准」。
        # ⇒ 真实偏移 = `l2d_shift[0] - 145`。
        #
        # ## 对照
        # ```
        # 403143 feiteliekaer_4 : l2d_x=190.4 → dx= +45.4  （微右）
        # 206072 aerbien_3      : l2d_x=-50   → dx=-195.0  （明显左）
        # 无配置（多数皮肤）      : l2d_x=145   → dx=   0    （居中）
        # ```
        # ## 第三版（定稿）：**直接用 `l2d_shift[0]`，不减任何基准**
        #
        # 决定性数据：`l2d_shift[0]` 的分布
        # ```
        #   0.0    → 185 个皮肤（78%）
        #   145.0  → **0 个**（没有皮肤恰好等于无配置的默认值）
        #   其余    → 分散的个别值
        # ```
        # ⇒ **0 才是「居中」**；145 只是「无配置时那次布局用的值」，
        #   不应被当作基准去减（第二版 `-145` 会让 185 个皮肤集体左移 79px，那是错的）。
        #
        # ## 三版对照（feiteliekaer_4，l2d_x=190.4）
        # ```
        # ① l2d - skin = 380.8  ⇒ 视口 208px  用户报「偏右」❌
        # ② l2d - 145  =  45.4  ⇒ 视口  25px  （基于错误基准）
        # ③ l2d        = 190.4  ⇒ 视口 104px  ✅ 定稿
        # ```
        e['dx'] = round(_l2[0], 3)
        e['dy'] = round(_l2[1], 3)
        e['scale'] = _l2[3]
        res['ships'][sid] = e

    print('解析条目: %d' % len(res['ships']))
    print('all 与条目一致: %s'
          % (set(str(x) for x in all_ids) == set(res['ships'].keys())))

    # 统计非默认
    non = {sid: (e['dx'], e['dy'], e['scale']) for sid, e in res['ships'].items()
           if (e['dx'], e['dy'], e['scale']) != (0.0, 0.0, 1.0)}
    print('实际生效值非默认 (dx,dy,scale): %d / %d'
          % (len(non), len(res['ships'])))
    for sid, v in list(non.items())[:10]:
        print('   skin=%-10s dx=%-8s dy=%-8s scale=%s' % (sid, v[0], v[1], v[2]))

    # ── 建 painting(模型名) → shift 的映射（前端按 `sk.key` 查，不必自己算 skinId）
    #    `ship_skin_template.json` 的 `painting` 就是模型目录名（如 `aerbien_3`），
    #    `id` 就是 `ship_l2d_shift` 的 key。2882 行有 painting。
    by_model = {}
    try:
        skin = json.load(io.open(SKIN, encoding='utf-8'))
        for k, v in skin.items():
            if not isinstance(v, dict):
                continue
            pt = v.get('painting')
            sid = v.get('id') or k
            if not pt or sid is None:
                continue
            e = res['ships'].get(str(sid))
            if not e:
                continue
            if (e['dx'], e['dy'], e['scale']) == (0.0, 0.0, 1.0):
                continue                     # 默认值不入表（省体积）
            by_model[str(pt)] = {'dx': e['dx'], 'dy': e['dy'], 'scale': e['scale']}
    except Exception as ex:
        print('⚠️ 建模型名映射失败: %s' % ex)
    res['by_model'] = by_model
    print('按模型名索引（非默认）: %d 个' % len(by_model))
    for m, v in list(by_model.items())[:6]:
        print('   %-18s dx=%-7s dy=%-7s scale=%s' % (m, v['dx'], v['dy'], v['scale']))

    io.open(OUT, 'w', encoding='utf-8').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('\n落盘: %s (%.1f KB)'
          % (OUT, os.path.getsize(OUT) / 1024.0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
