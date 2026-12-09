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
from math import isfinite

LUA = r'D:\AzurLaneLuaScripts\CN'
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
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
        # ## 第四版（最终定稿）：`l2d_shift − (145, 10)`
        #
        # ## 真源（`newmainmellowtheme.lua:89-104` + `mainpaintingshift.lua:4-6`）
        # ```lua
        # -- 无配置分支
        # MainPaintingShift.New({ -145, -10,    -- slot1[1], slot1[2] = meshImageShift
        #                          145,   0,     -- slot1[3], slot1[4] = l2dShift
        #                          145,   0, 1,1,1 })
        # -- 有配置分支
        # MainPaintingShift.New(GetConfigShift(skin), Vector3(-145, -10, 0))
        #
        # -- mainpaintingshift.lua
        # meshImageShift = Vector3(slot1[1], slot1[2], 0) + (slot2 or 0)   -- ★ 加 (-145,-10)
        # l2dShift       = Vector3(slot1[3], slot1[4], 0)                  -- 不加 slot2
        # ```
        #
        # ## 推导
        # ```
        # 无配置: meshImageShift=(-145,-10)  l2dShift=(145,0)  ⇒ 总位置=(0,-10)
        # 有配置: meshImageShift=(skin-145, skin_y-10)
        #         l2dShift      =(l2d-skin, l2d_y-skin_y)
        #         ⇒ 总位置 = (l2d_x-145, l2d_y-10)
        # ```
        # ⇒ **dx = l2d_shift[1] - 145 ； dy = l2d_shift[2] - 10**
        #   （无配置时 l2d_shift 应为 (145,0,0,1)，正好得 (0,-10)，自洽）
        #
        # ## 前三版错在哪
        # ```
        # ① l2d - skin  = 380.8  漏了父容器 meshImageShift
        # ② l2d - 145   =  45.4  x 对，但漏了 y 的 -10
        # ③ l2d         = 190.4  漏了 -145（本次修正）
        # ```
        # ⚠️ ② 的 x 是对的 —— 当初因「185 个皮肤集体左移 79px 看起来不对」而放弃，
        #    那是因为 185 个皮肤的 `l2d_shift[0]==0` 本就是「比无配置基准偏左 145」，
        #    **它们确实该左移**。（实测 skin_shift[0] 在 l2d=0 时分布为 0/-70/-30/-50/...，
        #    说明这 185 个是各自独立配置的，不是默认值。）
        # ## 第五版（含 l2dScale 修正）
        #
        # 上面得到 `l2d_y=0 时 dx=l2d_x-145` 只是 **l2dScale==1** 的特例。
        # 真源完整式（三层嵌套，l2dContainer 是 _tf 的子对象，父缩放会乘下来）：
        # ```
        # 总位置 = (skin_shift - (145,10)) + l2dScale × (l2d_shift - skin_shift)
        # ```
        # 231/236 的 l2dScale == 1 ⇒ 退化为 l2d_shift - (145,10)
        # 5 个 l2dScale != 1 必须用完整式（实测这 5 个里 3 个会差 6~60）
        MESH_OFF_X = 145.0
        MESH_OFF_Y = 10.0
        _s = _l2[3] if (_l2[3] and isfinite(_l2[3])) else 1.0
        e['dx'] = round((_sk[0] - MESH_OFF_X) + _s * (_l2[0] - _sk[0]), 3)
        e['dy'] = round((_sk[1] - MESH_OFF_Y) + _s * (_l2[1] - _sk[1]), 3)
        e['scale'] = _s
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
    # ★ 2026-11-15 L1第3项：补入 `offsetScale`（= live2d_offset[4]，模型每 V 单位多少 UI 像素）
    #   ## 为什么放在这里而不是单独一个文件
    #   页面只能读 `Output/gallery_v2/` 下的文件，而 `ship_skin_template.json`
    #   在 `inputs/azdata/`（不部署）。合并进已有的 shift.json 最省。
    #   ## 为什么取消「默认值不入表」
    #   `dx=0` 是合法值（不是「无配置」）；「不在表里」才是无配置。
    #   而且 `offsetScale` 必须对每个模型都可查（缺失时页面回退 52）。
    DEFAULT_OFFSET_SCALE = 52.0          # live2dpainting.lua:119 兑底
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
            lo = v.get('live2d_offset')
            osc = DEFAULT_OFFSET_SCALE
            # ★ 2026-11-16：**`lo[3] == 0` 是合法值，不能当假值**。
            #   旧写法 `and lo[3]` 会让 `live2d_offset[4] == 0` 的行静默退回默认 52。
            #   当前数据实测 0 个触发（53 个有配置的皮肤里无 lo[3]==0），
            #   但这是潜在坑：未来数据若出现会让缩放悄悄错掉。
            #   同一类坑在本项目已出现过（num=0 被 truthy 过滤，§G-27）。
            if isinstance(lo, list) and len(lo) >= 4 and lo[3] is not None:
                osc = float(lo[3])
            # ★★ 2026-12-08 补 `offX` / `offY`（= live2d_offset[0] / [1]）
            #   ## 为什么必须补
            #   SIREN camera.js:86-89 的取景公式里，模型根位置含**两个**偏移：
            #   ```
            #   position.x = viewW/2 - (internal.width/2 - (l2dOffset[0]+shiftX)*pxPerPt)*scale
            #   position.y = viewH/2 - (internal.height/2 + (l2dOffset[1]+shiftY)*pxPerPt)*scale
            #   ```
            #   `shiftX` = l2d_shift[0]-145（我们已有，字段 dx）；
            #   `l2dOffset[0/1]` = **模型自身的 live2d_offset**（本函数此前只取了 [3]）。
            #   ## 实测缺口（feiteliekaer_4）
            #   ```
            #   两边 dx 都已一致 45.4，但画廊横向仍偏右约 48px
            #   l2dOffset = [-61.5, -21.5] ⇒ 缺 -61.5pt 的横向修正
            #   ```
            #   ## 影响面
            #   2887 条 live2d_offset 里绝大多数是 [0,0,0]，非零的只有少数
            #   （feiteliekaer_4 / ougen_5 / ougen_6 / ougen_8 ...），
            #   ⇒ 补上后只影响这些皮肤的构图，其余不变（保守）。
            offx = 0.0
            offy = 0.0
            if isinstance(lo, list) and len(lo) >= 2:
                try:
                    offx = float(lo[0])
                except Exception:
                    offx = 0.0
                try:
                    offy = float(lo[1])
                except Exception:
                    offy = 0.0
            e = res['ships'].get(str(sid)) or {}
            entry = {
                'offsetScale': round(osc, 3),
                'offX': round(offx, 3),
                'offY': round(offy, 3),
                'dx': e.get('dx', 0.0),
                'dy': e.get('dy', -10.0),
                'scale': e.get('scale', 1.0),
            }
            by_model[str(pt)] = entry
    except Exception as ex:
        print('⚠️ 建模型名映射失败: %s' % ex)
    res['by_model'] = by_model
    print('按模型名索引: %d 个（全量，含 offsetScale）' % len(by_model))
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
