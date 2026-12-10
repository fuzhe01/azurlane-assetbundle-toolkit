# view.set 渲染侧接线：当前状态（如实记录）

> 2026-12-10 15:25
> 本轮试图修 `view.set` 只改状态对象不改渲染的问题，**未完成**。

## 一、审核员的核心指控（成立）

```
gallery_src/l2d_hud_data.js 的 view.set 只写 window.__l2UserView
而整个 index.html 里 __l2UserView 只出现在 L8130-8140（定义与读写对象）
**没有任何渲染代码读它的 zoom/offX/offY**

审核实测：
  set({zoom:1.5}) → uv.zoom=1.5
    model.scale.x  0.15721813373266022 → 0.15721813373266022（不变）
    model.x/y      -104.19/-246.57      → 不变
⇒ HUD 的 view.set 是「只改状态、不碰渲染」
⇒ 我的判据只读 HUD（同一对象）⇒ 状态标签自证 = 假绿
```

## 二、本轮做了什么

### 已修好并已验证的（3 项）

```
② __l2PaletteReset 落笔 core
   index.html L8337-8344：原来只 delete P.values[k]
   现在照 SIREN palette.js 补 core.setParameterValueByIndex(ax.idx, 0)
   ⇒ 面板未开（BANZI<=0.5，l2d_ambient.js:161 会 return）时 reset 也能生效

③ __l2PaletteMountedFor 按返回值置
   index.html:15217 原来：先置标记再调 l2PaletteMount，不查返回
   现在：let _ok = l2PaletteMount(core,want)!==false; MountedFor = _ok?want:null;
   ⇒ 换到无调色板皮肤时不再谎报已挂载
```

### 未完成的（1 项）：① view.set 接到渲染

```
尝试了 3 版：
  第 1 版：在 refit() 里写 z = z * _uv.zoom
          ⇒ 污染持久变量 z ⇒ 累乘 1.5 → 2.25 → 3.375
          ⇒ 自检 ⑦ 还原失败（sx 0.23582720 vs 0.15721813）

  第 2 版：把 _uvX/_uvY 定义在 apply 的 try{} 内、mdl.x 在 try 外
          ⇒ 块级作用域不可见 ⇒ ReferenceError
          ⇒ 我的插入脚本还把 L4640 截断（缺 ": 1;" 结尾）
          ⇒ model 永远不就绪

  第 3 版（当前）：三轴在 try 之前算、只读不写回
          ⇒ 语法 PASS，但自检显示 __l2ApplyModel 为 false
          ⇒ 说明 apply() 里我插入的那段**根本没执行**
```

### 关键困惑（必须下轮查清）

```
实测：
  window.__l2ApplyModel === undefined   （我插入的导出没执行）
  window.__l2ModelRef().scale.x === 1, x === 0, y === 0
  l2State.app.stage.children.length === -1（l2State.app 可能不是我以为的）

⇒ 有两种可能：
  A) apply() 确实没被调用（但模型显示了，说明渲染发生了）
  B) apply 是**另一个函数**（index.html 里有多个同名 apply：
     L789 主题用的、L1144 列表过滤用的、L4623 渲染用的）
     我插入的位置可能不在渲染那个 apply 里

⇒ 之前那次读到 0.157218 的样本，可能是 __l2ModelRef 当时恰好返回内层模型，
  而不是因为我的改动生效
```

## 三、当前工作树状态

```
已提交 / 已部署：
  · l2d_hud_data.js 的 view.set（白名单 + 类型校验 + 调 __l2RefitNow）
    ⚠️ 但 __l2RefitNow → refit() 不读 __l2UserView ⇒ 仍然是"只改状态"

未提交的改动（本轮）：
  · index.html ② reset 落笔 core           ← 已验证有效，应保留
  · index.html ③ MountedFor 按返回值        ← 已验证有效，应保留
  · index.html ① 三轴并入 apply             ← **未生效**，需下轮查清
  · scripts/diag/verify_selftest_inpage.py  页面内自检（方案有效，可复用）
```

## 四、下轮的正确做法

```
① 先定位**渲染那个 apply** 的准确起止行
   方法：grep 'function apply' 逐个看，确认哪个含 mdl.scale.set
         （本轮只确认了 L4623 附近有 mdl.scale.set，但没确认它属于哪个函数）

② 确认 apply 真的会被调用
   方法：在 apply 开头插 window.__applyCalls=(window.__applyCalls||0)+1
         看它是否增长

③ 确认 mdl 到底是哪个对象
   方法：插 window.__applyDbg={sx:mdl.scale.x, x:mdl.x, y:mdl.y}
         与 __l2ModelRef() 对比

④ 再接三轴（用已验证的最小改动）
```

## 五、页面内自检方案本身是成功的

```
scripts/diag/verify_selftest_inpage.py
  · 一次 Runtime.evaluate 跑完全部断言，结果写进 window.__SELFTEST
  · 外部只读一次 DOM/变量 ⇒ 避免反复连 CDP 造成断连
  · 实测可稳定跑出 7 项 pass + 3 项 fail
  · 归因探针（palette null 时查有没有色轴参数）有效
⇒ 这个方案应该保留并推广到其它验证脚本
```

## 六、本轮的环境经验（值得记）

```
· profile 必须放 %TEMP%，不能放 .diag/
  （chrome_tree.py:665 的 enforce_quota 会把 .diag 下的 profile 当旧临时目录回收）
· 需加 --noerrdialogs --do-not-de-elevate，否则 Edge 约 8~20s 自行退出
· 启动与验证必须解耦（跨命令时浏览器会被宿主回收）
· ws.recv 必须有 timeout（否则页面导航时永久阻塞）
· 就绪顺序：readyState=complete → **切 live2d tab** → 等 __l2ModelRef
  （不切 tab 等于死锁：renderLive2D 只在切 tab 时调用）
```