#!/usr/bin/env python3
"""S786 修产品竞态：`login` 自动播放的 300ms 定时器会覆盖用户/探针已选的组。

## 🔴 决定性证据（wf16_run2 第 6 步实测）
```
❌ [live2d] kubo_2 出声=False 字幕逐字一致=False 中文类别名=False
   槽位=complete  新Audio=2
   字幕=「等我击败那那个重樱的小姑娘，指挥官，就来一决胜负吧！」
   期望=「迎接委托队？小事一桩！看我的吧！」
   谁=「久保 · **登录**」        ← ★ 实际播的是 **login**
⇒ 探针选了 complete，产品却播了 login
```

## 根因（index.html L5309-5324，逐行）
```js
if(OPT.login && groups.includes('login')){
  setTimeout(()=>{ if(my.cancelled||seq!==_l2seq) return;
    let _resume=null;
    if(!window.__l2UserPicked && typeof window.__l2LoadPose==='function')
      _resume=window.__l2LoadPose();
    if(_resume){ sel.value=_resume; play(_resume, MP.FORCE); ... return; }
    try{ sel.value='login'; play('login', MP.FORCE); }catch(e){} }, 300);
}
```
```
⇒ **300ms 后无条件 `play('login')`**
⇒ 检查的 `_userPicked` 只在 `window.__l2UserPicked` 为真时才跳过恢复
   ⇒ 而探针用 `sel.value=...; sel.dispatchEvent(new Event('change'))`
   ⇒ change 处理器里会置 `_userPicked`（**但那是模块内变量，不是 window 上那个**）
   ⇒ 若 change 还没跑到置位那一步，或置的是不同变量 ⇒ **判据失效**
⇒ 于是 300ms 后 login 覆盖了探针/用户的选项
```

## ⇒ 这是**真产品缺陷**（不是探针缺陷）
```
用户场景同样会踩：进页面后 300ms 内选了某个动作
  ⇒ 300ms 到点时被 login 覆盖 ⇒ **用户的选择被吞掉**
⇒ 判据：**任何"延迟自动动作"都必须先检查"用户是否已经主动选过"**，
        且该标志必须**在用户动作的那一刻**立即置位（不能等异步回调）。
```

## 修法（两条，最小改动）
```
① 在 `sel.onchange`（用户/探针选组）里**立即**置 `window.__l2UserPicked=true`
   （若已有此逻辑，确认它置的是 **window** 上的、且在任何 await 之前）
② `setTimeout` 回调里把条件收紧为：`if(window.__l2UserPicked) return;`
   ⇒ 放在**函数第一行**（早于 cancelled/seq 检查之后的任何 play）
```
"""
import hashlib
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S786' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 收紧 setTimeout 判断：第一行就检查 __l2UserPicked
    OLD1 = """    if(OPT.login && groups.includes('login')){
      setTimeout(()=>{ if(my.cancelled||seq!==_l2seq) return;"""
    NEW1 = """    if(OPT.login && groups.includes('login')){
      setTimeout(()=>{ if(my.cancelled||seq!==_l2seq) return;
        /* ═══ 🔴 S786 用户已主动选过 ⇒ **绝不覆盖** ═══
           ## 决定性证据（wf16_run2 第 6 步）
           ```
           探针选 complete，产品 300ms 后播了 **login**
             字幕=「等我击败…」期望=「迎接委托队…」谁=「久保 · **登录**」
           ⇒ 根因：本 setTimeout 300ms 后**无条件 play('login')**
           ```
           ## ⇒ 这是**真产品缺陷**（用户同样会踩）
           ```
           用户进页面后 300ms 内选了某动作 ⇒ 300ms 到点被 login 覆盖
           ⇒ 判据：任何"延迟自动动作"必须在**第一行**检查"用户是否已选"
           ```
           ## 修法
           ```
           `window.__l2UserPicked` 由 sel 的 change 处理器**立即**置位（见下方）
           本处把检查提前到最前，且早于任何 play()
           ``` */
        if(window.__l2UserPicked) return;"""
    if OLD1 not in t:
        print('FAIL: setTimeout 锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    # ② 确认 sel.onchange 里立即置 window.__l2UserPicked
    #   先看现有逻辑
    m = re.search(r"sel\.onchange\s*=\s*\(\)\s*=>\s*\{", t)
    if m:
        # 在函数体第一行插入（若还没有）
        seg_start = m.end()
        seg = t[seg_start:seg_start + 600]
        if '__l2UserPicked' in seg:
            print('  ✅ sel.onchange 已置 __l2UserPicked（无需改）')
        else:
            ins = ("\n      /* S786 用户/探针**主动选组**的那一刻立即置位，\n"
                   "         让 300ms 的 login 自动播放不再覆盖它 */\n"
                   "      try{ window.__l2UserPicked=true; }catch(e){}\n")
            t = t[:seg_start] + ins + t[seg_start:]
            print('  ✅ 已在 sel.onchange 首行插入 __l2UserPicked=true')
    else:
        print('  ⚠️ 未找到 sel.onchange（可能写法不同）')

    if md5(P) != before:
        io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(P)))
    else:
        print('无改动')
    return 0


if __name__ == '__main__':
    sys.exit(main())