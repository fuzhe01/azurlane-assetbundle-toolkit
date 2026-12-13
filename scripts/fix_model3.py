#!/usr/bin/env python3
"""修复所有 Live2D model3.json 文件为 Live2DViewerEX / Web 运行时兼容格式。

输出目录可用 L2D_OUT_DIR 覆盖（用于先在临时目录验证再换入正式目录）。
"""

import os
# 🔴 2026-12-13：目录布局统一走 l2d_dir_layout（SIREN 对齐）
try:
    from l2d_dir_layout import DIR_MOTIONS
except ImportError:
    DIR_MOTIONS = 'motions'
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

# Groups 真源（EyeBlink / LipSync 的参数名单）
# 由 scripts/extract_group_truth.py 从源包标记组件提取：
#   CubismEyeBlinkParameter / CubismMouthParameter 的**宿主 GameObject 名**就是参数名
#   （组件自身 m_Name 为空 —— 与 CubismRaycastable / CubismDisplayInfo* 完全同构）
GROUP_TRUTH_PATH = os.environ.get("L2D_GROUP_TRUTH") or os.path.join(P.ROOT, '.diag', 'group_truth.json')
_GROUP_TRUTH = None


def _load_group_truth():
    """读 Groups 真源（EyeBlink/LipSync 参数名单）。

    **缺失时不硬失败**，与 hitareas 的处理不同，理由：
      · 源包里只有 39/264 模型有 CubismEyeBlinkParameter、155/264 有 CubismMouthParameter，
        真源本身就只覆盖一部分；
      · 在真源缺失的模型上，老办法（扫 moc3 找 ParamEyeLOpen/ROpen）是**有依据的**：
        实测 225 个无组件模型里 218 个的 moc3 确有这些参数，说明组件只是 Unity 编排层。
    ⇒ 所以：真源**存在**时以真源为准（修错），真源**缺失**时回退 moc3 探测（保能力）。
    这与 §182 对 hitareas「宁可失败也不猜」的处理不同，因为那里猜法是**双向出错**的，
    这里猜法只在 10 个模型上错，且真源一旦存在就完全覆盖它。
    """
    global _GROUP_TRUTH
    if _GROUP_TRUTH is None:
        try:
            with open(GROUP_TRUTH_PATH, encoding='utf-8') as f:
                _GROUP_TRUTH = json.load(f)
        except FileNotFoundError:
            print(f"  ⚠️ 缺 Groups 真源：{GROUP_TRUTH_PATH}")
            print(f"     → 本模型回退 moc3 探测（真源缺失时这条路径有依据，见函数注释）")
            print(f"     → 生成真源：py -3 scripts/extract_group_truth.py")
            _GROUP_TRUTH = {}
        except Exception as e:
            print(f"  ⚠️ Groups 真源读取失败：{e}")
            _GROUP_TRUTH = {}
    return _GROUP_TRUTH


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

    🔴 2026-11-03 关键修正（**前辈的两次尝试都错了，这次按前端消费链反过来定**）：

    前端的派发链是：
        `hitAt()` 返回 **hitArea 的 `Name`** → `ACTION_MAP[Name.toLowerCase()]` 查动作
    而 `ACTION_MAP` 的键是 **真源 `draw_able_name` 的小写**（见 index.html loadActionMap）。
    ⇒ **`Name` 必须等于 drawable 名**，否则点击查不到映射、动作/参数全错。

    所以「真源里一个区驱动动作、另一个区驱动参数」**不需要改 Name**：
      · `TouchDrag6`（drawable 名）→ `ACTION_MAP['touchdrag6']` = 动作 `touch_drag1` ✅
      · `TouchDrag1`（drawable 名）→ `ACTION_MAP['touchdrag1']` = 无 action 记录 ⇒ 前端按参数区处理 ✅
      两者**本来就是不同的 drawable、不同的键**，根本不会撞。

    我上一版（把参数区的 `Name` 写成动作组名 / 改成 `Id`）反而破坏了这条链：
      `TouchDrag1` 的 Name 被写成 `touch_drag1` ⇒ 点它查到了 `touch_drag1` 的动作记录
      ⇒ 参数区被当成动作区、`touch_drag1/2/3` 三个区的效果全错（用户实测）。

    ⇒ 现在 `Name` **一律填 drawable 名本身**（唯一例外是 Head/Body/Special 三个身体区，
      它们的 drawable 名就是 `TouchHead`/`TouchBody`/`TouchSpecial`，动作组名与之一致，
      无歧义）。`truth_groups` 只用于**校验/告警**，不再改 `Name`。
    """
    head = [a for a in areas if a in ('TouchHead', 'TouchBody', 'TouchSpecial')]
    head.sort(key=('TouchHead', 'TouchBody', 'TouchSpecial').index)
    rest = sorted(a for a in areas if a not in ('TouchHead', 'TouchBody', 'TouchSpecial'))
    out = []
    for area in head + rest:
        out.append({"Id": area, "Name": area})     # Name = drawable 名，派发链靠它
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
    mdir = os.path.join(model_dir, DIR_MOTIONS)  # 2026-12-13: motions/
    referenced = {os.path.normpath(m.get('File', '')) for ms in refs['Motions'].values() for m in (ms or [])}
    added = 0
    if os.path.isdir(mdir):
        for fn in sorted(os.listdir(mdir)):
            if not fn.endswith('.motion3.json'):
                continue
            rel = os.path.join(DIR_MOTIONS, fn)  # 2026-12-13: motions/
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

    # ② Groups：EyeBlink / LipSync
    #
    # 🔴 2026-11-04 改为**真源驱动**（原为 moc3 字符串猜，实测全局性出错）。
    #
    # 旧做法：在 moc3 字节流里搜 `ParamEyeLOpen`/`ParamEyeROpen`/`ParamMouthOpenY`，
    # 搜到就建组。这是 Cubism 通用约定，**不是游戏真源**。
    # 实测（`scripts/diag/p1_groups_verify.py` 全量 264）：
    #   · LipSync 有 **10 个模型**猜错：
    #       bola_2       真源 ['MouthOpen']             我们 []（完全没建）
    #       yilishabai_6 真源 ['ParamELMouthOpenAuto']  我们 []
    #       chuixue_3    真源 ['ParamMouthOpenY1']      我们 ['ParamMouthOpenY']
    #       huonululu_5  真源 ['ParamMouthKaiBiwawa']   我们 ['ParamMouthOpenY']
    #       xukufu_2     真源 ['ParamZ22']              我们 ['ParamMouthOpenY']
    #       nengdai_2    真源 ['zidongkoukaibi']       我们 ['ParamMouthOpenY']
    #       kalangshitade_2 / kewei_6 / chuyue_2 / ougen_5 同类
    #     ⇒ 这些模型的口型根本驱动不到正确参数（嘴不动或动错部件）。
    #   · EyeBlink 有 1 个模型漏参数：
    #       chicheng_5   真源 ['Param186','Param197','ParamEyeLOpen','ParamEyeROpen']
    #                    我们 ['ParamEyeLOpen','ParamEyeROpen']（漏 2 个）
    #
    # **真源在哪**：`CubismEyeBlinkParameter` / `CubismMouthParameter` 是纯标记组件
    # （组件自身 `m_Name` 为空），**其宿主 GameObject 的 `m_Name` 就是参数名**。
    # 与 `CubismRaycastable`、`CubismDisplayInfo*` 完全同构。
    # 覆盖率：EyeBlinkParameter 39/264、MouthParameter 155/264
    # （BlendMode 全库 39/39 = 2 / EyeOpening = 1.0，是常量，web 端无此层，不需要）。
    #
    # ⚠️ 当源包无该标记组件时的处理（225 / 109 个模型）：
    #   源包缺组件 ≠ 该模型不能用眨眼/口型。实测其中 218 个模型的 moc3 **确有**
    #   `ParamEyeLOpen`/`ParamEyeROpen` 参数，说明组件只是 Unity 侧的编排层，
    #   web 端没有这一层，有参数就能生效。
    #   ⇒ 真源**缺失**时回退到 moc3 探测（保留原有能力），真源**存在**时以真源为准。
    # 读 moc3 字节流：真源缺失时用它探测眨眼/口型参数是否存在
    try:
        with open(os.path.join(model_dir, f"{model_name}.moc3"), "rb") as f:
            moc3_bytes = f.read()
    except OSError:
        moc3_bytes = b''

    truth_groups = _load_group_truth()
    tg = truth_groups.get(model_name) or {}
    want_groups = []

    src_eye = tg.get('EyeBlink') or []
    src_lip = tg.get('LipSync') or []
    if src_eye:
        # 真源可信：只用真源名单（即使 moc3 里还有别的 Open 参数也不猜）
        want_groups.append({"Target": "Parameter", "Name": "EyeBlink", "Ids": list(src_eye)})
    elif moc3_bytes:
        eb = [p for p in ('ParamEyeLOpen', 'ParamEyeROpen') if p.encode() in moc3_bytes]
        if len(eb) == 2:
            want_groups.append({"Target": "Parameter", "Name": "EyeBlink", "Ids": eb})
    if src_lip:
        want_groups.append({"Target": "Parameter", "Name": "LipSync", "Ids": list(src_lip)})
    elif moc3_bytes and b'ParamMouthOpenY' in moc3_bytes:
        want_groups.append({"Target": "Parameter", "Name": "LipSync",
                            "Ids": ["ParamMouthOpenY"]})

    cur_groups = model.get('Groups') or []
    by_name = {g.get('Name'): g for g in cur_groups}
    rebuilt = list(cur_groups)
    for wg in want_groups:
        old = by_name.get(wg['Name'])
        if old is None:
            rebuilt.append(wg)
            changed = True
        elif (old.get('Ids') or []) != wg['Ids']:
            # 真源与已有条目不一致 ⇒ 以真源为准覆盖（这是修错的关键一步）
            old['Ids'] = wg['Ids']
            changed = True
            print(f"  {model_name}: {wg['Name']} 参数按真源改为 {wg['Ids']}")
    model['Groups'] = rebuilt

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
