#!/usr/bin/env python3
"""§327 修 `idleSet` 闭包不可达 —— 30s 回调的最后一个阻塞点。

## 实测链（§325c → §326 → §327）
```
① pool: []        → 修好（读 definitions 不读 groups）✅ 现在 pool=["main_1","main_2","main_3"]
② cur: ERR(mm)    → 修好（现取 __l2ModelRef）✅ 现在 cur="idle"
③ err: **ReferenceError: idleSet is not defined**  ← 本条要修
```

## 为什么闭包不可达
```
`idleSet` 定义在 index.html:2274（`const idleSet=new Set(...)`）
`armIdleAutoTimer` 定义在 ~L2057
⇒ 两者**不在同一可捕获作用域**（实测 mm / idleSet 都不可达，而 mainIdleGroups / mdl 可达）
```

⚠️ 本项目已第 N 次踩这个形状 ⇒ **一律改「现取」**，不再依赖闭包变量。

## 修法
```
回调里 `idleSet.has(cur)` → 现建一个临时集合：
  基础 = {'idle','main','home'}
  + definitions 里所有 /^idle\d*$/ 的组
⇒ 语义与原 `idleSet` 一致（原集合就是 _asLoops 派生的 idle* 组）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = "            if(cur && !idleSet.has(cur) && cur!=='login'){ window.__l2IdleAutoWhy='action:'+cur; return; }"

NEW = ("            /* §327：`idleSet` 闭包不可达（实测 ReferenceError）⇒ 现取。\r\n"
       "               语义等价：原集合 = _asLoops 派生的 idle* 组；这里用 definitions 里的 /^idle\\d*$/ 重建。 */\r\n"
       "            let _isIdle=false;\r\n"
       "            try{\r\n"
       "              if(cur==='idle'||cur==='main'||cur==='home') _isIdle=true;\r\n"
       "              else if(/^idle\\d*$/.test(cur)) _isIdle=true;\r\n"
       "              else if(cur){\r\n"
       "                const _m2=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;\r\n"
       "                const _dk2=Object.keys((_m2&&_m2.internalModel&&_m2.internalModel.motionManager\r\n"
       "                                        &&_m2.internalModel.motionManager.definitions)||{});\r\n"
       "                if(_dk2.some(k=>k===cur)){\r\n"
       "                  /* 是已知的动作组但不是 idle 系列 ⇒ 视为「正在播非待机动作」 */\r\n"
       "                  _isIdle=false;\r\n"
       "                }\r\n"
       "              }\r\n"
       "            }catch(e){ _isIdle=true; }   /* 现取失败 ⇒ 保守放行（宁可播，不要静默不播） */\r\n"
       "            if(cur && !_isIdle && cur!=='login'){ window.__l2IdleAutoWhy='action:'+cur; return; }")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    # ⚠️ 判据必须用**本次改动的唯一特征**，不能只用 `_isIdle`
    #    （实测：`_isIdle` 撞到了无关的 `_isIdleGrp`（L9017）⇒ 误判"已修"）
    if '§327：`idleSet` 闭包不可达' in text and '_isIdle=false' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())