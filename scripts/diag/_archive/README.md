# scripts/diag/_archive/ — 已归档的孤立诊断脚本

> **归档 ≠ 删除**。这些脚本经 `git mv` 迁入此处，git 历史完整保留（`git log --follow` 可追溯）。
>
> 迁入判据（2026-11-06 复算；判定器 `scripts/diag/find_orphan_scripts.py`）：
>
> ① 不出现在 `wf16_regression.py` 的 15 步 STEPS；
> ② 不被 `scripts/` 下**任何**代码文件引用（含 `scripts/diag/` 内部互引）；
> ③ 不被 `docs/**/*.md`（含 `archive/`）、`.agents/skills/**/*.md`、`PROJECT_STATUS.md` / `AGENTS.md` / `README.md` 引用。
>
> ⇒ 三条全中才算孤立。**"曾经做过什么取证"仍可检索**：下表每行取该脚本自身的 docstring 首行。
> 需要复用某个脚本时直接 `git mv` 搬回 `scripts/diag/` 即可（它在 `sys.path` 之外，靠路径调用）。

共 **376** 个脚本。

| # | 脚本 | 曾做什么（docstring 首行） |
|---|---|---|
| 1 | `ab_const_vs_streamed.py` | 决定性 A/B：把 ougen_8 的 motion 退回「补 ConstantClip 之前」的版本，看鞋是否出现。 |
| 2 | `ab_default_state.py` | 对照两站「刚打开、不主动播任何动作」时的默认画面。 |
| 3 | `ab_multiframe.py` | 多帧稳定性对比：排除「恰好两帧不同」的时序干扰，锁定稳定差异。 |
| 4 | `ab_near_full_opacity.py` | 追查可见 drawable 差 1 个（旧 313 / 新 312）与 #62 opacity 0.968→1.000。 |
| 5 | `ab_right_hand_diff.py` | 右手/左脚消失：新旧画廊逐 drawable 对账（按 Id 对齐，同时采 opacity 与 vis）。 |
| 6 | `ab_shot_one.py` | A/B：EMIT_CONST 产物 vs 仅 streamed 产物，看「鞋是否可见」。 |
| 7 | `actionfor_verify.py` | 直接验证 `actionFor` 的区间选择逻辑（不依赖点击几何）。 |
| 8 | `add_const_equivs.py` | 把 live2dconst 族已核实成立的等价写入映射表（6 条 port + 2 条 skip）。 |
| 9 | `apply_fake_ports.py` | A 步执行：按逐条判定修正映射（区分「真实现但 impl 写错」与「出口冒充」）。 |
| 10 | `asset_coverage_census.py` | 全资产提取状态盘点：哪些源包已提、哪些还是空白。 |
| 11 | `audit_macro.py` | 宏观体检：找出「应该全局修、我却一个个修」的结构性问题。 |
| 12 | `audit_map_layer1c.py` | 第 1 层收尾：把「API 级等价 / 诊断出口代理」逐条判定。 |
| 13 | `audit_map_layer2b.py` | 第 2 层收紧：用**定义位置所在的作用域**判定时机，不用 ±900 字符窗口。 |
| 14 | `audit_map_layer2c.py` | 第 2 层最终版：判「是否真的被每帧钩子调用」。 |
| 15 | `audit_override_driven.py` | 量化：`kind_override`（parameter 撞动作组名）里，有多少行**其实驱动了可见件**。 |
| 16 | `audit_param_range.py` | 核实：`ougen_8` 自己有没有 `parameter_range`（按播放前参数选动画的真源机制）。 |
| 17 | `audit_real_gaps.py` | 真实缺口汇总（**唯一口径**：直接读 `l2d_name_map.json` + 清单，不再硬编码）。 |
| 18 | `b0_verify.py` | b0_verify.py — B0 全量重导后的完整性验证（只读）。 |
| 19 | `b_impact_audit.py` | B 阶段的 R1 影响面盘点：把「6px」改成真源「30px + 0.5s」会影响什么。 |
| 20 | `backdrop_filter_stall_ab.py` | 第十三层取证（产品缺陷定根因）：`backdrop-filter`（毛玻璃）在每帧变化的 WebGL 背景上重算。 |
| 21 | `bare_moc3_repeat.py` | bare_moc3_repeat.py — 不经页面、不经渲染，直接 fromMoc + update() 重复 N 次。 |
| 22 | `beginframe_starvation_diag.py` | 第八层取证：主线程**空闲 72.6%** 却只有 1fps ⇒ 帧根本没被发出来（BeginFrame 被饿死）， |
| 23 | `bisect_part_vanish.py` | 按提交二分「部件消失」的引入点：只换页面（index.html），数据固定用当前可用版本。 |
| 24 | `bisect_syntax.py` | 二分定位主 script 块里的语法错误行。 |
| 25 | `c2_hitarea_gap_fix.py` | c2_hitarea_gap_fix.py — C2：把「真源有区但 model3 漏登记」的区补回产物。 |
| 26 | `c3c4_sot_hunt.py` | c3c4_sot_hunt.py — 从游戏数据里找 C3/C4 的答案（只读）。 |
| 27 | `c4_coord_audit.py` | C4 坐标空间审计：`getDrawableVertexPositions` 的单位到底是什么，与画布怎么换算。 |
| 28 | `c4_env_check.py` | 检查 index.json 与 gallery 的接线状态（C4 落地前的环境确认）。 |
| 29 | `c4_final_report.py` | C4 定案报告生成器：把本轮从 `global-metadata.dat` 反查到的全部证据整理成结论。 |
| 30 | `c4_live2dchar_dump.py` | C4 真源：完整 dump `Live2dChar` 组件的**所有**序列化字段（不只之前那 4 个）。 |
| 31 | `c4_offscreen_motion_check.py` | 关键验证：那 33 个「静止态在画布外」的判定区，播对应动作时会不会进画面？ |
| 32 | `c4_offscreen_positive.py` | C4 阳性对照：证明「包围盒与画布求交」判据真的能挡住被动作移出画面的区。 |
| 33 | `c4_pos_analyze.py` | 分析 C4 阳性对照产物：Touch* 框的实际位置与尺寸。 |
| 34 | `c4_react_mechanism.py` | C4 真源判定：游戏里「判定区随动作移出画面后不再可点」的机制到底叫什么。 |
| 35 | `c4_renderer_enabled_probe.py` | c4_renderer_enabled_probe.py — 测 C4 的正确判据（渲染器 enabled 等价物）（只读，CDP）。 |
| 36 | `c4_unwired_fields.py` | ship_l2d.json 未接线字段的语义核查（C4 候选真源）。 |
| 37 | `c4_vertex_motion_probe.py` | 排除「测量方法失效」：播动作时那些画布外区的顶点**到底动过没有**。 |
| 38 | `c_check_curve_gap.py` | c_check_curve_gap.py — 查 curve_sets 缺失是否按字母序截断（只读）。 |
| 39 | `cdp_latency_diag.py` | 量化 CDP 往返延迟，并把「仪器慢」与「产品重」分开（2026-10-29）。 |
| 40 | `cg_layer_roles.py` | 量「背景层」与「角色层」的像素覆盖关系，判断取景该以谁为准。 |
| 41 | `check_mode_available.py` | 查真源 mode 有没有导出到前端数据，以及前端 ACTION_MAP 读了哪些字段。 |
| 42 | `check_ougen8_costume.py` | check_ougen8_costume.py — 检查 costume_params.json 里 ougen_8 的条目（只读）。 |
| 43 | `check_red_heel.py` | 验证「红底高跟鞋」在两边是否都出现：多帧 + 颜色采样。 |
| 44 | `check_tdz_typeof.py` | 核实审计报告问题 1：`typeof` 在 TDZ 里是抛 ReferenceError 还是返回 'undefined'。 |
| 45 | `check_todo_funcs.py` | 核实「清单 todo 但可能已实现」的 21 个函数在代码里的真实状态。 |
| 46 | `click_hit_correct.py` | 正确计算判定区的屏幕坐标并点击（修正之前的坐标换算错误）。 |
| 47 | `click_hitarea_by_name.py` | 按页面的 hitAreas 结构定位 touchdrag17 并点它。 |
| 48 | `click_hitareas_dump.py` | 直接实验：在画布上按坐标点击，找出哪个区域能「让鞋子出现/消失」，并记录参数变化。 |
| 49 | `click_td17_v2.py` | 用 __L2_HITINFO 精确定位 touchdrag17，真实点击，观察脚部三态。 |
| 50 | `click_td17_v3.py` | 用「画布像素 → 屏幕像素」的直接映射定位判定区（不依赖 toGlobal 的中间语义）。 |
| 51 | `click_td17_v4.py` | 用页面自算的判定区屏幕坐标（__L2_SCREENOF）点击 touchdrag17。 |
| 52 | `click_touchdrag17.py` | 点 touchdrag17 判定区，抓点击前后全部参数变化 + 两帧截图。 |
| 53 | `cmp_shoe_regions.py` | 直接比两张截图的**左右脚区域**，判「两只脚是否都变」。 |
| 54 | `compare_idle2_visual.py` | 验证核心分歧：组名 = idle2 时，画面到底是不是 idle2。 |
| 55 | `del_blank_main.py` | 删除「空白点击播 main_N」机制（用户 2026-11-06 明确要求）。 |
| 56 | `delayed_accept.py` | 验收 `relation.delayed`（type=104 延时联动）。 |
| 57 | `delayed_src_audit.py` | 诊断：delayed 的「触发源动作」条件（真源 l2dPlayActionName == actionTrigger.action）。 |
| 58 | `delayed_third_ring.py` | 验 `relation.delayed` 的第三环：到期后**参数值是否真的被写**。 |
| 59 | `demote_bare_fields.py` | 把第 1 层复核确认的「裸字段」映射退回 todo（它们是数据形状，不是机制）。 |
| 60 | `diag_angleX_writer.py` | 抓住 ParamAngleX 的最终写入者（谁在 motion 写入后又把它改回 0）。 |
| 61 | `diag_archive_migrators.py` | diag_archive_migrators.py — 把已用完的一次性迁移器移入 .diag/cleanup（不再刷红）。 |
| 62 | `diag_curve_meta.py` | 定位 ParamAngleX 恒 0 的根因（已排除 restTick / focusController / Target 乱序）。 |
| 63 | `diag_curve_poison.py` | 验证 curves.push bug 对 baseSegmentIndex / segmentCount 的实际污染范围。 |
| 64 | `diag_curves_dup.py` | 查清 curves.length=826 vs curveCount=413 的具体成因。 |
| 65 | `diag_double_fallback.py` | 验证「二次回落」假说：动作 → best 待机组 → 又被拉回默认 idle。 |
| 66 | `diag_end_reset.py` | 一锤定音：动作结束瞬间参数是否被 loadParameters 重置为默认 0。 |
| 67 | `diag_evalcurve_trace.py` | 最终定位：运行时 evaluateCurve 对 ParamAngleX 返回 0 的确切原因。 |
| 68 | `diag_exits.py` | 诊断：`__l2IdleAutoState` / `__l2GetTouchPart` 出口为什么没注册。 |
| 69 | `diag_fade_fields.py` | 读 CubismMotion 的 fade 时间字段实值，验证 paramWeight≈0 假说。 |
| 70 | `diag_fallback_target.py` | 诊断：为什么所有非待机动作都回落到「初始 idle」而不是 motion_chain 的 best。 |
| 71 | `diag_flashback.py` | 长时观测 + 逐帧截图：确认回落后到底闪回什么。 |
| 72 | `diag_focus_override.py` | 验证 focusController 是否覆盖动作曲线（ParamAngleX 恒 0 的元凶）。 |
| 73 | `diag_gallery_ships.py` | diag_gallery_ships.py — 查 GALLERY.ships 的覆盖与 ?ship= 匹配能力（只读，CDP）。 |
| 74 | `diag_head_map.py` | diag_head_map.py — 查 TouchHead 在 ship_l2d_map 里有没有 action（只读）。 |
| 75 | `diag_index_fetch_mismatch.py` | diag_index_fetch_mismatch.py — 查页面 fetch 到的 index.json 与服务器是否一致（只读，CDP）。 |
| 76 | `diag_listener.py` | 直接调试 `_listenerApplyFor`：打印每一步的中间量。 |
| 77 | `diag_moc3_parts.py` | 从 moc3 二进制直接读：`ArtMesh845/834/838` 的 parent part 与可见性标志。 |
| 78 | `diag_moc3_parts2.py` | 精确读出 `parentPartIndices[179/610/613/621]` 的值，并判断右脚鞋到底归哪个 part。 |
| 79 | `diag_moc3_parts3.py` | 用「已知锚点」定位真正的 parentPartIndices 段。 |
| 80 | `diag_motion_curve_loaded.py` | 查清：播 touch_idle14 时 ParamAngleX 恒为 0 —— 动作曲线到底有没有生效。 |
| 81 | `diag_motion_weight.py` | 查 motion 权重/曲线应用：为什么 ParamAngleX 恒 0、Param194 只有 0.61（应 10）。 |
| 82 | `diag_now_value.py` | 直接测量 doUpdateMotion 收到的 now 与 entry.fadeInStart 的实际关系。 |
| 83 | `diag_old_gallery.py` | 诊断旧画廊（8777）为什么只显示背景。 |
| 84 | `diag_one_shoe.py` | 诊断用户报的第 1 条：「idle 一只鞋」。 |
| 85 | `diag_one_shoe2.py` | 细查「一只鞋」：这 6 个 ShoseOff 驱动图元的**父子关系与可见性**。 |
| 86 | `diag_one_shoe3.py` | 判「一只鞋」：这 4 个 `ShoseOff=0` 时可见的图元，到底覆盖**两只脚**还是**一只脚**。 |
| 87 | `diag_one_shoe4.py` | 判「一只鞋」的最终证据：脚部区域（V 空间 y<0）的可见 drawable 几何分布。 |
| 88 | `diag_one_shoe5.py` | 「一只鞋」定案：按左右簇列出脚部图元，并检查**渲染顺序 / 被谁遮挡**。 |
| 89 | `diag_page_error.py` | 诊断：页面跑到中途 `__l2ModelRef` 变成 not a function —— 抓控制台异常。 |
| 90 | `diag_page_error2.py` | 最小诊断：直接订阅 CDP 的 Runtime.exceptionThrown，抓页面**加载期**异常。 |
| 91 | `diag_page_load_one.py` | diag_page_load_one.py — 单模型页面加载诊断（只读，CDP）。 |
| 92 | `diag_page_state.py` | 诊断：页面到底加载了哪些数据、模型是否就绪。 |
| 93 | `diag_param_drawable.py` | 查「某参数是否真的驱动可见 drawable」—— 验证机制写入是否有画面效果。 |
| 94 | `diag_parse_calls.py` | 抓住 curves.length 翻倍的确切时机与调用方。 |
| 95 | `diag_part212.py` | 定案：part 212（右脚鞋所属部件，38 个 drawable）为什么全隐藏。 |
| 96 | `diag_queue_timeline.py` | 用正确字段路径读 motion 队列时间线，验证 paramWeight 是否 ≈0。 |
| 97 | `diag_rows.py` | 诊断 `__l2Rows()` 为何返回空数组（改动后回归）。 |
| 98 | `diag_screenof.py` | 诊断：`__L2_SCREENOF(draw)` 为什么对 qiershazhi_2 的 12 个候选全返回 null。 |
| 99 | `diag_server_root.py` | diag_server_root.py — 找出 8777 服务器真实根目录（只读）。 |
| 100 | `diag_ship_param_trace.py` | diag_ship_param_trace.py — 追踪 ?ship= 为什么仍然落空（只读，CDP）。 |
| 101 | `diag_shoe_final.py` | 「一只鞋」终局判定：`ArtMesh838/845/834` 为什么永久 opacity=0。 |
| 102 | `diag_shoe_part.py` | 定案：`ArtMesh845/834`（右脚鞋）为何 op=0 —— 查它们的 **parent part**。 |
| 103 | `diag_shoe_right.py` | 定案：`ShoseOff` 右侧受影响件（843/833/848）归哪个 part —— 它们的显隐为何不切换。 |
| 104 | `diag_shoe_steps.py` | 定案：`ShoseOff` 如何控制「两只鞋」—— 分左右两侧逐档位测。 |
| 105 | `diag_shoe_switch.py` | 「一只鞋」根因定位：找出驱动 `ArtMesh838/845/834/841/677` 这些**隐藏鞋件**的参数。 |
| 106 | `diag_shoe_switch2.py` | 定位「右脚鞋」的开关参数 —— **分批版**（避免单次调用超时）。 |
| 107 | `diag_stopdrag_unit.py` | 单测 `__l2ApplyStopDrag` 出口本身（绕开 play 的 try 包裹）。 |
| 108 | `diag_timer_delay.py` | 诊断：为什么回落定时器延迟了 7 秒（3.6s → 实测 10.1s）。 |
| 109 | `diag_touchdrag17.py` | 查 `ougen_8` 的 `TouchDrag17` 到底控制什么（用户说它能控制两只鞋）。 |
| 110 | `diag_truth_keys.py` | diag_truth_keys.py — 核对真源清单的 key 与源包实际文件（只读）。 |
| 111 | `diag_verify_action_override.py` | diag_verify_action_override.py — 验证「parameter 实为动作名」的修正（只读）。 |
| 112 | `diag_why_null_l2state.py` | diag_why_null_l2state.py — 查为什么 l2State 恒为 null（只读，CDP）。 |
| 113 | `diag_write_hgap.py` | 量化「结构性鸿沟」：`paramExec.commit` 每帧无条件写，与真源的「值达目标就不写」差多少。 |
| 114 | `e4_h3_debug.py` | 诊断 E4 的 H3 假阴性：为什么 ougen_8 报 0 个可用判定区（实际有 11 个）。 |
| 115 | `e4_health_gate.py` | E4：264 模型全量运行时健康闸门。 |
| 116 | `enable_gate_accept.py` | 验收 `enable` 白名单门控（真源 `live2d.lua:190-200` 双门控）。 |
| 117 | `exp3_fullscan.py` | 全盘穷尽：live2d 目录 264 个包的**全部 TextAsset 名**（不只看 physics3）。 |
| 118 | `exp3_hunt_v3.py` | 表情定义全盘 hunt v3：**子进程隔离**，每个包独立进程，彻底避免内存累积。 |
| 119 | `expand_name_map.py` | 把 4 条写错的映射改到本页真实标识符，并把 drag 簇 50 条等价候选写入映射表。 |
| 120 | `export_ui_ref_textures.py` | 从 AssetBundles 的 UI 图集里导出 Texture2D / Sprite，作为「按游戏风格做控件」的**取色参照**。 |
| 121 | `expression_asset_hunt.py` | 表情真源穷尽：`CubismExpressionData` 到底在不在源包里。 |
| 122 | `extract_wf16_fail.py` | 从 wf16 日志里精确抽取「第 4 项 交互五项」的失败判据行。 |
| 123 | `final_reclassify.py` | 最终收尾：剩余几条归到正确的类（§301）。 |
| 124 | `finalize_layer2.py` | 第 2 层收尾：把 3 条「不在每帧上下文」逐条定案。 |
| 125 | `find_added_syntax_error.py` | 定位本轮引入的语法错误：在「HEAD 版本 + 逐步插入我的新增行」的过程中找失败点。 |
| 126 | `find_real_shoe_switch.py` | 在浏览器里逐个验证：哪个参数真的能让「红底高跟鞋」出现/消失。 |
| 127 | `find_shoe_drawable.py` | 找出「红底高跟鞋」到底由哪些 drawable 画出来，再反查控制它们的参数。 |
| 128 | `find_shoe_params.py` | 定位「左脚/左腿在 idle 中不可见」的参数根因。 |
| 129 | `find_shoe_switch_param.py` | 决定性实验：把 idle 模式下被 restTick 复位掉的参数，逐一设为「非默认值」看鞋是否出现。 |
| 130 | `find_shoe_toggle.py` | 查「脱鞋」互动驱动哪些参数：用它反推「穿鞋状态」应该是哪组值。 |
| 131 | `find_syntax_error.py` | 定位「Invalid regular expression flags」的真正来源。 |
| 132 | `fix_302.py` | §302 收尾：`ClearLive2dSave` port + 3 个 `CheckXiaQi*` 归 scene。 |
| 133 | `fix_bad_skips.py` | 修正 7 条「skip 没有依据」的条目（§301 收尾，审计发现）。 |
| 134 | `fix_overstrict.py` | 修正 3 条「退回时判据过严」的映射（§301 收尾）。 |
| 135 | `gallery_state_shots.py` | 画廊控件状态取证：同一个元素，静止 / 悬停 / 按下 三态成对截图并拼一张对比图。 |
| 136 | `gate_determinism_verify.py` | gate_determinism_verify.py — 验证「关掉非确定性层」后基线可复现（跨会话）。 |
| 137 | `gate_key_verifiers.py` | 关键验收闸门化：把本轮最该有断言的 3 个脚本改成真闸门。 |
| 138 | `gate_selftest_check.py` | gate_selftest_check.py — 验证基线快照的**区分力**（阴性/阳性对照）。 |
| 139 | `gate_sets_live_diag.py` | 诊断 `_gateSets(g)` 拿到的 g 是什么。 |
| 140 | `gate_v2_check.py` | gate_v2_check.py — 检查 v2 基线的区分力与确定性（只读）。 |
| 141 | `hand_visibility_meter.py` | 量化「手部/脚部部件」在指定动作下的可见性，用于逐条修改的必要性评估。 |
| 142 | `heap_growth_stall_diag.py` | 第五层仪器故障取证（续）：`gapMax` 单调增长 20→34→88→491→1455ms ⇒ 逐帧累积。 |
| 143 | `hitarea_drag_classify.py` | 逐标记分类：TouchDragN 到底该播动作、该切参数、还是两者都没有。 |
| 144 | `inspect_costume_boxes.py` | 只读：打印 __costumeBoxes() 的真实字段结构（用于修正 healthcheck_costume.py）。 |
| 145 | `inspect_old_page.py` | inspect_old_page.py — 只读地看一遍旧画廊页面（_old_l2d_visual.html）里的模型结构。 |
| 146 | `inspect_ship_l2d_map.py` | 看 ship_l2d_map.json 的结构，确认 mode 能否在 put 调用处取到。 |
| 147 | `l2d_atier_probe.py` | l2d_atier_probe.py — 验证 A 档字段（react_pos / parts_data）真实接入（只读，CDP）。 |
| 148 | `l2d_calf_silk.py` | l2d_calf_silk.py — Part142 小腿 是否就是「小腿丝袜」，由谁驱动（只读，CDP）。 |
| 149 | `l2d_clip_param_diff.py` | l2d_clip_param_diff.py — 对单个 (模型, 动作组) 逐帧逐曲线求两组产物的参数取值差， |
| 150 | `l2d_costume_boxes_debug.py` | l2d_costume_boxes_debug.py — 查为什么 costumeBoxes() 找不到 TouchDrag15/16/17（只读，CDP）。 |
| 151 | `l2d_costume_probe2.py` | l2d_costume_probe2.py — 确认 COSTUME / PARAM_DRAWABLES 在页面里能否取到（只读，CDP）。 |
| 152 | `l2d_costume_struct_debug.py` | l2d_costume_struct_debug.py — 查页面运行时 COSTUME 的真实结构（只读，CDP）。 |
| 153 | `l2d_drag1_clips.py` | l2d_drag1_clips.py — 查 touch_drag1/2/3 是否有「穿丝袜/不穿丝袜」两套动画（只读）。 |
| 154 | `l2d_dress_keep_probe2.py` | l2d_dress_keep_probe2.py — 验证「动作播放期间 Stock1 是否被曲线写回」（只读，CDP）。 |
| 155 | `l2d_dress_param_trace.py` | l2d_dress_param_trace.py — 追踪装扮参数（Stock1 等）到底被谁写成中间值（只读）。 |
| 156 | `l2d_drift_bisect.py` | l2d_drift_bisect.py — 定位「新画廊里 ArtMesh255~258 从可见漂到隐藏」的触发源。 |
| 157 | `l2d_dual_shoe_unity.py` | l2d_dual_shoe_unity.py — 从 Unity 源包找双脚鞋的真实驱动（只读）。 |
| 158 | `l2d_dump_silk_entries.py` | l2d_dump_silk_entries.py — 完整 dump 3 个丝袜开关条目（只读）。 |
| 159 | `l2d_follow_debug.py` | l2d_follow_debug.py — 查 COSTUME_FOLLOW 为何没生效（只读，CDP）。 |
| 160 | `l2d_follow_failure.py` | l2d_follow_failure.py — 为什么 COSTUME_FOLLOW 在动作期间失效（只读，CDP）。 |
| 161 | `l2d_gallery_ab.py` | l2d_gallery_ab.py — 同一模型在两个画廊（旧 8777 / 新 8778）之间做渲染级 A/B。 |
| 162 | `l2d_gyro_audit.py` | l2d_gyro_audit.py — 审计 gyro 字段：涉及哪些模型、语义是什么、有无替代输入源（只读）。 |
| 163 | `l2d_hand_focus.py` | l2d_hand_focus.py — 聚焦测「名字含 Hand/手」的参数（只读，CDP）。 |
| 164 | `l2d_head_dispatch.py` | l2d_head_dispatch.py — 查 TouchHead 点击后到底派发到什么（只读，CDP）。 |
| 165 | `l2d_head_fix_verify.py` | l2d_head_fix_verify.py — 验证 head/body/special 派发修正（只读，CDP）。 |
| 166 | `l2d_hit_vis_verify.py` | l2d_hit_vis_verify.py — 验证「不可见标记不再可命中」（只读，CDP）。 |
| 167 | `l2d_hitarea_gap_fill.py` | l2d_hitarea_gap_fill.py — 查「区没有动作组」能否从真源补上（只读）。 |
| 168 | `l2d_hitarea_group_fill.py` | l2d_hitarea_group_fill.py — 用「区名 → 动作组」真源规则补 groups=None（只读）。 |
| 169 | `l2d_hitarea_truth_gap.py` | l2d_hitarea_truth_gap.py — 为什么真源清单缺这 3 个模型（只读，UnityPy）。 |
| 170 | `l2d_idle_curve_coverage.py` | l2d_idle_curve_coverage.py — 各待机的曲线覆盖对比，定位 T3（臀部特写件遮挡）（只读）。 |
| 171 | `l2d_key7_drivers.py` | l2d_key7_drivers.py — 只输出「谁驱动 Part136 丝袜大腿 / Part137 全光腿」（只读，CDP）。 |
| 172 | `l2d_loaded_resource_diag.py` | l2d_loaded_resource_diag.py — 检查页面实际加载了哪些资源、内容是否与磁盘一致。 |
| 173 | `l2d_look_isolate.py` | l2d_look_isolate.py — 隔离实验：为什么参数写对了但画面不变（只读，CDP）。 |
| 174 | `l2d_look_pixel_probe.py` | l2d_look_pixel_probe.py — 用像素哈希验证三层跟随是否真的改变了画面（只读，CDP）。 |
| 175 | `l2d_look_pixel_probe2.py` | l2d_look_pixel_probe2.py — 用 CDP 截图 + **像素差异率**验证三层跟随（只读）。 |
| 176 | `l2d_look_savedparams.py` | l2d_look_savedparams.py — 验证「必须同时更新 _savedParameters」（只读，CDP）。 |
| 177 | `l2d_lookparam_dump.py` | l2d_lookparam_dump.py — dump CubismLookParameter（眼神/头部跟随的轴与幅度真源）。 |
| 178 | `l2d_min_index.py` | 生成「只含指定 Live2D 模型」的最小画廊索引 index.json + index.js。 |
| 179 | `l2d_old_gallery_probe.py` | l2d_old_gallery_probe.py — 在旧画廊（无 ?ship= 支持）里用点击路径打开模型并采样。 |
| 180 | `l2d_p352_follow_ab.py` | l2d_p352_follow_ab.py — 验证「Param352 跟随丝袜状态」是否可行（只读，CDP）。 |
| 181 | `l2d_panel_cn_all.py` | l2d_panel_cn_all.py — 验证面板四个分区都应用了中文名（只读，CDP）。 |
| 182 | `l2d_panel_probe.py` | l2d_panel_probe.py — 验证参数面板的分区顺序与中文名（只读，CDP）。 |
| 183 | `l2d_param_persist_sot.py` | l2d_param_persist_sot.py — 「参数保留」的真源在哪（只读）。 |
| 184 | `l2d_parts_curves_check.py` | l2d_parts_curves_check.py — 查源包 AnimationClip 里是否有 `Parts/` 前缀曲线（只读）。 |
| 185 | `l2d_pin_timing_ab.py` | 参数 pin 的**写入时机** A/B 仪器（2026-10-28） |
| 186 | `l2d_reactpos_outliers.py` | l2d_reactpos_outliers.py — 列出 react_pos 落在 range 之外的行（只读）。 |
| 187 | `l2d_real_pointer_probe.py` | l2d_real_pointer_probe.py — 走**真实 pointermove 路径**验证三层跟随（只读，CDP）。 |
| 188 | `l2d_retention_sot_audit.py` | l2d_retention_sot_audit.py — 审计「参数保留」的真源程度（只读，离线 + CDP）。 |
| 189 | `l2d_segtype_downgrade.py` | l2d_segtype_downgrade.py — 把「零切线贝塞尔（smoothstep）」段降级为 Linear，生成对照 AB 组。 |
| 190 | `l2d_silk_combo_truth.py` | l2d_silk_combo_truth.py — 精确验证「丝袜大腿on + 屁股丝袜off」这个组合（只读，CDP）。 |
| 191 | `l2d_silk_dual_truth.py` | l2d_silk_dual_truth.py — 查「穿/不穿丝袜两套动画」到底怎么实现（只读）。 |
| 192 | `l2d_silk_final_mechanism.py` | l2d_silk_final_mechanism.py — 最终机制判定：参数正确但视觉不变，为什么（只读，CDP）。 |
| 193 | `l2d_silk_key_parts.py` | l2d_silk_key_parts.py — 只看用户说的关键件：丝袜大腿(Part136) / 全丝袜(Part264) / 无丝袜(Part266) |
| 194 | `l2d_silk_parts_frozen.py` | l2d_silk_parts_frozen.py — 冻结帧后，看丝袜件到底怎么变（只读，CDP）。 |
| 195 | `l2d_silk_pixel_attribution.py` | l2d_silk_pixel_attribution.py — 用**画面反推**定位丝袜差异落在哪个 drawable（只读，CDP）。 |
| 196 | `l2d_silk_pure_ab.py` | l2d_silk_pure_ab.py — 最干净的判据：冻结同一帧后改丝袜参数（只读，CDP）。 |
| 197 | `l2d_silk_pure_ab2.py` | l2d_silk_pure_ab2.py — 正确冻结：停 ticker + 手动 render（只读，CDP）。 |
| 198 | `l2d_silk_real_click.py` | l2d_silk_real_click.py — 走**真实点击路径**验证丝袜开关（只读，CDP）。 |
| 199 | `l2d_silk_relocate.py` | l2d_silk_relocate.py — 用**部件名反查**重新定位丝袜 drawable（只读，CDP）。 |
| 200 | `l2d_silk_sot_hunt.py` | l2d_silk_sot_hunt.py — 从**真源配置表**里找丝袜参数之间的映射关系（只读）。 |
| 201 | `l2d_silk_texture_ab.py` | l2d_silk_texture_ab.py — 丝袜/裸腿两种状态**到底长什么样**（只读，CDP + 出图）。 |
| 202 | `l2d_special_overlap.py` | l2d_special_overlap.py — TouchSpecial 为何被 TouchBody 抢走（只读，CDP）。 |
| 203 | `l2d_state_params_scan.py` | l2d_state_params_scan.py — 全库扫描「被定值曲线强制写 0 的互动参数」（只读）。 |
| 204 | `l2d_stock_reset_hunter.py` | l2d_stock_reset_hunter.py — 谁把 Stock1/Stock2 复位成 0（只读，CDP）。 |
| 205 | `l2d_switch_reset_probe.py` | 无头 Chrome + CDP 验证画廊「切动作轴」的参数残留复位（前端预留复位，非常量曲线）。 |
| 206 | `l2d_t1_d562_d569.py` | l2d_t1_d562_d569.py — 查 d562(丝袜大腿) / d569(全光腿) 到底由谁控制（只读，CDP）。 |
| 207 | `l2d_t1_runtime_silk.py` | l2d_t1_runtime_silk.py — T1 运行时：播 touch_drag1/2/3 时丝袜相关参数的真实值（只读，CDP）。 |
| 208 | `l2d_t1_runtime_silk2.py` | l2d_t1_runtime_silk2.py — T1 修正版：捕捉动作**播放中**的状态（只读，CDP）。 |
| 209 | `l2d_t1_who_overwrites.py` | l2d_t1_who_overwrites.py — T1 真因：谁在覆盖 Stock1/Stock2（只读，CDP）。 |
| 210 | `l2d_t3_after_fix.py` | l2d_t3_after_fix.py — T3 修复后验证（只读，CDP）。 |
| 211 | `l2d_t3_find_butt_parts.py` | l2d_t3_find_butt_parts.py — 找「臀部特写」到底对应哪些 drawable/部件（只读，CDP）。 |
| 212 | `l2d_t3_names.py` | l2d_t3_names.py — 查 T3 涉及参数的中文名与驱动件（只读）。 |
| 213 | `l2d_t3_param352_selfcheck.py` | l2d_t3_param352_selfcheck.py — 验证 Param352 的 pin 是否导致 T3（只读，CDP）。 |
| 214 | `l2d_t3_wdv_debug.py` | l2d_t3_wdv_debug.py — 查 _writeDefaults 为何没清掉 Param352（只读，CDP）。 |
| 215 | `l2d_t3_what_blocks.py` | l2d_t3_what_blocks.py — 47 个残留参数里，哪些真的造成「遮挡」（只读，CDP）。 |
| 216 | `l2d_writer_identify.py` | l2d_writer_identify.py — 抓 4350 次写入的**发起者身份**（只读，CDP）。 |
| 217 | `listener_gap_attrib.py` | 追查那 10 条 listener_data 缺口的真实原因。 |
| 218 | `locate_syntax.py` | 正确的方式找语法错误：整块编译 + 用浏览器的 error 定位。 |
| 219 | `mb_debug.py` | 诊断 __l2ModeToBlend 为什么是 undefined。 |
| 220 | `md_segments.py` | 识别 `global-metadata.dat`（v31）的各个数据段：段起点 + 元素 stride。 |
| 221 | `measure_gap.py` | 核心问题：**完美还原游戏 Live2D 需要什么，我们还差多少**（只读测量）。 |
| 222 | `moc3_official_ranges.py` | 用官方 py-moc3 读参数值域 —— 零启发式，零浏览器。 |
| 223 | `moc3_param_ranges.py` | 离线读 moc3 参数值域（**不启动浏览器**）。 |
| 224 | `moc3_ranges_final.py` | moc3 参数值域解析 —— 结构已完全确定，无启发式。 |
| 225 | `moc3_sot_v2.py` | 按**实测发现的真实 SOT 索引**解析 moc3 参数值域。 |
| 226 | `moc3_v5_probe.py` | 探明 moc3 v5 的 section 偏移表真实位置。 |
| 227 | `moc3_v5_ranges.py` | 用「Param* 字符串聚集区」反推 moc3 v5 的参数名表位置与值域。 |
| 228 | `observe_queue_readonly.py` | 复核队列堆积：去掉一切包装干扰，纯只读观察 qLen + 队首/队尾 + 参数波动。 |
| 229 | `observe_shoe_toggle.py` | 在真实浏览器里观察 ougen_8 的 touch_drag17 三态（与用户目视同一环境）。 |
| 230 | `offcanvas_debug.py` | 诊断：为什么 l2d_hit_offcanvas.py 返回 NoneType（页面 JS 取值失败）。 |
| 231 | `ownership_effective_diag.py` | 查「让渡标记是否生效」：为什么修后 2488 行仍每帧写 -1。 |
| 232 | `p1_groups_ab.py` | 小样本对照：Groups 真源 vs 现有产物（改 fix_model3 之前的影响面盘点）。 |
| 233 | `page_console_probe.py` | 抓画廊页的控制台报错与 DOM 状态。 |
| 234 | `paintingface_probe.py` | 查清 `paintingface` 到底是什么、与 Live2D 表情的关系。 |
| 235 | `paintingface_verdict.py` | 定论：`paintingface` 的表情贴图服务的是**立绘**还是 **Live2D**？ |
| 236 | `paintings_face_impact.py` | 下一步取证：立绘当前固定用「1 号表情」，而真源说每个状态该用不同编号。 |
| 237 | `param_branch_accept.py` | 参数敏感机制终极验收：同一区、不同参数值 ⇒ 播**不同动作**。 |
| 238 | `param_default_audit.py` | 取 moc3 里各参数的 (min, max, default)，与动作里写入的定值逐条比对。 |
| 239 | `param_sensitive_accept.py` | 验收「参数敏感」机制：参数在/不在区间时，播放结果必须不同。 |
| 240 | `param_sensitive_accept2.py` | 参数敏感验收 v2：直接走 fireTrigger 的判定分支，不依赖几何命中。 |
| 241 | `patch_v2_exact_frame.py` | patch_v2_exact_frame.py — 把 gate_v2_baseline 的轮询改成精确设帧。 |
| 242 | `patch_v2_freeze_order.py` | patch_v2_freeze_order.py — 修正冻结顺序：先停 ticker，再设帧。 |
| 243 | `patch_v2_physics_off.py` | patch_v2_physics_off.py — 给 gate_v2_baseline 的 FREEZE_JS 加物理关闭。 |
| 244 | `pd_curve.py` | 扫单个 (drawable, param) 的响应曲线，并逐帧打印该 param 的两组取值。 |
| 245 | `pd_ops.py` | 全量 drawable opacity 跨组差分，定位 #292 的乘数来源。 |
| 246 | `pd_pre.py` | 抓 `model.update()` 之后、`loadParameters()` 还原之前的真实参数值。 |
| 247 | `pd_scan.py` | 逐帧扫描两组 base 的参数向量，找**首次分歧帧**（pd_probe 只看指定帧，看不到分歧起点）。 |
| 248 | `pd_sens2.py` | 灵敏度扫描 v2：min / mid / max 三点，对比两组。 |
| 249 | `persist_accept.py` | 验收：跨会话持久化（saveData / loadData）是否真的生效。 |
| 250 | `port_delay_gate.py` | 按真源 port 两个缺失机制：`delayTargetTime` 门 + `checkResetTriggerTime`。 |
| 251 | `port_state_cleardata.py` | port 第 4 层退回的两个明确缺口： |
| 252 | `probe_costume_hotzone_coords.py` | 探查参数热区在「V 空间 → 屏幕坐标」的实际落点（诊断用，定位 __costumeScreenOf 返回 null 的原因）。 |
| 253 | `probe_costume_ranges.py` | 读取换装参数的真实值域（min/max/default/当前值）。 |
| 254 | `probe_drag_equivs.py` | 为 `live2ddrag.lua` 的待 port 函数寻找本页真实等价标识符（只读候选探测）。 |
| 255 | `probe_idle2_params.py` | 决定性测试：组名 = idle2 时，参数到底是不是 idle2 的值。 |
| 256 | `probe_mail_bindings.py` | 只读探针：核对 ougen_8 每个动作的「三容器曲线数 vs genericBindings vs 磁盘曲线数」。 |
| 257 | `probe_motion_curves.py` | 探测：如何**同步**拿到某个动作组驱动的参数 Id 清单。 |
| 258 | `probe_now_arith.py` | 锁定 paramWeight 恒为 0 的精确算术。 |
| 259 | `probe_p31_raw.py` | 一次性探针：读 ougen_8 的 mail/mission 原始 AnimationClip，打印 Param31 的 |
| 260 | `probe_param_write_site.py` | 决定性实验：参数写在**哪个位置**才会真的进入本帧渲染。 |
| 261 | `probe_shoe_click.py` | 实验：在红底高跟鞋位置点一下，记录前后**所有参数**的变化。 |
| 262 | `probe_shoseoff.py` | 专项验证 ShoseOff：它是「脱鞋」开关，值域 -1..1（非常规 0..1）。 |
| 263 | `probe_shoseoff2.py` | 用「非循环动作停末帧」冻结，再测 ShoseOff。 |
| 264 | `psm_archive.py` | PROJECT_STATUS.md 头部会话流水逐字外迁（保守方案）。 |
| 265 | `psm_verify.py` | 零丢失核对（skill 的三条硬核对）。 |
| 266 | `pump_capacity_diag.py` | 量推帧器的**真实容量**：到底是「浏览器钳住定时器」还是「单帧渲染成本顶住」。 |
| 267 | `pump_rate_verify.py` | 验证修好的推帧器（累加器余数保留）给出的帧率是否稳定、是否真的绕开节流。 |
| 268 | `pump_rate_verify2.py` | 帧源解耦的**最终验收**：所有速率都在页内用 `performance.now()` 算，宿主往返延迟不再进入读数。 |
| 269 | `quad_frame_probe.py` | 2x2 对照取证：页面（原项目 / fork）× 数据（原项目 / EMIT_CONST / fork）。 |
| 270 | `reclassify_rest.py` | 把剩余 14 条「真缺口」按 §291 的诚实分类重新定性（§301 收尾）。 |
| 271 | `revert_idle_accept.py` | 验收 `revert_idle_index`：切待机时，被拖动摆出的参数应复位。 |
| 272 | `revert_idle_accept2.py` | revert_idle_index 验收 v2：**必须走产品入口 `__l2play`**。 |
| 273 | `revert_idle_accept3.py` | revert_idle_index 验收 v3：**读窗口内采样**（不是帧末复原值）。 |
| 274 | `ro_click4_accept2.py` | #4 验收修正：在**标记件可见**的姿态下验四态机（前一轮选点在画布外）。 |
| 275 | `ro_click4_state_accept.py` | 验收 `checkClickAction` 四态机：`focus` 区在不同「上一个动作」下的行为差异。 |
| 276 | `ro_coord_chain.py` | 只读调查：`TouchDrag17` 的「V 空间直判成功、屏幕换算失败」这条换算链。 |
| 277 | `ro_empty_drag.py` | 只读：查「空 drawAbleName 的 drag 对象」是否有**别的**激活入口。 |
| 278 | `ro_fix_click.py` | 只读验证：idle9 下真实点击 TouchDrag17 的屏幕位置 → ShoseOff 是否变化。 |
| 279 | `ro_fix_pixel.py` | 只读终验：idle9 下点击 TouchDrag17 → **画面**是否真的变化（CDP 截图 + 阴性对照）。 |
| 280 | `ro_kiss_pixel.py` | 像素级验收：touch_idle12（应有唇印）vs touch_idle24（应无唇印）。 |
| 281 | `ro_main_trigger.py` | （无 docstring——原文件未写说明） |
| 282 | `seq_shot.py` | seq_shot.py — 播放一个动作，按固定间隔连拍截图，供目视判定「哪个部位在消失」。 |
| 283 | `shot_6_samples.py` | 6 个样本的目视验证：走前端真实 DOM 点击路径逐个打开并截图。 |
| 284 | `shot_6_samples_nologin.py` | 6 个样本的目视截图（login 关闭版）。 |
| 285 | `shot_frames.py` | shot_frames.py — 打开裸页，确定性步进到指定帧并逐帧 CDP 截图存盘（供人眼审查）。 |
| 286 | `shot_one_shoe.py` | 截图对比：判「一只鞋」到底缺了哪一只。 |
| 287 | `shot_ougen_cmp.py` | 在旧画廊（8777）里打开 ougen_8，截 idle 与 mail，供与新画廊对照。 |
| 288 | `skkey_diag.py` | 诊断：页面里 sk.key 是否等于 ship_l2d_map 的键名。 |
| 289 | `spine_dialog_report.py` | 问页面自己：天津风弹窗现在的取景参数与**每层实际落笔框**到底是多少。 |
| 290 | `start_cdp_browser.py` | start_cdp_browser.py — 为 param_drawables 探针起一个常驻 CDP 浏览器。 |
| 291 | `stateapply_diag.py` | 诊断 stateApply 是否执行、paramExec 是否有内容。 |
| 292 | `sweep_hitareas.py` | 找到「脱鞋」这个互动：逐个点击 hitArea，记录参数变化，定位鞋子显隐开关。 |
| 293 | `t12_conflict_v3.py` | T12 判据 v3：排除「连点档位」等**设计性写死**，只留真缺陷候选。 |
| 294 | `t12_const_curve_audit.py` | T12 判据（离线版）：找出「被动作曲线写死」的参数。 |
| 295 | `t12_curve_detail.py` | 查 gaoxiong_7 那几个「写死」曲线的实际内容，判断是否真的冲突。 |
| 296 | `t12_fill_ranges.py` | 补齐 5 条「参数不存在」的值域（上次读太早，页面未就绪）。 |
| 297 | `t1_change_focus_audit.py` | 任务2：真源里 `change_focus` 的分布 —— 「上一个动作的参数影响下一个动作」机制。 |
| 298 | `t1_four_params_type.py` | 查四个装扮参数的 actionTrigger.type —— 为什么 Stock1 掉回默认。 |
| 299 | `t1_param_flag_verify.py` | 验证 `_parameterUpdateFlag` 是否真的让「动作播放期间参数继续被玩家值驱动」。 |
| 300 | `t1_step_diag.py` | 定位 t1_regression_check 的异常来源（逐步执行，每步单独 try）。 |
| 301 | `t1_stock1_root.py` | 任务2 根因：为什么 `Stock1` 在动作播放期间从 0.9 掉到 0，而其它参数能保持？ |
| 302 | `t1_stock1_state_trace.py` | `Stock1` 掉回 0 的最后一层：查 `_on` / `_com` / `_costumeOwned` 的实际状态。 |
| 303 | `t2_area_arbitration.py` | T2 根因验证：`TouchDrag17` 的热区是否被重叠判定区**抢走点击**。 |
| 304 | `t2_cdp_repro.py` | 验证 `build_param_drawables.py` 的 CDP 起页方式是否导致模型未加载。 |
| 305 | `t2_coord_check.py` | T2 坐标换算核对：`(278, -6)` 的 y 是负数 ⇒ 点在画布外，探针必然假阴性。 |
| 306 | `t2_costume_raycast_src.py` | 核对：装扮参数（ShoseOff 等）在真源里**如何被点击到** —— 它们不是 CubismRaycastable。 |
| 307 | `t2_drawable_names.py` | 查 ougen_8 的真实 drawable 名：612 附近、以及鞋相关的那些。 |
| 308 | `t2_drawables_offline.py` | 查 `param_drawables.json` 里为什么没有装扮参数（离线）。 |
| 309 | `t2_drive_set.py` | 查 `ougen_8` 的装扮参数为什么探测不到（离线诊断 + 单模型复现）。 |
| 310 | `t2_exec_prio.py` | 为什么 `_tw` 推进正常但参数值不变：查 `paramExec` 的优先级裁决。 |
| 311 | `t2_feet_pixel.py` | 最终判据：「游戏里到底切几只脚」—— 用**产品自己的点击路径**观察真实运行时。 |
| 312 | `t2_final_trace.py` | T2 收尾：热区已建出（13 个）但点击仍不生效，逐环节定位。 |
| 313 | `t2_hit_test.py` | T2 收尾（用产品自己的 `__costumeHit`）：确认点击位置命中哪个热区。 |
| 314 | `t2_how_many_feet.py` | 回答「游戏里到底切几只脚」—— 三路离线证据交叉。 |
| 315 | `t2_impact_quantify.py` | 量化回退影响：350 个通用键丢失，前端到底哪块功能受影响、有多严重。 |
| 316 | `t2_layer3_grid.py` | T2 第三层定位：`ShoseOff=0`（穿鞋）时第二只鞋（drawable 612）是否可见。 |
| 317 | `t2_link_ab.py` | A/B：关掉 `COSTUME_LINK` 后，点一次 `ShoseOff` 是否**仍然双脚都变**。 |
| 318 | `t2_link_src_check.py` | 查真源 `ship_l2d.json` 里 `ougen_8` 的 ShoseOff / Param352 / Param233 行。 |
| 319 | `t2_moc3_keyform_offline.py` | 从 moc3 的 keyform 数据**离线**算出：`ShoseOff` 三档下有哪些部件可见、在左还是右。 |
| 320 | `t2_noise_vs_signal.py` | 判 A/B 里 B 组的残余变化（左 3599 / 右 3338）是本底噪声还是真实效果。 |
| 321 | `t2_one_param_two_shoes.py` | 任务1：真源里 `TouchDrag17` → `ShoseOff` 一个参数，为何能控两只鞋？ |
| 322 | `t2_opacity_varying.py` | 修正：`ShoseOff` 的驱动件**跨越左右**（左 5 / 右 9），但要看**哪些真的变可见**。 |
| 323 | `t2_own_pins.py` | 验证假设：`_costumeOwned=true` 但 pins 为空 ⇒ `stateApply` 走 P_COSTUME 分支却拿不到值 ⇒ 什么都不写。 |
| 324 | `t2_prio_check.py` | 核对真源顺序是否真的接进热区 prio，以及命中时选的是哪个。 |
| 325 | `t2_prio_race.py` | 看该点所有命中热区的 prio，判断真源裁决会选谁。 |
| 326 | `t2_product_entry_pixel.py` | 任务1 最终版：走**产品入口**（`__costumeToggle`）切档，逐档截图像素比较。 |
| 327 | `t2_raw_keys.py` | 直接看 `buildCosGeo` 产物的**原始键**，判断 prio/parts 为什么丢失。 |
| 328 | `t2_readiness_timing.py` | 定位 `build_param_drawables.py` 为何对 `ougen_8` 探测失败。 |
| 329 | `t2_stogs_check.py` | 查 STOGS 里 ShoseOff 那条的 `_on/_onV/_offV` 是否已初始化。 |
| 330 | `t2_three_state_pixel.py` | 任务1 定案：用**已验证可靠**的 CDP 像素判据，逐档观察 `ShoseOff` 的左右效果。 |
| 331 | `t2_tw_dbg.py` | 点击后 `_tw` 是否被设置、是否推进、值是否写出。 |
| 332 | `t2_two_paths.py` | 点击后参数为何不变：查 toggleState / costumeToggle 两条路径各自的实际效果。 |
| 333 | `t2_visible_pose_pixel.py` | 任务1 关键修正：在**鞋可见的姿态**下测（login 姿态鞋只有 1 件可见，分不出左右）。 |
| 334 | `t2_why_no_toggle.py` | 现在几何已按真源修正（每热区 1 个标记件），查该点到底命中谁、为什么到不了 toggle。 |
| 335 | `t3_merge_full_params.py` | 任务3 落地：把全参数探针 + 装扮产物**合并**写入 `param_drawables.json`。 |
| 336 | `t3_merge_plan.py` | 核对全量 --all 探测的质量，并生成合并方案。 |
| 337 | `t6_race_probe.py` | T6 竞态验证：`_savedParameters` 是否真的会被互相覆盖。 |
| 338 | `ticker_detach_diag.py` | 把「浏览器不发帧」与「产品每帧变慢」彻底分家的判据探针。 |
| 339 | `todo_live2d_recheck.py` | 复核 TODO_live2d 的 15 条：哪些已被这几天的改动顺带解决、哪些还活着。 |
| 340 | `trace_idle2_loop.py` | 长时观测 touch_idle1：确认 idle2 播完后是否发生「二次回落」到默认 idle。 |
| 341 | `trace_part_opacity_timeline.py` | trace_part_opacity_timeline.py — 逐时刻记录「部件不透明度」与当前动作组。 |
| 342 | `trace_part_visible.py` | trace_part_visible.py — 按 Part 分组统计「有多少帧不被绘制」，并与待机基线对照。 |
| 343 | `trace_touch_idle1.py` | 逐帧追踪 touch_idle1 的全过程：动作 → 回落 → 稳定，确认最终停在哪个组。 |
| 344 | `truth_gap_adjudicate.py` | 真源类「缺失少数模型」的真伪判定。 |
| 345 | `type13_accept2.py` | type=4 / type=13 验收 v2：走 `__l2FireTrigger`（产品的点击判定入口）。 |
| 346 | `type4_13_accept.py` | 验收 type=4（DRAG_RELATION_XY）与 type=13（DRAG_WITH_PARAMETER_MOVE）。 |
| 347 | `upgrade_idle_map.py` | `changeIdleIndex` 现在是**真实实现**（不只是解析），把它从 todo 恢复为 port。 |
| 348 | `upgrade_state_cleardata.py` | 把本轮新 port 的 2 个机制写入映射表（它们此前是 TODO 被第 4 层退回的）。 |
| 349 | `vanish_can_batch.py` | vanish_can_batch.py — 批量扫描可见件（一次浏览器会话跑完整个 AB 矩阵）。 |
| 350 | `vanish_single.py` | vanish_single.py — 对单个 (模型, 动作组) 跑一遍可见件扫描，并打印指定下标件的名字。 |
| 351 | `verify_click_hit.py` | 确认点击是否真的命中 touchdrag17：在页面里记录 onUp 的判定结果。 |
| 352 | `verify_costume_locality2.py` | 局部性验证（修正版）：用 effect 冻结 + 走 beforeModelUpdate 写参数。 |
| 353 | `verify_costume_locality3.py` | 局部性验证（最终版）：先暂停前端回落，再用非循环动作停末帧冻结。 |
| 354 | `verify_costume_locality4.py` | 局部性验证（最终版 v4）：用页面自带的 ?pause 停住渲染循环再测。 |
| 355 | `verify_costume_locality5.py` | 局部性验证 v5：暂停态 + 手动单帧重绘（两次操作完全对称）。 |
| 356 | `verify_costume_locality6.py` | 局部性验证 v6：暂停态 + beforeModelUpdate 钉值 + 手动重绘。 |
| 357 | `verify_emit_const_runtime.py` | 验证 EMIT_CONST 换入效果——按「切换轴」判据（技能明确要求）。 |
| 358 | `verify_ignore_react_agg.py` | 验收 `l2dIgnoreReact` 聚合（真源 `live2d.lua:439-442` + `live2ddrag.lua:786-793`）。 |
| 359 | `verify_ignore_react_agg2.py` | 验收 `l2dIgnoreReact` 聚合 —— 不依赖屏幕点，直接驱动 `dragDown` 状态。 |
| 360 | `verify_index.py` | verify_index.py — 验证新 index.json 覆盖（只读）。 |
| 361 | `verify_layer2_fp.py` | 查明第 2 层 9 条「硬不匹配」是否为误报：这些 impl 的定义位置与真正的外层函数。 |
| 362 | `verify_linear_curve.py` | 验收：`_smoothTw` 与回弹曲线改为**纯线性**（真源 `CustomSmoothValue`）。 |
| 363 | `verify_linear_live.py` | 验收线性曲线 —— **实测**版：读 `__l2SmoothDbg()` 的真实 k 与 cur。 |
| 364 | `verify_listener_real.py` | 验收 §290：用**真实可命中样本**验证 `_listenerApplyFor`。 |
| 365 | `verify_one_shoe_root.py` | 验收「一只鞋」的核心机制：`_wdvSkipIdx` 是否真的让 `idle` 的 `ShoseOff` 恒 0 曲线失效。 |
| 366 | `verify_part_vanish_src.py` | 缺陷①定性：同一动作下，本仓库页面 vs 旧画廊独立页面，逐 drawable 比「是否曾经可见」。 |
| 367 | `verify_row_smooth.py` | 验收：每行 `smooth` 的参数追踪（`live2ddrag.lua:252` + `:820-830`）。 |
| 368 | `verify_savedata_loaddata.py` | 验收 §286：`saveData` 写盘次数 + `loadData` 覆盖范围。 |
| 369 | `verify_served.py` | 核对两端口服务的内容是否含本轮改动（避免 PowerShell 引号地狱）。 |
| 370 | `verify_state_sets_fix.py` | 验收 §290：`_truthStateFor` 修复（去掉 `!e.param` 前置）。 |
| 371 | `verify_stopdrag_positive.py` | `isApplyStopDrag` **阳性**验收：拖动中播动作 ⇒ 真的收尾（计数=1）。 |
| 372 | `verify_tdz_precise.py` | 精确测：`:6096` 的 `typeof relClearAll` 到底是抛错还是静默。 |
| 373 | `verify_tdz_reclearall.py` | 实测：`loadData` 的 relClearAll 那行是否真的中断了读回循环。 |
| 374 | `verify_three_channels.py` | 验收 §290 完整：三个事件通道（1=PLAY / 2=DRAG_CLICK / 3=CHANGE_IDLE）都真的能发。 |
| 375 | `verify_type7_clean.py` | 验收 `type=7`（`DRAG_LISTENER_EVENT`）执行层 —— 干净重写版。 |
| 376 | `which_param_controls_shoe.py` | 反查：touchdrag17 区域那些 op=0 的 drawable，各自受哪个参数控制。 |

