#!/usr/bin/env python3
"""§339 修 §338 的残留：`_lookApply` 是**块作用域**，`my.off` 在块外引用不到。

## 缺陷（本轮身份枚举实测）
```
切换前 beforeModelUpdate = ['_lookApply', '_physOver']  (n=2)
切换后                    = ['_lookApply']              (n=1)
⇒ `_physOver` 摘掉了 ✅，`_lookApply` 仍在 ❌
```

**根因：**
```
L4971  `if(im && typeof im.on==='function'){`
L4972  `  const _lookApply=()=>{...}`        ← **块作用域**
L4992  `}`
...
L11389 `if(typeof _lookApply==='function')   ← 块外 ⇒ 该标识符根本不在作用域
       mdl.internalModel.off('beforeModelUpdate', _lookApply);`
⇒ `typeof` 对**未声明**标识符安全返回 'undefined' ⇒ **off 从不执行**
```

**⚠️ 这是本项目第 N 次「TDZ/作用域」同族事故。判据：**
```
`typeof X` 有两种行为：
  · X 未声明（不同作用域）      ⇒ 返回 'undefined'（安全，不抛错）
  · X 已声明但处于 TDZ（同作用域且在前）⇒ **抛 ReferenceError**
⇒ 用它做守卫时，**必须确认 X 与守卫在同一作用域**，否则守卫恒假、静默不执行
```

## 修法
```
在函数作用域（L4970 之前）加 `let _lookApplyOuter=null;`
块内赋值 `_lookApplyOuter=_lookApply;`
my.off 用 `_lookApplyOuter`
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_lookApplyOuter' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ① 在 `try{` 之前声明外层变量
    t = None
    for i, l in enumerate(lines):
        if "im.on('beforeModelUpdate', _lookApply);" in l:
            t = i
            break
    if t is None:
        print('✗ 找不到注册行')
        return 1
    # 往上找 `try{`（L4970）
    base = None
    for k in range(t - 1, max(-1, t - 30), -1):
        if lines[k].strip() == 'try{':
            base = k
            break
    if base is None:
        print('✗ 找不到外层 try{')
        return 1
    ind = len(lines[base]) - len(lines[base].lstrip())
    tail = '\r' if lines[base].endswith('\r') else ''
    print(f'外层 try{{ 在 L{base+1}')

    lines.insert(base, (' ' * ind + "/* §339：`_lookApply` 定义在下面的 if 块内（块作用域），"
                        "my.off 在块外引用不到 ⇒ 这里留一个函数级引用 */
""" + tail)
                        .replace('\n', ''))
    # 上一行写法太乱，直接用简单形式
    lines[base] = (' ' * ind +
                   "let _lookApplyOuter=null;   /* §339：块内 _lookApply 的**函数级引用**，供 my.off 摘除 */" + tail)
    lines.insert(base, '')
    lines[base] = ''

    # ② 块内赋值
    t2 = None
    for i, l in enumerate(lines):
        if "try{ im.on('beforeModelUpdate', _lookApply); }catch(e){}" in l:
            t2 = i
            break
    if t2 is None:
        print('✗ 找不到注册行(2)')
        return 1
    ind2 = len(lines[t2]) - len(lines[t2].lstrip())
    tail2 = '\r' if lines[t2].endswith('\r') else ''
    lines.insert(t2 + 1,
                 (' ' * ind2 + "_lookApplyOuter=_lookApply;   /* §339：导出到函数级 */") + tail2)

    # ③ my.off 改用外层引用
    t3 = None
    for i, l in enumerate(lines):
        if "typeof _lookApply==='function'" in l and 'off(' in l:
            t3 = i
            break
    if t3 is None:
        print('✗ 找不到 off 行')
        return 1
    ind3 = len(lines[t3]) - len(lines[t3].lstrip())
    tail3 = '\r' if lines[t3].endswith('\r') else ''
    lines[t3] = (' ' * ind3 +
                 "/* §339：必须用函数级引用 `_lookApplyOuter` —— 直接写 `_lookApply` 在块外是"
                 "**未声明标识符** ⇒ `typeof` 恒 'undefined' ⇒ off 静默不执行 */" + tail3)
    lines.insert(t3 + 1,
                 (' ' * ind3 + "try{ if(typeof _lookApplyOuter==='function') "
                  "mdl.internalModel.off('beforeModelUpdate', _lookApplyOuter); }catch(e){}") + tail3)

    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    print(f'   _lookApplyOuter: {out.count("_lookApplyOuter")} 处')
    return 0


if __name__ == '__main__':
    sys.exit(main())