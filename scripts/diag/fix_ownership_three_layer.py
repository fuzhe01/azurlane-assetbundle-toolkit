#!/usr/bin/env python3
"""§354 按审核的三层方案重建归属判据：**86 个模型 + 0 污染**（不是 8 个 + 0）。

## 🔴 我上一版的问题（审核指出，我接受）
```
我报告「污染 51→0 / 36→0」—— 但那是把 **86 个模型砍到 8 个**换来的
  78 个模型、496 条数据被丢掉
  lafeiii_3（拉菲III，合法模型）从 5 条 → 0 条
  baifeng_2 从 20 条 → 2 条；suweiaitongmeng_3 从 43 条 → 38 条
⇒ **这不是修污染，是过度阉割**

⇒ 而「36→0」这个判据本身有漏洞：**砍掉合法数据也能让它归零**
   ⇒ 正确判据必须同时验「覆盖率不降」
```

## 两层都不对（审核实测）
```
A（gate1 组名∈motion + gate2 参数∈moc3，**不依赖 skin**）:
  有 state_sets 的模型 **86 个**，但**串味 94.7%**
  · 同一行被 ≥2 模型共收：**21/40**
  · 极端：id=119901135（suweiaitongmeng_3 的行）被 **80 个模型**同时收下
  · 归属正确率 **38/715 = 5.3%**
  根因：gate2 只保证「参数名在本模型 moc3 里」，但**同名参数到处都是**
        （`touch_drag1` 在 238 个模型里都有）⇒ 参数命名空间全库共享，不构成归属证据

B（A + skin_ids 反查闸）= 我当前实现 ⇒ **8 个模型**（过度阉割）
```

## 三层方案（审核给的，本节实现）
```
第 1 层：行 → skin    = `ship_skin_id`（数据自带，权威）
                     自洽验证：2271/2505 行的 `str(id)[:6] == ship_skin_id`
第 2 层：skin → 模型  = ship_skin_template 的 **key 就是 skin_id**
                     （实测：key='100000' → prefab='gin'）
                     ⇒ 用该行 prefab/painting 与目录名 **casefold** 比较（238/264 权威）
                     + `_hx` 去后缀启发式 ⇒ **打 source:'hx_inferred' 标记**
                     + 都匹配不到 ⇒ **该行不上任何模型**（宁缺不猜）
第 3 层：参数 ∈ 本模型 moc3 ⇒ **skip 该参数，不 skip 整行**
                     （qianjian_2/Water4 证据：配置写了模型已删的参数，
                       但同组 Water1/2/3 合法，不能连坐）
```

## 验收（**两条都要**，只看后半条会被"砍到 8 个"骗过）
```
① 有 state_sets 的模型数 ≥ **80**（不是 8）
② 外来参数模型 = **0**
③ 每条 state_set 带 source（'skin' / 'hx_inferred'），推断部分不计入"真源"标签
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')

NEW_FUNC = r'''def build_skin_to_model_map(models):
    """建 `{skin_id(int): (model_key, source)}` 索引。

    ## 三层方案的「第 2 层」（审核给的关键修法）
    ```
    第 1 层：行 → skin   = `ship_skin_id`（数据自带，权威；2271/2505 行自洽 str(id)[:6]）
    第 2 层：skin → 模型 = 本函数
    ```

    ## 为什么不能跳过第 2 层
    ```
    只用「动作组名 + 参数名 ∈ moc3」两道闸 ⇒ **串味 94.7%**（审核实测）
      · 同一行被 ≥2 模型共收：21/40
      · 极端：id=119901135（suweiaitongmeng_3 的行）被 **80 个模型**同时收下
      · 归属正确率 **38/715 = 5.3%**
    根因：参数命名空间全库共享（`touch_drag1` 在 238 个模型里都有）
    ```

    ## 映射来源（实测确认）
    ```
    `ship_skin_template` 的 **key 就是 skin_id**（如 key='100000' → prefab='gin'）
    ⇒ 用该行 prefab / painting 与 264 个目录名 **casefold** 比较 ⇒ 238/264 权威命中
    ```
    ## `_hx` 变体（26 个）
    ```
    `char/<prefab>` 存在率：_hx 26 个里只有 **5/26**；非 _hx **238/238**
    ⇒ 21 个 _hx 是「同一皮肤的和谐版贴图变体」，不是独立皮肤
    ⇒ 去掉 `_hx` 后缀再匹配 ⇒ 命中则 **source='hx_inferred'**（启发式，不算真源）
    ```
    ## 匹配不到
    ```
    ⇒ 该 skin_id **不进索引** ⇒ 那行**不上任何模型**（宁缺，不猜）
    ```
    """
    lower_models = {m.casefold(): m for m in models}
    idx = {}
    try:
        sk = json.load(open(os.path.join(ROOT, "inputs", "azdata",
                                         "ship_skin_template.json"), encoding="utf-8"))
    except Exception:
        return idx
    for k, v in sk.items():
        if not isinstance(v, dict):
            continue
        try:
            sid = int(k)
        except Exception:
            continue
        cands = []
        for f in ("prefab", "painting", "name"):
            s = str(v.get(f) or "").strip()
            if s:
                cands.append(s.casefold())
        hit = None
        for c in cands:
            if c in lower_models:
                hit = lower_models[c]
                break
        if hit:
            idx[sid] = (hit, "skin")
            continue
        # `_hx` 启发式
        for c in cands:
            if c.endswith("_hx"):
                base = c[:-3]
                if base in lower_models:
                    idx[sid] = (lower_models[base], "hx_inferred")
                    break
    return idx


def build_true_state_sets(model):
    """真源 `listener_data.change` → `{动作名: {参数: 值}}`（**真源原样，不做推断**）。

    ## 🔴 2026-11-06（§354）三层归属判据（审核给的正确形态）
    ```
    第 1 层：行 → skin    `ship_skin_id`（数据自带，权威）
    第 2 层：skin → 模型  由 `build_skin_to_model_map` 给出（238/264 权威 + 26 个 _hx 启发式）
    第 3 层：参数 ∈ moc3 **skip 该参数，不 skip 整行**
    ```

    ## 我上一版的两处错（本节修）
    ```
    ① 「skin_ids 反查不到 ⇒ return {}」⇒ 把 **86 个模型砍到 8 个**
       （78 模型 / 496 条合法数据被丢，含合法的 lafeiii_3 / baifeng_2）
    ② 参数不在 moc3 ⇒ `continue`（跳整行）⇒ 连坐同组其它合法参数
       （qianjian_2 的 Water4 不在 moc3，但 Water1/2/3 合法）
    ```
    """
    p = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
    try:
        rows = json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}, {}
    # 本模型的真实动作组（本地事实）
    mdir = os.path.join(LIVE2D_OUT, model, "motion")
    own_groups = set()
    try:
        for fn in os.listdir(mdir):
            if fn.endswith(".motion3.json"):
                own_groups.add(fn[:-len(".motion3.json")])
    except Exception:
        own_groups = set()
    if not own_groups:
        return {}, {}
    # 本模型 moc3 参数表（第 3 层）
    own_params = set()
    try:
        mp = json.load(open(os.path.join(GALLERY_OUT, "moc3_params.json"), encoding="utf-8"))
        own_params = set(mp.get(model) or [])
    except Exception:
        own_params = set()
    if not own_params:
        return {}, {}
    # 第 2 层：skin → 模型（缓存到模块级，避免每次重建）
    my_skins = None
    try:
        my_skins = _SKIN2MODEL_CACHE
    except Exception:
        my_skins = None
    if my_skins is None:
        all_models = sorted(d for d in os.listdir(LIVE2D_OUT)
                            if os.path.isdir(os.path.join(LIVE2D_OUT, d)))
        my_skins = build_skin_to_model_map(all_models)
        globals()["_SKIN2MODEL_CACHE"] = my_skins

    out, rel, src = {}, {}, {}
    for _id, r in rows.items():
        if not isinstance(r, dict):
            continue
        sid = r.get("ship_skin_id")
        try:
            sid = int(sid)
        except Exception:
            continue
        ent = my_skins.get(sid)
        if not ent:
            continue                       # ★ 第 2 层：映射不到 ⇒ 不上任何模型
        target, source = ent
        if target != model:
            continue                       # ★ 这一行不是本模型的
        ld = r.get("listener_data")
        if not isinstance(ld, dict):
            continue
        ch = ld.get("change")
        if not isinstance(ch, list):
            continue
        pname = r.get("parameter")
        if not pname or str(pname) == "empty":
            continue
        if str(pname) not in own_params:
            continue                       # ★ 第 3 层：skip **该参数**（不跳整行）
        for item in ch:
            if not isinstance(item, list) or len(item) < 3:
                continue
            mode, groups, val = item[0], item[1], item[2]
            if not isinstance(groups, list):
                groups = [groups]
            for g in groups:
                g = str(g)
                if g not in own_groups:
                    continue
                if mode == 2:
                    out.setdefault(g, {})[str(pname)] = val
                    src.setdefault(g, {})[str(pname)] = source
                elif mode == 1:
                    rel.setdefault(g, {})[str(pname)] = {"__rel__": val}
    # 把 source 挂在结果上（供审计区分"权威"与"推断"）
    if src:
        try:
            globals().setdefault("_STATE_SET_SOURCE", {})[model] = src
        except Exception:
            pass
    return out, rel'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(SCRIPT)
    text = io.open(SCRIPT, encoding='utf-8', newline='').read()
    if '§354）三层归属判据' in text:
        print('⊘ 已改')
        return 0
    lines = text.split('\n')
    si = None
    for i, l in enumerate(lines):
        if l.startswith('def build_true_state_sets('):
            si = i
            break
    if si is None:
        print('✗ 找不到 build_true_state_sets')
        return 1
    ei = None
    for k in range(si + 1, len(lines)):
        if lines[k].startswith('def ') or lines[k].startswith('# ──'):
            ei = k - 1
            break
    if ei is None:
        print('✗ 找不到函数结束')
        return 1
    print(f'替换 L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    tail = '\r' if lines[si].endswith('\r') else ''
    new = [(s + tail) if s else tail for s in NEW_FUNC.strip('\n').split('\n')]
    lines[si:ei + 1] = new
    out = '\n'.join(lines)
    if md5(SCRIPT) != before:
        print('✗ 写前变了')
        return 2
    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改  md5 {before} → {md5(SCRIPT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())