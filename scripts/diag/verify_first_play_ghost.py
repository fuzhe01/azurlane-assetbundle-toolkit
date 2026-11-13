#!/usr/bin/env python3
"""验证「首播残影 / 首播状态不对」是否仍然存在（feiteliekaer_4）。

## 用户报的现象
「某些动作第一次播的时候有残影，第一次播放时好像不是初始状态或者满好感度状态」

## 判据设计（读载荷，不读状态标签）
残影的本质 = **同一个动作，首次播与二次播的画面不同**。
若不同，说明「首播前的参数基线」不干净。

```
① 记录 A = 从干净 idle 播 touch_drag20 期间第 N 帧的 §drawable opacity§ 快照
② 播完 → 回 idle → 再播同动作，记录 B
③ 逐 drawable 比较 A 与 B：
     完全相同 ⇒ 无残影
     有差异   ⇒ 有残影，且差异 drawable 的编号可定位
④ 阴性对照：同一动作连播两次（中间不换任何状态），A 与 B 必须相同
   （若阴性也不同 ⇒ 是渲染随机性/采样时序，不是残影）
```

## 加分：定位「残影载体」
对差异 drawable，取它的顶点/opacity 在**首播前**与**二播前**的值，
看是不是首播前就有非 0 残留。
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = os.environ.get('M', 'feiteliekaer_4')
ACT = os.environ.get('ACT', 'touch_drag20')


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def snap(pg):
    """当前全部 drawable 的 opacity + 前 4 个顶点（区分形状变化）。"""
    return jl(pg.ev("""(()=>{try{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const n=c.getDrawableCount(); const o=[];
      for(let i=0;i<n;i++){
        let op=null,v=null;
        try{ op=+c.getDrawableOpacity(i).toFixed(4); }catch(e){}
        try{ const p=c.getDrawableVertexPositions(i);
             if(p&&p.length>=8) v=[+p[0].toFixed(2),+p[1].toFixed(2),
                                   +p[4].toFixed(2),+p[5].toFixed(2)]; }catch(e){}
        o.push([op,v]);
      }
      return JSON.stringify({n:n, o:o});
    }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})


def play(pg, g, wait=1.0):
    pg.ev("window.__l2play&&window.__l2play('idle')")
    time.sleep(0.7)
    if g and g != 'idle':
        pg.ev("window.__l2play&&window.__l2play('%s')" % g)
    time.sleep(wait)


def diff_snap(a, b):
    """返回 (opacity 差异列表, 顶点差异列表)"""
    oa, ob = a.get('o') or [], b.get('o') or []
    dop, dver = [], []
    for i in range(min(len(oa), len(ob))):
        pa, pb = oa[i], ob[i]
        if not pa or not pb:
            continue
        if pa[0] is not None and pb[0] is not None and abs(pa[0] - pb[0]) > 1e-3:
            dop.append((i, pa[0], pb[0]))
        va, vb = pa[1], pb[1]
        if va and vb and any(abs(x - y) > 0.5 for x, y in zip(va, vb)):
            dver.append((i, va, vb))
    return dop, dver


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='ghost')
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                ok = True
                break
        if not ok:
            print('⊘ 未就绪')
            return 3
        time.sleep(3.5)

        print('模型 %s  动作 %s' % (MODEL, ACT))

        # ── ④ 阴性先行：连播两次（中间仅回 idle），两次快照必须相同
        print()
        print('=== ④ 阴性对照：同一动作连播两次的快照差异（期望≈0）===')
        play(pg, ACT, 1.0)
        s1 = snap(pg)
        play(pg, ACT, 1.0)
        s2 = snap(pg)
        n_dop1, n_ver1 = diff_snap(s1, s2)
        print('  opacity 差异 %d 个 ｜ 顶点差异 %d 个' % (len(n_dop1), len(n_ver1)))
        print('  样例: %s' % (n_dop1[:5] or '（无）'))
        neg_ok = (len(n_dop1) <= 2 and len(n_ver1) <= 2)
        print('  ⇒ 阴性 %s（差异应≈0，否则说明采样有随机性，后续结论不可信）'
              % ('PASS' if neg_ok else 'FAIL'))

        # ── ① 首播 vs 二播
        # ⚠️ 采样时机必须是「动作本身的固定相位」，不能是「播后固定秒数」——
        #    idle/动作是循环动画，固定 sleep 会取到不同相位 ⇒ 顶点差异全是指令相位差，
        #    与残影无关（本轮实测：drawable[0].x 121.85 vs 127.14，是 X 平移，无参数能产生
        #    ⇒ 只能是动画相位；且连播两次的阴性也有 2 个顶点差异，量级同源）。
        #    改法：**播到动作首帧**（play 后立刻取，此时曲线尚未推进）再比较。
        print()
        print('=== ① 首播 vs 二播（取动作首帧，消除相位差）===')
        play(pg, 'idle', 1.0)
        pg.ev("window.__l2play&&window.__l2play('%s')" % ACT)
        time.sleep(0.05)          # 只等一帧
        first = snap(pg)

        play(pg, 'idle', 1.0)
        pg.ev("window.__l2play&&window.__l2play('%s')" % ACT)
        time.sleep(0.05)          # 同样只等一帧
        second = snap(pg)

        d_dop, d_ver = diff_snap(first, second)
        print('  opacity 差异 %d 个 ｜ 顶点差异 %d 个'
              % (len(d_dop), len(d_ver)))
        for i, a, b in d_dop[:8]:
            print('    drawable[%4d] opacity  first=%.4f  second=%.4f' % (i, a, b))
        for i, a, b in d_ver[:6]:
            print('    drawable[%4d] vertex   first=%s  second=%s' % (i, a, b))

        # ── 加分：差异 drawable 在「播前」的残留
        print()
        print('=== 加分：首播前 vs 二播前 的基线（残影载体残留）===')
        play(pg, 'idle', 1.5)
        base_first = snap(pg)
        play(pg, ACT, 1.0)
        play(pg, 'idle', 1.5)
        base_second = snap(pg)
        b_dop, b_ver = diff_snap(base_first, base_second)
        print('  播前 opacity 差异 %d 个 ｜ 顶点差异 %d 个'
              % (len(b_dop), len(b_ver)))
        for i, a, b in b_dop[:8]:
            print('    drawable[%4d] baseline first=%.4f  second=%.4f' % (i, a, b))

        print()
        print('=' * 74)
        ghost = (len(d_dop) > 2 or len(d_ver) > 2)
        print('  ① 首播 vs 二播差异: %d/%d ⇒ %s'
              % (len(d_dop), len(d_ver),
                 '★ 存在首播差异（残影/状态不同）' if ghost else '无差异（已自愈）'))
        print('  ② 播前基线差异:     %d/%d' % (len(b_dop), len(b_ver)))
        print('  ④ 阴性对照:         %s' % ('PASS' if neg_ok else 'FAIL'))
        if not neg_ok:
            print('  ⚠️ 阴性未过 ⇒ 上面的差异可能是采样随机性，结论不可信')

        out = os.path.join(ROOT, '.diag', 'f4_ghost.json')
        json.dump({'model': MODEL, 'act': ACT,
                   'first_vs_second': {'op': d_dop[:30], 'vertex': d_ver[:30]},
                   'baseline': {'op': b_dop[:30], 'vertex': b_ver[:30]},
                   'negctl': {'op': n_dop1[:10], 'vertex': n_ver1[:10]},
                   'neg_ok': neg_ok, 'ghost': ghost},
                  io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
