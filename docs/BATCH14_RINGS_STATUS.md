# 批 14 rings 验证的真实结论

> 2026-12-10
> 审核员 audit-b14 指出我原来的 rings 验证是假绿，本轮修正判据后**暴露了真实情况**。

## 一、修正后的判据（3 条，全部有区分力）

```
② 判据：至少一条 ret 解析出 ok===true
   （原来只看候选列表非空 ⇒ 3 条触发全报 TypeError 仍打 ok）

③ 判据：trace 里必须有 advance 标签
   （原来只看 trace 非空，但 :3175 read / :12872 read_al 也是只读路径也写 trace
    ⇒ 分不清"真播了"与"只是查了一下配置"）

④ 判据：先写哨兵 [["__SENTINEL__",-1,-1,"","advance"]]，触发不存在区后
        断言「哨兵仍在 且 长度未增」
   （原来先 delete 再断言 undefined ⇒ 恒绿）
```

## 二、修正后的实测（xiafei_4）

```
② FAIL —— 3 条触发全部 ok:false
   TouchIdle5   → {"ok":false,"am":{"action":"touch_idle5","type":3,...}}
   TouchIdle10  → {"ok":false,"am":{"action":"touch_idle11","type":3,...}}
   TouchIdle15  → {"ok":false,"am":{"action":"touch_idle17","type":3,...}}

③ FAIL —— advance 标签 0 条
   trace 只有 read_al：[["touchidle15",0,2,"touch_idle17","read_al"]]
   HUD rings = 0（readRings 过滤后正确排除）

④ PASS —— 哨兵仍在（n=1），不存在的区未新增 trace

SUMMARY pass=3 fail=2
```

## 三、为什么 FAIL（这是真实现象，不是缺陷）

```
xiafei_4 的多动作区（TouchIdle5/10/15）全部是 type=3（DRAG_CLICK_RANGE）
type=3 有时间门槛（needMs），__l2FireTrigger 即时调用达不到门槛
⇒ 返回 ok:false ⇒ 不产生 advance

⇒ 这个模型**没有可用于验证 rings 的样本**
```

## 四、已完成的代码修复（不依赖此验证）

```
readRings 已改为只认 advance 标签：
  const adv = v.filter(x => Array.isArray(x) && x[4] === 'advance');
  return adv.slice(-12);

实测（有区分力）：
  只调 __l2ActionFor（只读不播）→ trace 有 1 条 read_al，HUD rings = 0  ✅ 正确过滤
```

## 五、仍未验证的部分（如实记录）

```
❌ 「真实播放后 rings 能读到 advance 条目」这一条 **没有验证成功**
   原因：找不到「多动作 + 非 type3（无时间门槛）」的样本

要完成这条验证，需要其一：
  ① 找一个 action_list.length>1 且 type != 3 的区
  ② 用真实鼠标点击（走完整链路，type3 的时间门槛会自然满足）
  ③ 给 __l2FireTrigger 传 heldMs > needMs（可能可行，需试验）

⇒ 在此之前，rings 的**过滤逻辑**已验证（read_al 被排除），
  但**正向用例**（advance 能被读到）未验证。
```

## 六、复现

```powershell
cd D:\azurlane-assetbundle-toolkit
# 需要先起 CDP（9790，用 chrome_tree.launch 避免被宿主清理）
py -3 scripts\diag\verify_rings_fire.py
# 期望：pass=3 fail=2（② ③ 因 xiafei_4 样本不合适而 FAIL）
```

## 七、找合适样本的方法

```powershell
py -3 scripts\diag\find_playable_draw.py
# 遍历所有多动作 draw，逐个 __l2FireTrigger，找 ret.ok===true 的
```