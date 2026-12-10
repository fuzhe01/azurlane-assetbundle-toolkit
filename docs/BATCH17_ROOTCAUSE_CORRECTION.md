批17 根因调查：ApiMissing 假设被否证，断点结论被修正（2026-12-10）

## 一、ApiMissing 假设 —— 否证

原假设：`_crApi`/`_tjApi` 为 null ⇒ TypeError 被 catch 吞 ⇒ 后续出口全 undefined

实测（probe_batch17_api_missing.py，aerbien_3）：
```
L2DClickResp / L2DTypeJudge / L2DAmbient / L2DSplit /
L2DHud / L2DUtil / L2DMotion  全部 typeof=object  ✅ 模块都加载成功
__l2ClickRespApiMissing / __l2TypeJudgeApiMissing /
__l2AmbientApiMissing / __l2SplitApiMissing  全部 undefined  ✅ 没有缺失标记
⇒ 假设不成立
```

## 二、"断点在 L12426" —— 结论被修正（我上一份文档错了）

BATCH17_RUNTIME_DIAG.md 说：
```
L12426 之前的出口 function，之后的全 undefined
⇒ 执行流在 L12378~L12426 被静默截断
```

**这个推论是错的**，因为新发现：

```
__l2ApplyStopDrag 定义在 **L17902**（不是 L12426 附近），探测也是 undefined
__l2ActionListState 定义在 **L14217**，也是 undefined
__l2XiaqiMoves     定义在 **L13955**，也是 undefined
__l2Type3HoldTest  定义在 **L12696**（不是文档记的 L12532）

⇒ 这些出口分散在 L12400~L18000 的广大区域，不是集中在 L12426
⇒ "执行流在某一点被截断"无法解释
⇒ 更可能：这些出口各自在**条件块/另一个函数**里，默认不执行
```

## 三、条件性定义的证据（diag_batch17_conditional.py）

```
__l2ApplyDownTarget  L12502  try{ window.__l2ApplyDownTarget=... }catch
                     前 L12488 `if(ix<0) return false` —— 条件性
__l2Type3HoldTest    L12696  try{ window.__l2Type3HoldTest=... }
                     （旧文档 L12532 是**注释文字**，不是定义 —— 我的探测把注释当定义了）
__l2T3Dbg            L12642  try{ window.__l2T3Dbg=_dbg } —— 只在 tick 里赋值
__l2ApplyStopDrag    L7690   `if(typeof __l2ApplyStopDrag==='function')` —— 这是**读取**
                     L17902  真正定义在更后面
```

⚠️ 又一个「注释文字被当成代码」的实例：
```
__l2Type3HoldTest 在 L12580 的命中是注释
  「而 window.__l2Type3HoldTest=... 在本 try 块**之外**」
真正的定义在 L12696
⇒ 与 SURVEY_all_unfixed.md 记录的「正则把注释当活代码」完全同类
```

## 四、当前状态（诚实）

```
❌ 批17 的 8 个出口 undefined 的**确切根因仍未查明**
❌ 我上一份文档的「L12378~L12426 截断」结论已作废
✅ ApiMissing 假设已否证
✅ 确认这些出口分散在多处，且部分是条件性/另一函数内
```

## 五、正确的下一步（不靠猜）

```
按 BATCH17_EXIT_SURVEY.md 的建议：
用 CDP Debugger.setBreakpoint 在真正的定义行（L12427/L12502/L12597/L12696/L17902）
下断点，看优化后的页面执行时到底命不命中哪个。

⚠️ 这是修改步骤（下断点/插标记）⇒ 按用户硬要求先开审核子代理批准
```

技能: 无新增（否证结论写入本文件，避免下个会话重跑 ApiMissing 假设）