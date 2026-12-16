# -*- coding: utf-8 -*-
"""方案②单测：l2d_state_store.js 容器的 owner/归位语义（node 直接跑）。

关键验收链（对应"重置后播动作符纸复活"整类 bug）：
  1 grant 授予 owner 后 getOwned 读得到，ownedEntries 有条目（写回层能写）
  2 reset 后 owner 清空：getOwned 读不到、ownedEntries 空
  3 重置后即使有人 set(value=1) 但没 grant（无 owner），getOwned 仍读不到
    ⇒ 残留 capture/play(lastGroup) 无法让符纸复活
  4 重新 grant（用户再点符纸）才恢复
  5 镜像 window.__l2StateOwners 同步（兼容旧验收脚本）
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / "gallery_src" / "l2d_state_store.js"

NODE_SCRIPT = r"""
const assert = require('assert');
const M = require(process.argv[1]);
const mk = () => M.createStateStore({startValueFor:(model,p)=>0});
const out = [];
function t(name, fn){ try{ fn(); out.push({name, ok:true}); }catch(e){ out.push({name, ok:false, err:String(e&&e.message||e)}); } }

t('1 grant后 getOwned/ownedEntries 可见', () => {
  const s = mk();
  assert.strictEqual(s.grant('m','Param162',1,'touch_drag8','play'), true);
  assert.strictEqual(s.getOwned('m','Param162',0), 1);
  assert.strictEqual(s.get('m','Param162',0), 1);
  assert.deepStrictEqual(s.ownedEntries('m'), [['Param162',1]]);
  assert.strictEqual(s.ownerOf('m','Param162'), 'touch_drag8');
});

t('2 reset后 owner清空, getOwned读不到, ownedEntries空', () => {
  const s = mk();
  s.grant('m','Param162',1,'touch_drag8','play');
  s.grant('m','Param163',1,'touch_drag7','play');
  assert.strictEqual(s.reset('m'), 2);
  assert.strictEqual(s.getOwned('m','Param162',0), 0);
  assert.strictEqual(s.get('m','Param162',0), 0);  // value 归位到 startValue
  assert.strictEqual(s.ownerOf('m','Param162'), null);
  assert.deepStrictEqual(s.ownedEntries('m'), []);
});

t('3 重置后只set不带owner -> getOwned仍读不到(治复活)', () => {
  const s = mk();
  s.grant('m','Param162',1,'touch_drag8','play');
  s.reset('m');
  s.set('m','Param162',1,'residual_capture');   // 残留 capture 写值但无 owner
  assert.strictEqual(s.get('m','Param162',0), 1);      // value 被写
  assert.strictEqual(s.getOwned('m','Param162',0), 0); // 但无主人 => 写回层不认
  assert.deepStrictEqual(s.ownedEntries('m'), []);
});

t('4 重新grant才恢复', () => {
  const s = mk();
  s.grant('m','Param162',1,'touch_drag8','play');
  s.reset('m');
  assert.strictEqual(s.getOwned('m','Param162',0), 0);
  s.grant('m','Param162',1,'touch_drag8','play');
  assert.strictEqual(s.getOwned('m','Param162',0), 1);
  assert.deepStrictEqual(s.ownedEntries('m'), [['Param162',1]]);
});

t('5 镜像 window.__l2StateOwners 同步+清空', () => {
  global.window = global.window || {};
  const s = mk();
  s.grant('m','Param164',1,'touch_drag8','play');
  assert.strictEqual(global.window.__l2StateOwners.m.Param164, 1);
  s.reset('m');
  assert.strictEqual(global.window.__l2StateOwners.m.Param164, undefined);
});

t('6 非法输入不写', () => {
  const s = mk();
  assert.strictEqual(s.grant('m','',1,'x'), false);
  assert.strictEqual(s.grant('m','p',NaN,'x'), false);
  assert.strictEqual(s.set('','p',1), false);
});

console.log(JSON.stringify(out));
"""

def main():
    if not MOD.exists():
        print(f"FAIL 模块不存在: {MOD}")
        return 2
    p = subprocess.run(["node", "-e", NODE_SCRIPT, str(MOD)],
                       capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        print("FAIL node 退出码", p.returncode)
        print(p.stderr[:4000])
        return 1
    try:
        results = json.loads(p.stdout.strip())
    except Exception as e:
        print("FAIL 解析失败:", e)
        print(p.stdout[:2000])
        return 1
    bad = [r for r in results if not r["ok"]]
    for r in results:
        print(f"[{'PASS' if r['ok'] else 'FAIL'}] {r['name']}" + (f" <- {r.get('err','')}" if not r['ok'] else ""))
    print(f"\n合计 {len(results)} 项，失败 {len(bad)} 项")
    return 0 if not bad else 1

if __name__ == "__main__":
    sys.exit(main())
