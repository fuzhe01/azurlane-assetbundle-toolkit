# 教训：验证网页不该反复启动 headless 浏览器

> 2026-12-10
> 用户两次纠正后才真正理解。

## 一、我犯的错

### 错 1：反复连 CDP，起了 21 个 headless Edge

```
本轮我起过的实例（按 profile 名）：
  9810 9820 9830 9840 9850 9860 9861 9870 9880 9891
  9900 9910 9920 9930-9935(5个) 9940 9950 9960 9970 9980 9990
  ⇒ 21 个 profile 目录，3.5 GB

每个 headless Edge = 15~25 进程（含 GPU/SwiftShader 软渲染子进程）
⇒ 累计约 400 个进程
⇒ 每个都在跑 Live2D WebGL 软渲染 = CPU 密集型
⇒ 用户电脑被压到卡顿
```

### 错 2：用户第一次提醒后，我只做了"减到连一次"

```
用户说：「改用页面内的自检脚本，而不是从外面一遍遍连 CDP」
我做的是：把断言写进页面（l2d_selftest.js），但**仍然要外部连一次 CDP 去触发**
⇒ 治标不治本
```

### 错 3：用户第二次提醒才想到 —— **有 wincu 电脑操控插件**

```
用户说：「我们不是有可以让你控制外界浏览器的电脑操控插件了吗？」

⇒ wincu（windows_computer_use_*）可以直接控制真实浏览器窗口
⇒ 根本不需要自己起 headless Edge、不需要 CDP
⇒ 这是本该第一时间想到的方案
```

## 二、根因：本机 Edge 无法用常规方式启动

```
实测（决定性）：
  Start-Process / subprocess.Popen 启 msedge → **1 秒内 exit=0 退出**
  连 msedge --version 都 exit=0 且**无输出**
  换空闲高位端口（18800）也一样
  换独立 profile 也一样

唯一有效的启动方式：**explorer-shell**（资源管理器代理）
  wincu 的 windows_computer_use_launch_app 用的就是这个
  ⇒ 成功拉起窗口（pid 35052）

⇒ 本机对「直接创建 Edge 进程」有限制（可能是安全软件/策略/父子进程校验）
⇒ 这条也解释了之前 WF-230 记录的「加 --noerrdialogs --do-not-de-elevate 才活」
   那只是碰巧绕过了某个检查，不稳定
```

## 三、正确做法（已验证）

### 方案：wincu 控制真实浏览器 + 页内自检 + 标题回传

```
① 用 wincu 的 launch_app 启动 Edge（走 explorer-shell，能起来）
   windows_computer_use_launch_app(target=edge.exe, desktop=current)

② 用 wincu 的 snapshot 拿地址栏元素 ID
   （不用 CDP，走 UIA）

③ 用 set_value 填 URL + keypress Enter 导航
   URL 带 ?selftest=1

④ 页面内自检脚本（gallery_src/l2d_selftest.js）自己跑：
   · 自己切 live2d tab（WF-229 的教训）
   · 自己等模型（最长 240s）
   · 自己跑全部断言
   · **把摘要写进 document.title**：`[SELFTEST] p7 f3 | 原标题`

⑤ 用 wincu 的 list_windows 读窗口名 → 直接拿到 `p7 f3`
   或用 OCR / snapshot 读页面内容拿明细
```

### 实测（aerbien_3）

```
窗口名: [SELFTEST] p7 f3 | 碧蓝航线资产浏览器 · Azur Lane Asset Browser
⇒ pass=7 fail=3，不需要连 CDP、不需要读 DOM

3 个 fail 正是 view.set 没接到渲染侧：
  view② 渲染侧 scale.x 真的变了      1 → 1
  view③ 渲染侧 x 真的变了（offX）     0 → 0
  view④ 渲染侧 y 真的变了（offY）     0 → 0
```

## 四、判据：什么时候用哪种方案

| 场景 | 用什么 | 为什么 |
|---|---|---|
| 验证页面逻辑/数值 | **wincu + 页内自检 + 标题回传** | 不起额外浏览器、不用 CDP、标题即结论 |
| 需要读大量结构化数据 | wincu snapshot / OCR | 走 UIA，不依赖 CDP |
| 需要精确 DOM 操作 | wincu 的 browserTab（若可用） | 插件自带，非自建 CDP |
| 批量导出/截图 | 才考虑 headless（且必须先确认能启动） | 这是 headless 的真正用武之地 |
| **绝不要** | 自建 CDP + 反复重试 | 本机 Edge 起不来，重试只会堆进程 |

## 五、写进规则

```
1. 验证网页前，先问：「能否用 wincu？」
   能 ⇒ 用 wincu（launch_app + snapshot + set_value + list_windows）
   不能 ⇒ 才考虑 headless，且**先测一次能否启动**，不能就别重试

2. 页内自检的产物要放在**外部可读**的位置：
   · document.title（最省事，list_windows 直接读到）
   · 可见的 DOM 节点（OCR 可读）
   · 不要只放屏幕外的 <pre>（OCR 读不到）

3. 起 headless 前先查：
   · 本机 Edge 能否启动（msedge --version 要有输出）
   · 目标端口是否被占（9222 被 EAC 启动器的 WebView2 占用）
   · profile 是否放 %TEMP%（.diag 会被 enforce_quota 回收）

4. 一次验证只起一个实例，用完立即 taskkill /F /T + 删 profile
```

## 六、本机环境事实（备忘）

```
Edge 版本: 158.0.4370.61
直接启动: 失败（exit=0，无输出）
explorer-shell 启动: 成功
9222 端口: 被 msedgewebview2.exe 占用（EAC 启动器 dev.eac.launcher）
  ⇒ 任何想用 9222 的 CDP 方案都会撞车
DSH 浏览器通道 (browserLane): 启动失败（同样卡在 Edge 起不来）
  ⇒ 需要走 desktop 通道（nativeWindowHandle）而不是 browserTab
```