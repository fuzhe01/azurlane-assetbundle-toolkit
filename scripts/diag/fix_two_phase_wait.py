#!/usr/bin/env python3
"""S493 修稳定判据的致命缺陷：`valTrace=[0.5546,0.5546,0.5546]` 一路不变。

## 缺陷（我引入的）
```
S492 的循环：从**点击前**就开始轮询；
  起点值 0.5546 连续 3 次相同 ⇒ 立刻判 "stable=0.5546"（stableWaits=400）
⇒ 根本没等点击后的变化 ⇒ paramChanged=false、cutToOtherEnd=false
⇒ **判据把"没变化"当成"已稳定"** —— 这是"稳定判定"的经典误用
```

## 正确顺序（两段式）
```
① **先等它变化**：轮询到 |v - v0| > 0.5（确认点击真的生效），上限 3s
   · 超时仍无变化 ⇒ paramChanged=false（这才是真失败）
② **再等它稳定**：轮询到连续 2 次相同，上限 3s
⇒ 两段都有超时，且**顺序不能颠倒**
```
## 与 §387 教训同源
```
「等它真的到达」而不是「固定时刻采样」——但"等到达"前面必须先确认"它开始动了"
⇒ 否则"没动"会被误判成"已到达"
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
Q3 = chr(34) * 3

OLD = """    let _stable=null, _prev=null, _sameN=0, _waits=0, _dbg=[];
    if(S0.costume){
      try{
        const cw=window.__l2CoreRef();
        for(let q=0;q<15;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_prev!==null && Math.abs(v-_prev)<0.01){ _sameN++; if(_sameN>=2){ _stable=v; break; } }
          else { _sameN=0; }
          _prev=v;
          await t(200); _waits+=200;
        }
      }catch(e){}
    } else { await t(700); }"""

NEW = """    /* ═══ S493 两段式：先等「真的变了」，再等「稳定」═══
       ## 我上一版的致命缺陷（实测）
       ```
       valTrace=[0.5546, 0.5546, 0.5546]  stableWaits=400
       ⇒ 从**点击前**就轮询，起点值连续相同 ⇒ 立刻判 "已稳定"
       ⇒ 把"没变化"当成"已稳定" ⇒ paramChanged=false（误判为产品没反应）
       ```
       ## 正确顺序（颠倒就是 bug）
       ```
       ① 先等变化：|v - v0| > 0.5（确认点击生效），上限 3s
          超时仍无变化 ⇒ 真失败（paramChanged=false）
       ② 再等稳定：连续 2 次相同，上限 3s
       ```
       ## 与 §387 同源
       「等它真的到达」前面必须先确认「它开始动了」，
       否则"没动"会被误判成"已到达"。 */
    let _stable=null, _moved=false, _waits=0, _dbg=[];
    if(S0.costume){
      try{
        const cw=window.__l2CoreRef();
        const _v0=(S0.costumeVal===null)? null : S0.costumeVal;
        /* ① 先等变化 */
        for(let q=0;q<15;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_v0!==null && Math.abs(v-_v0)>0.5){ _moved=true; break; }
          await t(200); _waits+=200;
        }
        /* ② 再等稳定（仅在确实变化之后） */
        if(_moved){
          let _prev=null, _sameN=0;
          for(let q=0;q<20;q++){
            const v=+cw.getParameterValueById(S0.costume).toFixed(4);
            _dbg.push(v);
            if(_prev!==null && Math.abs(v-_prev)<0.01){
              _sameN++;
              if(_sameN>=2){ _stable=v; break; }
            } else { _sameN=0; }
            _prev=v;
            await t(150); _waits+=150;
          }
        }
      }catch(e){}
    } else { await t(700); }"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S493' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: stable block anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    # 输出加 _moved
    old2 = "      stable:_stable, stableWaits:_waits, valTrace:_dbg.slice(0,15),"
    new2 = ("      stable:_stable, moved:_moved, stableWaits:_waits,\n"
            "      valTrace:_dbg.slice(0,20),")
    if old2 in text.replace('\r\n', '\n'):
        text = text.replace(old2.replace('\n', nl), new2.replace('\n', nl), 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK two-phase wait')

    lines = text.split(nl)
    a = b = None
    for i, l in enumerate(lines):
        if 'JS = r' in l and Q3 in l:
            a = i
            break
    for j in range((a or 0) + 1, len(lines)):
        if Q3 in lines[j]:
            b = j
            break
    if a is not None and b is not None:
        js = lines[a].split(Q3, 1)[1] + '\n' + '\n'.join(lines[a + 1:b])
        tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag', 'chk_s493.js')
        io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
        r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=90,
                           creationflags=0x08000000)
        print('node --check: %s' % ('✅' if r.returncode == 0 else '❌'))
        if r.returncode != 0:
            print((r.stderr or '')[:600])
            return 3
        try:
            os.remove(tmp)
        except OSError:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())