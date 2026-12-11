# 32 行「跨皮肤混入」定性：**误判，非缺陷**（2026-12-11）

> 用户要求「查出根因后修」。查完的结论是：**没有根因，因为这不是缺陷**。

## 一、v1 检测脚本为什么错

`scripts/diag/audit_skin_crossmix.js`（v1）的做法是：

```js
// 用「id 前缀众数」反推每个导出 skin 的数字 skin_id
for (const r of exp[skey]) c[id2skin[r.id]] = ...   // 众数
// 然后比对：某行的 id 属于别的 skin ⇒ 报"混入"
```

**错在这个前提**：真源里 `ship_skin_id` 与 lid 编号段**不严格对应**。

项目自己在 `build_ship_l2d_map.py:782-788` 已记录：

```
三处证据都会说谎，但强度不同：
  lid 列表      不可信：18 个 painting 的 lid 列表「抄了前一个皮肤」
                例 buleisite_3(899032) 用 89903101 / shi_2(205161) 用 20515101
  ship_skin_id  1.5% 脏数据（lid=19903239 写 199041，用户实测否定）
  数字前缀      98.6% 有效，且与用户实测一致
⇒ 前缀优先 → sid 兜底 → lid 列表最后
```

⇒ v1 拿「前缀众数」当 ground truth，与项目已知的 1.5% 脏数据直接冲突。

## 二、逐条核实（以 moc3 为硬证据）

模型文件是硬事实：**一个区名只可能属于「它有这个 artMesh 的那个模型」**。

`scripts/diag/verify_crossmix_by_moc3.js`：

```
=== 6 个可疑 skin 的 draw 是否都在自己的 moc3 里 ===
ankeleiqi_3      有 draw 的行 43   在模型里 43   不在 0   ✅
aersasi_2        有 draw 的行 10   在模型里 10   不在 0   ✅
jinluhao_2       有 draw 的行  3   在模型里  3   不在 0   ✅
jinluhao_3       有 draw 的行 63   在模型里 63   不在 0   ✅
wuerlixi_3       有 draw 的行  6   在模型里  6   不在 0   ✅
yingxianzuo_3    有 draw 的行 16   在模型里 16   不在 0   ✅
```

重点核实 `ankeleiqi_3` 里那 18 个"脏"行（`lid` 前缀是 199032）：

```
TouchDrag1  在 ankelelqi_3.moc3: true
TouchDrag2  在 ankelelqi_3.moc3: true
TouchDrag4  在 ankelelqi_3.moc3: true
TouchDrag6  在 ankelelqi_3.moc3: true
...
⇒ 存在 18 / 不存在 0
```

**⇒ 归到 `ankeleiqi_3` 是正确的。**

### 补充证据

- `ship_skin_id=199041` 的 52 行里，lid 前缀分布是 `199032(18) / 199041(33) / 206062(1)`
  ⇒ 18 行是**真源编号乱**（lid 写进了邻段），不是"抄"
- 这 18 行的 lid 与 `199032` 本尊的 lid **零冲突**（`199032` 自己 25 行是 `19903201~19903241`）
- 与 `199032` 的 `(draw|param)` **零完全相同** ⇒ 不是重复定义

## 三、修正检测脚本

`audit_skin_crossmix.js` 改为 v2，判据换成 **draw 是否存在于本 skin 的 moc3**：

```
检查 skin: 142（moc3 缺失 0）
检查有 draw 的行: 3687
draw 不在本 skin moc3 的行: 24     ← 正是已定性过的「数据多余项」
```

**那 24 行**（`buleisite_2` 的 14 个 `TouchIdle*` 等）的性质此前已确认：
模型里根本没有这个区 ⇒ 游戏里也点不到 ⇒ 数据多余项，不是缺陷。

## 四、反向验证

`scripts/diag/audit_crossmix_positive.js`（"该 draw 在别的 skin 的 HitAreas 有、但本 skin 没有"）：

```
被导出到"本 skin 无此区、但别的 skin 有"的行: 24
  buleisite_2/TouchIdle1 （该区在 adaerbote_3,aerbien_3,aersasi_2 里存在）
  ...
```

仍是那 24 行。

⚠️ 注意：`TouchDrag1` 这类名字在几乎所有模型里都有（通用命名），
「别的 skin 也有这个名字」本身**不构成**串皮肤证据。

## 五、结论

```
✅ 不存在「32 行跨皮肤混入」缺陷。
   v1 的检测脚本用了错误判据（id 前缀众数），与项目已记录的 1.5% 脏数据冲突。
   v2 改用 moc3 硬证据后：
     · 6 个可疑 skin 的 draw 全部在自己模型里
     · 全库 3687 个有 draw 的行里，只有 24 行不在本模型 —— 且这 24 行此前已定性为数据多余项
```

**所以本轮不需要改任何产品代码，也不需要改导出器。** 要修的是**检测脚本本身**（已修）。

## 六、教训

```
1. 检测脚本的「ground truth」必须先证明可信。
   我用「id 前缀众数」反推 skin_id，而项目文档早就写了「ship_skin_id 1.5% 脏」。
   拿一个已知不可靠的量做基准，结论必然是噪声。

2. 优先用**物理事实**当判据。
   moc3 文件里有没有这个 artMesh，是比「id 前缀」「ship_skin_id 字段」都硬的证据。
   这与 AGENTS.md DoD 6.6「先跑通取值链」同源：先确认判据本身站得住。

3. 「报出缺陷」比「报没问题」更需要证据。
   上一轮我把 32 行写进 PROJECT_STATUS 的遗留清单，其实当时就该先验判据。
```

技能: 无新增（三条均属既有 DoD 6.6 的具体化）
