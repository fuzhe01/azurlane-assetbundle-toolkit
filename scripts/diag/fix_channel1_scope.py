#!/usr/bin/env python3
"""S586 修缺陷 3：通道 1（ON_ACTION_PLAY）不该被 `if(idleSet.has(g))` 包住。

## 决定性证据
```
控制流：
  4296 try{
  4297   if(idleSet.has(g)){              ← ★ 只有待机组才进
  4321     try{ _listenerApplyFor(1, _ctxP); ... }
  4330   }
  4331 }catch(e){}

⇒ `touch_drag3`（非待机组）⇒ 通道 1 永不发
⇒ 而真源注释（L4312）自己写「ON_ACTION_PLAY = 1 ← 动作播放 **★ 每次 play 都发**」
⇒ 那 42 条 type=1 的 listener 行里，非待机组那部分**仍收不到事件**
```

## 修法
```
· 通道 1（PLAY）⇒ 移到 `if(idleSet.has(g))` **之外**，仍在本 try 块内
  ⇒ 每次 play 都发
· 通道 3（CHANGE_IDLE）⇒ **保留在 if 内**（真源语义：只在待机组变化时发）
· 两者共用同一个 `_ctxP`
· 顺序：先发通道 1（无条件），再在 if 内发通道 3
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
    if 'S586' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 先删掉 if 内的通道 1+3 发送块（保留注释）
    OLD_INNER = """            try{
              if(typeof _listenerApplyFor==='function'){
                const _ctxP={actionName:String(g||''),
                             idle:_idleVariantNo(g),
                             draw:'', param:null};
                _listenerApplyFor(1, _ctxP);
                if(_idleChange) _listenerApplyFor(3, _ctxP);
              }
            }catch(e){}"""
    NEW_INNER = """            /* S586 通道 1 已移到 `if(idleSet.has(g))` **之外**（每次 play 都发）；
               这里只保留通道 3（CHANGE_IDLE，只在待机组变化时发）。 */
            try{
              if(_idleChange && typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      draw:'', param:null});
              }
            }catch(e){}"""
    if OLD_INNER not in t:
        print('FAIL: inner anchor not found')
        return 1
    t = t.replace(OLD_INNER, NEW_INNER, 1)

    # ② 在 if 块之后（`        }catch(e){}` 那一行是 L4331）插入通道 1
    OLD_OUTER = """        }catch(e){}
        /* 切到待机组时重算呼吸层（idle9 自身无呼吸通道，需要运行时呼吸才有摆动） */"""
    NEW_OUTER = """        }catch(e){}
        /* ═══ 🔴 S586 通道 1（ON_ACTION_PLAY）**每次 play 都发** ═══
           ## 缺陷（本轮定位）
           ```
           原来通道 1 被 `if(idleSet.has(g))` 包住
           ⇒ `touch_drag3` 等**非待机组**永远收不到 PLAY 事件
           ⇒ 那 42 条 type=1 的 listener 行里，非待机组那部分仍收不到
           ⇒ 而真源注释自己写「ON_ACTION_PLAY = 1 ← 动作播放 ★ **每次 play 都发**」
           ```
           ## 为什么放这里
           ```
           在 if 块之后 ⇒ 无条件发；仍在 play() 内 ⇒ 时机是"组切换已成功"
           （上面 try 块完成即视为成功，失败路径已在更早处 return false）
           ```
           通道 3（CHANGE_IDLE）仍留在 if 内 —— 真源语义是"待机组变化时"。 */
        try{
          if(typeof _listenerApplyFor==='function'){
            _listenerApplyFor(1, {actionName:String(g||''),
                                  idle:_idleVariantNo(g),
                                  draw:'', param:null});
          }
        }catch(e){}
        /* 切到待机组时重算呼吸层（idle9 自身无呼吸通道，需要运行时呼吸才有摆动） */"""
    if OLD_OUTER not in t:
        print('FAIL: outer anchor not found')
        return 1
    t = t.replace(OLD_OUTER, NEW_OUTER, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())