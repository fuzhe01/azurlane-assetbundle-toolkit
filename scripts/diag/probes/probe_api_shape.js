#!/usr/bin/env node
/** probe_api_shape.js — 6.6 静态探针：打印模块真实 API 形状（供写测试前确认） */
'use strict';
const path = require('path');
const { createSandbox, loadModules, MODULES } = require(path.join(__dirname, 'l2d_sim.js'));

const sandbox = createSandbox({});
loadModules(sandbox, MODULES);

const targets = ['L2DTypeJudge', 'L2DRelation', 'L2DTrigger'];
for (const ns of targets) {
  const m = sandbox[ns] || (sandbox.window && sandbox.window[ns]);
  console.log('=== ' + ns + ' ===');
  if (!m) { console.log('  MISSING'); continue; }
  console.log('  keys:', Object.keys(m).join(','));
  for (const k of Object.keys(m)) {
    if (typeof m[k] === 'function' && k !== '_version') {
      const inst = (() => {
        try { return m[k]({}); } catch (e) { return null; }
      })();
      if (inst && typeof inst === 'object') {
        console.log('  ' + k + '() -> {' + Object.keys(inst).join(',') + '}');
      } else {
        console.log('  ' + k + '() -> ' + (inst === null ? 'null/throw' : typeof inst));
      }
    }
  }
  console.log('');
}
