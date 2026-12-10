修 3 项待修 + 挖出 2 个真 bug（getParameterIndex 语义 / getModelRef 缺括号）

## 一、盘点出的未完成项（全部处理）

| # | 项 | 状态 |
|---|---|---|
| ① | palette①②③ 重言式 | ✅ 已换成载荷判据 |
| ② | fail-open | ✅ 已堵 |
| ③ | 断言数不固定 | ✅ 固定 12 条 |
| ④d | `.bak*` 可 HTTP 下载 | ⏳ 未修（下轮） |
| ④e | `__l2PaletteState` 双份定义 | ⏳ 未收敛（下轮） |
| ④f | 28 个孤儿生成器 | ⏳ 既有问题（下轮） |

## 二、挖出的两个真 bug（审核员 audit-b14-sign 决定性发现）

### bug 1：`getParameterIndex` 对不存在的名字返回**越界索引**，不是 -1

```
实测三个模型：
  wuzang_3        count=417  BANZI→5     REAL   touch_drag11→11   REAL
  aerbien_3       count=759  BANZI→759   OOB    touch_drag11→15   REAL
  feiteliekaer_4  count=478  BANZI→479   OOB    touch_drag11→480  OOB
  touch_drag99 → count+n，__NOPE__ → count+n+1（单调递增）

越界读返回 0、越界写 no-throw 且能读回 ⇒ **静默无效、假成功**
```

**后果（功能代码受损）**：
```
l2d_ambient.js:140  if (!axes.length || panelIdx < 0) return false;
  panelIdx 是 OOB（>= 0）⇒ 旁路失效
  ⇒ 无调色板的模型被"成功挂载"，axes 存越界 idx
  ⇒ 后续 setParameterValueByIndex(越界) 静默无效
```

**修法**：
```js
// l2d_ambient.js 新增 helper
function _paramIdx(core, name) {
  var i = core.getParameterIndex(String(name));
  var n = core.getParameterCount();
  return (i >= 0 && i < n) ? i : -1;    // ← 关键：加上界
}
// l2RingTick / l2PaletteMount 的三处全部改用 _paramIdx
```

**实测修复效果**：
```
修复前：feiteliekaer_4 axisN=4（假，实际 0）
修复后：feiteliekaer_4 axisN=0  ✅
        aerbien_3      axisN=4（真，有色轴无 BANZI）
```

### bug 2：`getModelRef` 注入少了一对括号

```js
index.html:15223
  getModelRef: ()=>window.__l2ModelRef,        ← 返回**函数对象**
→ getModelRef: ()=> (window.__l2ModelRef ? window.__l2ModelRef() : null),

l2d_ambient.js:41
  getModelRef = D.getModelRef || (() => null);

l2PaletteCycle:
  const core = (getModelRef() || {}).internalModel.coreModel;
                ↑ 拿到函数 ⇒ .internalModel undefined ⇒ core undefined ⇒ **从不写 core**
```

**实测（wuzang_3，修复前）**：
```
cycle 返回 1 / -1        （HUD 的 P.values 变了）
core 里该参数 0 → 0       （**core 侧没变**）
__l2PaletteCycleErr = {"why":"no-core","mrType":"function","mrIsFn":true}
```

**修复后**：
```
cycle 返回 = 1   v1 = 1    ← core 真写了
cycle2 返回 = -1 v2 = -1   ← 0→1→-1 完整循环
__l2PaletteCycleOk = {"idx":11,"before":0,"after":1,"changed":true}
```

**这个 bug 也影响 `l2RingTick`（誓约戒指写 Paramring）**——它从来没真正生效过。

## 三、palette 判据重写（从重言式 → 载荷级）

```
旧（重言式）：
  palette① axes === axisIds.length        同一数组两个投影
  palette② count === values 键数          sCount 在断言前被改写成 _valsN
  palette③ form === 'full'                无条件返回三键 ⇒ 恒真

新（载荷级）：
  palette⓪ core 可读（前置，堵 fail-open）
  palette① cycle(axis) 后 core 里该参数**真的变了**
  palette② reset 后 core 里该参数**真的回到 0**
  palette③ values 键数 === axisIds 长度（HUD 侧一致性，辅助）
  palette④ mountedFor === skinKey
  palette⑤ null 归因（core 可读 + 无 BANZI/无轴）
```

**固定 12 条**：palette 为 null 时记 3 条 skip（仍计入总数），不再随模型变化。

## 四、实测（3 模型 12/12）

```
wuzang_3        pass=12 fail=0  paletteSkip=None   ← 走载荷路径
  cycleProbe: {"axis":"touch_drag11","idx":11,"v0":0,"v1":1,"ret":1}
  resetProbe: {"ret":true,"after":0}

aerbien_3       pass=12 fail=0  paletteSkip=True   ← 有色轴无 BANZI，诚实 skip
feiteliekaer_4  pass=12 fail=0  paletteSkip=True   ← 两者都无，诚实 skip
```

**区分度验证**：只有 `wuzang_3` 有真实调色板，它走载荷路径；另外两个走 skip。判据不再是恒绿。

技能: 无新增（两个 bug 的判据写入本文件）