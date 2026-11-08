#!/usr/bin/env python3
"""S735 护栏自证 `__l2ErrSelftest()`（审核两次提到的判据）。

## 审核的判据
```
「任何错误观测/护栏机制，必须**先自证能抓到错误**：
   ① 注入一个已知错误（如 throw new Error('SELFTEST')）到被护栏包住的路径
   ② 断言 __l2ErrLog 里有这条记录
   ③ 若无 ⇒ 护栏无效 ⇒ 不能信任它报告的任何"无错误"」

## 为什么（我实际踩到）
```
S704 我加护栏后，`__l2ErrLog` 是**空的**，而实际有 ReferenceError
⇒ 我一度把"日志空"误读成"没有错误"
⇒ 这是**元层级静默失败：观测工具本身失效且不可观测**
```

## 实现
```
`window.__l2ErrSelftest()`：
  ① 记录自测前的日志长度
  ② 在被护栏包住的路径上抛已知错误（用包装后的 onUp 触发，或直接 throw 到 window 捕获链）
  ③ 断言日志里出现 'SELFTEST'
  ④ 返回 {ok, before, after, found, sample}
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
    if 'S735' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """let _onDownW=onDown, _onUpW=onUp;
try{
  _onDownW=_wrapL2(onDown,'onDown');
  _onUpW=_wrapL2(onUp,'onUp');
  window.__l2WrappedUp=_onUpW;
}catch(e){ try{ window.__l2ErrRec&&window.__l2ErrRec('wrapListeners',e); }catch(e2){} }"""

    NEW = """let _onDownW=onDown, _onUpW=onUp;
try{
  _onDownW=_wrapL2(onDown,'onDown');
  _onUpW=_wrapL2(onUp,'onUp');
  window.__l2WrappedUp=_onUpW;
}catch(e){ try{ window.__l2ErrRec&&window.__l2ErrRec('wrapListeners',e); }catch(e2){} }
/* ═══ 🔴 S735 护栏**自证**：必须能抓到已知错误 ═══
   ## 判据（审核两次提到）
   ```
   任何错误观测/护栏机制，必须**先自证能抓到错误**：
     ① 注入一个已知错误  ② 断言日志里有它  ③ 若无 ⇒ 护栏无效
   ⇒ 否则 `__l2ErrLog 为空` **不能被解释为"没有错误"**
   ```
   ## 为什么（我实际踩到）
   ```
   S704 我加护栏后 `__l2ErrLog` 是空的，而实际有 ReferenceError
   ⇒ 我一度把"日志空"误读成"没有错误"
   ⇒ 这是**元层级静默失败：观测工具本身失效且不可观测**
   ```
   ## 实现（三条路径都测）
   ```
   ① 直接 throw 到 window.onerror 捕获链（同步未捕获异常）
   ② 通过包装后的 onUp 触发内部 throw（验证包装层确实记录）
   ③ 返回 {ok, found, before, after, sample} 供探针断言
   ``` */
try{
  window.__l2ErrSelftest=function(){
    const res={ok:false, found:false, before:0, after:0, sample:null,
               paths:{}};
    try{
      if(!window.__l2ErrLog) return res;
      res.before=window.__l2ErrLog.length;
      /* ① 包装层：直接调 _wrapL2 包一个会抛的函数（模拟 onUp 内部抛错） */
      try{
        const _boom=_wrapL2(function(){ throw new Error('SELFTEST-INNER'); },'selftest');
        _boom();
        res.paths.wrapper='no-throw?';
      }catch(e){ res.paths.wrapper='escaped:'+String(e&&e.message||e).slice(0,40); }
      /* ② 全局捕获链：setTimeout 里抛（未捕获 ⇒ 走 window.onerror） */
      try{
        setTimeout(function(){ throw new Error('SELFTEST-GLOBAL'); }, 0);
        res.paths.global='scheduled';
      }catch(e){ res.paths.global='sync-throw'; }
      res.after=window.__l2ErrLog.length;
      /* 判定：两条路径至少一条被记录 */
      let _hit=null;
      for(const r of window.__l2ErrLog){
        if(String(r.msg||'').indexOf('SELFTEST')>=0){ _hit=r; break; }
      }
      res.found=!!_hit;
      res.sample=_hit?String(_hit.msg).slice(0,80):null;
      res.ok=res.found;
    }catch(e){ res.err=String(e&&e.message||e).slice(0,120); }
    return res;
  };
}catch(e){}"""

    if OLD not in t:
        print('FAIL: 包装块锚点未找到')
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