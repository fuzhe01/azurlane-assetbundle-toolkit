#!/usr/bin/env python3
"""§359 修 `_truthStateFor` 的目标参数判据：回退条件改成「action ∈ moc3」。

## 缺陷（本轮全库实测）
```
全库带 `state_sets` 的行分类：
  param 有值                          : **51** 行
  param 空 + action ∈ moc3（**可救**）  : **8** 行
  param 空 + action ∉ moc3（不可救）    : **0** 行

而前端 `_truthStateFor` 是 `if(!e.param) continue`
⇒ 那 8 行被**整行丢弃** ⇒ 它们的 state_sets 永远不生效
```

## 铁证（suweiaitongmeng_3 / touch_idle18 / touch_drag2）
```
map 里那行：{"param": null, "action": "touch_drag2", "param_was_action": true,
             "state_sets": {"touch_drag6":0, "touch_idle16":1, "touch_idle17":1,
                            "touch_idle18":1, "touch_idle19":1}}
源数据 id=70502234：parameter='touch_drag2'
                 change=[[2,["touch_drag6"],0],
                         [2,["touch_idle16","touch_idle17","touch_idle18","touch_idle19"],1]]
真源语义：**动作 touch_idle18 播放时把参数 `touch_drag2` 设为 1**
⇒ 目标参数就是 `touch_drag2`，它此刻在 `action` 字段里
⇒ 实测后果：raw core touch_drag2 = **0**（期望 1）

## 两次历史结论各对一半
```
§292：回退到 `e.action`（条件 param_was_action 为真）  ⇒ 方向对，但条件不精确
§295：只能用 `e.param`                                  ⇒ 对「action 是动作名」有效，
                                                          但对这 8 行造成数据丢弃
```
## 新判据（比两者都精确）
```
目标参数 = e.param
         ?? (e.param_was_action && e.action ∈ 本模型 moc3 ? e.action : null)
⇒ 用「action ∈ moc3」作为可救判据 —— 那是**客观事实**，不依赖留痕字段
⇒ moc3 表缺失时退回只用 e.param（宁可少，不写错）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

NEW_LINES = [
    "          /* 🔴🔴 2026-11-06（§359）**第四次修正：回退条件改成「action ∈ moc3」**",
    "             ## 为什么 §295 的「只能用 e.param」范围过窄（本轮全库实测）",
    "             ```",
    "             全库带 state_sets 的行分类：",
    "               param 有值                          : **51** 行",
    "               param 空 + action ∈ moc3（**可救**） : **8** 行",
    "               param 空 + action ∉ moc3（不可救）   : **0** 行",
    "             ⇒ §295 担心的「action 是动作名、当参数会写不存在的东西」**全库 0 例**",
    "             ⇒ 而那 8 行被整行丢弃 ⇒ 它们的 state_sets 永远不生效",
    "             ```",
    "             ## 铁证（suweiaitongmeng_3 / touch_idle18 / touch_drag2）",
    "             ```",
    "             map：{\"param\":null, \"action\":\"touch_drag2\", \"param_was_action\":true,",
    "                   \"state_sets\":{\"touch_drag6\":0, \"touch_idle16\":1, \"touch_idle17\":1,",
    "                                  \"touch_idle18\":1, \"touch_idle19\":1}}",
    "             源数据 id=70502234：parameter='touch_drag2'",
    "             真源语义：**动作 touch_idle18 播放时把参数 touch_drag2 设为 1**",
    "             ⇒ 目标参数就是 touch_drag2，它此刻在 action 字段里",
    "             ⇒ 实测后果：raw core touch_drag2 = **0**（期望 1）",
    "             ```",
    "             ## 新判据（比 §292 / §295 都精确）",
    "             ```",
    "             目标参数 = e.param",
    "                      ?? (e.param_was_action && e.action ∈ 本模型 moc3 ? e.action : null)",
    "             ⇒ 用「action ∈ moc3」作为可救判据（客观事实，不依赖留痕字段）",
    "             ⇒ moc3 表缺失时退回只用 e.param（宁可少，不写错）",
    "             ``` */",
    "          let _tp=null;",
    "          if(e.param) _tp=String(e.param);",
    "          else if(e.param_was_action && e.action){",
    "            try{",
    "              const _own=(window.__MOC3_PARAMS && window.__MOC3_PARAMS[sk.key])||null;",
    "              if(_own && _own.has && _own.has(String(e.action))) _tp=String(e.action);",
    "            }catch(err){}",
    "          }",
    "          if(_tp===null) continue;",
    "          out[_tp]=v;",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§359' in text:
        print('⊘ 已改')
        return 0
    lines = text.split('\n')
    t = None
    for i, l in enumerate(lines):
        if l.strip() == 'if(!e.param) continue;':
            # 确认下一行是 out[String(e.param)]=v;
            if i + 1 < len(lines) and 'out[String(e.param)]=v;' in lines[i + 1]:
                t = i
                break
    if t is None:
        print('✗ 找不到目标行')
        return 1
    ind = len(lines[t]) - len(lines[t].lstrip())
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'替换 L{t+1}~L{t+2}（缩进 {ind}）')
    base = ' ' * ind
    new = []
    for s in NEW_LINES:
        # NEW_LINES 里除了最后几行，都是注释正文（需要与 ind 对齐）
        new.append((base + s.strip()) + tail)
    lines[t:t + 2] = new

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())