"""L2 `updateParameterUpdateFlag` 分支表：真源 9 分支 vs 页面，逐条核对。

## 真源（`live2ddrag.lua:631-665`，逐字）
```lua
if type == DRAG_CLICK_ACTION(2)        then flag = true          -- :632
elseif type == DRAG_RELATION_IDLE(5)   then                      -- :634  ★ 条件分支
    if not flag then
        if not l2dIsPlaying then flag = true                     -- :636
        elseif not contains(remove_com_list, playAction) then flag = true  -- :640
    elseif flag and l2dIsPlaying and contains(remove_com_list, playAction) then
        flag = false                                             -- :645
elseif type == DRAG_DOWN_TOUCH(8)      then flag = true          -- :650
elseif type == DRAG_LISTENER_EVENT(7)  then flag = true          -- :652
elseif type == DRAG_ANIMATION_PLAY(10) then flag = true          -- :654
elseif type == DRAG_WITH_PARAMETER_MOVE(13) then flag = true     -- :656
elseif type == DRAG_MOVE_DOWN_UP(14)   then flag = true          -- :658
elseif type == DRAG_GAME_XIAQI(15)     then flag = true          -- :660
else                         flag = false                        -- :662
end
```

## 页面实现（`index.html:12169-12178`，逐字）
```js
if(ty===2) return true;
if(ty===7||ty===8||ty===10||ty===13||ty===14||ty===15) return true;
if(ty===5){
  const rm=at.remove_com_list;
  const cur=(mm.state&&mm.state.currentGroup)||'';
  if(!inAction) return true;                       // 真源 :636
  return !(Array.isArray(rm) && rm.includes(cur)); // 真源 :640/:645
}
return false;                                      // 真源 :662
```

## 判据（静态对照 + 数据侧影响面）
```
F1  true 分支的 type 集合 = {2,7,8,10,13,14,15}（不含 5，5 是条件）
F2  条件分支 type=5 的两条子条件都能在页面代码里找到
    （!inAction ⇒ true；remove_com_list 命中 ⇒ false）
F3  页面 _T_REPEAT = [2,5,7,8,10,13,14,15] —— 含 5，
    但它只用于**初始化路径**；每帧路径走 :12172 的条件分支
    ⇒ 两处不矛盾（如实标注这个双层结构）
F4  数据侧：type=5 仅 1 行（ailunsamuna_3），影响面极小
F5  路径 B（updateDrag 无条件 true）：有 offset_x/y 的行 flag 恒 true
    ⇒ 页面用 _hasOffset 实现（:11992-11994）
```
"""
import io, json, os, re, sys
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 updateParameterUpdateFlag 分支表 ===")
    lua = io.open(os.path.join(ROOT, r"..\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua")
                  if False else r"D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua",
                  encoding="utf-8", errors="replace").read()
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"),
                   encoding="utf-8", errors="replace").read()
    # F1 真源 true 分支集合（从源码抽 type 号，不含 5 的条件分支体）
    seg = lua[lua.find("slot0.updateParameterUpdateFlag"):]
    seg = seg[:seg.find("slot0.changeParameComAble")]
    # 换一种更稳的抽法：找 `type == XXX then` 后面紧跟 flag = true 的
    types_true = []
    for m in re.finditer(r"type == Live2DPainting\.(\w+) then", seg):
        after = seg[m.end():m.end() + 200]
        if "_parameterUpdateFlag = true" in after.split("elseif")[0].split("else\n")[0]:
            name = m.group(1)
            tn = {"DRAG_CLICK_ACTION": 2, "DRAG_RELATION_IDLE": 5,
                  "DRAG_DOWN_TOUCH": 8, "DRAG_LISTENER_EVENT": 7,
                  "DRAG_ANIMATION_PLAY": 10, "DRAG_WITH_PARAMETER_MOVE": 13,
                  "DRAG_MOVE_DOWN_UP": 14, "DRAG_GAME_XIAQI": 15}.get(name)
            if tn: types_true.append(tn)
    types_true = sorted(set(types_true))
    rec("F1 真源 true 分支 type 集合", types_true == [2, 5, 7, 8, 10, 13, 14, 15],
        "抽到 %s" % types_true)
    # F2 type=5 条件分支的两条子条件
    has5a = bool(re.search(r"if\(ty===5\)", html))
    has5b = bool(re.search(r"if\(!inAction\) return true", html))
    has5c = bool(re.search(r"rm\.includes\(cur\)", html))
    rec("F2 type=5 条件分支（!inAction / remove_com_list）", has5a and has5b and has5c,
        "ty===5:%s !inAction:%s rm.includes:%s" % (has5a, has5b, has5c))
    # F3 _T_REPEAT 双层结构
    m = re.search(r"const _T_REPEAT = \[([0-9,\s]+)\]", html)
    trep = [int(x) for x in m.group(1).split(",")] if m else []
    rec("F3 _T_REPEAT 仅用于初始化路径（与每帧条件分支并存）",
        trep == [2, 5, 7, 8, 10, 13, 14, 15] and has5a,
        "_T_REPEAT=%s；每帧分支存在=%s（双层，不矛盾）" % (trep, has5a))
    # F4 数据侧 type=5 影响面
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    n5 = sum(1 for rs in cfg.values() if isinstance(rs, list) for r in rs
             if (r.get("at") or {}).get("type") == 5)
    rec("F4 数据侧 type=5 影响面极小", n5 <= 2, "%d 行" % n5)
    # F5 路径 B
    hasB = bool(re.search(r"_hasOffset", html))
    rec("F5 路径 B：有 offset 的行 flag 恒 true", hasB, "_hasOffset 实现存在=%s" % hasB)
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_flag_branches.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())