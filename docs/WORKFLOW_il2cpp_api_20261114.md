# B 阶段：IL2CPP 接口语义查询基建（2026-11-14）

> 治根因二：「Lua 里只有签名、没有实现 ⇒ 只能猜语义」。
> 本轮把「Lua 接口名 → native 地址 → 反汇编 → 语义特征」打通并工具化。

---

## 一、工具：`scripts/diag/il2cpp_api.py`

```bash
py -3 scripts/diag/il2cpp_api.py selftest              # 结构常量自检（3 项）
py -3 scripts/diag/il2cpp_api.py type Live2dChar       # 列类型全部方法+地址+大小
py -3 scripts/diag/il2cpp_api.py disasm Live2dChar GetTouchPart
py -3 scripts/diag/il2cpp_api.py probe  Live2dChar GetTouchPart   # 语义特征判定
py -3 scripts/diag/il2cpp_api.py find   Param75        # 四层搜索某名字
py -3 scripts/diag/il2cpp_api.py buildmap              # 建 151015 条方法名表
```

**数据源是项目自带的，不需外部下载**：
```
files/il2cpp/Metadata/global-metadata.dat   v31
files/il2cpp/libil2cpp.so                  ELF x86-64, 116 MB
```

**结构常量的确定性来源**（不是猜的）：
```
M_SIZE  = 36      methodsSize 5436540 / 151015 = 36.000 精确
TD_SIZE = 0x58    typeDefsSize 1515536 / 17222 = 88.000 精确
```
两者交叉校验 REA 独立取得的权威计数（151015 方法 / 17222 类型），完全吻合。

`selftest` 三条（当前全 PASS）：
```
方法数 151015（期望 151015）: PASS
类型数 17222（期望 17222）  : PASS
方法[13943] = Live2dChar.GetTouchPart : PASS
```

---

## 二、B-2 结果：17 个接口的语义特征表

| 类型 | 方法 | 地址 | 字节 | call | cmp | 浮点比较 | 判定 |
|---|---|---|---|---|---|---|---|
| Live2dChar | **GetTouchPart** | 0x3b83290 | 498 | **16** | 13 | 0 | **有实际逻辑（遍历/判定）** |
| Live2dChar | **GetDragPart** | 0x3b83482 | 470 | **16** | 11 | 0 | **有实际逻辑（遍历/判定）** |
| Live2dChar | SetTouchParts | 0x3b8326a | 19 | 0 | 0 | 0 | 纯访问器 |
| Live2dChar | SetDragParts | 0x3b8327d | 19 | 0 | 0 | 0 | 纯访问器 |
| Live2dChar | SetParameterValue | 0x3b83a6d | 20 | 0 | 0 | 0 | 纯访问器 |
| Live2dChar | SetParaRange | 0x3b83658 | 85 | 2 | 2 | 0 | 纯访问器 |
| Live2dChar | GetCubismParameter | 0x3b8396a | 158 | 6 | 8 | 0 | 有逻辑（中） |
| Live2dChar | GetDrawablePart | 0x3b83a08 | 101 | 4 | 2 | 0 | 有逻辑（中） |
| Live2dChar | AddParameterValue | 0x3b83ef9 | 142 | 4 | 3 | 0 | 有逻辑（中） |
| Live2dChar | removeParameterValue | 0x3b840d8 | 186 | 7 | 6 | 0 | 有逻辑（中） |
| Live2dChar | ChangeParameterData | 0x3b84192 | 149 | 5 | 5 | 0 | 有逻辑（中） |
| Live2dChar | SetCenterPart | 0x3b830bb | 431 | 15 | 10 | 0 | 有实际逻辑 |
| Live2dChar | SetReactMotions | 0x3b82f01 | 221 | 9 | 7 | 0 | 有逻辑（中） |
| Live2dChar | SetAction | 0x3b83014 | 160 | 6 | 4 | 0 | 有逻辑（中） |
| Live2dChar | Update | 0x3b836ad | 640 | 15 | 12 | 1 | 有实际逻辑 |
| Live2dChar | LateUpdate | 0x3b83a81 | 790 | 29 | 22 | 2 | 有实际逻辑 |
| Live2dChar | Awake | 0x3b82bfa | 581 | 28 | 12 | 0 | 有实际逻辑 |

### 最关键的一条
**`GetTouchPart` 与 `GetDragPart` 是「遍历 + 判定」，不是简单可见性检查。**
- 16 次调用、13/11 次 `cmp`
- 对照 `SetTouchParts`：19 字节、0 次调用、只写字段偏移 216

⇒ 本轮修的 bug（原实现「只看可见性就 return i+1」）**与此特征完全不符**，
   现在的修法（按 `localHit(x,y)` 的命中名判定）才是同构的。

### 其它类型
```
CubismModel     ✅ index 14103，38 个方法   ← Cubism 核心，参数/部件读写的真正实现
CubismParameter ✅ index 14104，13 个方法
Live2DPainting  ❌ 不在本程序集（是纯 Lua 类）
Live2DExtend    ❌ 同上
Live2dConst     ❌ 同上
AssistantInfo   ❌ 同上
```
⇒ 这个分布本身是有价值的信息：**Lua 侧的类不需要逆向，C# 侧的类现在可查**。
以后遇到「这个方法行为不明」，先 `find` 看它在哪一侧，再决定是读 Lua 还是反汇编。

---

## 三、修正一处我自己的错误结论

我最初在 `DIAG_A_split_params` 里写「`GetTouchPart` 含 `comiss` 浮点比较」——
**这是错的**。那是用 `\xf3\x0f` 字节粗判得出的假阳性。

精确指令统计：
```
mov 33 / call 16 / lea 11 / test 8 / je 7 / cmp 5 / movss 1
comiss/cmpps: 0 次
```
⇒ 它是「多次调用 + 整数比较」的遍历判定，**没有浮点阈值**。

已更正文档。**教训**：静态特征必须按指令精确统计，不能用字节模式粗判——
这与项目里「判据必须读载荷、不能读状态标签」是同一条原则。

---

## 四、限制（必须知道，否则会误判）

| 限制 | 影响 | 缓解 |
|---|---|---|
| 方法边界是「元数据顺序 + 相邻差值」推的 | `bytes` 是**上限**，可能把下一个方法头算进来 | 结论只依赖「量级」（19B vs 498B）与「call 数」，不依赖精确边界 |
| 未剥离静态构造/初始化代码 | 反汇编里会混入无关片段 | — |
| 只看静态特征，不证运行时行为 | 「有 cmp」≠「按坐标命中」的具体算法 | 算法仍要读反汇编或做行为实验 |
| 泛型方法实例未链接 | 泛型接口查不到地址 | 显式报 `no-address`，不静默 |

**⇒ 它的定位是「快速把猜测变成有据的假设」，不是「自动给出正确语义」。**
最终确认仍需反汇编细读或行为实验，但**起点从"凭直觉"变成了"看特征"**。

---

## 五、这次建的东西和以前 109 条 § 的区别

以前每轮加的基建（`window.__l2*` 出口 240 个、`verify_*.py` 141 个）都在同一层：
**验证"我的实现是否按我的理解执行"**。

本次是**上一层**：
**验证"我的理解是否与真源一致"**。

这就是它为什么能防止 `GetTouchPart`、D3c、D5d 这类错误重复发生——
那些错误的共同点都不是"代码没按我写的跑"，而是"我理解错了，代码忠实地实现了错误理解"。
