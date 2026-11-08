#!/usr/bin/env python3
"""S704 给「静默失败」加结构性护栏：全局错误记录器 + 关键监听器包日志。

## 为什么（根因③）
```
S701 实测：产品里**空 catch 共 404 处**，其中 onUp 作用域内 27 处
⇒ 任何 TypeError / ReferenceError 都会被静默吞掉
⇒ 症状 = "点了没反应"，看起来像"功能没做"，而不是"代码抛错"
⇒ 我在 S651→S665 上浪费 5 轮，就是因为**没有任何报错**
```

## 护栏（三层，缺一不可）
```
① `window.__l2ErrLog` 数组 + 记录函数（带时间/来源/消息/栈）
② `window.onerror` + `unhandledrejection` 捕获未处理异常
③ **关键监听器**（pointerup/pointerdown）包一层 try/catch 并写日志
   ⇒ 即使内部某个空 catch 吞了，外层也会留痕
```
⇒ 判据：改完后"某处抛错"必须能在 `__l2ErrLog` 里查到，而不是无声无息
"""
import hashlib
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S704' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 在 wrap.addEventListener('pointerdown', onDown) 之前插入记录器 + 包装
    m = re.search(r"( *)wrap\.addEventListener\('pointerdown',\s*onDown\);\n", t)
    if not m:
        print('FAIL: pointerdown 注册点未找到')
        return 1
    indent = m.group(1)
    line = m.group(0)

    GUARD = '''/* ═══ 🔴 S704 「静默失败」结构性护栏（根因③）═══
   ## 为什么（S701 实测）
   ```
   产品里**空 catch 共 404 处**，其中 onUp 作用域内 27 处
   ⇒ 任何 TypeError / ReferenceError 都被静默吞掉
   ⇒ 症状 = "点了没反应"，看起来像"功能没做"，不像"代码抛错"
   ⇒ 我在 S651→S665 上浪费 5 轮，因为**没有任何报错**
   ```
   ## 三层护栏
   ```
   ① __l2ErrLog 记录函数（带时间 / 来源 / 消息 / 栈）
   ② window.onerror + unhandledrejection 捕获未处理异常
   ③ pointerdown / pointerup 包一层 try/catch 并写日志
      ⇒ 即使内部空 catch 吞了，外层也留痕
   ``` */
try{
  if(!window.__l2ErrLog){
    window.__l2ErrLog=[];
    window.__l2ErrRec=function(src,err){
      try{
        window.__l2ErrLog.push({
          t:Date.now(), src:String(src),
          msg:String((err&&(err.message||err))||'').slice(0,300),
          stack:String((err&&err.stack)||'').slice(0,500)
        });
        if(window.__l2ErrLog.length>200) window.__l2ErrLog.shift();
      }catch(e){}
    };
    window.addEventListener('error',function(ev){
      window.__l2ErrRec('window.onerror', ev.error||ev.message||ev);
    },true);
    window.addEventListener('unhandledrejection',function(ev){
      window.__l2ErrRec('unhandledrejection', ev.reason);
    });
  }
}catch(e){}
/* 包装关键监听器：任何异常都留痕（不改变行为，只在 catch 时记录） */
const _wrapL2=function(fn,nm){
  if(typeof fn!=='function') return fn;
  const w=function(){
    try{ return fn.apply(this,arguments); }
    catch(e){ try{ window.__l2ErrRec&&window.__l2ErrRec(nm,e); }catch(e2){} }
  };
  w.__l2Wrapped=nm;
  return w;
};
try{
  const _onDownW=_wrapL2(onDown,'onDown');
  const _onUpW=_wrapL2(onUp,'onUp');
  if(typeof onMove==='function'){ /* onMove 在别处注册，这里只处理下面两个 */ }
  window.__l2WrappedUp=_onUpW;
'''

    t = t[:m.start()] + GUARD + line.replace('onDown)', '_onDownW)') + t[m.end():]

    # ② 把 pointerup 注册也换成包装版
    t2, n2 = re.subn(r"window\.addEventListener\('pointerup',\s*onUp\)",
                     "window.addEventListener('pointerup', _onUpW||onUp)", t)
    if n2:
        t = t2
        print('  ✅ pointerup 已换成包装版')
    else:
        print('  ⚠️ pointerup 注册点未找到（保留原样）')
    # 关闭 GUARD 的 try 块
    t = t.replace("  window.__l2WrappedUp=_onUpW;\n",
                  "  window.__l2WrappedUp=_onUpW;\n}catch(e){}\n", 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())