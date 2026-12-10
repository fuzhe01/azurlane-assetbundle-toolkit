# 批17 关键定性更正：8 个 undefined 出口全是**纯诊断出口**（2026-12-10）

> 复现：`py -3 scripts/diag/diag_batch17_test_exits.py`
> 这一步是**只读引用面统计**，不改产品代码。

## 决定性证据

逐个统计这 8 个出口的外部引用：

```
__l2ClickCdState / __l2ApplyDownTarget / __l2Type3HoldTest / __l2TJBridge /
__l2T3Dbg / __l2ActionListState / __l2XiaqiMoves / __l2ApplyStopDrag
```

| 出口 | 定义点 | 外部引用来源 | 产品代码引用 |
|---|---|---|---|
| `__l2ClickCdState` | L12427 | `bisect_*` / `debug_holdtest` / `diag_*` 探针 | **0** |
| `__l2ApplyDownTarget` | L12502 | 同上 | **0** |
| `__l2Type3HoldTest` | L12696（L12580 是注释）| 同上 | **0** |
| `__l2TJBridge` | L12597 | `probe_*` / `diag_*` 探针 | **0** |
| `__l2T3Dbg` | L12642/12711 | 同上 | **0** |
| `__l2ActionListState` | L14217 | `find_stateful_models` / `probe_*` | **0** |
| `__l2XiaqiMoves` | L13955 | `probe_d20_d26` / `probe_*` | **0** |
| `__l2ApplyStopDrag` | L17902（L7690 是读取）| `backfill_map` / `find_fake_ports` | **0** |

## 结论：我之前的「8 项功能受阻」是**错误定性**

```
❌ 错误：把「诊断出口 undefined」当成「功能没实现」
✅ 正确：这些出口只被 scripts/diag/* 探针读写，产品代码从不读。
         它们只在特定动作/条件下赋值（如 __l2AccumBase 只在 mode===1）
         ⇒ undefined 是正常行为，不是缺陷。
```

## 真正的判据应该是什么

对每个 H1-H15 项，判据必须落在**功能本身**，不是诊断出口的存在性：

| 项 | ❌ 错误判据 | ✅ 正确判据 |
|---|---|---|
| D19 type3 按住 | `__l2Type3HoldTest` 存在 | 真实按住后**动作连播了**（currentGroup 推进） |
| D26 下棋 | `__l2XiaqiMoves` 存在 | 下棋动作**真的走子**（参数/画面变化） |
| D33 stopDrag | `__l2ApplyStopDrag` 存在 | 拖拽中被 stop 后**状态真的迁移** |

这正是 AGENTS.md 反复强调的「判据不许读状态标签，要读载荷」——
我又一次在给批 17 定级时违反了它。

## 下一步

```
① 等 audit-b17-rootcause 独立复核（已开）
② 按「功能判据」而非「出口判据」重列批 17 的 12 项验证清单
   —— 其中 12 项 BATCH17_SURVEY 已标「真页面验证通过」，需逐项确认它们用的是功能判据
```

技能: 无新增（定性更正写入本文件，避免下个会话再把诊断出口 undefined 当缺陷）