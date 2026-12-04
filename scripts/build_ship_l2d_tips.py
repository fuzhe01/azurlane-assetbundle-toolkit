#!/usr/bin/env python3
"""从真源 `ship_l2d_tips.lua` 提取「交互提示」配置 → `Output/gallery_v2/ship_l2d_tips.json`。

# ⚠️⚠️ 2026-11-14 20:50 用户裁定：**链接已撤回，本脚本仅作数据资产保留**。
#
# 撤回理由（实测，不是推测）：
# ```
# model3.json 的 HitAreas（drawAreas 的数据源）= 103 个
# 本表 ship_l2d_tips                 =  91 个
# 交集 = 91 （本表的 91 个**全部**在 HitAreas 里）
# 只在 HitAreas = 12（TouchHead / TouchBody / TouchSpecial / TouchDrag29,38-44,48 …）
# 只在本表    =  0
# ```
# ⇒ 本表是 `drawAreas` 的**严格子集**。页面里另建一层 `drawTips` 只能提供
#   「图标分组」（l2dui / l2dui_5…），而图标资源 `ui/l2dui*` 在 UI AssetBundle 里未导出
#   ⇒ 唯一差异也失效 ⇒ `drawTips` + `#l2TipsBtn` 已删。
#
# 保留本脚本的理由：若将来导出了 `ui/l2dui*` 图标资源、要做真正的
#   「换装道具图标分组」，数据已经提取好，不用重做取证。
#
# 另：本表与好感度**无关**——`affection/favor/intimacy/好感/亲密度/mood`
#   在表里各出现 0 次；也不包含 TouchHead/Body/Special
#   （那三个是部位，本来就在角色身上看得见，不需要提示图标）。
 提取「交互提示」配置 → `Output/gallery_v2/ship_l2d_tips.json`。

## 真源（2026-11-14 查证，此前完全未实现）
```
sharecfg/ship_l2d_tips.lua
  pg.ship_l2d_tips.all = { 302291, 206023, ... }        -- 62 个皮肤有交互提示
  pg.base.ship_l2d_tips[<skinId>] = {
      id = <skinId>,
      tips_icon = {                                      -- 图标分组
          { icon="l2dui",   drawable={ "TouchDrag1", ... } },
          { icon="l2dui_2", drawable={ "TouchDrag11", "TouchDrag12", "TouchDrag20", "TouchDrag21" } },
          { icon="l2dui_6", drawable={ "TouchDrag28" } },
      },
      tips_offset = { { drawable={...}, offset={0,0} } }, -- 图标位置偏移
      tips_scale  = { { drawable={...}, scale={1,1,1} } },-- 图标缩放
      idle_black_list = { { idle={..}, drawable={..} } }, -- 待机时隐藏
      anim_white_list = { { white_list={..}, drawable={..} } }, -- 播动作时仍显示
  }
```

## 消费链（`view/ship/l2dboundsui.lua`，30fps）
```
L2dBoundsUI:SetData(bounds, skinId)
    _tipConfig = pg.ship_l2d_tips[skinId]
L2dBoundsUI:step()                       -- Timer 0.0333s
    for each bound in bounds:            -- bounds = live2dChar:GetDragBounds()
        MeshRenderer.bounds  → 屏幕矩形 → 一个可点击 UI 框
        setUIVisible(条件)
        框内图标 = getDragBoundUI(drawableName) 按 tips_icon 分组选
        图标位置 = GetOffset(drawableName)  按 tips_offset
        图标缩放 = GetScale(drawableName)   按 tips_scale
live2d.lua:1308 GetDragBounds():
    for each drag: if liveCom:GetDrawablePart(drawAbleName) then
        drag:IsTouchAble(); dragRenders.insert(MeshRenderer)
```

## 意义
游戏不是「点画面反查命中哪个 drawable」，而是**在每个可交互 drawable 上
实时盖一个带 EventTriggerListener 的 UI 框**，框的位置来自该 drawable 的
实际渲染包围盒。玩家点的是**框**，不是模型像素。

⇒ 这解释了为什么大量 `TouchDragN` 行**没有 action/param** 却仍然存在：
   它们是**提示锚点**（`TouchDrag26/27/30-35` 即属此类）。
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # 仓库根与 Lua 真源位置：见 scripts/paths.py（AL_ASSETS_ROOT / AL_LUA_ROOT 可覆盖）

LUA = P.LUA
ROOT = P.ROOT
SRC = os.path.join(LUA, 'sharecfg', 'ship_l2d_tips.lua')
SKIN = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')
OUT = P.GALLERY_OUT and os.path.join(P.GALLERY_OUT, 'ship_l2d_tips.json')


def _find_block(s, start):
    """从 start（指向 '{' 之后）找配对的 '}'，返回 (body, end_index)。"""
    depth = 1
    i = start
    while i < len(s):
        c = s[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return s[start:i], i
        i += 1
    return None, len(s)


def _parse_drawable_list(body):
    """从一段 `drawable = { "A", "B" }` 里抽名字。"""
    m = re.search(r'drawable\s*=\s*\{(.*?)\}', body, re.S)
    if not m:
        return []
    return re.findall(r'"([^"]+)"', m.group(1))


def _parse_number_list(body, key):
    m = re.search(re.escape(key) + r'\s*=\s*\{([^}]*)\}', body, re.S)
    if not m:
        return None
    vals = re.findall(r'-?\d+(?:\.\d+)?', m.group(1))
    return [float(v) for v in vals] if vals else None


def parse_entry(seg):
    """解析单个皮肤的条目。"""
    out = {'tips_icon': [], 'tips_offset': [], 'tips_scale': [],
           'idle_black_list': [], 'anim_white_list': []}

    # ── tips_icon
    m = re.search(r'tips_icon\s*=\s*\{', seg)
    if m:
        body, _ = _find_block(seg, m.end())
        # 逐个 { icon = "...", drawable = {...} }
        for im in re.finditer(r'\{\s*icon\s*=\s*"([^"]+)"', body):
            sub, _ = _find_block(body, im.end())
            out['tips_icon'].append({'icon': im.group(1),
                                     'drawable': _parse_drawable_list(sub)})

    # ── tips_offset / tips_scale（数组，每项 { drawable, offset|scale }）
    for key, valkey, store in (('tips_offset', 'offset', 'tips_offset'),
                               ('tips_scale', 'scale', 'tips_scale')):
        m = re.search(re.escape(key) + r'\s*=\s*\{', seg)
        if not m:
            continue
        body, _ = _find_block(seg, m.end())
        for im in re.finditer(r'\{\s*drawable\s*=\s*\{', body):
            # ⚠️ 必须从**整个项**的 `{` 开始配对，不能从 drawable 的 `{` 之后开始
            #    —— 从 im.end() 开始只会拿到 drawable 列表本身，
            #    而 `offset`/`scale` 在它的闭合 `}` 之后（本轮踩到，offset 恒 0 组）。
            item_body, _ = _find_block(body, im.start() + 1)
            if item_body is None:
                continue
            names = _parse_drawable_list(item_body)
            nums = _parse_number_list(item_body, valkey)
            if names and nums:
                out[store].append({'drawable': names, valkey: nums})

    # ── idle_black_list / anim_white_list
    m = re.search(r'idle_black_list\s*=\s*\{', seg)
    if m:
        body, _ = _find_block(seg, m.end())
        for im in re.finditer(r'\{', body):
            sub, _ = _find_block(body, im.end())
            idle = _parse_number_list(sub, 'idle') or []
            names = _parse_drawable_list(sub)
            if names and idle:
                out['idle_black_list'].append(
                    {'idle': [int(x) for x in idle], 'drawable': names})
        # 只保留解析成功的
        out['idle_black_list'] = out['idle_black_list'][:2000]

    m = re.search(r'anim_white_list\s*=\s*\{', seg)
    if m:
        body, _ = _find_block(seg, m.end())
        for im in re.finditer(r'\{', body):
            sub, _ = _find_block(body, im.end())
            wl = re.search(r'white_list\s*=\s*\{(.*?)\}', sub, re.S)
            names = _parse_drawable_list(sub)
            if names and wl:
                acts = re.findall(r'"([^"]+)"', wl.group(1))
                out['anim_white_list'].append(
                    {'white_list': acts, 'drawable': names})
        out['anim_white_list'] = out['anim_white_list'][:2000]

    return out


def main():
    s = io.open(SRC, encoding='utf-8', errors='replace').read()

    m = re.search(r'pg\.ship_l2d_tips\.all\s*=\s*\{(.*?)\}', s, re.S)
    all_ids = [int(x) for x in re.findall(r'(\d+)', m.group(1))] if m else []
    print('all 列表: %d 个皮肤' % len(all_ids))

    res = {'all': all_ids, 'ships': {}}
    # 逐条目
    for em in re.finditer(r'pg\.base\.ship_l2d_tips\[(\d+)\]\s*=\s*\{', s):
        sid = em.group(1)
        body, _ = _find_block(s, em.end())
        if body is None:
            print('  ⚠️ %s 解析失败' % sid)
            continue
        res['ships'][sid] = parse_entry(body)

    print('实际条目: %d' % len(res['ships']))
    print('all 与条目一致: %s'
          % (set(str(x) for x in all_ids) == set(res['ships'].keys())))

    # 统计
    from collections import Counter
    ic = Counter()
    n_draw = 0
    for sid, e in res['ships'].items():
        for g in e['tips_icon']:
            ic[g['icon']] += 1
        n_draw += len(set(d for g in e['tips_icon'] for d in g['drawable']))
    print('图标类型分布: %s' % dict(ic))
    print('被提示的 drawable 总次数: %d' % n_draw)

    # 抽查 feiteliekaer_4
    fk = res['ships'].get('403143')
    if fk:
        names = set(d for g in fk['tips_icon'] for d in g['drawable'])
        print()
        print('抽查 403143（feiteliekaer_4）:')
        print('  tips_icon 分组: %s' % [(g['icon'], len(g['drawable']))
                                        for g in fk['tips_icon']])
        print('  drawable 去重: %d' % len(names))
        for t in ('TouchDrag26', 'TouchDrag27', 'TouchDrag30', 'TouchDrag31',
                  'TouchDrag32', 'TouchDrag33', 'TouchDrag34', 'TouchDrag35',
                  'TouchDrag28'):
            print('    %-14s %s' % (t, '在' if t in names else '**不在**'))
        print('  tips_offset 组: %d   tips_scale 组: %d'
              % (len(fk['tips_offset']), len(fk['tips_scale'])))

    # ── 建 painting(模型名) → tips 的映射（前端按 `sk.key` 查，不必自己算 skinId）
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
            # drawable → 图标名 的扁平表（前端最常用，省得每次线性扫分组）
            icon_of = {}
            for g in e['tips_icon']:
                for d in g['drawable']:
                    icon_of[d] = g['icon']
            if not icon_of:
                continue
            by_model[str(pt)] = {
                'icon_of': icon_of,
                'offset': {x['drawable'][0]: x['offset'] for x in e['tips_offset']
                           if x.get('drawable')},
                'scale': {x['drawable'][0]: x['scale'] for x in e['tips_scale']
                          if x.get('drawable')},
                'idle_black': e['idle_black_list'],
                'anim_white': e['anim_white_list'],
            }
    except Exception as ex:
        print('⚠️ 建模型名映射失败: %s' % ex)
    res['by_model'] = by_model
    print('按模型名索引: %d 个模型' % len(by_model))

    io.open(OUT, 'w', encoding='utf-8').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print()
    print('落盘: %s (%.1f KB)'
          % (OUT, os.path.getsize(OUT) / 1024.0))
    return 0


if __name__ == '__main__':
    sys.exit(main())