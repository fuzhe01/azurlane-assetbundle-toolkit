#!/usr/bin/env python3
"""S734 实现 Q2 判 (c)：只对「单行」二元组启用平滑（按 (模型, 参数) 判）。

## 数据依据（S733 实测）
```
按 (模型, 参数) 二元组：
  单行 1372（99.9%）/ 多行 1（0.1%，qiershazhi_2 的 touch_drag1 [100,200]）
只按参数名判：多值参数名 46 个（12.2%）⇒ **会整批误排**
⇒ 必须按二元组 ⇒ (c) 覆盖率 99.9%
```

## 审核的理由（比我的硬）
```
touch_drag1 有 12 个 smooth 值（10~3000，跨度 300 倍）
⇒ 取错行行为差 300 倍 ⇒ (b) 取最小/最大都不对
⇒ (c) 只对单行启用是风险最小的降级
```

## 实现
```
`_smDurOf(pid)` 里先判「该 (model, param) 是否单行」：
  多行 ⇒ return 0（**不启用平滑**，保持现状）
⇒ 默认就安全（不需要额外白名单配置）
⇒ 另加 `__l2SmoothAllowMulti`（默认 false）供将来 (a) 方案落地后放开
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
    if 'S734' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """      try{
        const rows=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];
        for(const r of rows){
          if(String(r.param||'')===String(pid)) return +r.smooth||0;
        }
      }catch(e){} return 0; };"""

    NEW = """      try{
        const rows=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];
        /* ═══ 🔴 S734 Q2 判 (c)：只对「单行」二元组启用平滑 ═══
           ## 数据依据（S733 实测，按 (模型, 参数) 二元组）
           ```
           单行 1372（99.9%）/ 多行 **1**（0.1%，qiershazhi_2 的 touch_drag1 [100,200]）
           只按参数名判：多值参数名 46 个（12.2%）⇒ **会整批误排**
           ⇒ 必须按 **(模型, 参数)** 二元组判（不是只按参数名）
           ```
           ## 为什么多行不能用（审核的理由，比我的硬）
           ```
           touch_drag1 有 12 个 smooth 值（10/20/35/50/75/80/100/150/180/200/700/3000）
           ⇒ 跨度 **300 倍** ⇒ 取错行行为差 300 倍
           ⇒ (b) 取最小/最大 **两种都不对**（真源是"哪行触发用哪行的值"）
           ⇒ (c) 只对单行启用 = 风险最小的降级（多行保持现状，不比现在更差）
           ```
           ## 将来做 (a) 方案（put 加"来源行"参数）后可放开
           ```
           window.__l2SmoothAllowMulti = true ⇒ 允许对多行参数启用
           （默认 false；(a) 落地前不要开） */
        const _allowMulti=!!window.__l2SmoothAllowMulti;
        const _same=[];
        for(const r of rows){
          if(String(r.param||'')!==String(pid)) continue;
          const s=+r.smooth||0;
          if(s>0) _same.push(s);
        }
        if(!_same.length) return 0;
        if(!_allowMulti){
          /* 该 (模型, 参数) 内 smooth 必须唯一 ⇒ 否则是多行 ⇒ 不启用 */
          const _u=new Set(_same);
          if(_u.size>1){
            try{
              if(!window.__l2SmoothMultiSkip) window.__l2SmoothMultiSkip={};
              window.__l2SmoothMultiSkip[pid]=
                (window.__l2SmoothMultiSkip[pid]||0)+1;
            }catch(e){}
            return 0;
          }
          return _same[0];
        }
        return _same[0];   /* allowMulti：取第一条（近似，仅供 (a) 落地前试验） */
      }catch(e){} return 0; };"""

    if OLD not in t:
        print('FAIL: _smDurOf 锚点未找到')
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