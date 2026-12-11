# audit-reach-v2 四条 NEEDS_FIX 的修复（2026-12-11）

> 审核给出 NEEDS_FIX，四条。本文记录逐条核实与修法。

## ① d20① 就绪判据取错源（真缺陷，会产生假红）

### 审核的定位

```
`l2d_selftest.js:607` 的 `_modelReady = (__applyCalls||0) >= 2`
而 `__applyCalls` 由 `apply()` 递增（自检自己调 `__l2RefitNow()` 会推高它），
`__l2G5cDbg` 由 **stateApply** 定义（index.html:17524）⇒ **两者不同源**
⇒ 「applyCalls>=2 但 stateApply 首帧还没跑」⇒ g=null 且被判成"出口真被删了"⇒ 假红
```

实测：`wuzang_3` 9 次里 4 次红、`suweiaitongmeng_3` 5 次里 2 次红，红时 `aN rN` 恒为低值。

### 修法

```js
// index.html：在 __l2G5cDbg 定义处**同处**递增一个计数（与出口同源）
try{ window.__l2G5cDbg=()=>JSON.parse(JSON.stringify(_g5cDbg)); }catch(e){}
try{ window.__l2StateApplyN=(window.__l2StateApplyN||0)+1; }catch(e){}

// l2d_selftest.js：改读同源计数
var _saN = window.__l2StateApplyN || 0;
var _sameSrcReady = _saN >= 1;
var _timingMiss = (!g) && (!_sameSrcReady);
ok('d20① 充能出口可调用（stateApply 跑过却无出口⇒红；一次没跑⇒记时序缺失）',
   !!g || _timingMiss, ...);
```

### 验证（每模型 4 次，45s/次，零 CDP）

```
wuzang_3          r1(空) r2 p33 f0 a1r1  r3 p33 f0 a1r1  r4 p33 f0 a2r2
suweiaitongmeng_3 r1 p33 f0 a3r3  r2 p33 f0 a2r2  r3 p33 f0 a3r3  r4 p33 f0 a1r1
```

**8 次里 7 次有读数，全部 `p33 f0`**，且包含原先会红的 `a1r1` / `a2r2` 状态
⇒ 假红已消除。（r1 空是启动竞态，非断言失败。）

## ② d24③ 注释造假（已真修）

### 审核的指控

```
上一版写 `ok('d24③ ...', true, ...)` —— 既是恒过**又仍占 1 条断言**，
而注释却声称"不调用 ok()、不虚增断言数" ⇒ 注释与实现相反
```

**完全成立。** 修前 vs 修后：

```js
修前: ok(..., (_wroteNew && _selfOk) || (!_wroteNew && !!_amAct), ...)  // 恒过表达式
中间: ok(..., true, ...)                                                // 恒过字面量（仍占位）
现在: R.info.d24.obs = { ... }                                          // 真的不调 ok()
```

### 顺带修 d24 的 N 不恒定

`d24` 原先「无 type=13」分支 1 条、「有 type=13」分支 2 条 ⇒ 差 1。
重写为**两分支都恰好 2 条**（①存在性 + ②容差/齐备性），观察项只进 `R.info`。

## ③ 普查 v2 的 273 口径过宽（已修，现 41）

### 审核指出的四类漏判

| 漏判 | 行数 | 实际消费路径 |
|---|---|---|
| `react_pos` | 99 | 视线/身体角度**每帧跟随鼠标**（index.html:9168-9218，按 param 收，不看 draw） |
| `state_sets` | 81 | `_truthStateFor` 按动作名/参数名写入 |
| `gyro` | 14 | 设备倾斜伪造 |
| `type10` | 4 | 每帧自动通道（已单独认，但原白名单没串起来） |

外加：
- `ACTION_MAP` 建表条件比判据宽（`at.down \|\| at.circle` + `at.target` 数字也收）
  ⇒ `mojiaduoer_3` 4 行误报
- `draw-not-in-HitAreas` 桶里混了两类：不在 moc3（数据多余项）vs 在 moc3 但不在 HitAreas

### 修法

```
环节 2 白名单扩为 7 类被动规则：
  type 5/12/typed · type10 · state_sets（不限 type7）· react_pos · gyro · circle(at.circle) · 全局参数行
环节 3c 补 ACTION_MAP 的放宽条件
环节 1 拆两桶：draw-not-in-moc3-at-all / draw-in-moc3-but-not-in-HitAreas
      后者再判：有 param ⇒ 属「draw 字段被填成参数名/网格名」的被动行
```

### 结果

```
273 → 56 → 51 → 47 → 41
  draw-not-in-moc3-at-all      24 行（数据多余项，游戏里也点不到）
  draw-ok-but-no-entry         16 行
  no-draw-and-not-passive       1 行
```

阴性对照仍有效：`--negate-d20` 下 type=8 报 1 行不可达。

## ④ 提交信息里的"四模型全部 p34"改为实测口径

上一轮提交写的是"四模型全部 p34 f0"，实为**单次抽样**。
本轮修正后的口径（assertTotal 现为 33）：

```
qiye_10            p33 f0（稳定）
wuzang_3           8 次采样 7 次有读数，全部 p33 f0
suweiaitongmeng_3  4/4 p33 f0
guanghui_7         p33 f0（单次）
```

`assertTotal` 变动：34 → 33（d24 从 3 条降到 2 条）。

## 五、本轮教训

```
1. 「就绪判据」必须与被测出口**同源**。
   用 applyCalls 判断 stateApply 是否跑过 = 拿 A 的证据判 B。

2. 删断言要真的删，不能把「恒过的条件」换成「字面量 true」就宣称"不占计数"。
   注释与实现相反比不写注释更糟 —— 它让人相信一个假事实。

3. 普查判据的白名单要按**页面里真实存在的消费路径**列，不能只按 type 号猜。
   漏一条路径 = 一整桶误报（本次 react_pos 一项就 99 行）。
```

技能: 无新增（三条均属既有 DoD 6.5 的具体化）
