#!/usr/bin/env python3
"""修复所有 Live2D model3.json 文件为 Live2DViewerEX / Web 运行时兼容格式。

输出目录可用 L2D_OUT_DIR 覆盖（用于先在临时目录验证再换入正式目录）。
"""

import os
import re
import json
import sys as _p_sys, os as _p_os
_p_sys.path.insert(0, _p_os.path.dirname(_p_os.path.abspath(__file__)))
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）

OUTPUT_DIR = os.environ.get("L2D_OUT_DIR") or P.LIVE2D_OUT

# ===== 判定区真源（2026-11-01）=====
# 游戏用官方 Cubism SDK 的射线机制定义交互区：`CubismRaycastable` 是挂在 GameObject
# 上的 MonoBehaviour 组件（证据：global-metadata.dat 有该类；live2d/abeikelongbi_3
# 里 1401 个 MonoBehaviour 中恰有 3 个 Raycastable，宿主名 TouchHead/TouchBody/TouchSpecial；
# aersasi_3 有 67 个）。真源由 scripts/extract_hitareas.py 落盘。
#
# 为什么不能只靠下面那段扫 moc3 字节的规则（实测 262 个模型全量对照）：
#   · 少登 601 区：`if cand in gexact` 把「没有 touch_<x> 动作组」的区整批丢弃，
#     而 TouchDrag1..N 是**物理拖拽手柄**（源包 Live2dChar 带 DragRateX/inDrag），
#     本来就不播动作，却仍是游戏里能点的区；
#   · 多登 72 区：`known` 只按原样 Id 判重，`TouchHead` 与 `Touch_Head` 被当成两个区
#     （实测 chaijun_6 登记 146 而真源只有 100）。
# 两个方向的错误同时存在，且都静默。真源里这两件事本来就是区分好的，不需要再推断。
#
# 分工：**真源决定「有哪些区」，下面原有的动作组匹配决定「每个区播什么」**。
# 保留原有的匹配层是必须的——真源只给区域名（TouchIdle6），不告诉你对应哪条 motion。
TRUTH_PATH = os.environ.get("L2D_HITAREA_TRUTH") or os.path.join(P.ROOT, '.diag', 'hitareas_truth.json')
_TRUTH = None


def _load_hitarea_truth():
    """读权威交互区清单；**缺失即硬失败**，不再降级为旧的 moc3 猜法。

    2026-11-02 用户裁定：以后不走旧猜法。旧猜法实测双向出错——
    少登 601 区（`if cand in gexact` 把无动作组的 TouchDrag* 整批丢弃）、
    多登 72 区（`TouchHead` 与 `Touch_Head` 被当成两个区，chaijun_6 登记 146 而真源 100）。
    更糟的是它**静默**：错了不报错，只有前端「点了没反应」时才暴露，
    而「点不动」与「本来就没这个区」长得一模一样，无法区分。

    所以这里宁可让整条命令非零退出：缺真源时跑出来的产物是错的，
    让它「能跑完」比让它失败危险得多。
    """
    global _TRUTH
    if _TRUTH is None:
        try:
            with open(TRUTH_PATH, encoding='utf-8') as f:
                _TRUTH = json.load(f)
        except FileNotFoundError:
            _p_sys.exit(f"!! 缺权威交互区清单：{TRUTH_PATH}\n"
                        f"   先跑：py -3 scripts/extract_hitareas.py\n"
                        f"   （它从源包的 CubismRaycastable 组件提取真源，约 3 分钟）")
        except Exception as e:
            _p_sys.exit(f"!! 权威交互区清单读不出：{TRUTH_PATH}\n   {e}")
        if not _TRUTH:
            _p_sys.exit(f"!! 权威交互区清单是空的：{TRUTH_PATH}（重跑 extract_hitareas.py）")
    return _TRUTH


def _match_group(area, motions):
    """交互区名 → 该模型真实存在的动作组；找不到返回 None（调用方保留区名）。

    判定规则与前端 dragGroupOf 的命名口径一致：
      TouchIdle6  → touch_idle6 / idle6
      TouchHead   → touch_head / head
      TouchDrag1  → touch_drag1 / drag1（多模型没有该组 ⇒ None，前端轮转兜底）
    """
    body = area[5:] if area.startswith('Touch') else area
    snake = re.sub(r'(?<!^)(?=[A-Z])', '_', body).lower()
    snake = re.sub(r'_+', '_', snake).strip('_')
    for cand in ('touch_' + snake, snake):
        if cand in motions:
            return cand
    return None


