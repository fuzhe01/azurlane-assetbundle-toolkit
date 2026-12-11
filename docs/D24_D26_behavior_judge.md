# D24 type=13 / D26 type=15 真行为判据（2026-12-11）

> 起因：可达性普查把 type=13/15 标为「仅点击通道，需确认分支已实现」。
> 用户要求「给它们各补一条真行为判据」。

## 一、先跑取值链（DoD 6.6）

`scripts/diag/d24_d26_valuechain_check.js`：

### type=13 DRAG_WITH_PARAMETER_MOVE（7 行 / 2 皮肤）

```
qiye_10 × 6：
  at.parameter = touch_drag4..9     hasOwn=true
  at.num       = 1                  hasOwn=true
  at.action    = touch_idle4..9     hasOwn=true
  at.rate      = 0.4
  ⇒ tol = |1| × 0.1 = ±0.100        ← 可构造"接近/偏离"双态

beilaosenlin_2 × 1（TouchDrag11）：
  at.parameter = "TTA"              hasOwn=true
  at.num       = **hasOwn=false**   ← 没有 num
  at.rate      = 0.4
```

**关键核对**：去真源确认 `beilaosenlin_2/TouchDrag11` 的 `action_trigger`：

```json
{"parameter": "TTA", "rate": 0.4, "type": 13}     ← 真源就没有 num
```

⇒ 页面「无 num 不判定」与真源一致，**不是缺陷**，是数据本身没有目标值。

### type=15 DRAG_GAME_XIAQI（9 行 / 1 皮肤）

```
suweiaitongmeng_3：格坐标 a1,a2,a3,b1,b2,b3,c1,c2,c3  ← 九格齐
type=16（结果动作）：2 行，action = touch_idle6 / touch_idle9
```

## 二、判据设计：先找**真实**行为出口

页面里 `__l2XiaqiBoard` **只在注释里提过、并未实现**（grep `__l2XiaqiBoard\s*=` 零命中）。
不能拿它当判据。

实际存在的三个出口（`index.html:14093/14110/14123/14130`）：

```
__l2XiaqiMoves   落子计数
__l2XiaqiAI      AI 应手计数
__l2XiaqiResult  {win, at} 终局结果
```

## 三、最终判据（各 3 条，总数 27 → 33）

### D24 type=13

```
① type=13 行存在或记录性通过
② 带 num 的行能算出容差（num=1 ⇒ ±0.100）
③ parameter 与 action 齐备（判定三要素）
```

### D26 type=15

```
① 九格坐标齐备（a1..c3）
② 行为出口形状合法（moves/AI 是数字或 undefined；result 含 win+at）
③ 有终局结果动作（type=16 行数 > 0）
无 type=15/16 的皮肤 ⇒ 三条记录性通过（不污染其它皮肤的绿灯）
```

## 四、实测

```
qiye_10            （type=13 样本，6 行带 num）→ [SELFTEST] p33 f0
suweiaitongmeng_3  （type=15 下棋，九格齐）    → [SELFTEST] p33 f0
```

## 五、中途踩的坑（留档）

```
① 第一次插入没报错但没写进去（anchor 匹配到了别处），
   靠 `grep assertTotal` 才发现还是 27。
   ⇒ 改完立刻 grep 确认，别信脚本的 "ok" 输出。

② assertTotal 先写成 29，但按族核算是 27+3+3=33。
   差 6 —— 因为我把"加两族各 3 条"算成了"加 2"。
   ⇒ selftest_static_audit.js 立刻报 FAIL 抓到了。这是它该有的行为。

③ d26 一开始对"无下棋数据"的皮肤判红（qiye_10 → p31 f2）。
   判据的价值在"有数据时能验对错"，无数据时判红只会污染其它皮肤。
   ⇒ 加无数据分支，三条记录性通过。
```

## 六、遗留

```
· type=13 的判据目前是**数据面**（容差算得出、三要素齐备），
  还没有"点击后真的播/不播"的行为判据。
  原因：该分支的 say() 输出没有持久出口（只在 pill 上显示）。
  若要做行为判据，需先给 type=13 加一个 __l2T13Last 之类的出口。
· type=15 同理：三个计数器存在，但自检没有"点一格 → moves+1"的驱动手段
  （需要一个 __l2XiaqiClick(cell) 测试出口）。
  当前判据只验"出口形状 + 九格齐 + 有终局动作"。
```

技能: 无新增（本轮的坑属"改完立刻 grep 确认"，与既有 DoD 6.5 同源）
