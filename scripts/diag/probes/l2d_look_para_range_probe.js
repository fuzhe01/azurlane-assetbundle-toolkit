"""量测首屏：header 的 DOM 高度 + look/para_range 取值链（只读，不改页面）。

口径：全部落在 DOM 载荷（getBoundingClientRect / core 参数读数 / 数据文件内容），
      不看样式标签，不看「函数存在」这类状态标签。

用法（wincu 在 gallery 页面内执行）：
  ① 首屏度量：`__l2MeasureHeader()` 由本文件注入前需页面已加载
  ② look 越界：`__l2LookProbe(modelKey, eyeX, eyeY)` 直接驱动 eyeT 并读 core

web 侧片段见文件末尾 PROBE_HEADER / PROBE_LOOK。
"""
import json
import sys

PROBE_HEADER = r"""
(() => {
  const h=document.querySelector('header.main-toolbar');
  if(!h) return {err:'no header'};
  const r=h.getBoundingClientRect(), cs=getComputedStyle(h);
  const rows=new Map();
  [...h.children].forEach(el=>{const b=el.getBoundingClientRect(); if(!b.height) return;
    rows.set(Math.round(b.top), (rows.get(Math.round(b.top))||0)+1);});
  const more=document.getElementById('tMore');
  return {headerH:Math.round(r.height), pad:cs.paddingTop+'/'+cs.paddingBottom,
    gap:cs.rowGap+'/'+cs.gap, rowTops:[...rows.keys()].sort((a,b)=>a-b), rowN:rows.size,
    moreH: more? Math.round(more.getBoundingClientRect().height):null};
})()
"""

PROBE_LOOK = r"""
(async () => {
  const key = window.__l2SkinKey ? window.__l2SkinKey() : '';
  const ranges = window.__MOC3_RANGES || {};
  const rng = (ranges[key] ? (ranges[key].get ? await ranges[key].get(key) : ranges[key]) : null) || {};
  const pr = (window.__L2_PARA_RANGE && window.__L2_PARA_RANGE[key]) || null;
  const eye = window.__eyeT || {x:0,y:0};
  const out = {key, params:{}, para_range:pr!==null, src:rng&&Object.keys(rng).length?'moc3':'none'};
  const tab = (window.__l2LookTableNow ? window.__l2LookTableNow() : []);
  for(const it of tab){
    const p=it.param, f=it.factor;
    let moc3 = rng[p] ? [rng[p].min, rng[p].max] : null;
    let clampedTo = moc3 ? 'moc3' : 'factor';
    if(pr && Array.isArray(pr[p])) { clampedTo = 'para_range'; }
    out.params[p] = {factor:f, moc3, use: clampedTo,
                     wantAtFull: f, willBe: clampedTo==='para_range' ? pr[p]
                              : (moc3 ? [Math.max(-f,moc3[0]), Math.min(f,moc3[1])] : [-f,f])};
  }
  out.eye = {x:eye.x, y:eye.y};
  return out;
})()
"""

if __name__ == '__main__':
    print(PROBE_HEADER)
    print('===' * 10)
    print(PROBE_LOOK)
