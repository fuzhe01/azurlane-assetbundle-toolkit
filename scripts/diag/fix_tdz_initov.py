#!/usr/bin/env python3
"""S533 修 TDZ：`_initOvParams` 定义在 L8785，而 `_writeDefaults` 在 L3036 就引用它。

## 决定性诊断（diag_s531_state.py 实测）
```
[②] _initOvParams 内容: {"hasDbg":false,"size":null}   ⇒ **根本没有这个集合**
[③] target: ix=12 rawId='touch_drag7' v=180 saved=180 dv=-180 hasInitOvFlag=false
[⑤] 播 touch_drag1 后: v=180 saved=180   ⇒ **单播一个动作时不丢**
```

## 根因（TDZ + 静默吞错）
```
`_initOvParams` 定义在 **L8785**（stateApply 内）
`_writeDefaults` 在 **L3036** 就引用它
⇒ **执行顺序：L3036 先跑 ⇒ ReferenceError: Cannot access '_initOvParams' before initialization**
⇒ 而 `_writeDefaults` 整体包在 `try{...}catch(e){}` 里 ⇒ **错误被静默吞掉**
⇒ 我 S531 的修法**完全没生效，且看不出来**
```

**⇒ 这正是「静默吞错」第 8 次坑。判据：任何 try/catch 必须至少记一个诊断字段。**

## 修法
```
① 把 `_initOvParams` 定义挪到 **L2897**（`_wdvSkipIdx` 旁边，最早处）
② 删除 L8785 的原定义
③ 在 `_writeDefaults` 的 catch 里记 `window.__l2WdvErr`（不再静默）
④ 加 `window.__l2InitOvParams` 出口（供探针读，验证集合真的被填充）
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
    if 'S533' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    n = 0

    # ① 在 _wdvSkipIdx 定义后插入（最早处）
    for i, l in enumerate(lines):
        if 'let _wdvSkipIdx=new Set();' in l:
            lines.insert(i + 1,
                         '    /* ═══ 🔴 S533 `_initOvParams` 必须**定义在最前** ═══\n'
                         '       ## TDZ 事故（实测）\n'
                         '       ```\n'
                         '       原定义在 L8785（stateApply 内），而 _writeDefaults 在 L3036 就引用\n'
                         '       ⇒ 执行顺序：L3036 先跑 ⇒ ReferenceError（Cannot access before initialization）\n'
                         '       ⇒ 而 _writeDefaults 整体在 try{...}catch(e){} 里 ⇒ **错误被静默吞掉**\n'
                         '       ⇒ S531 的修法完全没生效，且看不出来（探针读到 hasDbg:false）\n'
                         '       ```\n'
                         '       ⇒ 挪到此处（L2897 旁，最早执行点） */\n'
                         '    const _initOvParams=new Set();\n'
                         '    try{ window.__l2InitOvParams=_initOvParams; }catch(e){}')
            n += 1
            print('① 已把 _initOvParams 挪到 L%d 之前' % (i + 1))
            break

    # ② 删掉 L8785 的原定义（现在是 S531 加的那两行）
    for i, l in enumerate(lines):
        if l.strip().startswith('/* S531 记录「初始化 Override 写过哪些参数」'):
            # 删这一行 + 下一行（const _initOvParams=new Set();）
            print('② 删除原定义 L%d（%s）' % (i + 1, l.strip()[:60]))
            del lines[i:i + 2]
            n += 1
            break

    # ③ _writeDefaults 的 catch 加诊断
    for i, l in enumerate(lines):
        if 'const _writeDefaults=(targetGroup)=>{' in l:
            # 往下找 `}catch(e){}` 或 `}catch(e){` 
            for k in range(i, min(i + 80, len(lines))):
                s = lines[k].strip()
                if s.startswith('}catch(e)') or s.startswith('}catch(err)'):
                    lines[k] = ('    }catch(e){ try{ window.__l2WdvErr=String(e).slice(0,160); }'
                                'catch(e2){} }   /* S533 不再静默吞错 */')
                    n += 1
                    print('③ _writeDefaults catch 已记诊断（L%d）' % (k + 1))
                    break
            break

    # ④ 初始化块里的 add 加诊断（原来就是 try/catch 静默）
    for i, l in enumerate(lines):
        if 'try{ _initOvParams.add(String(_pid)); }catch(e){}   /* S531 */' in l:
            lines[i] = ('              try{ _initOvParams.add(String(_pid)); }'
                        'catch(e){ try{ window.__l2InitOvAddErr=String(e).slice(0,120); }'
                        'catch(e2){} }   /* S533 */')
            n += 1
            print('④ add 加诊断')
            break

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK 改了 %d 处；md5 %s -> %s' % (n, before, md5(P)))
    return 0 if n >= 3 else 2


if __name__ == '__main__':
    sys.exit(main())