"""盘点我们已实现 vs 缺失的机制（读运行时真实值，不读代码注释）。

## 为什么这么查
用户指出：我们早有「动作驱动参数豁免」，只是命名不同（stateParams / carryParams /
曲线驱动集），不该照抄 SIREN。所以要先证明**哪些已经通了**。

## 判据
逐项读运行时出口的**实际条目数**，不是"函数是否存在"。
"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP

# 一次性读全部机制的运行时规模
PROBE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var out={ok:!!m};
  if(!m) return JSON.stringify(out);
  var cm=m.internalModel.coreModel;

  // ① 状态参数 / carry / 豁免全集（对应 SIREN statePids/carryPids/preservePids）
  var ch=null;
  try{ ch=window.__l2ChainModel?window.__l2ChainModel():null; }catch(e){}
  out.chainModel = !!ch;
  if(ch){
    out.state_params = Object.keys(ch.state_params||{}).length;
    out.switch_params = Object.keys(ch.switch_params||{}).length;
    out.gated_params = Object.keys(ch.gated_params||{}).length;
    out.idle_groups = (ch.idle_groups||[]).length;
    var csc=ch.clip_state_carry||null;
    out.clip_state_carry_clips = csc? Object.keys(csc).length : 0;
    if(csc){
      var one=Object.keys(csc)[0];
      out.carry_sample_clip = one;
      out.carry_sample_n = Object.keys((csc[one]||{}).carry||{}).length;
    }
  }
  // ② 我们的 __l2StateN（stateParams.size 的真实值）
  out.__l2StateN = window.__l2StateN;

  // ③ 曲线驱动集（对应 SIREN drivenIdxOf）
  var cs=window.__l2CurveSetOf?window.__l2CurveSetOf():null;
  if(cs && cs.size!==undefined) out.curveSet_now = cs.size;
  else if(cs) out.curveSet_now = Object.keys(cs).length;
  else out.curveSet_now = 'no exit';
  out.curveSet_commit = (function(){
    try{ var s=window.__l2CommitCurveSet; return s&&s.size!==undefined? s.size:'no'; }catch(e){ return 'ERR'; }
  })();
  // ④ 复位相关
  out.smoothReset = typeof window.__l2SmoothReset;
  out.curve_nature_keys = (function(){
    try{ return window.__l2CurveNatureOf? 'exit':'no'; }catch(e){ return 'ERR'; }
  })();
  // ⑤ 闸门
  out.gate_dbg = typeof window.__l2GateDbg;
  out.gate_info = (function(){ try{ return JSON.stringify(window.__l2GateInfo||null).slice(0,120); }catch(e){ return 'ERR'; } })();
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e)})}})()
"""


def main():
    print('== 机制清单盘点（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        # 等数据加载（motion_chain 64.8MB，需要时间）
        time.sleep(12)
        r = tab.ev(PROBE)
        print()
        try:
            d = json.loads(r or '{}')
        except Exception:
            print('  解析失败:', str(r)[:200])
            return
        if d.get('err'):
            print('  ERR:', d['err'])
            return
        print('  %-26s %s' % ('模型', d.get('ok')))
        print('  %-26s %s' % ('chainModel 就绪', d.get('chainModel')))
        print()
        print('  ── 状态/摆位参数（对应 SIREN statePids/carryPids）──')
        print('  %-26s %s' % ('state_params', d.get('state_params')))
        print('  %-26s %s' % ('switch_params', d.get('switch_params')))
        print('  %-26s %s' % ('gated_params', d.get('gated_params')))
        print('  %-26s %s' % ('idle_groups', d.get('idle_groups')))
        print('  %-26s %s' % ('clip_state_carry 的 clip 数', d.get('clip_state_carry_clips')))
        print('  %-26s %s' % ('  └ 样例 clip', d.get('carry_sample_clip')))
        print('  %-26s %s' % ('  └ 该 clip 的 carry 数', d.get('carry_sample_n')))
        print()
        print('  ── 我们自己的实现（命名不同）──')
        print('  %-26s %s' % ('__l2StateN（豁免全集）', d.get('__l2StateN')))
        print('  %-26s %s' % ('曲线驱动集 当前', d.get('curveSet_now')))
        print('  %-26s %s' % ('曲线驱动集 提交时', d.get('curveSet_commit')))
        print()
        print('  ── 复位与闸门 ──')
        print('  %-26s %s' % ('__l2SmoothReset', d.get('smoothReset')))
        print('  %-26s %s' % ('__l2CurveNatureOf', d.get('curve_nature_keys')))
        print('  %-26s %s' % ('__l2GateDbg', d.get('gate_dbg')))
        print('  %-26s %s' % ('__l2GateInfo', d.get('gate_info')))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
