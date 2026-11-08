#!/usr/bin/env python3
"""S707 修 S704 自己引入的 bug：块级 const 在块外引用 ⇒ ReferenceError。

## 决定性（S705/S706/S707）
```
S704 我插入：
  try{
    const _onDownW=_wrapL2(onDown,'onDown');   ← **块级 const**
    const _onUpW=_wrapL2(onUp,'onUp');
    window.__l2WrappedUp=_onUpW;
  }catch(e){}
      wrap.addEventListener('pointerdown',_onDownW);   ← **块外引用 ⇒ ReferenceError**
      window.addEventListener('pointerup', _onUpW||onUp);  ← 同样

⇒ ReferenceError 中断后续初始化 ⇒ **l2wrap 不再创建**
⇒ 症状：click_fresh_coords 视口内并点击了 **0** 个

判据（git stash 对照，审核教的最硬判据）：
  撤掉改动 ⇒ `l2wrap: EXISTS 1049x779` ✅
  加回改动 ⇒ `l2wrap: NULL`              ❌
⇒ **确认是我的改动破坏的**，不是环境
```

## 这是"静默失败"的同族错误（讽刺）
```
我加护栏是为了防"空 catch 吞错"，结果护栏自己用空 catch 吞了自己的 ReferenceError
⇒ 而且 __l2ErrLog 也是空的（错误发生在初始化早期，日志通道未生效）
⇒ 教训：**块级 const 声明在 try 内、使用在 try 外 = 必然 ReferenceError**
```

## 修法
```
把 `_onDownW`/`_onUpW` 提到 try 外，且**用 let + 原值兜底**：
  let _onDownW=onDown, _onUpW=onUp;
  try{ _onDownW=_wrapL2(onDown,'onDown'); _onUpW=_wrapL2(onUp,'onUp'); }catch(e){}
  window.__l2WrappedUp=_onUpW;
⇒ 即使包装失败，也退回原函数（不中断初始化）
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
    if 'S707' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """try{
  const _onDownW=_wrapL2(onDown,'onDown');
  const _onUpW=_wrapL2(onUp,'onUp');
  if(typeof onMove==='function'){ /* onMove 在别处注册，这里只处理下面两个 */ }
  window.__l2WrappedUp=_onUpW;
}catch(e){}"""

    NEW = """/* ═══ 🔴 S707 修 S704 自己引入的 bug ═══
   ## 缺陷（决定性：git stash 对照）
   ```
   S704 原写：
     try{ const _onDownW=...; const _onUpW=...; }catch(e){}
         wrap.addEventListener('pointerdown', _onDownW);   ← **块外引用块内 const**
   ⇒ ReferenceError ⇒ **中断后续初始化 ⇒ l2wrap 不再创建**
   ⇒ 症状：探针「视口内并点击了 0 个」
   撤掉改动 ⇒ l2wrap EXISTS ✅ ；加回 ⇒ NULL ❌ ⇒ 确认是我的改动
   ```
   ## 这是「静默失败」的同族错误（讽刺）
   ```
   我加护栏正是为防"空 catch 吞错"，结果护栏自己用空 catch 吞了自己的 ReferenceError
   ⇒ 教训：**块级 const 声明在 try 内、使用在 try 外 ⇒ 必然 ReferenceError**
   ```
   ## 修法：提到块外 + let + 原值兜底（包装失败也不中断初始化） */
let _onDownW=onDown, _onUpW=onUp;
try{
  _onDownW=_wrapL2(onDown,'onDown');
  _onUpW=_wrapL2(onUp,'onUp');
  window.__l2WrappedUp=_onUpW;
}catch(e){ try{ window.__l2ErrRec&&window.__l2ErrRec('wrapListeners',e); }catch(e2){} }"""

    if OLD not in t:
        print('FAIL: S704 块未找到')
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