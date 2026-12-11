# 端口审计判据修复 + 149 探针 l2State 假阴性（2026-12-11）

> 触发：审核子代理 `audit-d33-port` 给 **NEEDS_FIX**
> 结论：D33 阳性判据本身 **PASS**（可采纳）；端口迁移与探针就绪判据有真缺陷

## 一、审核认定的两件事

### ① D33 阳性判据 = PASS（可采纳）

审核员独立复跑，值与声称一致：

```
就绪 __l2play=function，行表总数 30
dragging=false → 播idle → 计数 0        ✅
dragging=true  → 播idle → 计数 1 → dragging=false ✅
VERDICT: PASS
```

判据读的是载荷（`__l2StopDragApplied` 只在真的清空后加 1，L17930-17934 有 `had` 守卫；
`dragging` 由真实 pointerdown 设置 L18338）。**未放宽判据**。

审核员保留的唯一意见是**覆盖广度**：11 条 drag 行只抽了第一条，
`aerbien_3` 单模型没覆盖 `down:1`、`circle`、`relation` 支路 —— 这属测试面问题，不是判据造假。

### ② 端口迁移 = FAIL

审核员实测：`310→9` 那个数字是**审计工具量出来的**，不是真实剩余量。

| 类别 | 审核员结论 |
|---|---|
| 该保留的 5 个 | `ab_*` / `compare_galleries` 的 A/B 端点、`cmp_shoe_pixels` SITES、`ensure_servers` SERVERS、`serve_gallery_8778` 启动器 |
| 真漏改 3 个 | `l2d_parts_snap_verify.py:45`（已接集中配置但默认仍 8778）、`l2d_state_toggle_regress.py:38`（写死 URL 与 L39 的 PORT=9407 矛盾）、`verify_motion_fades.py:23`（默认 8791） |
| 稳定假阴性 5 个 | `l2d_canvas_hash_diag` / `l2d_costume_writable_probe` / `l2d_costume_write_diag` / `l2d_ctrldrag_removed_verify` / `l2d_toucharea_ui_verify`：`L31 SRV = "8778"` 硬编码无 env |
| 半个迁移 2 个 | `l2d_costume_ui_verify.py:31`、`l2d_hand_probe.py:43` |

**根因**：`audit_probe_ports.py` 只检查「文件里有没有非 8777 的端口**字面量**」，
`SRV="8778"` 这种变量赋值 + 字符串拼接型全部被漏检。

## 二、本轮修复

### 2.1 八个探针的硬编码端口

```
SRV = "8778"  → "8777"        l2d_canvas_hash_diag / costume_writable_probe /
                              costume_write_diag / ctrldrag_removed_verify /
                              toucharea_ui_verify
environ.get(..., "8778") → "8777"   l2d_costume_ui_verify / l2d_hand_probe
arg('--port','8778') → '8777'      l2d_ro_stability_diag
```

### 2.2 三个半迁文件 + 两个同类

```
l2d_parts_snap_verify.py   os.environ.get('GALLERY_PORT','8778') → '8777'；
                           文档示例 --port 8778 → 8777
l2d_state_toggle_regress.py 写死 http://127.0.0.1:8778/... → 走 GALLERY_BASE，
                            默认 8777（同类 L39 的 PORT=9407 是 CDP，保留）
verify_motion_fades.py     GALLERY_BASE 默认 8791 → 8777（8791 只是某个 CDP 端口）
pd_probe.py / vanish_can.py   arg('port','8778') → '8777'
```

全部 `py_compile` 通过（12 个文件 0 失败）。

### 2.3 判据本身重写：`audit_probe_ports.py`

上一版有一个**比漏检更严重的问题**：它把 `8778` 判成 CDP 端口了。

```
is_cdp_port: s[:2] in {'87','92',...}   ← '8778'[:2]=='87' ⇒ 恒 True
⇒ 8778 被静默过滤，判据恒绿，永远报 0
```

这正是本项目反复踩的「判据自身假绿」。修法：

```python
CDP_EXACT = {9222, 9229}
CDP_PREFIX = {'92','93','94','95','96','97','98'}   # 87xx 不进集合
def is_cdp_port(v):
    if v in CDP_EXACT: return True
    s = str(v)
    return len(s)==4 and s[:2] in CDP_PREFIX and v not in (8777, 8778)
```

