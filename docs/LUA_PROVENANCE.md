# 真源 lua 台账（LUA_PROVENANCE）

> 由 `scripts/check_lua_drift.py --update` 生成。
> 用途：游戏更新后检测 lua 漂移 ⇒ 规格书（LIVE2D_MECHANISM_SPEC.md）的行号引用可能失效。

## 已跟踪文件

| 文件 | md5 | 行数 | 字节 | 说明 |
|---|---|---|---|---|
| view/ship/live2ddrag.lua | 3d39d3b9da0a9aad9973f06061a9c641 | 1547 | 45848 | 交互核心（拖拽机本体，67 函数/1547 行） |
| view/ship/live2d.lua | cc636caeee833a1bb95deefe94b85982 | 1525 | 39179 | L2D 主控（含遮罩） |
| view/ship/live2dpainting.lua | 6da000683feb910c831baca50813e0f1 | 1595 | 40174 | scale/mask/live2d_offset 关键段 |
| view/ship/live2dconst.lua | 84698a8718d261d68d2d5ced325e28a8 | 205 | 5692 | SaveDragData / 常量枚举 |
| view/ship/live2dextend.lua | ff6be895af5fd11943cc4bea6d766fb4 | 167 | 2674 | CustomSmoothValue 等扩展 |
| mgr/live2dmgr.lua | 9e4a7461fbd06a3e79d850224e45587b | 36 | 861 | L2D 管理器 |
| sharecfg/ship_l2d.lua | 9ccf58ec1999dcc560bd115207285229 | 223246 | 4085824 | 行为配置（ship_l2d.json 的源头） |
| sharecfg/ship_skin_newmainui_shift.lua | e8c6e77503c85cc3a1a846a632850940 | 11516 | 118697 | 构图位移表 |
| sharecfgdata/ship_skin_template.lua | 44334783f80a8afaa7328b772f4659de | 380236 | 5373022 | 皮肤表 |

## 漂移处置流程

```
1. 检测到漂移（md5 变化）
2. 跑 py -3 scripts/verify_spec_refs.py 看哪些行号引用失效
3. 重新核对受影响函数 → 更新 LIVE2D_MECHANISM_SPEC.md 的行号
4. py -3 scripts/check_lua_drift.py --update 记录新台账
5. git commit（message 写明"lua 漂移 + 规格书同步"）
```

## 历史

| 日期 | 事件 |
|---|---|
| 2026-12-09 | 建立台账（首次 `--update`） |
