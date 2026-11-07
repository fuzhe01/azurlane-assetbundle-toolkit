#!/usr/bin/env python3
"""S492 修 `cutToOtherEnd` 的采样时机：等参数真正稳定后再判。

## 失败明细（S491 打印）
```
range = {mn:-30, hi:30, dv:0, off:0}
costumeValBefore = 0.9296
costumeValAfter  = **28.5199**   ← 目标是 30，但采样时还在 tween 中途
pill             = "项圈 · ParamNeckZ → 30"   ← 产品自己说目标 30
assert.cutToOtherEnd = **false**
其余 4 条全 true
```

## 判定
```
✅ 判据本身正确（它抓到了"没到终点"）
❌ 但采样时机太早：装扮 tween 有过渡（smooth 时长），我在 +700ms 采样时还没到 30
⇒ 修法：**轮询到值稳定**（连续 2 次相同且接近 hi 或 offV），上限 3 秒
   —— 这与 §387 的"等它真的到达"教训同源：
      固定时刻采样没有区分力（时长会变）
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

OLD = """    await t(700);                     /* 让装扮 tween 落地 */"""
NEW = """    /* S492 等装扮 tween **真正稳定**（不做固定时刻采样）
       实证（S491）：+700ms 时 ParamNeckZ=28.5199，目标 30 ⇒ 仍在 tween 中途
       ⇒ 固定时刻采样没有区分力（smooth 时长会变）
       ⇒ 改成：轮询到「连续 2 次相同」，上限 3s；并对 aersasi_3 打印稳定过程 */
    let _stable=null, _prev=null, _sameN=0, _waits=0, _dbg=[];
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


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S492' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: tween wait anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    # 把 _stable 用于 S1.costumeVal（若稳定值拿到，用它；否则用现场读）
    old2 = """        S.costumeVal=null;
        if(S0.costume&&core2){
          try{ S.costumeVal=+core2.getParameterValueById(S0.costume).toFixed(4); }catch(e){}
        }"""
    new2 = """        S.costumeVal=null;
        if(S0.costume&&core2){
          try{ S.costumeVal=+core2.getParameterValueById(S0.costume).toFixed(4); }catch(e){}
        }
        /* S492 若已测到稳定值，优先用它（避免 tween 中途采样） */
        if(_stable!==null) S.costumeVal=_stable;"""
    if old2 in text.replace('\r\n', '\n'):
        text = text.replace(old2.replace('\n', nl), new2.replace('\n', nl), 1)
        print('S1 uses _stable when available')
    else:
        print('WARN: S1 anchor not found')

    # 把 _dbg 写进输出
    old3 = "      idleCount:(S0.idle||[]).length, missing:S0.missing||null,"
    new3 = ("      idleCount:(S0.idle||[]).length, missing:S0.missing||null,\n"
            "      stable:_stable, stableWaits:_waits, valTrace:_dbg.slice(0,15),")
    if old3 in text.replace('\r\n', '\n'):
        text = text.replace(old3.replace('\n', nl), new3.replace('\n', nl), 1)
        print('output includes stable/valTrace')
    else:
        print('WARN: output anchor not found')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')

    # node 语法检查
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
        tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag', 'chk_s492.js')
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