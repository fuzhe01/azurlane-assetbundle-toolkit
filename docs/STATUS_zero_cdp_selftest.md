# 零 CDP 自检方案（已跑通）+ view.set 未接线（已确认）

> 2026-12-10 16:00
> 用户指出：反复连 CDP 把 CPU 压满了。改用页面内自检 + 单次 HTTP 读取。

## 一、问题确认：CPU 被压满确实是 CDP 造成的

```
我本轮起的 headless Edge 实例（按 profile 名数）：
  9810 9820 9830 9840 9850 9860 9861 9870 9880 9891
  9900 9910 9920 9930-9935(5个) 9940 9950 9960 9970 9980 9990 ...
  ⇒ 21 个 profile 目录，3.5 GB

每个 headless Edge = 15~25 个进程（含 GPU/SwiftShader 子进程）
⇒ 累计创建过约 400 个进程
⇒ 且每个都跑 Live2D（WebGL 软渲染 = CPU 密集）

已清理：
  · .diag 下 21 个 edge profile：释放 3538 MB
  · %TEMP% 下 5 个：释放 593 MB
  · 合计 4.1 GB
```

**但注意**：当前进程表里没有我留下的 headless Edge（11 个 msedge 全是用户自己的，10 个无 profile 参数 + 1 个 User Data），也没有卡死的 python。所以 CPU 卡顿主要是**历史累积 + 系统进程**（System/MsMpEng/svchost 累计时间最高，这是历史值不是瞬时值）。

## 二、零 CDP 方案：已跑通

### 架构

```
gallery_src/l2d_selftest.js          页面内自检（约 200 行）
  · 由 URL 参数 ?selftest=1 触发
  · 自己切 live2d tab（WF-229 的教训）
  · 自己等模型就绪（最长 240s）
  · 自己跑完全部断言
  · 结果写进 <pre id="__selftest_out"> + document.title

scripts/diag/run_selftest_zero_cdp.py   外部运行器
  · 只起 1 个 headless Edge
  · 只用 /json/list 确认 target（不连 websocket）
  · 轮询读 <pre> 内容（每次新建短连接、读完即关）
  · 拿到结果后 taskkill /F /T + 删 profile（一次）
```

### 实测（aerbien_3，端口 9640）

```
target 就绪 @1s
轮询... 40s 后拿到结果
info: {"cutTab": true, "waitSec": 28, "skinKey": "aerbien_3",
       "mountedFor": "aerbien_3", "before": {"sx":1,"x":0,"y":0}, "axes": 4}
耗时: 40s
SUMMARY pass=7 fail=3
```

**关键改进**：
```
· 一条命令、一个浏览器、一次结果（之前要重试 20+ 次）
· 页面自己切 tab（之前外部切，容易撞执行上下文销毁）
· 页面自己等模型（之前外部轮询，每次轮询都可能断连）
· 耗时从「几分钟 + 20 个实例」降到 40s + 1 个实例
```

## 三、结论：view.set 确实没接到渲染侧

```
FAIL view② 渲染侧 scale.x 真的变了      1 → 1
FAIL view③ 渲染侧 x 真的变了（offX）     0 → 0
FAIL view④ 渲染侧 y 真的变了（offY）     0 → 0
```

**审核员 audit-b14-final 的指控完全成立**：
```
view.set 只写 window.__l2UserView，渲染侧从不读它
⇒ 我的判据读 HUD（同一个对象）⇒ 状态标签自证 = 假绿
```

### 我的三次修复尝试都失败了

```
第 1 版：refit() 里 z = z * _uv.zoom
  ⇒ 污染持久变量 z ⇒ 累乘 1.5 → 2.25 → 3.375
  ⇒ 自检 ⑦ 还原失败

第 2 版：_uvX/_uvY 定义在 try{} 内、mdl.x 在 try 外
  ⇒ 块级作用域不可见 ⇒ ReferenceError
  ⇒ 我的插入脚本还把 L4640 截断（缺 ": 1;" 结尾）
  ⇒ 模型永不出现

第 3 版（当前 HEAD）：三轴在 try 之前算、只读不写回
  ⇒ 语法 PASS，但自检显示 scale.x 仍是 1、x/y 仍是 0
  ⇒ 说明 **apply() 里我插入的那段没执行，或者 apply 不是我改的那个函数**
```

### 还没查清的两个问题

```
① index.html 里有 **3 个同名 apply**：
   L789  主题切换用的
   L1144 列表过滤用的
   L4623 渲染用的（有 mdl.scale.set）
   我改的是 L4623 附近，但没能确认它属于哪个函数、是否被调用

② __l2ApplyModel 导出后读到 undefined
   ⇒ 我插入的 `try{ window.__l2ApplyModel=mdl; }catch(e){}` 没执行
   ⇒ 说明它所在的代码块没被走到
```

## 四、当前工作树状态

```
已提交并部署（已验证有效）：
  · __l2PaletteReset 落笔 core（SIREN palette.js 口径）
  · __l2PaletteMountedFor 按返回值置
  · 分片取不到时回退整文件（跳向静默丢数据的新变体）
  · 404 不写永久负缓存
  · meta 缺失注释说明

未完成：
  · view.set → 渲染侧（3 次尝试都失败，原因未定位）

新增且有效的方法论资产：
  · gallery_src/l2d_selftest.js + scripts/diag/run_selftest_zero_cdp.py
    零 CDP 自检，40s 出结果，1 个浏览器实例
    ⇒ 应推广到所有需要验证页面的场景
```

## 五、下轮的正确做法（不要再盲改）

```
① 先**定位渲染那个 apply**：
   grep -n 'function apply' gallery_src/index.html
   逐个看它的函数体，确认哪个含 mdl.scale.set(k)
   记下它的起止行与所在的闭包

② 确认它**真的被调用**：
   在函数入口插 window.__applyCalls = (window.__applyCalls||0)+1
   跑一次零 CDP 自检，看 __applyCalls 是否增长

③ 确认 mdl 到底是哪个对象：
   在函数内插 window.__applyDbg = {sx:mdl.scale.x, x:mdl.x, y:mdl.y}
   与 __l2ModelRef() 的返回值对比

④ 三件事都确认后，再接三轴（用最小改动 + 零 CDP 自检验证）
```

## 六、给用户的话

```
CPU 卡顿的主因是 CDP 重试导致的 20+ 个 headless Edge 实例（每个 15~25 进程）。
已清理 4.1 GB profile 残留，且确认当前无残留 headless 进程。

零 CDP 自检方案已跑通（40s / 1 个实例 / 一条命令），以后验证页面都用它，
不再反复连 CDP。

但 view.set 这个缺陷**没修好**，我三次尝试都失败，原因还没定位到。
下轮按上面 5 节的四步先诊断，不再盲改。
```