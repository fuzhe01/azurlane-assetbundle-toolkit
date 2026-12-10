# D18 修复执行记录 + 验证受阻（2026-12-10）

## 已执行的修改（严格按 audit-d18-fix 定稿）

```
① index.html 主路径 L19475（原 _cdx<30 && _cdy<30 && heldMs<500）：
   → 改为 L2DGameConst.CLICK_RADIUS / CLICK_TIME*1000
   —— 语义不变，只去硬编码（审核明确：主路径本来就对）

② index.html L2865-2880 语音点击：
   → 补 downAt 时间戳
   → 判定改双轴开区间 + 时间：
     if(dx>=CLICK_RADIUS || dy>=CLICK_RADIUS) return;
     if(dt>=CLICK_TIME*1000) return;
   —— 真源 live2ddrag.lua:1413-1414 口径

③ 4 处豁免未动（核实仍存在 4 处）：
   L19377 / L19391 / L19409 / L19416 的 6px 保持原样
```

语法检查 PASS。已部署（deploy_gallery.py 同步完成）。

## 验证受阻（诚实记录）

```
试图用 __l2ClickRule 出口 + 合成 pointerdown/up 事件验证功能判据：
  - 就绪判据第一版错用 typeof null==='object'（假就绪）→ 已修为等 __l2play
  - 事件目标从 canvas 改到 l2wrap → 仍 __l2ClickRule=null
  - 查 L3884 发现「__l2ClickRule 每帧覆盖」是**注释里的状态表**，非赋值行
  - 真正赋值在 L19480 附近，但需要走到真实点击判定路径

⇒ 合成事件没触到真实 handler（可能 pointer capture / 绑在别的元素 / 需要真实坐标命中判定区）
⇒ 功能判据的**运行时验证尚未完成**

已确认的间接证据：
  - CLICK_RADIUS=30 / CLICK_TIME=0.5 页面可见 ✅
  - 源码中主路径已引用常量 ✅
  - 4 处豁免未被误伤 ✅
```

## 待办（需审核）

```
① 找到 __l2ClickRule 真正的赋值触发路径（真实 pointer 事件如何流转到 L19480）
② 或改用页面已有的真实点击验证工具（l2d_clickresp / hit_verify 类）
③ 补完整阴阳判据：阳性25/25/0.3s / 阴性35/10、10/35、0.6s、边界30 / 消融
④ 运行时判据未出之前，不声称 D18 修复完成
```

技能: 无新增（验证受阻写入本文件，避免下个会话假装已验证）