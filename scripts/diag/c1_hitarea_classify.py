# -*- coding: utf-8 -*-
"""c1_hitarea_classify.py — C1：把全部判定区按真源分类成「动作/参数/联动/无」。

## 目标

4491 个判定区（264 模型）逐一归类，每类都要有**真源依据**，不靠猜。

## 真源（`inputs/azdata/ship_l2d.json`）里的分类依据

| 字段 | 语义 | 判据 |
|---|---|---|
| `action_trigger.action` | 播哪个动作组 | 非空 ⇒ **动作型** |
| `action_trigger.parameter` | 驱动哪个参数 | 非空 ⇒ **参数型**（可能是联动子） |
| `parameter`（顶层） | 该区驱动的参数 | 非空 ⇒ **参数型** |
| `relation_parameter` | XY 配对 / 映射曲线 | 非空 ⇒ **联动型** |
| `action_trigger.type` | Lua 常量（1~16） | 决定具体行为 |
| `ignore_action` | 1=不播动作 | 与上面交叉校验 |
| `listener_data.change` | 跨状态量 | 非空 ⇒ **事件型** |
| 以上全空 | — | **无行为**（纯命中占位 / 真缺口） |

## 额外交叉校验（能抓出真源的内部矛盾）

- `ignore_action=1` 但 `action_trigger.action` 非空 ⇒ **矛盾**（真源自相矛盾，需人工确认）
- `parameter` 值是动作组名但它不是该模型的参数 ⇒ **参数名错误**
- 区名匹配不到任何真源条目 ⇒ **无真源条目**（如 `TouchHead`，靠 Cubism 命名约定）

## 输出

`Output/gallery_v2/hitarea_class.json`
```
{
  "模型": {
    "区名": {
      "kind": "action|parameter|relation|event|none|std-convention|no-entry",
      "action": "动作组名" | null,
      "param": "参数名" | null,
      "type": 2,
      "ignore_action": 0|1,
      "evidence": "字段名",          ← 判据来源，必须写
      "warnings": [...]              ← 矛盾/可疑点
    }
  }
}
```
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
G = os.path.join(ROOT, "Output", "gallery_v2")
L2D = os.path.join(ROOT, "Output", "Live2D")
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")

# Cubism 标准身体分区（不靠配置表，靠 SDK 命名约定）
STD_AREAS = {"touchhead": "touch_head", "touchbody": "touch_body",
             "touchspecial": "touch_special"}


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    l2d = load(os.path.join(AZ, "ship_l2d.json")) or {}
    skin = load(os.path.join(AZ, "ship_skin_template.json")) or {}
    truth = load(TRUTH) or {}

    # ═══════════════════════════════════════════════════════════════════
    # 🔴 2026-11-09 S909：成员集改读**产品口径**（`ship_l2d_map.json`）
    #
    # ## 缺陷（审核报告 10）
    # ```
    # 旧实现：m = paint(row.ship_skin_id)            ← 反查「行 → 皮肤」
    # 而真源（live2d.lua:108 / :496-527）是「皮肤 → 行」：
    #     skin.ship_l2d_id（有序列表）→ pg.ship_l2d[id]
    # build_ship_l2d_map.py 已按权威方向产出 ship_l2d_map.json（S907 修）
    # 但本分类器还在自己反查 ⇒ **两条链两个口径**
    # ⇒ 实测：分类器报 no-entry 1649，产品口径只有 1487（虚高 162 区）
    # ```
    # ## 新实现
    # ```
    # 成员集 = ship_l2d_map.json 的 (model, row.id)；raw 字段仍从 ship_l2d.json 取
    # 一条链只能有一个 owner：归属由 build_ship_l2d_map 决定，这里不再自己算
    # ```
    _MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    _mp = load(_MAP) or {}
    by_model = defaultdict(lambda: defaultdict(list))
    _from_map = 0
    for _model, _rows in _mp.items():
        for _r in (_rows or []):
            if not isinstance(_r, dict):
                continue
            _rid = _r.get('id')
            _raw = l2d.get(str(_rid))
            if not isinstance(_raw, dict):
                _raw = dict(_r)
                _raw['_from_map'] = True
                _from_map += 1
            _d = (_r.get('draw') or _raw.get('draw_able_name') or '').strip().lower()
            if not _d:
                continue
            _raw['_key'] = str(_rid) if _rid is not None else ''
            by_model[_model][_d].append(_raw)
    if not by_model:                     # 兜底：map 不存在时退回旧反查
        def paint(sid):  # noqa: F811
            return (skin.get(str(sid)) or {}).get("painting") or ""
        for k, v in l2d.items():
            if not isinstance(v, dict):
                continue
            m = paint(v.get("ship_skin_id"))
            d = (v.get("draw_able_name") or "").strip().lower()
            if not m or not d:
                continue
            v["_key"] = k
            by_model[m][d].append(v)

    # 模型动作组清单（用于校验 action 名真实性）
    def groups_of(model):
        d = os.path.join(L2D, model, "motion")
        if not os.path.isdir(d):
            return set()
        return {f[:-len(".motion3.json")] for f in os.listdir(d)
                if f.endswith(".motion3.json")}

    result = {}
    stat = Counter()
    warns = []

    # ═══ 🔴🔴 2026-11-10 S976：全库动作组名并集（判「param 装的是组名还是参数名」）═══
    # ## 缺陷（审核 6-6 实证）
    # ```
    # 530 个 parameter 型里 **393 个的 param 是动作组名**（touch_drag13 / touch_drag14…），
    # 只有 137 个是真参数名。而下面 :219 的判法只用**本模型**的 grps：
    #     if prm in grps:  → action
    #     else:            → parameter, param=prm
    # ⇒ 当真源说「点它播 touch_drag13」而**该模型的 motion 目录里没有这个组**时，
    #   prm 不在本模型 grps ⇒ 落到 parameter 型 ⇒ param='touch_drag13'
    # ```
    # ## 后果（比"分类不准"严重得多）
    # ```
    # verify_d2_realclick.py 的 2d 判据对 parameter 型要求 `str(param) in __l2PinsOf()`
    # ⇒ 'touch_drag13' 永远不在 pins 里 ⇒ **直接判 FAIL**
    # ⇒ 393 条假红（审核实测口径 495 含 drag 全部）
    # ⇒ 而它们真实语义是「真源指定了动作，但该模型没这个动作资源」
    #   —— 既不是产品的参数缺陷，也不该算进 2d 的分母
    # ```
    # ## 判法
    # ```
    # param 值出现在**全库任何模型**的 motion 组集合里 ⇒ 它是**组名**，不是参数名
    #   （参数名形如 Param26 / MB_xxx / Param_Angle_…，不会与组名撞车）
    # ⇒ 单立 kind='action-missing'：真源指定了组、该模型没有该组 ⇒ 出分母、单列
    # ```
    _all_groups = set()
    for _m in truth:
        try:
            _all_groups |= groups_of(_m)
        except Exception:  # noqa: BLE001
            pass
    # ═══ 🔴🔴 2026-11-10 S988b（审核 P1-4）：精确串匹配**太严**，漏 29 条 ═══
    # ## 缺陷
    # ```
    # 只用 `prm in _all_groups` 精确比对 ⇒ 下列写法漏判、仍留 parameter：
    #   touchdrag1      → 全库组名是 touch_drag1      （缺下划线）
    #   Touch_drag14    → 全库组名是 touch_drag14     （大小写）
    # 共 **29 条**，其中 **7 条落在 816 可判区里**（gaoxiong_7/TouchDrag14、
    #   liekexingdunii_2 的 TouchDrag1/2/3/21、mingji_2 的 TouchDrag3/6）
    # ⇒ 它们继续走 2d（pins 判据）⇒ 继续造 FAIL/PRECONDITION_MISSING **假红**
    # ```
    # 修：比对前做 `lower()` + 去下划线归一（与页面 `__L2_SCREENIN` / `_cls_of`
    #     用的同一套归一化口径，避免"三处各有一套"）
    _norm = lambda s: str(s or '').lower().replace('_', '')
    _all_groups_norm = {_norm(x) for x in _all_groups}
    print('[全库动作组名] %d 个（精确）／%d 个（归一化后；用于区分 param 装的是组名还是参数名）'
          % (len(_all_groups), len(_all_groups_norm)))

    for model, t in sorted(truth.items()):
        areas = t.get("areas") or []
        grps = groups_of(model)
        mout = {}
        for area in areas:
            low = area.lower()
            ents = by_model.get(model, {}).get(low, [])
            rec = {"kind": None, "action": None, "param": None,
                   "type": None, "ignore_action": None,
                   "evidence": None, "warnings": []}

            if not ents:
                # 无真源条目 —— 用 Cubism 命名约定兜底
                want = STD_AREAS.get(low)
                if want and (not grps or want in grps):
                    rec.update(kind="std-convention", action=want,
                               evidence="Cubism 标准命名（TouchHead→touch_head）")
                    if grps and want not in grps:
                        rec["warnings"].append("约定组不存在于该模型动作组")
                else:
                    rec.update(kind="no-entry", evidence="ship_l2d 无该 draw_able_name 条目")
                    rec["warnings"].append("真源无条目，且无约定可套")
                mout[area] = rec
                stat[rec["kind"]] += 1
                continue

            # 取优先级：action > relation > listener > parameter > none
            e = max(ents, key=lambda x: sum([
                bool((x.get("action_trigger") or {}).get("action")),
                bool(x.get("relation_parameter")),
                bool((x.get("listener_data") or {}).get("change")),
                bool(x.get("parameter")),
            ]))
            at = e.get("action_trigger") if isinstance(e.get("action_trigger"), dict) else {}
            rec["type"] = at.get("type")
            rec["ignore_action"] = e.get("ignore_action")

            act = at.get("action")
            # ⚠️ `action` 可能是 list（真源里一份条目可配多个动作）
            act_list = act if isinstance(act, list) else ([act] if act else [])
            act = None if isinstance(act, list) else act
            rel = e.get("relation_parameter")
            ld = e.get("listener_data")
            prm = e.get("parameter")

            # ═══ 🔴🔴 2026-11-10 S999（审核 P0-3）：circle/drag 是**参数区**，不许判 action ═══
            # ## 反证
            # ```
            # 21 个 FAIL 里 19 个的 map 行**没有 action 字段**：
            #   wuqi_3/TouchDrag4 {"kind":"circle","param":"touch_drag4","target":1}
            #   wuqi_3/TouchDrag6 {"kind":"drag","param":"touch_drag6","dragAxis":"y"}
            # ⇒ 真源里它们是参数区，点击本就不播动作组
            # ⇒ 期望值 `action=touch_drag4` 是**分类器自己加的**
            # ```
            # ## 两边已经不一致：导出器是对的
            # ```
            # build_ship_l2d_map.py:117-163  「真源 circle==true 时**不得 override**」
            #   （circle=true 是游戏自己标的"参数切档"; 实测 28 行撞组名）
            # c1_hitarea_classify.py 这里 `if act_list: → action` **忽略 at.circle**
            # ⇒ 同一个真源字段，导出器判 circle、分类器判 action ⇒ 打架
            # ```
            # ## 修法
            # ```
            # circle==true 且 action 值是**全库动作组名** ⇒ 'param-group-conflict'
            #   （真源标了参数切档，但"参数名"是组名 ⇒ 数据本身矛盾 ⇒ 出分母、单列）
            # circle==true 且不是组名 ⇒ 原样 'parameter'（param=该值）
            # ```
            _is_circle = isinstance(at, dict) and at.get('circle') is True
            # ═══ 🔴 2026-11-10 S999c：drag 型（offset_x/offset_y + parameter）也是参数区 ═══
            # 权威判据在导出器 build_ship_l2d_map.py:508-510：
            #   `if (row.get('offset_x') or row.get('offset_y')) and param:  return 'drag'`
            # 分类器此前完全不看这两个字段 ⇒ parameter 撞组名就被判 action
            # 实测 wuqi_3/TouchDrag6：map 是 kind=drag，分类器是 kind=action
            _is_drag = bool(e.get('offset_x') or e.get('offset_y'))
            _is_param_zone = _is_circle or _is_drag
            if act_list and _is_param_zone:
                _p0 = str(act_list[0])
                if _p0 in _all_groups or _norm(_p0) in _all_groups_norm:
                    rec.update(kind="param-group-conflict", param=_p0,
                               evidence="action_trigger.circle（参数切档）但参数名是动作组名")
                    rec["warnings"].append(
                        "真源标了 circle（参数切档），但给的参数名 %r 是动作组名 ⇒ 数据矛盾" % _p0)
                else:
                    rec.update(kind="parameter", param=_p0,
                               evidence="action_trigger.circle（参数切档）")
            elif act_list:
                rec.update(kind="action", action=act_list[0], evidence="action_trigger.action")
                if len(act_list) > 1:
                    rec["action_list"] = act_list
                for a in act_list:
                    if isinstance(a, str) and a not in grps and grps:
                        rec["warnings"].append(f"动作组 {a} 不存在于该模型")
# ═══ 🔴 2026-11-09 S901 修：这条判据错了，不是矛盾 ═══
# 此前判法（错，已废）：
#     if e.get("ignore_action") == 1:
#         warnings.append("本身 ignore_action=1 却配了 action（真源矛盾）")
#     ⇒ 报了 1524~1559 条"矛盾"，占 action 型 97%
# 为什么错（真源原文 live2ddrag.lua）：
#     :48    slot0.ignoreAction = slot1.ignore_action == 1
#     :235   slot0.startDrag = function(slot0, slot1)
#     :236       if slot0.ignoreAction and slot0.l2dIsPlaying then
#     :237           return
#     :238       end
#   ⇒ ignore_action=1 的语义是「**动作播放中**，该 drag 不响应按下」
#     它在 startDrag 里，不是"该不该播"的决策点
#   ⇒ ignore_action=1 + action=xxx 完全正常：
#     空闲时点它播 xxx；动作播放中再点它不响应（避免打断）
# 数据印证（scripts/diag/c1_semantics_check.py）：
#     ignore_action=1 共 2318 条，其中 1735 条有 action（74.8%）
#     若真是矛盾 ⇒ 近四分之三的数据都是坏的 ⇒ 不可能
# ⇒ 正确判法：两者共存是**正常**，不放进 warnings
#   （否则 warnings 池被假警报淹没，真缺口看不见）
            elif isinstance(rel, (dict, list)) and rel:
                rec.update(kind="relation", evidence="relation_parameter")
                if prm:
                    rec["param"] = prm
            elif isinstance(ld, dict) and ld.get("change"):
                rec.update(kind="event", evidence="listener_data.change")
                if prm:
                    rec["param"] = prm
            elif prm and prm != "empty":
                # ═══ 🔴🔴 2026-11-10 S999b：`at.circle` 分支**也必须**在这里生效 ═══
                # ## 缺陷（19 个 FAIL 的最后缺口）
                # ```
                # map      wuqi_3/TouchDrag4 {"kind":"circle","param":"touch_drag4",
                #                              "at":{"circle":true,"target":1}}
                # 分类器   同样条目 {'kind':'action','action':'touch_drag4',
                #                    evidence:'parameter 实为动作组名'}
                # ⇒ 分类器走的是这条 `prm in grps → action`，**忽略 at.circle**
                # ⇒ 导出器按 circle 判、分类器按组名判 ⇒ 两边打架
                # ```
                # ## 修法
                # ```
                # at.circle==true 时 `parameter` 就是**参数名**，不论撞不撞组名：
                #   撞组名 ⇒ 'param-group-conflict'（真源矛盾，出分母）
                #   不撞   ⇒ 'parameter'（参数切档，走 2d）
                # ```
                if _is_param_zone:
                    if prm in grps or prm in _all_groups or _norm(prm) in _all_groups_norm:
                        rec.update(kind="param-group-conflict", param=prm,
                                   evidence="参数区（circle/drag）但 parameter 是动作组名")
                        rec["warnings"].append(
                            "circle 区（参数切档）的 parameter %r 是动作组名 ⇒ 真源矛盾" % prm)
                    else:
                        rec.update(kind="parameter", param=prm,
                                   evidence="action_trigger.circle（参数切档）")
                # parameter 值可能是动作组名（qiershazhi_2 那类）
                elif prm in grps:
                    rec.update(kind="action", action=prm,
                               evidence="parameter 实为动作组名")
                    rec["warnings"].append(
                        "parameter 字段装的是动作组名（已在导出器 override）")
                else:
                    # ═══ S976：param 在本模型没有该组，但**全库有** ⇒ 它是组名，不是参数名 ═══
                    if prm in _all_groups or _norm(prm) in _all_groups_norm:
                        rec.update(kind="action-missing", action=prm,
                                   evidence="parameter 装的是动作组名（本模型无该组）")
                        rec["warnings"].append(
                            "真源指定动作 %r，但该模型 motion 目录里没有该组" % prm)
                    else:
                        rec.update(kind="parameter", param=prm,
                                   evidence="顶层 parameter")
                        if e.get("ignore_action") == 0:
                            rec["warnings"].append(
                                "ignore_action=0（该播动作）但只有 parameter")
            else:
                rec.update(kind="none", evidence="全部行为字段为空")

            if rec["warnings"]:
                for w in rec["warnings"]:
                    warns.append((model, area, w))
            mout[area] = rec
            stat[rec["kind"]] += 1
        result[model] = mout

    # 输出
    out = os.path.join(G, "hitarea_class.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print("=" * 96)
    print(f"C1 判定区分类完成：{len(result)} 模型 / {sum(stat.values())} 个区")
    print("=" * 96)
    print(f"\n  {'类别':<18}{'数量':>8}{'占比':>9}")
    print("  " + "-" * 40)
    total = sum(stat.values()) or 1
    for k, n in stat.most_common():
        print(f"  {k:<18}{n:>8}{n/total*100:>8.1f}%")

    print(f"\n  ⚠️ 可疑/矛盾 {len(warns)} 条")
    for model, area, w in warns[:20]:
        print(f"     {model:<18} {area:<16} {w}")

    # 每模型抽样
    print("\n" + "=" * 96)
    print("抽样（前 3 个模型的分类）")
    print("=" * 96)
    for model in list(result)[:3]:
        m = result[model]
        print(f"\n  {model}: {len(m)} 区")
        cc = Counter(v["kind"] for v in m.values())
        print(f"    类别分布: {dict(cc)}")
        for area, rec in list(m.items())[:8]:
            print(f"      {area:<16} kind={rec['kind']:<14} "
                  f"action={str(rec['action']):<16} param={str(rec['param'])}")

    print(f"\n  产物: {out} ({os.path.getsize(out)/1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())