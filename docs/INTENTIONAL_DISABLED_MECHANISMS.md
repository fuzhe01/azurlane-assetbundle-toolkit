# 游戏有、但画廊刻意不启用的机制（默认关闭清单）

> 用户裁定 2026-12-06：**这类机制先详细对齐真源，然后默认关闭；以后再发现同类，汇报后一律默认关闭。**
> 本文是这类机制的权威清单。每条都带：真源机制、我们的实现差异、默认关闭判据、恢复开关。
> "默认关闭"必须是**真接线**（读返回值验证），不是"定义了开关但没生效"。

## 1. 点击空白处播 `main_*`

| 项 | 内容 |
|---|---|
| 真源 | 主界面 `mainlive2dpainting.lua:214-234 OnClick`：`GetTouchPart()>0` 走 touch 事件；否则 `GetIdleEvents()` 从 `main_1..N` 随机播（亲密度按 0，按台词条数过滤） |
| 我们的实现 | `gallery_src/index.html:18521+` 完整 port（含池选择 / `lastChatEvent` 去重 / sel 回写） |
| 差异 | 本质同构；但画廊是看资源的工具，点空白弹台词动作会干扰"点一下看某个部位"的确定性 |
| 默认关闭 | **2026-11-20 用户拍板**，L18681 `if(!window.__l2EnableBlankMain) return`；该 flag 全文件无写入 ⇒ 真默认关闭 |
| 恢复开关 | `window.__l2EnableBlankMain=true`（回归验收用） |

## 2. 放置 30 秒自动播 `main_*`

| 项 | 内容 |
|---|---|
| 真源 | 主界面 `mainbasepainting.lua:246-270`：`Timer.New(OnTimerTriggerEvent, 30, 1, true)`，池 `CollectIdleEvents` = 活动完成→`mission_complete`→`mail`→`main_1..N`+`mission`，带台词，播完重排 |
| 我们的实现 | `gallery_src/index.html:2994-3108`，`IDLE_AUTO_MS=30000`、`mainIdleGroups()` 池（画廊无那三类业务事件 ⇒ 恒为 main_1..N） |
| 差异 | 池口径缩小（无 mail/mission 业务态）；语义同源 |
| 默认关闭 | **2026-11-20 用户拍板**，L3008 `if(!window.__l2EnableIdleAuto) return`；flag 全文件无写入 ⇒ 真默认关闭 |
| 恢复开关 | `window.__l2EnableIdleAuto=true` |

## 3. 待机 8 秒轮播池

| 项 | 内容 |
|---|---|
| 真源 | 主界面 30 秒 + 事件池 + 台词（同上第 2 条）；**不是** 8 秒强切 idle 组 |
| 我们的实现 | `gallery_src/index.html:3628-3744`：pool size 20、`holdMs=max(8000, 时长)`、加权随机、去重，每 8 秒换一条待机动作 |
| 差异 | 机制完全不同（无事件池/台词/30 秒）；且 10-07 被双录像实证否证（每 8 秒一个 84.8‰ 尖峰 vs 游戏全程平滑不换动作），提交 `8a5b782` 撤销过、`fa1cbd4` 又恢复 |
| 默认关闭 | **2026-12-06 用户裁定**，L3673 `if(!window.__l2EnablePoolAuto) return false`；flag 全文件无写入 ⇒ 真默认关闭 |
| 恢复开关 | `window.__l2EnablePoolAuto=true`；手动单次轮换 `__l2PoolRotate()` 不受门影响（绕过临时开再恢复） |
| 判据 | `scripts/diag/verify_pool_auto_off.py` 三判据 PASS：默认 24s group 恒 `idle` / 手动 `idle→idle2` / 消融后 24s 4 个不同组（有区分力） |

## 通用规则（以后同类机制照此办理）

1. **先对齐真源**：读真源所在场景类的完整触发链（注意同名概念分散在助理/主界面/皮肤详情三个类，`mainlive2dpainting` 在 `view/newmain/`，别只 grep `view/ship/`）。
2. **写清差异**：真源触发条件/周期/池口径 vs 我们的实现，逐条列。
3. **默认关闭**：加单一 flag 守卫，默认 falsy；守卫要在真实执行路径开头，不能只写在注释里。
4. **保留消融开关**：`window.__l2EnableXxx=true` 恢复原行为，供回归验收；不删实现（保留对照性）。
5. **真接线判据**：必须实测默认不生效 + 开关打开后生效（两条缺一不可），判据读**载荷**（实际 group/动作名），不读"flag 存在"。
6. **登记本文**：新增一条到本清单。
