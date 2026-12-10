# 当前进度快照（2026-12-10 晚）

## 本轮完成

| 批 | 状态 | 证据 |
|---|---|---|
| 批 15 P1 | ✅ | MODULE_OWNERSHIP.md 22/22 |
| 批 15 P2 | ✅ | 分屏线 V2S 修复，sx 852~863 画布内，PASS |
| 批 16 | ✅ | golden_trace.py，阳性 0 差异/阴性注入 NaN 6 差异 |
| 批 1-13 补审 | ✅ | 自检 11/13（2 项已知限制，非缺陷） |
| 批 17 出口根因 | ⚠️ | 定性为诊断出口（产品不读），但 7 个出口为何未赋值仍未查明 |

## 批 17 已作废假设（勿重跑）

```
① _crApi/_tjApi 为 null → 否证（7 个 L2D 模块全 object）
② 执行流在 L12426 截断 → 作废（出口分散 L12427~L17902）
③ 审核 PASS 说「定义域未进入，等 __l2play 即可」→ 被反证：
   切 tab 11 次后 __l2play=function，7 个出口仍 undefined
```

## 批 17 当前定性

```
8 个 undefined 出口全是诊断出口，产品代码引用 = 0
（diag_batch17_test_exits.py 逐个统计）
⇒ 不影响功能，别当"8 个真缺失"

真正未查明：renderLive2D 执行了，为何这 7 个出口仍未赋值
下一步：audit-b17-rebuttal 复核反证；之后下断点看执行流（修改步骤需审核）

D18 判据缺陷：只有 eq(CLICK_RADIUS,30)，缺行为验证
```

## 反复失败模式（动手前自查）

```
1. 定义存在 ≠ 调用可达 → 真调用一次贴返回值
2. 判据读载荷，不读状态标签
3. typeof 对 TDZ const 会抛
4. 测据放宽当修复 → 指标下降要指出具体产物
5. 文件不在磁盘 ≠ 服务器拦截 → 阳性对照
6. 正则把注释当活代码（已栽 4 次）
7. 自检 ok=True 手填 → 必须从 exit code 算
```

## 文档索引

```
BATCH15_module_ownership_split.md  分屏线
BATCH16_golden_trace.md            golden trace
BATCH17_SURVEY.md / EXIT_SURVEY.md / RUNTIME_DIAG.md /
  ROOTCAUSE_CORRECTION.md / DIAGNOSTIC_EXITS.md /
  SIGNOFF.md / AUDIT_REBUTTAL.md / CRITERIA_AUDIT.md   批17 全部调查
FIX_selfcheck_falsegreen.md        自检假绿修正
SURVEY_all_unfixed.md              13/13 未修项盘点
```
