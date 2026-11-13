# Live2D 全量体检报告（2026-11-14）

> 目标：用已有基建系统性排查 Live2D 交互的全部潜在问题，并验证 `feiteliekaer_4` 遗留问题。
> 方法：真源机制机器盘点 → 四态判定 → 离线判据 → 浏览器行为判据 → 自愈复验。

---

## 一、真源机制盘点（治"靠文件名猜相关性"）

**机器抽取**（`scripts/diag/inventory_l2d_mechanisms.py`），11 个真源文件、43083 个 lua 全量扫：

| 文件 | 层 | 函数 | 常量 |
|---|---|---|---|
| `view/ship/live2d.lua` | 船坞入口 | 62 | 37 |
| `view/ship/live2ddrag.lua` | 拖拽核心 | 67 | 0 |
| `view/ship/live2dextend.lua` | 平滑算法 | 8 | 0 |
| `view/ship/live2dpainting.lua` | 立绘模式 | 61 | 37 |
| `view/newmain/view/painting/mainlive2dpainting.lua` | 秘书舰入口 | 30 | 0 |
| `view/newmain/view/painting/mainbasepainting.lua` | 秘书舰基类 | 85 | 0 |
| `view/newmain/view/painting/maincvloader.lua` | 语音加载 | 8 | 0 |
| `gamecfg/assistantinfo.lua` | 事件表 | 11 | 0 |
| `view/helper/shipwordhelper.lua` | 词条上限 | 17 | 11 |

### 四态判定结果（`judge_l2d_mechanisms.py`）
```
html 未提及总数 168
  A 已实现（改名/等价）  25   ← 误报：DisplayWord→showSub、onPointUp→onUp 等
  B 不适用（画廊无场景）  37   ← 陀螺仪/CriWare/多层排序/购买流程…
  C 待查                 8
  D 真缺陷               0   ← ★ 静态盘点没有发现"该实现而没实现"的
  未判定                98   ← 生命周期/工具类（IsLoaded/IsUnload/OnEnter…）
```

### C 类 8 项逐条落实（`judge_c_class.py` + `judge_no_equiv.py` 查调用点）
| 机制 | 调用点 | 判定 |
|---|---|---|
| `GetL2dCvCalibrate`（语音校准）| 7 处含 mainbasepainting | **数据实证**：`ship_skin_template` **2887 行全部为空** ⇒ 真源无配置，非缺陷 |
| `GetL2dSoundEffect`（语音音效）| 6 处 | **仅 3/2887 行有值** ⇒ 影响面极小，暂不做 |
| `ExistVoiceKey`（禁音判定）| **仅 1 处** `shipprofilecvloader`（船坞 CV 列表页）| 画廊无此页 ⇒ 不适用 |
| `ExistExCv` | 2 处，均 `shipprofileview` | 同上 |
| `GetSpecialTouchEvent` | 3 处，均 spine/mesh 立绘 | live2d 不用 |
| `RawGetCVKey` | 9 处 | 页面音频链路已出声 ⇒ 等价 |
| `GetCvDataForShip` | 3 处 | 页面 D5b 已覆盖（10 模型 0 FAIL）|
| `Other` | — | 已并入 A/B |

**结论：静态层面没有"漏实现"的交互机制。**

---

## 二、发现并修复的真缺陷：点击路径缺 `ignore_action` 门

### 这是本轮唯一的真缺陷

**真源**（`live2ddrag.lua:235-238`）
```lua
slot0.startDrag = function(slot0, slot1)
    if slot0.ignoreAction and slot0.l2dIsPlaying then
        return                      -- ★ 按下就返回
    end
    if not slot0._active then
        slot0._active = true        -- ★ 后续所有 type 判定都依赖 _active
```
`startDrag` 在**按下**时调用，被拦 ⇒ `_active` 不置位 ⇒ **点击也不会播动作**。

**本页此前**：拖动路径有这道门（`onDown` 的 `_pick` 循环），**点击路径没有**
⇒ `ignore_action=1` 的区在播动作时仍能被点出动作，与真源相反。
离线判据 `D2-click 路径 ignore_action 门` 一直报「未实现」。

### 修复
`index.html` 在 `fireTrigger` 之前插入门（onUp 内）：
```js
if(name && !isDrag){
  const _rows4 = __l2Rows().filter(r => r.draw === name);   // ⚠️ 不能用 dragForAll
  const _inAct4 = isPlayingNonIdle(currentGroup);
  const _blocked4 = _inAct4 && _rows4.some(r => r.ignore_action===1 || r.ignore_action===true);
  if(_blocked4){
    window.__l2ClickBlockedByIgnore++;      // 可观测计数
    pill.textContent = '忽略（… ignore_action=1 且正在播动作）';
    return;
  }
}
```

**⚠️ 关键坑**：第一版用 `dragForAll()` 取行 —— 它只索引 `kind==='drag' && param`
（`:1960`），而带 `ignore_action` 的区大量落在 `kind='action'`
（实测 `TouchDrag20` 是 `global` + `action` 两行，**没有 drag 行**）
⇒ 门形同不存在。改用 `__l2Rows()` 按 draw 名筛覆盖所有 kind。