def _build_hitareas_from_truth(areas, motions, truth_groups=None):
    """真源区域列表 → model3 的 HitAreas。

    顺序固定为「Head / Body / Special 在前，其余按名排序」：
    源包的 MonoBehaviour 枚举顺序是散的（aersasi_3 第一个是 TouchDrag10），
    直接落盘会让 HitAreas[0] 每次含义不同；前端与探针（interact_verify 的
    headClick 断言取 hitAreas[0]）都假定第一个是头部，必须定序。

    🔴 2026-11-02 修：`Name` 必须优先取 `truth_groups`（= extract_hitareas 从
    `ship_l2d` 权威表解出的 `区名→动作`）。
    此前这里一律走 `_match_group` 同名猜测，于是 `TouchIdle3 → touch_idle3`、
    而游戏实际是 `TouchIdle3 → touch_idle4`（编号整体错位）——用户报的
    「点 touch_idle7 / touch_idle3 播的动作不对」就是这个。
    `truth_groups` 里没给出（或给出的组本模型不存在）时才退回同名猜测。

    🔴 2026-11-03 关键修正：**「参数驱动区」的 Name 必须是它自己，不能猜成动作组**。
    真源里一个区有两种语义（见 extract_hitareas._load_l2d_action_map）：
        `TouchDrag6  → 动作 touch_drag1`    （action 驱动）
        `TouchDrag1  → 参数 BondEyes`       （param 驱动，`groups` 里是 None）
    旧代码对 None 走 `_match_group` 同名猜测 ⇒ 参数区被填成 `touch_drag1`
    ⇒ 与动作区的 Name **撞名**。实测 ougen_8 三个 Name 各出现 2 次，后果：
        · 判定区标签**画两个**（同名条目被前端各画一次）——用户问题 3
        · 动画到 idle9 点 `TouchDrag3`，本该播 `touch_drag3`，却拿到 `ChestMoney`
          ——用户问题 4
    ⇒ 现在：`truth_groups` 明确给出 `None`（真源说是参数区）时，`Name` 用 **`Id` 本身**
      （如 `TouchDrag3`），既不撞名、也不会误报成某个动作。
      只有真源**完全缺该区**（key 不存在，返回 not-in-dict）时才退回同名猜测。
    """
    head = [a for a in areas if a in ('TouchHead', 'TouchBody', 'TouchSpecial')]
    head.sort(key=('TouchHead', 'TouchBody', 'TouchSpecial').index)
    rest = sorted(a for a in areas if a not in ('TouchHead', 'TouchBody', 'TouchSpecial'))
    tg = truth_groups or {}
    out = []
    for area in head + rest:
        if area in tg:
            auth = tg[area]
            if auth and (not motions or auth in motions):
                name = auth                     # 真源给了动作组
            elif auth is None:
                name = area                     # 真源明确说是参数区 ⇒ 用 Id 本身，不猜
            else:
                name = _match_group(area, motions) or area   # 给了但组不存在 ⇒ 兜底
        else:
            name = _match_group(area, motions) or area       # 真源完全没有这个区
        out.append({"Id": area, "Name": name})
    return out


def _tex_key(f):
    """贴图名里的编号即 moc3 索引；无编号者排在带编号之后按名称序。"""
    m = re.search(r'(\d+)', os.path.basename(f))
    return (0, int(m.group(1)), '') if m else (1, 0, f)


