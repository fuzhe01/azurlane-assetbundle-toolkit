# D33 total=0 真根因：端口错配（8778 vs 8777）

> 复现：`py -3 scripts/diag/verify_stopdrag.py --model aerbien_3`

## 决定性发现
```
verify_stopdrag.py L29 原：PORT_URL = int(os.environ.get('GALLERY_PORT','8778'))
Get-NetTCPConnection 实测：只有 8777 在监听，8778 根本没有服务
⇒ 脚本连错端口 ⇒ 页面不是最新的 ⇒ 出口全 undefined ⇒ total=0
```

修正 8778→8777 后立刻：
```
就绪: __l2play=function（之前 undefined）
数据面: {"total":30,"type14":0}（之前 total=0）
```

## 这推翻了我之前所有的"出口 undefined"探测吗？

```
部分推翻 —— 但双时点统计（EXIT_UNDEFINED_FINAL.md）仍然成立：
  T0 读早了确实也是个原因（6个出口 T0=0/5, T1=5/5）
端口错配是**更底层**的原因：连错端口连页面都不是最新的

⇒ 我连续猜错的清单再加一条：
  "出口undefined"的部分案例可能是**连错端口**（8778无服务）
```

## 当前 D33 状态
```
✅ 端口修正 → total=30（有数据）
✅ __l2play=function（就绪正确）
⚠️ 注入方式仍错：'dragDown 不是闭包变量'
   —— 这是注入方法问题，不是产品缺陷（外部访问不到闭包）
   —— 正确做法：CDP 真实 pointerdown 建立 dragDown，再播动作读计数增量
```

## 下一步（需审核）
```
把 verify_stopdrag.py ② 从"注入闭包变量"改为"CDP 真实拖动"：
  ① 找 drag 判定区坐标（__l2Rows 里 kind==='drag' 的 draw）
  ② Input.dispatchMouseEvent pressed 在该区
  ③ __l2play 播动作
  ④ 读 __l2StopDragApplied 增量（应 >0）+ __l2DragState().dragging（应 false）
  ⑤ 阴性：没拖动时播动作计数不增（脚本③④已覆盖）
```

技能: 无新增（端口错配写入本文件，这是最底层的一个坑）