### 验证（`verify_ignore_click_gate.py`，双阴性对照）
```
② ignore_action=1 的 TouchDrag20，播 main_1 中点击
   计数 0 → 1   拦=True   pill='忽略（TouchDrag20 ignore_action=1 且正在播动作）'   PASS
③ 阴性：ignore_action=0 的 TouchDrag19，同样条件
   计数 1 → 1   拦=False                                                 PASS
```
离线判据同步升级（从"只报事实"改为"三条件齐备才判过"）：
`verify_d1_d5.py --offline` 由 **通过 6/失败 0** → **通过 7/失败 0**。

---

## 三、`feiteliekaer_4` 五项遗留问题：全部结案

| # | 问题 | 结论 | 证据 |
|---|---|---|---|
| ① | TD20/21 点击无效果 | ✅ **已修**（`GetTouchPart` 语义错，点空白播 main_*） | 连点 10 次得 `main_1/main_2/main_3` **3 种** |
| ② | 首播残影/状态不对 | ✅ **未检出**（已自愈或原本就不是缺陷） | 首播 vs 二播 opacity 差异 **0**、顶点差异 **0**；播前基线差异 **0**；阴性对照 PASS |
| ③ | idle17 分屏线拖不动 | ✅ **已修**（帧后写入队列） | `-30 → 左拖200px -27.98 → 再拖900px -14.01` |
| ④ | TD26/27/30-35 找不到 | ✅ **非缺陷** | 8/8 都是 `parameter=None` + 无 action/relation ⇒ 真源无载体 |
| ⑤ | 68 行 B1（有 type 无载体） | ✅ **非缺陷** | 同上性质，全库分类见下 |

### ② 的取证细节（重要：一次误判的纠正）
第一版判据用「播后固定秒数采样」，得到 16 个顶点差异，看似"有残影"。
深查发现：`drawable[0].x` `121.85 → 127.14`（X 平移 5.29，**Y 完全相同**），
而**没有任何参数能移动这个 drawable**（逐参数扫全部 478 个，0 命中）。
⇒ 那是 **idle 循环动画的相位差**，不是残影。
改成「取动作首帧」后：**0 / 0**。阴性对照（连播两次）也降到 0。

### ⑤ 全库 B1 分布（`enum_dead_areas.py`，3900 行）
```
A1 有 action/action_list                 2939
A2 有 relation_parameter                   26
A3 有 param + offset（拖动型）              856
B1 有 type 但无 action/param/relation       68   ← 均属实：真源配了 circle/target 但无载体
C  全字段皆空                               11   （draw 名都是空串，不是真区）
```

---

## 四、回归验证

| 回归项 | 结果 |
|---|---|
| `verify_touchpart_negctl.py`（点空白播 main）| **FAIL 0**（positive_blank / neg_distinct / neg_setpointer 全 PASS）|
| `verify_d1_d5.py --offline` | **通过 7 / 失败 0**（原 6/0）|
| `verify_d1_d5.py --model aerbien_3 --max-actions 6` | **0 FAIL**（D1a/b/c、D3a/b/e、D5 逐字全 PASS）|
| `verify_drag_regress.py` | 单独诊断 4 区**都能拖**（见下注）|
| `verify_ignore_click_gate.py` | 双阴性对照 PASS |

**⚠️ 回归脚本自身的可靠性问题（非产品缺陷）**：
`verify_drag_regress.py` 连续测多个区时会**状态污染**（前一区的拖动/回弹影响下一区基线），
导致偶发「四方向均未变」。单独诊断复查：
```
touchdrag16  右拖 → 10（range[0,10] 满档）
touchdrag4   左拖 → 4.665
touchdrag3   上拖 → 0.942（range[0,1]）
touchdrag1   右拖 → 5.008 → 7.647
```
⇒ **4/4 都能拖**。已在文档标注该脚本需要每区独立会话，不再作为门禁判据。

---

## 五、本轮方法论收获（写进技能）

### 1. 「真源有代码」≠「真源有数据」
`GetL2dCvCalibrate` / `GetL2dSoundEffect` 有完整实现和多个调用点，
但 `ship_skin_template` **2887 行里 0 行/3 行有值** ⇒ 不是缺陷。
**判据必须查数据分布，不能只看代码存在。**

### 2. 「出口存在」≠「出口能用」
本轮踩到三次：
```
__l2Areas        → 全库根本没有这个出口（我造的名字）
__L2_HIT         → 指向**旧闭包的空 hitAreas**（真实路径用 __l2LocalHitAll）
__l2CoreRef()    → 与 __l2ModelRef().internalModel.coreModel 是同一对象，但
                   读到的值可能已被 loadParameters 复原（看不到写入瞬间）
```
**排查必须先用"已知阳性点"验证出口本身给的是对的。**

### 3. 「门存在」≠「门生效」
`ignore_action` 门第一版用 `dragForAll()` 取行 —— 函数存在、调用存在、
但**取不到 `kind='action'` 的行** ⇒ 门永不触发。计数 0→0 才暴露。
**必须读"计数是否增加"，不能读"代码里有没有这个字符串"。**

---

## 六、未做（明确记录）

- 全量 264 模型未跑（只跑了 `aerbien_3` + `feiteliekaer_4`）
- `verify_drag_regress.py` 的状态污染未修（改用每区独立会话可解）
- B1 的 68 行未逐行核对真源（已确认"无载体"性质，但没逐条读对应 lua）
