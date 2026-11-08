<!-- 2.10.1 change 通道不生效（含 execL 缺陷代码位置） | 原第 135-163 行 | 2026-11-08 外迁 -->

#### 2.10.1 🔴 当前**不生效**的功能：`listener_data.change` 通道（必须在任何"通过率"之前读）

```
真源 `live2ddrag.lua:137-171` 的 `onListenerEvent` → `listener_data.change`
由产品 `_listenerApplyFor`（L2889）承载。
但它内部 `execL(tgt, v, prio)` 把 `paramExec` **对象**当函数调用：
    L2894  execL = (window.__l2ParamExecRef && window.__l2ParamExecRef()) || null
    L8627  window.__l2ParamExecRef = () => paramExec        ← 返回**对象**
    L2957  execL(tgt, v, prio)                              ← 当**函数**调用
⇒ 每次都抛 `TypeError: execL is not a function`
⇒ 被 `catch(e){}` **静默吞掉** ⇒ 计数 `n` 恒 0 ⇒ **该通道从未写入过任何参数**

影响面（全库）：
  listener_data.type=1（ON_ACTION_PLAY）  42 行
  listener_data.type=2（ON_ACTION_DRAG_CLICK）11 行
  listener_data.type=3（ON_ACTION_CHANGE_IDLE）7 行
⇒ 60 行全部**不生效**
```

**⇒ 因此下面这些"通过"必须理解为「表观绿」，不是功能正确：**

| 判据 | 表观结果 | 真实原因 |
|---|---|---|
| `state_set` 跨模型抽样 | 81.0%（17/21） | 靠 `captureActionState` 跨动作保留 + 曲线自己产出，**不是靠 change** |
| WF-16 第 9 步（像素级·监听事件链） | 曾绿 | `ButtHeart1` 由**曲线**推动，与 change 无关 |
| WF-16 第 15 步（心形不被固定） | 曾绿 | 同上 |

**⇒ 规格侧处置（TODO，尚未做）：把 80 条 `state_set` 标为 `KNOWN_UNIMPLEMENTED`，不计入通过率。**

