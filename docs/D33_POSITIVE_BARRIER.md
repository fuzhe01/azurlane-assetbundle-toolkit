# D33 阳性判据障碍根因（2026-12-10）

## 背景
批17 盘点发现 D33 stopDrag 缺阳性载荷：verify_stopdrag.py ② 报 "no drag row" / 无法注入。

## 只读根因（read_stopdrag_inject.py L125-135）

```
脚本注入逻辑：
  const h=rs.find(x=>x&&x.kind==='drag'&&x.param);
  if(!h) return {err:'no drag row'};           ← ① 找不到 drag 行
  if(typeof dragDown==='undefined')
    return {err:'dragDown 不是闭包变量'};       ← ② 想注入闭包变量
```

两个障碍：
```
① "no drag row"：zhenzhuhao_2 默认模型 __l2Rows() 里没有 kind==='drag' 的行
   —— 要看是否所有模型都没有，还是只有这个模型没有

② typeof dragDown 判断本身就是我反复踩的坑：
   dragDown 是闭包变量，外部 typeof 返回 'undefined'（未声明标识符不抛错）
   ⇒ 脚本以为"不是闭包变量"，其实是"从外部根本访问不到闭包变量"
   ⇒ 用注入闭包变量的方式做阳性，从原理上就走不通
```

## 正确的阳性路径

```
不能注入闭包 ⇒ 必须用真实 pointer 按下建立 dragDown 状态：
  ① 找一个有 kind==='drag' 判定区的模型（先全库扫确认存在）
  ② CDP Input.dispatchMouseEvent 在该判定区 pointerdown（建立 dragDown）
  ③ 播放一个动作（__l2play）
  ④ 读 __l2StopDragApplied 计数（应 >0）+ __l2DragState().dragging（应 false）
  ⑤ 阴性：没拖动时播动作，计数应 0（脚本③④已覆盖）
```

## 当前状态

```
D33 阳性判据未做 —— 需要：
  a. 全库扫找有 drag 行的模型（可能都在 drag 数据文件而非 __l2Rows）
  b. 用真实 pointer 而非闭包注入
这是明确待办，不是当前能快速完成的

真源等价：stopDrag 无条件（type14=0 是正常的，不是缺数据）
—— 别再去找 "type14 模型"，方向错了（上一轮我的假设被这里纠正）
```

技能: 无新增（障碍根因写入本文件，避免下个会话再走 typeof 闭包注入的死路）