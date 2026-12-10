# 发现：`clip_state_carry` 断链（生成器能跑但从未接入管线）

> 2026-12-10
> 发现路径：修 P1-7（survey_hud4_slots 的注释过滤）时，注释不再污染搜索结果，
> 意外看到 `index.html:4954/4976` 的真实实现。

## 一、事实链（四步全部实测）

### ① 页面侧确实在读 `clip_state_carry`
```js
// gallery_src/index.html:4976-4985
const carryParams=new Set();
try{
  const _csc=(chainModel&&chainModel.clip_state_carry)||null;
  if(_csc){
    for(const _clip in _csc){
      const _ca=(_csc[_clip]||{}).carry;
      if(_ca&&typeof _ca==='object') for(const _p in _ca) carryParams.add(String(_p));
    }
  }
}catch(e){ ... }
```

### ② 数据侧 `clip_state_carry` **全空**
```
Output/gallery_v2/motion_chain.json
  264 个模型
  clip_state_carry 非空的：**0 / 264**
```
⇒ `carryParams` 恒为空集 ⇒ 连续摆位参数不被豁免复位

### ③ 生成器存在且能正常工作
```
scripts/build_clip_state_carry.py（401 行）
实测：py -3 scripts/build_clip_state_carry.py --name feiteliekaer_4
  → clips=110  state唯一=681  carry唯一=271

（index.html:4966 的注释说「feiteliekaer_4 实测 carry 272 个」，与 271 基本一致）
```

### ④ 但它**从未接入管线**
```
scripts/build_motion_chain_map.py  里没有 clip_state_carry
scripts/update_pipeline.py         里没有这个阶段
scripts/build_clip_state_carry.py  需要 --all --write 才写回 motion_chain.json
⇒ 从未运行过，或运行过又被 build_motion_chain_map.py 覆盖
```

## 二、这个断链的实际后果

`index.html:4955-4975` 的注释自己写明了：

```
## 为什么需要
SIREN 的 `preservePids = statePids ∪ carryPids`（runtime.js:36），两者**都**豁免
`beginSmoothReset` 的复位。区别只在门控：state 参与前置门控、carry 不参与。
我们原来只读 `state_params`（12 个），carry 一个都没读 ⇒ 换动作时连续摆位参数
（`All_X` / `All_Y` / `Man_Angle` 这类整体位移/旋转）被擦回 moc3 默认 ⇒
画面在切动作瞬间「跳回原位」，正是用户报的「动作衔接不干脆」。
```

⇒ **这个断链会导致「换动作时画面跳回原位」的老 bug 复发**
⇒ 注释描述了修复，但修复依赖的数据从未生成

## 三、为什么之前没发现

```
① 页面代码写了（L4976）
② 生成器写了（build_clip_state_carry.py）
③ 注释描述了预期效果（「feiteliekaer_4 实测 carry 272 个」）
④ 但**数据不存在**

⇒ 三段代码都在，中间缺了「跑生成器 + 接入管线」这一环
⇒ 这正是 DoD 6.5 的「定义存在 ≠ 调用可达」的变体：
   「生成器存在 ≠ 数据已生成」
```

## 四、修复方案（需用户确认后执行）

### 方案 A：跑一次生成器 + 接入管线（推荐）
```powershell
# ① 先单模型验证（已做，产出 271 个 carry，正常）
py -3 scripts/build_clip_state_carry.py --name feiteliekaer_4

# ② 全量生成（需用户确认，约需时间视模型数而定）
py -3 scripts/build_clip_state_carry.py --all --write

# ③ 接入管线（在 update_pipeline.py 的 l2d_configs 阶段后加一步）
#   这一步需要改代码，需用户确认
```

### 方案 B：先验影响面再决定
```powershell
# 统计有多少模型会因此受益
py -3 scripts/build_clip_state_carry.py --all   # 不写盘，只看统计
```

## 五、风险

```
· build_clip_state_carry.py --all --write 会**改写 motion_chain.json**
  ⇒ 该文件是 264 个模型的主数据，改前必须备份
· 若该生成器有 bug，会污染整个 motion_chain.json
  ⇒ 必须先跑单模型（已做）→ 再小批量（3-5 个）→ 最后全量
  ⇒ 全程与 git 对照，可 git checkout 回退
```

## 六、待用户拍板

```
1. 是否现在跑 --all --write 生成 clip_state_carry？
2. 是否把它接入 update_pipeline.py（防止再次断链）？
3. 还是先只记录下来，留给后续批次处理？
```