修剩余 3 项：.bak 暴露 / paletteState 双份定义 / 孤儿生成器

## 一、`.bak*` 可 HTTP 下载（审核员 audit-carry-split 的 D 项）

### 实测
```
GET /gallery_v2/motion_chain.json.bak-before-carry → 200, 4,652,448 B
同类 .bak* 共 16 个，全部可下载
```

### 修法（双保险）
```
① _gallery_server.py 的 do_GET 加拦截：
   if '.bak' in path or path.endswith(('.orig','.old','.swp')): send_error(404)
② 16 个 .bak 全部移出 web 根 → .diag/bak_out_of_webroot/
```

### 实测
```
修复后 GET → 404（文件已不在 web 根）
web 根剩余 .bak: 0
```

## 二、`__l2PaletteState` 双份定义（本项目反复出事的老模式）

### 现状
```
L8404   window.__l2PaletteState = function(){...}  完整版
L15305  window.__l2PaletteState = function(){...}  完整版（我上轮改的）
⇒ 两处都在 renderLive2D 内，后者覆盖前者
⇒ 内容虽同，但「同一出口多处定义、后写者静默覆盖」正是本项目的老失效模式
```

### 修法
```
删除 L15305 的函数体，改为「前一处因异常未定义时」的兜底 + 说明注释
保留 L8404（与 __l2PaletteCycle/Reset 同组，放一起）
```

### 实测
```
__l2PaletteState 定义处数: 1（应为 1）
3 模型自检 12/12 全过（功能未破）
```

## 三、孤儿生成器 28 → 24

### 分类（先分类再接入，不盲目全塞进管线）
```
A. 真需要入管线 4 个 → **已接入**
   build_state_set_from_interaction.py → motion_chain.json
   build_talisman_state.py             → motion_chain.json
   build_map_state_sets.py             → ship_l2d_map.json
   build_cg_slots.py                   → cg_slots.json
B. 一次性诊断 1 个（verify_pipeline_e2e.py）→ 不进
C. 手工工具 4 个（backfill_* / merge / patch）→ 不进（人工介入用）
D. 待查 5 个（export_costume_params / filter_hx_gallery / infer_state_params /
        l2d_costume_export / l2d_costume_params_scan）
```

### 插入位置（关键，有顺序依赖）
```
build_motion_chain_map.py（重写整个文件）
  ↓
build_clip_state_carry.py（追加 clip_state_carry + gated_params）
  ↓
build_state_set_from_interaction.py  ← 新增
build_talisman_state.py              ← 新增
build_map_state_sets.py              ← 新增
build_cg_slots.py                    ← 新增
  ↓
build_l2d_behavior.py
  ↓
split_big_configs.py（分片）
```
理由：三个写 motion_chain.json 的步骤必须排在重写者之后、分片之前，否则被覆盖或分片拿到旧数据。

### ⚠️ 过程中发现的第二个错：`--write` 应为 `--apply`

```
我第一版接入写的是 ['--write']，但逐个读源码：
  build_state_set_from_interaction.py:36  apply = '--apply' in args
  build_talisman_state.py:124             apply = '--apply' in args
  build_map_state_sets.py:43              apply = '--apply' in args
  build_cg_slots.py:176                   if '--apply' in sys.argv and res:

⇒ --write 被**静默忽略** ⇒ 每次管线跑都是预览模式、什么都不写
⇒ 这正是 AGENTS.md 点名的「rc=0 但一个字节都不写」同类缺陷
⇒ 已全部改为 --apply
```

### ⚠️ 第三个错：产物路径 `None` 导致管线不校验
```
('build_state_set_from_interaction.py', None, 0, ['--apply']),
                                         ↑ prod=None ⇒ 不校验产物
⇒ 即使脚本 rc=0 但没写盘也判绿
⇒ 已改为 'motion_chain.json' / 10_000
```

### 过程中一次事故（已止损）
```
我跑 `--help` 检查参数支持，但这 4 个脚本**没有 argparse**
⇒ --help 被忽略，脚本直接开始干活
⇒ build_cg_slots 跑到 100/220 才发现
⇒ 已 job_kill + 杀 py 进程
⇒ 检查数据文件：motion_chain.json 仍是 13:31 版本、cg_slots.json 不存在
⇒ **数据未被改写**（它们默认预览模式）
```

### 实测
```
孤儿生成器: 28 → 24
调用点: 55 → 59
4 个新步骤全部 DETECTED
```

## 四、仍未处理（如实记录）

```
D 类 5 个待查脚本（export_costume_params / filter_hx_gallery / infer_state_params /
                  l2d_costume_export / l2d_costume_params_scan）
B/C 类 5 个（不该进管线，但 verify_pipeline_sync 仍会把它们算进孤儿数）
⇒ 需要给 verify_pipeline_sync 加「白名单」机制，把诊断/手工工具排除
⇒ 这是下一个该做的
```

技能: 无新增（三类修复的判据写入本文件）