识别模式也从 1 种扩到 6 种：

| 模式 | 正则要点 | 治什么 |
|---|---|---|
| `var` | `SRV/PORT/GALLERY_PORT = "xxxx"` | 审核员点名的漏检主类 |
| `env` | `environ.get('…PORT/SRV/BASE/URL/HOST…', "xxxx")` | **键名必须像端口**，否则 `HZ_WATCHDOG=1200` 会被当端口 |
| `arg` | `arg('--port','xxxx')` | CLI 默认值 |
| `url` | `127.0.0.1:xxxx/gallery_v2` | URL 拼接。**不能写裸 `127.0.0.1:xxxx`** —— 实测会把 8780(diag sink)/9222(CDP)/5180(SIREN) 全误报 |
| `urlbare` | `^BASE = 'http://127.0.0.1:xxxx'` | 裸 BASE 赋值 |
| `gp` | `GALLERY_PORT … , 'xxxx'` | 旧式 |

三类豁免，且**每一条都打印理由**：

```
按名豁免：A/B 端点与启动器（ab_* / compare_galleries / ensure_servers / serve_gallery_8778 …）
自建临时服务：文件自己 http.server / serve_forever / make_server 起该端口（不是"连错"）
语义服务端口：5180(SIREN) / 5199 / 8765 / 8780(diag sink) / 8326
```

### 2.4 判据区分力：三阳性 + 一阴性（缺一不可）

```
阴性（干净）        非 8777 且未豁免: 0      exit 0   ✅
阳性A  SRV="8778"        🔴 抓到  exit 1      ✅
阳性B  GALLERY_PORT 默认8778  🔴 抓到  exit 1      ✅
阳性C  BASE='...:8778/gallery_v2'  🔴 抓到  exit 1      ✅
```

> 第一次写这个判据时阳性对照**没抓出来**（报 0），才查出 `87` 前缀那个自噬 bug。
> **教训：判据写完必须先跑阳性对照，否则你不知道它是不是恒绿。**

## 三、149 个探针的 l2State 假阴性（审核员只点到 5 个，实际是全局）

`l2d_canvas_hash_diag.py` 修好端口后仍然失败。追下去发现：

```
页面 L3747:  let l2State = null;      ← 模块级 let，不在 window 上
页面 L8152 注释原文：「`l2State` 是模块级 `let`，**不在 window 上**，探针写
               `window.l2State.app...` 恒为 undefined」
探针 L41:    const app=l2State.app;   ← ReferenceError → 走 catch → 'ERR:...'
```

**实测**：`scripts/diag` 里 **149 个 .py** 引用了 `l2State`。

修法两步：

1. **页面补只读出口**（`gallery_src/index.html` L3944 后）：

```js
try{ window.__l2AppRef=()=>my.app; }catch(e){}
```

用函数不用属性 —— 换肤会重建 app，属性会被定格在注册那一刻（与 `__l2ModelRef` 同一道理）。

2. **探针改走出口 + 判据读载荷**：

```
就绪判定  typeof l2State!=='undefined'  →  __l2play + __l2ModelRef() 双就绪
模型引用  l2State.app.stage.children[0] →  window.__l2ModelRef()
画布      l2State.app                   →  window.__l2AppRef()
退出码    固定 return 0                 →  5 条载荷判据，任一失败 return 1
```

新增的 5 条载荷判据：

```
H0 哈希可读          h0a/h0b 不是 EVALERR/ERR
H0 两次一致          仪器稳定，否则判据不可靠
H1 能感知画面变化    h1 != h0b（模型右移 40）
H2 参数写后读回==3   back == 3
H3 该参数驱动 drawable  n_changed != 0
```

### 实测对照

```
阴性（--ship zzz_nonexistent_999）
  [FAIL] 就绪超时…仪器无效，不作任何判定。   exit 1   ✅
```

阳性（`--ship benningdun_2`）**仍然 FAIL**，原因写在下一节。

## 四、修订：阳性仍失败的原因（未解决，明确记录）

`l2d_canvas_hash_diag.py --ship benningdun_2` 就绪超时。

```
→ 说明 __l2play / __l2ModelRef 在该 URL（裸 ?ship=benningdun_2）下没有同时就绪
→ 而 D33 里用的就绪梯子是：GALLERY → 切 live2d tab → __l2play
→ 本探针直接带 ?ship= 参数打开、没有切 tab 这一步
```

