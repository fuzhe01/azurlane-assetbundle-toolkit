批 16：golden trace 框架（逐帧采集 + 阴阳对照判据）

## 交付
scripts/diag/golden_trace.py
  · 用法 A 采集：golden_trace.py --model aerbien_3 --frames 8 --out <path>
  · 用法 B 比对：golden_trace.py --model aerbien_3 --frames 8 --compare <基线>
  · 用法 C 阴性：在 B 基础上加 --negative（注入 NaN，判据必须报 FAIL）

## 复现条件 {model, draw, idleGroup, paramState}
```
model      = 命令行 --model（锁死，不等就 INVALID_EVIDENCE）
idleGroup  = 页面 __l2IdleGroupInit（锁死）
paramState = 参数键集合数量（锁死）
draw       = 采样时刻动作组 —— **只记录不判等**
```
⚠️ draw 不判等的理由（实测）：两次运行落在动作的不同阶段是合法的
（base='login' new='idle'，idle 播完自动切组），拿它判等会产生假 INVALID_EVIDENCE。

## 判据设计（三易其稿，逐条记录失败）

### 第 1 稿：逐帧绝对值相等 ⇒ 失败
```
280 项里 8 项差异，全是 #0/#1（ParamAngleX/Y）
⇒ 动画相位导致值波动，两次采样时刻不同必然不同
⇒ 判据设计错误，不是产品回归
```

### 第 2 稿：范围包含 [min,max] ⇒ 失败
```
基线 8 帧采在动作 A 段 #0∈[-22,0]，新样本采在 B 段 #0∈[-17,28]
⇒ 短窗口范围依赖相位，不是稳定不变量
```

### 第 3 稿（采用）：跨运行不变量
```
① 结构：参数键集合一致
② 有限性：所有采样值是有限数（v!=v / ±inf / |v|>1e4 ⇒ 判 FAIL）
③ 几何：mdl.x/y/sx 有限且存在
动作相位导致的值波动 → golden trace **记录但不判**
（要看同相位行为一致，用离线 motion3 比对技能，不是本工具）
```

## 阴阳对照实测（都通过）
```
阳性：同模型复跑 → 比对项=56 差异=0  VERDICT: PASS
阴性：注入 NaN  → 差异=6（out-of-range）  阴性对照: FAIL（判据有区分力）
                                      VERDICT: PASS（阴性用例正确地失败）
```

## 过程踩坑（都写进代码注释）
1. Page 类切 tab 后出口全 undefined（页面 ?ship= 自动切 tab 失败、shipParamFail=aerbien_3）
   ⇒ 弃用 Page，复用已验证的 chrome_tree + websocket 模式
2. 早点击被 tab 重建吃掉 ⇒ 改为重试点击直到 __l2ApplyModel 出现
3. 首帧 group 未就绪 ⇒ 等连续 2 帧 ok+group 非空才开采
4. chrome_tree 清理后偶有残留（1-2 个）⇒ 收尾仍需手工核对（本次已清）

## 新的诊断脚本
scripts/diag/diag_golden_boot.py / diag_tab_state.py

技能: 无新增（判据写入本文件；「动画逐帧数据不能逐帧比绝对值、
      要取跨运行不变量」这条属通用方法，先在 docs 观察）


---

## 2026-12-12 补审（audit-batch16 PASS）+ import 副作用真修

### 审核四项全 PASS
① 三模式实现（`collect()` L88 / `compare()` L253 / `if a.compare:`）；
② **draw 只记录不判等**与实现一致（L307 只锁 `model`/`idleGroup`/`paramStateCount`，
   L311 仅 print 备注；`compare()` 全程无 draw 判等）；
③ 阴阳对照离线复算复现：阳性 `same=True` / 比对项 56 / 差异 0（56 = 32 键 + 8 帧×3）；
   阴性注入 `'NaN'` → 6 项 out-of-range → `same=False`（判据报 FAIL，阴性用例判 PASS）；
④ 判据读载荷（`frames[].params` 有限性、键集合、`mdl.x/y/sx` 几何），非状态标签。

### 观察项 → 真修：import 副作用
原脚本在模块顶层 `a = ap.parse_args()` + 直接跑主逻辑 ⇒ `import golden_trace` 会起浏览器、
写基线（审核核验时误触发过一次）。
⇒ 参数解析与主逻辑都包进 `main()`，末尾 `if __name__ == '__main__': main()`。

中途一次补丁把主逻辑误缩进进 `compare()`（`audit-b16-guard` 判 FAIL），二次修正后
`audit-b16-guard2` PASS：`if a.compare:` 在 L48，与 `a = ap.parse_args()` 同为 4 空格、
在 `def main():` 内；import 基线 3→3 / Edge 21400 进程 0；`compare()` 离线复算 True/0/56 未破坏。

⚠️ 仍存在的观察项（不阻塞）：采集用 `chrome_tree`+CDP，与「验证优先 wincu」偏好不符，
   本轮只核实现真实性，未重构验证方式。
