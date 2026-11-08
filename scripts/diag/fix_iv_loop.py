#!/usr/bin/env python3
"""S731 修循环短路：`!S0.costume` 让 played 没机会更新。

## 决定性（S729 实测，自相矛盾）
```
assert: {playedOk:false, played:"idle", cand:["touch_head"]}
pill  : 「部位 TouchHead → touch_head」      ← 产品**确实播了**
⇒ **探针读到 idle，而产品实际播了 touch_head** ⇒ 读时序问题

## 根因（代码）
```js
let played=st().grp, waited=0;
while(waited<12000 && !candG.includes(played) && !S0.costume){
  await t(300); waited+=300; played=st().grp;
}
```
⇒ `S0.costume` 非空（ParamNeckZ）⇒ `!S0.costume`=false ⇒ **循环立即跳过**
⇒ `played` 保持"点击后立刻读"的值 ⇒ 此刻动作还没开始 ⇒ 读到 idle
⇒ **旧语义（装扮优先）下这个短路是合理的；S661 单链后不再成立**
```

## 修法
```
去掉 `!S0.costume` 短路：即使命中装扮热区，也要等 played 更新
（单链语义下：命中区无自己的 circle ⇒ cb=null ⇒ 走动作支）
+ 装扮支保护：若 S0.costume 非空且 4s 内 played 无变化 ⇒ 提前退出（省时）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S731' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    let played=st().grp, waited=0;
    while(waited<12000 && !candG.includes(played) && !S0.costume){
      await t(300); waited+=300; played=st().grp;
    }"""

    NEW = """    /* ═══ 🔴 S731 去掉 `!S0.costume` 短路 ═══
       ## 决定性（S729 实测，自相矛盾）
       ```
       assert: {playedOk:false, played:"idle", cand:["touch_head"]}
       pill  : 「部位 TouchHead → touch_head」   ← 产品**确实播了**
       ⇒ 探针读到 idle 而产品播了 touch_head ⇒ **读时序问题**
       ```
       ## 根因
       ```
       原条件 `... && !S0.costume`：
         S0.costume 非空（ParamNeckZ）⇒ `!S0.costume`=false ⇒ **循环立即跳过**
         ⇒ played 保持"点击后立刻读"的值 ⇒ 此刻动作还没开始 ⇒ 读到 idle
       ⇒ 旧语义（装扮优先）下这个短路合理；**S661 单链后不再成立**
         （单链：命中区无自己的 circle ⇒ cb=null ⇒ 走动作支）
       ```
       ## 修法
       ```
       去掉短路：即使命中装扮热区也要等 played 更新；
       + 装扮支保护：S0.costume 非空且 4s 内 played 无变化 ⇒ 提前退出（省时）
       ``` */
    let played=st().grp, waited=0;
    const _p0=played;
    while(waited<12000 && !candG.includes(played)){
      await t(650); waited+=650; played=st().grp;
      if(S0.costume && waited>=4000 && played===_p0) break;  /* 装扮支：提前退出 */
    }"""

    if OLD not in t:
        print('FAIL: 循环锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())