**结论**：这条探针的就绪仍缺「切 tab」一环。这属于批次待办，不与本次端口修复混为一谈。
**不要声称本探针已通过** —— 它目前只证明了「失败时会正确报 FAIL」，没有证明「成功路径可用」。

## 五、可复用判据（写技能时优先引这几条）

1. **审计工具的盲区就是你的盲区**：`audit_probe_ports.py` 只认字面量 ⇒ 变量拼接型全漏。
   量出来的「剩余 9 个」是**工具的视野**，不是**磁盘的事实**。
2. **判据自己的 CDP 识别会吃掉被审对象**：`'8778'[:2]=='87'` ⇒ 恒绿。
   写白名单/黑名单前，先把**被审对象的取值**跑过一遍函数。
3. **阳性对照必须在判据写完的当下跑**：这次是阳性没抓出来才发现自噬 bug。
4. **模块级 `let` 不在 window 上**：页面注释写对了，149 个探针没照做。
   ⇒ 任何 `typeof X` 就绪判定，先去页面里 grep 这个 X 到底是不是 `window.X`。

技能: 无新增（上面 5 条属于「先观察是否复现」，暂不上升）

## 六、2026-12-11 追加：探针就绪已修好，但仪器仍有像素 bug（未解决，如实记录）

### 6.1 就绪梯子补全后的实测

`l2d_canvas_hash_diag.py --ship aerbien_3 --param ParamAngleX`：

```
模型 aerbien_3 / 参数 ParamAngleX
  view = {"w":965.86,"h":0}
  模型 = {"x":-80,"y":-134.3,"s":0.1207}
  H0 连续两次   : 1062645621_2300_nz0   1062645621_2300_nz0   稳定
  H1 模型右移40 : 1062645621_2300_nz0   取不到画面(假阴性)
  H2 写ParamAngleX=3 : 1062645621_2300_nz0   读回=0   无视觉变化
  H3 drawable   : {"n_changed":0,"sample":[]}
  VERDICT: FAIL — 3/5
```

### 6.2 分项定性（哪些已修，哪些是新问题）

| 判据 | 状态 | 说明 |
|---|---|---|
| 就绪（切页签梯子） | ✅ 已修 | 补上 CUT 后 `__l2play`/`__l2ModelRef` 均就绪，H0 能跑出真实哈希 |
| H0 哈希可读 | ✅ 通过 | 拿到了 `1062645621_2300_nz0`，不是 EVALERR |
| H0 两次一致 | ✅ 通过 | 两次完全相同，仪器自洽 |
| H1 感知画面变化 | ❌ | **探针仪器 bug**，见 6.3 |
| H2 参数读回==3 | ❌ | 同上，`getParameterValueById` 读回 0 |
| H3 drawable 驱动 | ❌ | `n_changed:0` |

### 6.3 根因：WebGL canvas 直接 drawImage 必然取到全透明

```
HASH_JS L47:  g.drawImage(app.view, 0, 0, ...)
```

`app.view` 是 PIXI 的 WebGL canvas。浏览器默认 `preserveDrawingBuffer = false`
⇒ 每次合成帧后后备缓冲被清空 ⇒ `drawImage` 抓到的是全透明画布
⇒ 哈希恒为 `..._nz0`（nz0 = 非零字节 0 个），三次必然相同。

**这不是产品缺陷，是这条探针的取图方式从一开始就不成立。**
H0「两次一致」也因此是**假通过** —— 它一致是因为两次都是空的。

同理 H2 读回 0、H3 `n_changed:0`，需要单独确认是同一原因还是参数本身在当前
`aerbien_3` 上不驱动 drawable（**未验证，不得当成结论**）。

### 6.4 下一步（未做，留给下一轮）

```
① 取图改用 CDP Page.captureScreenshot，或给页面加 __l2CanvasSample()
   （renderer.extract.canvas / app.renderer.gl.readPixels，需 GPU 上下文）
② H0「两次一致」必须配一个「阴性：故意改坐标 hash 必须变」才有区分力
③ H2/H3 分开查：参数在读回 0 是「参数名不存在」还是「写入被忽略」
```

**明确声明**：本节之前那句「阳性路径仍就绪超时」已失效（就绪已修好），
现存障碍是**取图方式**，两者是不同的问题，不要混为一谈。
