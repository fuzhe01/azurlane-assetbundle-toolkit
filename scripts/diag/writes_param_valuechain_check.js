/* 6.6 取值链取证：写回层接入 writesParam() 前的误杀风险检查。
 * 打印 l2d_behavior 的 stateParams 每项结构 + writesParam 判定，
 * 确认心形/唇印(ButtHeart1/KissShow 等 state_sets 参数)不会被白名单误杀。
 * 用法: node scripts/diag/writes_param_valuechain_check.js [model]
 */
'use strict';
const fs = require('fs');
const path = require('path');
const Flag = require('../../gallery_src/l2d_param_flag.js');

const model = process.argv[2] || 'ougen_8';
const root = path.resolve(__dirname, '../..');
const file = path.join(root, 'Output', 'gallery_v2', 'l2d_behavior', model + '.json');
if (!fs.existsSync(file)) { console.error('缺行为文件: ' + file); process.exit(2); }
const beh = JSON.parse(fs.readFileSync(file, 'utf8'));
const sp = beh.stateParams || {};
console.log('模型=' + model + '  stateParams 数=' + Object.keys(sp).length);
console.log('--- 每项的 writesParam 判定 ---');
for (const pn of Object.keys(sp)) {
  const row = sp[pn] || {};
  const ev = row.endValues;
  const verdict = Flag.writesParam({
    type: row.type, actionTriggerType: row.actionTriggerType,
    origin: row.origin, endValues: ev, writtenBy: row.writtenBy,
  });
  console.log(JSON.stringify({
    param: pn,
    keys: Object.keys(row),
    origin: row.origin || null,
    type: (row.type !== undefined ? row.type : row.actionTriggerType) ?? null,
    endValuesKeys: ev && typeof ev === 'object' ? Object.keys(ev) : [],
    writtenBy: row.writtenBy || [],
    writesParam: verdict,
  }));
}
console.log('--- 结论 ---');
const allPass = Object.keys(sp).every(pn => Flag.writesParam(sp[pn] || {}));
const anyFail = Object.keys(sp).filter(pn => !Flag.writesParam(sp[pn] || {}));
console.log('全部 stateParams 均 writesParam=true ? ' + allPass);
if (anyFail.length) console.log('会被白名单挡掉的参数(有则写回层接入会误杀): ' + anyFail.join(','));
