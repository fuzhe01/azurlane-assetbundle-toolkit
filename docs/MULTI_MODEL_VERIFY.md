多模型验证：view.set 修复普适（3/3 全过 10-0）+ 修 palette 判据假红

## 用户要求「不要停在单一模型」

## 结果

```
模型                pass  fail   k 值（真实计算，各不相同）
aerbien_3             10     0    0.15721813373266022
wuzang_3              10     0    0.22978035368429253
feiteliekaer_4        10     0    0.1590002126405379
结论：✅ 全部通过（修复普适）
```

## 首轮发现 palette 判据假红（与本轮 view.set 修复无关）

第一轮跑出：
```
aerbien_3        pass=9 fail=1  palette① axes === axisIds 长度
feiteliekaer_4   pass=9 fail=1  palette① axes === axisIds 长度
wuzang_3         pass=7 fail=1  palette④ null 归因
```

但独立诊断（diag_palette_struct.py）显示 aerbien_3 的 palette **完全正常**：
```
axes=4  axisIds=4  values=4  count=4  form=full
banziIdx=759  ← BANZI 确实存在（运行时参数，静态 moc3 表里查不到）
色轴 idx = 15/16/17/18
paletteDbg = {mounted:true, axes:[4个], panelIdx:759}
```

## 根因：waitReady 的兜底提前放行

```js
// 原来
if(hasHud && hasRef && (mounted || n - cutAt > 30))
//                          ↑
//        palette 挂载慢时，30s 后不等了直接放行
//        ⇒ run() 读 s.palette 时还没挂载 ⇒ axes=null ⇒ null===4 ⇒ FAIL
```

## 修法：按「该模型有没有色轴」分流

```js
if(hasHud && hasRef){
  var axisN = 0, hasBanzi = false;
  // 从 core 查 BANZI 与 touch_drag11-14
  ...
  var needPalette = (axisN > 0 && hasBanzi);
  if(needPalette){
    // 有轴 + 有 BANZI ⇒ 必须等挂载（最多再等 60s）
    if(mounted || n - cutAt > 60){ ... cb(); }
  }else{
    // 无轴或无 BANZI ⇒ palette 本应为 null，立刻跑
    ... cb();
  }
}
```

## 顺带修正一个此前的错误认知

```
我之前用 moc3_param_ranges 静态查 BANZI，得出「只有 wuzang_3 有 BANZI」。
实测 core.getParameterIndex('BANZI') 在 aerbien_3 上返回 **759**
⇒ BANZI 是运行时参数（或动态添加），静态参数表查不到
⇒ audit-carry-split 说的「含 BANZI 的只有 wuzang_3」是基于静态表，不准确
⇒ audit-b14-final 说的「aerbien_3 panelIdx=759」是对的（759 就是 BANZI 索引，不是参数总数）
```

## 新增脚本

```
scripts/diag/run_selftest_multi.py      多模型批量跑页内自检（零 CDP）
scripts/diag/diag_palette_struct.py     诊断 palette 实际结构（含 core 索引）
```

技能: 无新增（判据细节写入本文件）