fixed = 0
for model_name in sorted(os.listdir(OUTPUT_DIR)):
    model_dir = os.path.join(OUTPUT_DIR, model_name)
    if not os.path.isdir(model_dir):
        continue
    
    model3_path = os.path.join(model_dir, f"{model_name}.model3.json")
    if not os.path.isfile(model3_path):
        continue
    
    try:
        with open(model3_path, 'r', encoding='utf-8') as f:
            model = json.load(f)
    except:
        continue
    
    changed = False
    refs = model.get('FileReferences', {})

    # 修复 Pose: 对象 → 删除（我们没有 .pose3.json 文件）
    if 'Pose' in refs and isinstance(refs['Pose'], dict):
        del refs['Pose']
        changed = True

    # 修复 DisplayInfo: 对象 → 删除（我们没有 .cdi3.json 文件）
    if 'DisplayInfo' in refs and isinstance(refs['DisplayInfo'], dict):
        del refs['DisplayInfo']
        changed = True

    # 修复 Groups: "Id"+"GroupIds" → "Ids"
    if 'Groups' in model:
        for group in model['Groups']:
            if 'GroupIds' in group:
                group['Ids'] = group.pop('GroupIds')
                changed = True
            # 移除多余的 "Id" 字段
            if 'Id' in group and 'Ids' in group:
                del group['Id']
                changed = True

    # 修复 HitAreas: 若在 FileReferences 里，先移到顶层（生成真实判定区的逻辑在下方 Motions 定稿后）
    if 'HitAreas' in refs:
        model['HitAreas'] = refs.pop('HitAreas')
        changed = True

    # 修复 Expressions: 删除空数组（我们没有 .exp3.json 文件）
    if 'Expressions' in refs:
        del refs['Expressions']
        changed = True

    # 修复 Physics: 确保引用存在
    physics_path = os.path.join(model_dir, f"{model_name}.physics3.json")
    if os.path.isfile(physics_path) and 'Physics' not in refs:
        refs['Physics'] = f"{model_name}.physics3.json"
        changed = True

    # 修复 Textures 顺序: moc3 只按索引引用贴图（文件里不含任何贴图名），
    # 所以数组第 i 项必须是索引 i 那张。reconstruct_live2d.py 按 UnityPy 对象枚举序落清单，
    # 枚举序 ≠ 索引序时模型渲染成部件堆叠的碎片。闸门: scripts/diag/l2d_texorder_check.py
    tex = refs.get('Textures') or []
    tex_sorted = sorted(tex, key=_tex_key)
    if tex_sorted != tex:
        refs['Textures'] = tex_sorted
        changed = True
        print(f"  {model_name}: 贴图清单按索引重排 {tex} → {tex_sorted}")

    # 修复 Motions: 添加 FadeInTime/FadeOutTime；并**剔除指向不存在文件的动作组**
    # （碧蓝有极少数 clip 在资产层就是空的，如 *_3 的 effect / wuqi_3 的 idle11；
    #   extract_motions.py 现在不再为此写空壳，留着引用只会在下拉里出现"点了没反应"的死项）
    refs['Motions'] = refs.get('Motions') or {}
    pruned = 0
    for group_name in list(refs['Motions'].keys()):
        keep = []
        for motion in refs['Motions'][group_name] or []:
            fp = os.path.join(model_dir, motion.get('File', ''))
            if motion.get('File') and os.path.isfile(fp):
                if 'FadeInTime' not in motion:
                    motion['FadeInTime'] = 0.5
                    motion['FadeOutTime'] = 0.5
                    changed = True
                keep.append(motion)
            else:
                pruned += 1
        if keep:
            if refs['Motions'][group_name] != keep:
                refs['Motions'][group_name] = keep
                changed = True
        else:
            del refs['Motions'][group_name]
            changed = True
    if pruned:
        print(f"  {model_name}: 剔除 {pruned} 条指向缺失文件的动作引用")

    # 补登记：磁盘上存在但 model3.json 没引用的动作文件
    # （权威提取能解出的 clip 比旧占位清单多——实测多 852 条，不补就永远选不到）
    mdir = os.path.join(model_dir, 'motion')
    referenced = {os.path.normpath(m.get('File', '')) for ms in refs['Motions'].values() for m in (ms or [])}
    added = 0
    if os.path.isdir(mdir):
        for fn in sorted(os.listdir(mdir)):
            if not fn.endswith('.motion3.json'):
                continue
            rel = os.path.join('motion', fn)
            if os.path.normpath(rel) in referenced:
                continue
            group = fn[:-len('.motion3.json')]
            refs['Motions'].setdefault(group, [])
            refs['Motions'][group].append({'File': rel.replace('\\', '/'),
                                           'FadeInTime': 0.5, 'FadeOutTime': 0.5})
            added += 1
    if added:
        print(f"  {model_name}: 补登记 {added} 条未引用的动作")
        changed = True

    # ===== 判定区：只认真源（2026-11-02 用户裁定「以后不走旧猜法」）=====
    # 真源 = 源包里挂在 GameObject 上的 `CubismRaycastable` 组件（见文件顶部说明）。
    # 旧的两段 moc3 字符串猜法已**整段删除**，理由不是「新方法更好看」，而是它实测双向出错：
    #   · 少登 601 区：`if cand in gexact` 把没有 touch_<x> 动作组的 TouchDrag* 整批丢弃，
    #     而那是物理拖拽手柄（源包 Live2dChar 带 DragRateX/inDrag），游戏里照样能点；
    #   · 多登 72 区：`known` 只按原样 Id 判重，`TouchHead` 与 `Touch_Head` 被当成两个区
    #     （实测 chaijun_6 登记 146 而真源只有 100）。
    # 两个方向同时错、且全程静默 ⇒ 留一条「稳健兜底」等于留一条会悄悄产出错数据的路径。
    # 真源缺失时由 _load_hitarea_truth() 直接 sys.exit，不给猜法任何上场机会。
    truth = _load_hitarea_truth()
    t_entry = truth.get(model_name) or {}
    t_areas = t_entry.get('areas') or []
    t_groups = t_entry.get('groups') or {}
    if t_areas:
        new_hits = _build_hitareas_from_truth(t_areas, list(refs.get('Motions', {}).keys()), t_groups)
        if new_hits != (model.get("HitAreas") or []):
            model["HitAreas"] = new_hits
            changed = True
            print(f"  {model_name}: 按源包真源写入 {len(new_hits)} 个判定区")
    else:
        # 真源里有这份清单、但该模型一条区都没有 ⇒ 源包本身没有 Raycastable（非降级场景）。
        # 这种情况保留 model3 里已有的 HitAreas，不覆盖、也不报错，但**明确记一行**，
        # 免得下次有人把它当成「真源漏了这个模型」。
        print(f"  {model_name}: ⚠️ 真源无交互区（源包无 CubismRaycastable），保留原 HitAreas")

    # ===== 与权威参考实现对齐的三项补齐（2026-09-23，基准 l2d.su 的 antu_2 导出）=====
    # ① 淡入淡出：旧版给每条动作硬写 FadeInTime/FadeOutTime=0.5。运行时的默认是
    #    「非 idle 组 500ms、idle 组 2000ms」(config.motionFadingDuration / idleMotionFadingDuration)，
    #    硬写 0.5 让回落 idle 快了 4 倍 → 反应没收尾就被拽回去（用户报「闪过东西 / 像两个动作」）。
    #    参考版一条都不写 → 非 idle 组一律删掉，交回运行时默认。
    #    ⚠️ idle 组例外，必须显式拆开写：库里 fade-in / fade-out 共用同一个 idle 默认值 2s，
    #    而 idle 现在带全部定值曲线（安土 278 条），淡出 2s 意味着点完部位后 idle 仍拖尾 2 秒、
    #    把 278 个参数往回拽 → 反应动作开头出现「手臂自己动一下」。
    #    故 idle 取 FadeInTime=2.0（回落到待机要柔）+ FadeOutTime=0.5（被打断要快）。
    for g, entries in refs.get('Motions', {}).items():
        for e in entries:
            if g == 'idle':
                if e.get('FadeInTime') != 2.0 or e.get('FadeOutTime') != 0.5:
                    e['FadeInTime'] = 2.0
                    e['FadeOutTime'] = 0.5
                    changed = True
            elif 'FadeInTime' in e or 'FadeOutTime' in e:
                e.pop('FadeInTime', None)
                e.pop('FadeOutTime', None)
                changed = True

    # ② Groups：参考版带 EyeBlink / LipSync 两组。没有它们，运行时的眨眼/口型模块
    #    根本不会创建（我们此前"模型不眨眼"的原因；口型则由游戏侧音频驱动）。
    try:
        with open(os.path.join(model_dir, f"{model_name}.moc3"), 'rb') as f:
            moc3_bytes = f.read()
    except OSError:
        moc3_bytes = b''
    if moc3_bytes:
        want_groups = []
        eb = [p for p in ('ParamEyeLOpen', 'ParamEyeROpen') if p.encode() in moc3_bytes]
        if len(eb) == 2:
            want_groups.append({"Target": "Parameter", "Name": "EyeBlink", "Ids": eb})
        if b'ParamMouthOpenY' in moc3_bytes:
            want_groups.append({"Target": "Parameter", "Name": "LipSync", "Ids": ["ParamMouthOpenY"]})
        cur_groups = model.get('Groups') or []
        have = {g.get('Name') for g in cur_groups}
        add = [g for g in want_groups if g['Name'] not in have]
        if add:
            model['Groups'] = cur_groups + add
            changed = True

    # ③ 判定区补全：**已删除**（2026-11-02）。
    #    这里原本扫 moc3 里的 `Touch*` 字符串补登记，属于旧猜法的第二段。
    #    它有三个已知缺陷（少登 601 / 多登 72 / 静默失败），上方的真源块已完整取代它，
    #    详见文件顶部说明与 docs/TROUBLESHOOTING.md §182。

    if changed:
        model['FileReferences'] = refs
        with open(model3_path, 'w', encoding='utf-8') as f:
            json.dump(model, f, indent=2, ensure_ascii=False)
        fixed += 1

print(f"Fixed {fixed} model3.json files")
