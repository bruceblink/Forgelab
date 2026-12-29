# ForgeLab 线性开发计划：平台冻结与实验扩展

现行计划，2026-12-29。此文件是唯一活动开发计划；[统一 Runner Contract](runner/contract/contract.md) 是唯一执行语义来源，[目标架构](docs/design.md) 定义模块职责。旧的八阶段计划保留在 [PR #36 合并基线](https://github.com/bruceblink/forgelab/blob/d93b0d4cd7419fa01da32609280489ad970e37a5/DEVELOPMENT_PLAN.md)，不再作为平行开发路线。

## 1. 最终产品与开发边界

ForgeLab 是浏览器原生、Local-first 的系统工程实验工作台。用户阅读实验、编辑授权源码、在真实 Unkernel Guest 内编译、链接和测试完整 Go module，查看结构化证据并复跑。

**2026-12-26 负责人新增产品决策：** 全面重写新前端，打造完整、现代 SaaS 风格产品。新的产品信息架构、交互、视觉、功能和验收唯一目标见 [ForgeLab Product Frontend VNext](DESIGN.md)。既有前端作为可运行回归/发布基线，不再由旧样式约束新方案。SaaS 风格不是授权远程执行、商业化或多租户托管。

连续开发时期：

- A：完成剩余 G6 技术核心闭环，冻结执行环境、Runner/Builder/Registry/契约与真实证据边界。
- F：产品前端 VNext。F0 仅设计、用例、原创高保真合成原型，可在 A 收口时独立推进；F1–F4 在 G6 技术核心验收后，形成隔离候选前端，保留真实执行核心，重新验收新 UI 发行、数据与离线接线。F 完成前不替换默认生产入口。
- B：待 A 与 F 全部通过并冻结准确产品身份后，仅增加或扩展实验内容，复用固定 Module Builder、Registry、Runner、VNext 工作台和证据格式。

WIP=1 实现切片；并行只允许 F0 只读设计与 A 原有验收。A 未通过不推进 F1–F4 或 B；F 未通过不进入 B。B 不再维护通用平台功能路线。Rust/Java/Elixir、商业化、远程执行、容器池、API/数据库/消息队列、多 Guest/虚拟网络/快照等仍不在活动计划。前端全新设计是负责人唯一新增授权，不扩大运行时、安全或服务端边界。

## 2. 当前事实与冻结状态

2026-12-29，F1-A 至 F1-C 的隔离研究已完成本机验证。F1-C 基线为 `a7ca1c0e2f0de8514e73ba5db766b2bcf5b720b2`，Git Tree 为 `e4021fc5f5826a56f71e2b3d74d2fbc83a311e1f`。经负责人同意，`web-next/` 已完成独立范围转换。F2-A 候选验收见第 4 节。生产入口和发布尚未切换。

G6 历史核查基线为 `f069147bc80dac2c6162f7287e8f3e6a0249d061`，Git Tree 为 `2e10df184a43e39d5812d470223df05f3b1b1501`。G6 已合入离线恢复证据工具、归档快照修复、Python 3.14 SQLite 连接清理和 ZIP 元数据预算。最后一项合并后远端开放 PR 为 0。相关合并记录见 [PR #93](https://github.com/bruceblink/Forgelab/pull/93)、[PR #94](https://github.com/bruceblink/Forgelab/pull/94)、[PR #95](https://github.com/bruceblink/Forgelab/pull/95) 和 [PR #96](https://github.com/bruceblink/Forgelab/pull/96)。

本次按负责人要求在本机使用 Python 3.14.11 验收。固定输入重新构建 5 个实验与 57 个静态文件，共 144,217,878 字节。静态清单 SHA-256 为 `75e5fc4316dd6c1fcbe727b312f12e23da3ad76d9006af965f06bb75b3877db2`。产品构建输入对应 `9d0405af60ee998ca28d6e9d3d52b5276f0df8d1`，之后至 `f069147` 的差异仅涉及发布预检研究的三个文件。主线核心清单校验通过，共 262 个文件。

本机重新打包的静态 ZIP 通过逐文件复验，SHA-256 为 `5b03fd941b669bc88d1d0aa56019c16c259cdc38ae3d4ec08025f8d7f3fed0c1`。ZIP 预算和 SQLite 状态研究分别在 Python 普通、优化模式下各通过 16 项与 63 项。Web 单测 85 项、G1 契约 341 项及真实 Chromium 制品复核 61 项通过。三个 Guest 集成分组分别通过 19、5 和 8 个场景，覆盖 Stage 01、Stage 05 和 sample-summary v1/v2。HTTP 离线矩阵通过，含断网重启、更新回退与崩溃恢复。

首轮并行运行时 Stage 05 触发运行超时。改为串行后，工作区隔离通过 1 项，五实验 Chromium 离线回归通过 6 项，Stage 05 浏览器生命周期通过 3 项。复跑沿用原有超时配置。五实验从同一缓存运行，核验了 21 项离线资源，服务端收到的离线应用资源请求为 0。全量浏览器的 39 项通过记录来自上一轮本机验收，对应同一静态清单摘要。

G0–G5 已通过。G6 本机验收和核心清单复核已通过，[PR #99](https://github.com/bruceblink/forgelab/pull/99) 于 2026-12-29 合并至 `cbebcfd3711f173d1934cf4203e2ccf8623e77e8`，冻结回执生效：CORE_FROZEN。见 [G6 冻结回执](#g6-冻结回执)。

**历史主线核查基线（2026-12-28）：** `f6ec8d344a5a4af0938334ffd7999d0d2e968229`，Git Tree `0054555cd703d637e83fcf0b1ce3cfda8e8f07d4`。第五个独立模块 sample-summary v2 已完成产品主线技术验收，核心清单与范围检查已合并。

该基线的 [CI](https://github.com/bruceblink/forgelab/actions/runs/52197481782) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52197482808) 四项作业已成功；这是准确提交的 CI 结果，不能单独作为 G6 退出回执。

- 环境锁：[runner/platform-environment.lock.json](runner/platform-environment.lock.json)，身份 `forgelab-go-arm64-20261210-python31411`，负责人批准 Python 专项迁移，PR #47 已验收合并；旧环境锁与历史绿色 CI 保留为原身份证据。G4 新版离线候选在本地实测 Cache.put NetworkError，改为缓存同一份已验证字节后完整 HTTP 离线矩阵通过；不等同真实 HTTPS、Pages 或生产发布验收。
- G4、G5 退出记录分别见 [G4 退出验收](docs/audits/g4-exit-acceptance-20261211.md) 与 [PR #66 正式回执](https://github.com/bruceblink/forgelab/pull/66#issuecomment-7668655191)。第五项和核心清单增量见下方 G6 记录。
- DBL-0 技术来源证据闭包已验收；go-sqldb Stage 01/05 已在 G5 产品主线注册和验收。PR #32 的 SQLite 宿主机探索、#33 Guest 诊断、#34 DBR-01 原型均为历史研究证据。DBR-01 修复 source ID 前的原始日志只绑定旧源码。DBR-02 未实施，TCP/QUIC 600 次正式 Guest 矩阵未执行。统一保留在研究储备。

**2026-12-26 前端设计时的历史核查：** 当时 main 为 `0759bc7d02641dc25d7ca6137971ae07a966f2d3`，[PR #81](https://github.com/bruceblink/forgelab/pull/81) 尚在验收；后续私有双修订 Guest 与第五项产品注册的结果见下方 G6 记录。前端 F0 为设计阶段。

冻结分两层：ENVIRONMENT_PINNED（版本和配置锁入主线、CI 通过）与 CORE_FROZEN（G6 真实平台验收完成）。这两者不得互相代替。

## 3. A：一次性平台闭环

### G0 — 对齐基线与冻结环境

收敛计划、架构和实验范围；固定内核、Go 工具链、构建/验证版本、依赖锁和目标预算；冻结普通 PR 中的环境锁字节。核对实际主线、PR、验收证据、研发责任及可观察的在途变更。允许独立的契约/证据/构建治理变更，不启动第二个活动运行时实现。

当前环境基线：Unkernel v0.3.0-261129-61519ce；Go 1.27.4、linux/arm64、GOARM64=v8.0、CGO_ENABLED=0；Node.js 24.22.3、pnpm 12.24.0；Playwright JS 1.65.1、Chromium 159.0.8154.6/revision 1255；正式 CI Python 精确固定 3.14.11（2026-12-08 正式发布，2026-12-10 负责人批准）。2026-12-11 负责人明确接受本地 Sprite 的 Python 3.14.x 补丁版本差异（已观察 3.14.4），只记录实际偏差，不单独阻塞本地开发或验收；正式 CI 及环境锁不变。构建主机与用户 Guest 分开；GitHub Actions 的 Linux 构建主机不是 ForgeLab 的用户执行后端。确切摘要与校验脚本见 [环境锁说明](docs/platform-environment.md)。

退出：锁文件及检查合并，CI 通过，来源与当前研发责任明确；不得将不可访问的协同工作状态标记为已核实。

**G0 验收记录（2026-12-08）：PASS / OWNER-CONFIRMED。** 环境冻结验收及主线 CI 已通过；项目负责人明确确认 dot 已接手，[Issue #41 交接记录](https://github.com/bruceblink/forgelab/issues/41#issuecomment-7508001088) 已记录并关闭。此为负责人确认，不是对 dot 私有任务 ID、执行环境或工作树的独立认证。该交接为当时组织决议；现行研发责任以第 5 节 2026-12-10 负责人新决议为准。实际写入前核对自己的执行环境、精确 main/PR、工作树和可观察的在途变更，不启动竞争性实现。此项持续检查不扩大 G0 技术冻结范围。


### G1 — 完成唯一契约组件

保留已有三份 Schema、FL-CJSON-1、严格解析、身份/依赖图/配方校验和错误映射。原始完整评审包不可恢复的部分，使用新身份的独立候选向量，经审查明确替代范围，不改写历史摘要。关闭 Issue #37 及剩余覆盖缺口；可信 Go 元数据尚未证明的未引用源码必须拒绝。完成生产校验组件的接口、完整固定向量与 CI，不另写执行协议。

退出：候选替代范围确认、完整契约与生产验证组件可复核，旧协议拒绝；运行时的实际统一接线及故障证据在 G4/G5 验收。G1 不以单个候选 PR 合并判定关闭。

**G1 验收记录（2026-12-09）：PASS / DATA CONTRACT。** 验收基线 `4ebf1c065a986751ecbefa97037c34cd150b8613`，Git Tree `e4ecb701ac504098db4baefb304f2ca0a37871b9`。[最终验收决议](https://github.com/bruceblink/forgelab/pull/42#issuecomment-7539985993) 确认全部 G1 组件及独立替代向量的接受范围；PR #42 普通审查无发现，主线全量 CI 通过，实际复跑 Node 341/341、Chromium 61/61、环境 11/11、三语言基础向量 60/60、Go 独立制品 59/59、重新打包 4/4、独立 Python 复核均通过。旧完整评审包未恢复，不改写历史身份。接受当前受控 gzip/USTAR profile、分层验证接口及固定数据错误映射；不把诊断辅助函数作为执行许可。真实 Go 元数据/合法排除、来源/许可/依赖档案、真实编辑/进程观察、终态锁与资源证据仍分别按 G2–G6 验收。当前活动旧 Runner 尚未替换。写入前核查按第 5 节现行协同规则执行。

### G2 — 固定首批实验来源与构建证据

完成 errgroup provenance 与 DBL-0；以 go-sqldb 为数据库实现/教学唯一事实来源，验证固定 commit/tree、Go 1.27.4 活动文件与排除原因、全部测试变体、历史 WAL/hex、依赖及许可来源记录。不能从文件名或声明推断不活动源码；合法排除须有可信构建证据，不得静默省略。冻结 tag 不移动。

退出：所有首批实验有明确来源、完整输入及可复核的技术依赖闭包，技术缺失项阻塞注册。当前 ForgeLab 自有源码采用 [AGPL-3.0-only](LICENSE)；按 [许可政策决议](docs/audits/g2-owner-license-policy-20261209.md) 记录许可证及分发法律风险，不将法律审批作为独立内部技术或发布门禁。

**G2 验收记录（2026-12-09）：PASS / MERGED。** [PR #43](https://github.com/bruceblink/forgelab/pull/43) 的验收提交为 `94473d8a5f31bc46496234d7c7f2bd77965ab609`；[CI](https://github.com/bruceblink/forgelab/actions/runs/48259216130) 与 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/48259216144) 全部通过，[普通审查](https://github.com/bruceblink/forgelab/pull/43#issuecomment-7540150878) 完成且无发现。Rebase 合并后的主线为 `8e884177deadbfc4fc0ff318f198b6e8a5bfe105`，Git Tree 与验收提交一致，主线两套 CI 复验通过。许可风险按负责人决议记录。 [来源审计及历史 WAL 复跑](docs/audits/g2-source-admission-20261209.md) 记录 Stage 01–05 固定 tag/commit/tree、目标 ARM64 的实际 Go package/test 依赖元数据与开发主机 test/race/vet；五阶段均通过，无外部 Go module 依赖记录。PR #19/#20 历史 WAL 各 15 行，两次生成字节一致，冻结 Stage 05 通过原生兼容性验证；固定摘要与可执行开发复跑脚本已提供。两份合成历史 WAL 原始字节已在 [固定留存目录](docs/audits/g2-history-wal-20261209/README.md) 归档，并以原始摘要和 Stage 05 原生复验绑定。原始日志已在既有授权开发环境的持久化私有目录留存，30 份历史绑定记录、15 份补充记录共 45 份逐文件校验通过，检查点 v38 已创建并确认；[公开索引与许可来源核查](docs/audits/g2-retention-license-20261209.md) 不包含原始日志。旧 errgroup 命令 package 与 negative_control 原生证据保持不变，纯库输入迁移见下。

G2 已补充 [五阶段逐文件来源清单](docs/audits/g2-inventory-20261209/README.md)：103 条固定文件记录、54 条本地编译变体记录（按快照累计），独立重复生成字节一致。Stage 05 的历史 fixture 工具由显式 Go 元数据证明排除于默认活动 package；未分类文件、未审查排除及不一致变体均拒绝。17 项来源审计回归已通过并纳入 CI。

G2 已补充 [errgroup 固定纯库输入迁移证据](docs/audits/g2-errgroup-input-20261209.md)：核验 16 个历史来源文件，确定性材料化 12 个候选文件，保留两个活动纯库 package、四个本地编译变体、五项原始测试及固定 x/sync 依赖。参考解答仅替换一个授权文件，不增加导入；starter 四项预期失败，solution 五项通过，solution race、两者 vet 及 ARM64 交叉编译通过。七项来源变换回归通过，实际迁移证据重复生成字节一致并纳入 CI。此为开发期输入候选，不是正式 Registry/Runner 输入。

G2 已补充 [独立真实多包验收样例](docs/audits/g2-real-module-20261209.md)：9 个固定输入文件、2 个活动纯库 package、7 个实际本地编译变体、5 个顶层测试和 2 个子测试。原生 test/race/vet 及两个 ARM64 测试目标交叉编译通过；实际负例验证同名测试按 package 隔离及相对路径 fixture 缺失失败。保留真实外部测试 ImportMap，证据重复生成字节一致，纳入 CI。此为 G5 输入，未注册或执行真实 Guest。

[负责人许可决议与最终技术核查](docs/audits/g2-owner-license-policy-20261209.md) 已记录 GPLv3 / AGPLv3 声明、固定 Go ARM64 归档与 Unkernel 许可来源、历史对应源码候选实际完整性复验和法律风险；原始预检 BLOCKED 及未验证项目保留。最终审查已修复历史 WAL 复跑仅依赖 Git status 的来源完整性缺口；17 项来源审计回归及真实固定源码 WAL 复跑通过，隐藏工作树变动在生成前拒绝，详见 [最终审查记录](docs/audits/g2-source-admission-20261209.md#十二最终审查历史-wal-复跑来源完整性)。G2 已按上述证据完成最终 CI、普通审查与 Rebase 合并；当前按顺序推进 G3。实际 Tag 再核验、完整 archive/recipe 和真实子进程测试语义分别按 G3/G5 验收。不得提前注册实验、改变冻结环境或部署。

### G3 — 完成唯一通用 Module Builder

实现完整 inventory、package/test DAG、固定依赖 archive、真实 Go test recipe、testmain、importcfg/linkcfg、bundle、Manifest 和 Registry 的数据生成。实验自身 package 在 Guest 编译，外部固定依赖/标准库允许预制。无实验专用构建器，无任意动态下载。

退出：同一构建器支持真实多文件、多 package、同包/外部测试；可重建确定性输入身份，预算和篡改负例通过。

**G3 验收记录（2026-12-10）：PASS / MERGED。** [PR #44](https://github.com/bruceblink/forgelab/pull/44) 的验收提交 `13e5b6b52d5c3371e043d1f3d5bc2c389df1718b` 通过全部 5 项 CI 与最新提交普通审查，无未解决意见；[最终验收决议](https://github.com/bruceblink/forgelab/pull/44#issuecomment-7573255604)。Rebase 合并后实际主线及 Git Tree 见第 2 节，源分支已删除，主线复验全部通过。 [构建图阶段验收](docs/audits/g3-module-graph-20261209.md) 记录开发期通用构建组件 `runner/builder/module_graph.py`：固定输入字节、实际 Go 元数据、内部/外部测试变体、标准库与固定 vendor 依赖 archive 摘要、原始生成 testmain、完整 importcfg/linkcfg、源码与配方记录及 base_module_sha256。四个首批固定输入均实际生成，两次独立源码快照输出一致；本地 19/19 回归通过（CI 默认 17 项，另两项需要本地固定数据库 checkout）。仅修改开发期 Builder 与 CI/证据，不接线活动 Runner。上述增量已验收合并。

[完整制品与参考编译验收](docs/audits/g3-module-bundle-20261209.md) 新增同一开发期 Builder 的实际字节装配、官方目标工具链校验、依赖 ZIP / go.sum / vendor 闭包、确定性 USTAR/gzip 分块、Manifest 与私有候选 Registry 生成；四个首批输入均通过现有 G1 完整字节/身份/配方验证，实际 35 个编译单元、11 个目标使用固定 Go 宿主工具交叉编译/链接成功。13 项制品回归通过；默认 CI 下载一次固定 Go ARM64 发行包及 x/sync ZIP，核对固定摘要后验证独立样例与 errgroup；两份实际数据库 checkout 为本地可选验收。未执行 AArch64 二进制、未发布或注册实验、未接线活动 Runner。此次实测开发 Python 3.13.17 与冻结 CI 3.13.18 有一个补丁版本差异，冻结锁未修改，远端 CI 已通过。

[独立冷缓存验收](https://github.com/bruceblink/forgelab/pull/44#issuecomment-7553673465) 使用两套独立初始空 Go build/module cache 重建四个候选，两套各 24 个输出文件、97,005,241 字节逐字节一致，且与原固定制品身份一致（同一开发主机，未宣称跨主机可重现）。G3 已按顺序闭合。G4/G5 仍须用真实 Unkernel Guest 编译/链接/测试，宿主构建对照不作为执行后端或 Guest 验收。

### G4 — 完成统一 Runner v2

一条 Host/Worker/Guest/Compiler/Result Validator 管线。所有实验通过固定 module 输入和授权编辑执行；每次新 Guest、实际 compile/link/test、唯一终态、真实退出、取消/deadline、输出预算、清理。移除旧四字段请求、固定预编译执行、单文件、固定 CHECKS 和 fallback。

退出：协议、编译图、资源及证据均接入唯一运行时，正负向测试通过。开发期不得发布新旧混合版本。

**历史参考增量（PR #45，已合并）。** [真实 Guest 输入接线参考](docs/audits/g4-guest-input-reference-20261210.md) 复用已验收 G3 errgroup 私有候选及现有 G1 校验器；两次独立 Chromium Worker / Unkernel Guest 在 768 MiB、单 vCPU、无内存降级配置下完成 149/149 文件实际读回、只读写入拒绝、实际 Go 1.27.4 compile/link 版本核验及一个固定普通编译单元的真实 spawn/退出/产物摘要，两次 archive 摘要相同；Guest stop 已观察、Worker terminate 已调用。真实分块篡改在浏览器/Guest 创建前拒绝。仅测试路径，不实现竞争性 Runner，不执行完整 DAG/link/test，不授予成功结果或实验注册。

**G4 历史核心增量（当时为 PARTIAL / CORE MERGED）。** [核心组件验收记录](docs/audits/g4-runtime-core-20261210.md) 与 [PR #47](https://github.com/bruceblink/forgelab/pull/47) 绑定实际 Supervisor、Worker、Guest、编辑检查器与真实制品接线。37 项 Node 回归（含 27 项新 Supervisor）、22 项 Go 编辑检查子测试、19 项构建图、13 项制品回归及 10 项真实 Guest 场景在本地通过。核心增量已通过最新提交完整 CI 与普通审查并 Rebase 合并；合并不代表 G4 整体 PASS。

[PR #48](https://github.com/bruceblink/forgelab/pull/48) 历史产品迁移候选：固定 Registry/Manifest/Bundle、Web UI、v2 工作区、唯一 Worker、统一构建与 format 2 离线缓存；删除旧活动执行路径和预编译实验构建入口。原提交 f671d2afe2a74fddfa46aa13fdcc28f16d593663 的五项 CI 已通过，普通自动审查无法完成，未合并。现将同一 G4 范围的实际工作区与 Host 解压资源闭合修复纳入该 PR，不建立第二集成分支。

[2026-12-11 实际工作区与资源闭合验证](docs/audits/g4-workspace-closure-20261211.md)：Guest 实际源码/fixture 只读挂载、有效字节读回及固定非特权测试身份验证通过；Host 取消/deadline 等待真实原生解码器关闭后才释放 admission。独立复跑 G1 341/341、Web 41/41、真实 Guest 集成 10/10；实际生命周期、输出边界和完整 HTTP 离线复验通过。未证明 OS 物理资源回收、通用权限逃逸或实际 HTTPS/Pages/鉴权。

[PR #48 最终验收](https://github.com/bruceblink/forgelab/pull/48#issuecomment-7610938660)：独立代码审查、PR 全部五项 CI、Rebase 合并、实际 main 5a4f0721af9c2f59a32599a063a88cab997798d0、Git Tree 9961139c9315e4590866cb4e2d2b81f56d0a9848、源分支不存在及合并后的 [CI](https://github.com/bruceblink/forgelab/actions/runs/48718377793) / [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/48718377634) 全部五项作业通过。该增量已验收；G4 整体仍为 PARTIAL。

[PR #49 主线验收](https://github.com/bruceblink/forgelab/pull/49#issuecomment-7614248717)：实际 main fe22659626919b331405927475841c08ae527100，Git Tree c7396512d44b1658c33f7dc0f048469cdb8eb9a8；[CI](https://github.com/bruceblink/forgelab/actions/runs/48736118058) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/48736118075) 共五项作业通过，产品浏览器 22/22、真实 Guest 集成 10/10、完整 HTTP 离线矩阵通过。该异常存储恢复增量已合并；[合并后实质审查意见](https://github.com/bruceblink/forgelab/pull/49#discussion_r4884679029) 指出 IndexedDB 无法打开时 fallback-only 重置仍不完整，该缺陷随后由 PR #51 修复并完成主线复验，原审查线程已解决。

[Issue #46](https://github.com/bruceblink/forgelab/issues/46) 的 G4 后续缺陷修复与验收链。[Worker Registry 授权闭合](docs/audits/g4-worker-registry-20261211.md) 修复实际 Worker 使用消息 binding 充当授权来源的契约缺陷；产品 Worker 与 Host 使用同一构建时固定 Registry 的独立快照，私有集成样例仅在测试环境提供固定测试 Registry。[PR #50 最终验收](https://github.com/bruceblink/forgelab/pull/50#issuecomment-7616306126)：独立审查、完整 PR CI、Rebase 合并与实际 main 47f1741f31d8f712b41f177896306fae06da9739 / Tree a45c2d244391b10842749166bca64f051875772c 的两套主线 CI 均通过；实际 Guest 13/13、产品浏览器 22/22、负向生命周期 9/9，Worker Registry 授权闭合增量已验收。源分支不存在。[PR #51 最终验收](https://github.com/bruceblink/forgelab/pull/51#issuecomment-7619978827)：fallback-only 重置修复已独立审查、完整 CI、Rebase 合并；实际 main `1d04cb0ec5ee02f5191874bdafd364dc3dabcc93`、Tree `7b00b8cc7d90268016ac716c2e870ee64e0f9e0f`，两套主线 CI 全部五项作业通过。产品浏览器 26/26、负向生命周期 11/11；历史记录保留，暂不可访问的主库不虚报删除。[PR #52 最终验收](https://github.com/bruceblink/forgelab/pull/52#issuecomment-7621636066)：终态耗时修复已 Rebase 合并，实际 main 8894b204dad00d1af0d2b6039777212a9836b377 / Tree 19640dbeb54639b6974d837e3ffc597c0a389cf4，PR 和主线各五项 CI 通过，Web 45/45、G1 341/341、实际 Guest 13/13、产品浏览器 26/26、负向生命周期 11/11、真实解码关闭及完整 HTTP 离线矩阵通过。[PR #53 最终验收](https://github.com/bruceblink/forgelab/pull/53#issuecomment-7624547961)：非法 Unicode 请求关联字段修复已 Rebase 合并，实际 main a7887c2a0c3d6998e896c862fd0a12c06f2f6a46 / Tree e2fb4e94e1119a8ac06d74fbeee0dc4a859eaded。PR 与主线各五项 CI 通过，九个非法输入子场景、Web 46/46、G1 341/341、真实 Guest 13/13、产品浏览器 26/26、负向生命周期 11/11、完整 HTTP 离线矩阵与正式冻结环境通过。本地 Python 补丁差异经负责人接受，原记录保留。现行契约允许强制终止后的 Guest stop unconfirmed；Worker terminate called 不等于 OS 物理资源回收，不能额外宣称此类证明。**G4 退出验收（2026-12-11）：PASS / RECORD INTEGRATED。** [正式审计](docs/audits/g4-exit-acceptance-20261211.md) 将四类 G4 退出条件与准确代码基线、完整 push CI、真实 Guest 场景、本地独立复跑及已解决审查线程绑定。此次只归档验收证据和更新计划；记录 [PR #54](https://github.com/bruceblink/forgelab/pull/54#issuecomment-7625502081) 已完成审查、五项 PR CI、Rebase 与准确主线复验，Issue #46 已关闭并补齐正式回执。G4 PASS，按顺序进入 G5。第一项只验收 errgroup；多包私有样例、Stage 01/05 尚未完成 G5 产品验收，不提前注册。CORE_FROZEN 尚未达成。

### G5 — 完成首批真实验收

严格依次验收 errgroup、独立真实多包样例、DBL-1 Stage 01、Stage 05。保留现有 UI 与 IndexedDB，完成阅读→编辑→运行→故障分析→重跑→保存/导出。覆盖断网、资源损坏、取消、超时、输出上限、清理与缓存身份，记录实际 Chromium、Guest、工具链、制品和运行证据。Stage 05 试点不代表 Stage 02–04 已独立注册。

**G5 当前状态：PASS / G5.1 PASS / G5.2 PASS / G5.3 PASS / G5.4 PASS。** [errgroup 学习闭环实测](docs/audits/g5-errgroup-learning-loop-20261211.md) 和 [机器可读真实终态](docs/audits/g5-errgroup-learning-loop-20261211.json) 绑定已验收 G4 主线及新增测试。[PR #55 最终验收](https://github.com/bruceblink/forgelab/pull/55#issuecomment-7626513249)：实际 main `e0f4cadf74ff4834be75b3c76649eae5f23dccc8` / Tree `f47cbe0028d68ddb99ccebb5aca939605b2ae28c`，PR 和准确主线 CI 各 5/5，G1 341/341、staged Web 46/46、真实 Guest 13/13、产品 27/27、负向生命周期 11/11、完整 HTTP 离线矩阵及冻结环境均通过。新增学习闭环三次实际 Guest，主线 starter exit 1、两次授权编辑/导入后重跑 exit 0，检查 1/5、5/5、5/5，保存/导出/刷新恢复及历史隔离通过。G5.1 正式 PASS。

G5.2 第一增量：[多实验制品暂存及验证](docs/audits/g5-multi-asset-set-20261212.md) 复用既有两个真实候选和同一 Builder/验证器，私有双条目集合 7/7 回归通过，固定实验无编辑权限，跨身份替换、重复/缺失/额外目录、失败不生成部分集合均拒绝。Web 46/46、G1 341/341、离线清单/许可证 6/6、Pages 预览 1/1、静态构建通过；现有正式 errgroup catalog 及 40 文件静态 inventory 原字节不变。完整 corpus 构建纳入新增回归。[PR #56 最终验收](https://github.com/bruceblink/forgelab/pull/56#issuecomment-7629693609)：实际 main cac148eca0825e4ab160142bbd42d9a0543d4718 / Tree a2c8167d33d058b2598ad84e8ed13aca31d16bfb，准确 PR/主线 CI 各五项通过，真实双制品 7/7，原有产品、Guest 和离线矩阵无回归。基础增量 PASS。

G5.2 第二增量：[多实验离线发行身份](docs/audits/g5-offline-release-set-20261212.md) 将静态 inventory / offline Manifest 迁移为 format 3 runners 集合，Runner Contract v2 不变。实际同一打包器、同一 Service Worker、完整真实双制品的私有环回 Chromium 安装及断网资源读回通过；新增回归 6/6，两个 Manifest、七个分块均实际验证，断网无网络请求。正式 catalog 与运行时不变。[PR #57 最终验收](https://github.com/bruceblink/forgelab/pull/57#issuecomment-7637381039)：实际 main 6f2a37a897d4712119bbcf9e8236e224c504eadc / Tree 5b5f2b25074f35d266717740b1b9c8170c382a23，PR/主线各五项 CI 通过，双制品离线 6/6，9/9 断网资源读回、0 网络请求、完整 HTTP 矩阵及既有产品回归均通过。离线发行集合增量 PASS；跨格式旧发行实机更新未验收。

G5.2 第三增量：[实验选择与工作区隔离](docs/audits/g5-workspace-selection-20261212.md)。页面绑定编译时 Registry 中的 Manifest 身份，实验选择与 hash 导航经同一保存/运行门禁；固定实验 edit=null、无源码编辑，工作区与 fallback/pending/history 按 Manifest 分离，旧全局历史仅由默认 errgroup 导出。私有双候选产品构建复用同一 UI/Runner，实际 Chromium/Unkernel 固定样例完成 7 个编译单元、2 个链接及测试目标、5/5 检查、exit 0；保存失败拒绝切换、运行中 hash 切换拒绝、跨身份导入、fallback 恢复和独立重置均实测。此增量当时的正式 catalog 仍仅 errgroup。[PR #58 最终验收](https://github.com/bruceblink/forgelab/pull/58#issuecomment-7641833042)：实际 main e36a2a4702df465c43efac0d982c9e0b0fb6e8d7 / Tree a9127bee854bd2009fc00e74b1f375bcb93baa51，PR 与准确主线 CI 各五项通过，实际双候选 Guest 7/2/5、exit 0，六项隔离断言与完整 HTTP 矩阵均通过。工作区隔离增量 PASS。

G5.2 第四增量：[正式双实验注册与真实产品验收](docs/audits/g5-registered-multi-package-20261212.md)。默认构建与编译时 catalog 原子选择同一审核双制品集合，保留 errgroup 原身份、固定多包 edit=null；不新增执行后端。实际正式候选构建、在线工作区隔离、实际 Unkernel Guest 集成（14 项，保留验证过的未注册测试专用 revision 与矛盾 binding 拒绝）、实际双实验离线运行与固定缓存分块损坏拒绝均通过本地验证。两实验离线各 5/5 checks、exit 0；9 个制品资源 SHA-256 匹配，无应用资源网络请求或响应，浏览器级 Worker 更新探测被服务端阻断。旧产品 27/27、Web 46/46、G1 341/341、原静态与离线回归通过。[PR #59 最终验收](https://github.com/bruceblink/forgelab/pull/59#issuecomment-7643057380)：实际 main f3529e53ac3072373f3c764d69366d50c75f435a / Tree 9a83ed438f9c0b0077c488bc33c32a8f3a5bf6e3，准确 PR/main 各五项 CI 成功，从源重建双制品、实际 Guest 14/14、产品27/27、负向11/11、双制品与工作区8/8、双实验离线6/6、完整 Python HTTP 矩阵均通过。正式注册增量 PASS。

G5.2 第五增量：[固定多包生命周期与退出证据](docs/audits/g5-fixed-lifecycle-20261212.md) 及 [实际结构化记录](docs/audits/g5-fixed-lifecycle-20261212.json)。固定实验真实 compile 阶段取消、Manifest 加载 deadline、缺失 Manifest、损坏 artifact 分块及三次独立恢复运行在正式产品构建实测通过（新增浏览器测试3/3，7次不同 run_id/7个 Worker；其中三次成功各7编译单元/2测试目标/5检查，输出402字节、未截断；取消明确 guest_stop=unconfirmed，未宣称物理回收）。固定模块编辑权限为空，未篡改源码制造忙循环/输出溢出；运行中 deadline 和 64 KiB 输出溢出保留共享 Runner 的 errgroup 真实回归，固定样例专属覆盖为实际加载 deadline、编译取消、原身份重跑、资源损坏与历史恢复。原正向、负向 CI 自动发现新增测试，不删减既有门禁。[PR #60 正式退出回执](https://github.com/bruceblink/forgelab/pull/60#issuecomment-7645198795)：准确主线 84bbd7ba33820ee8a89ebb74781abaea32482338 / Tree 6cf083c9b76cafe6f1790a1641b1512cd30ab746，PR/main 各五项作业成功，真实 Guest 14/14、正向 30/30、负向 14/14、固定生命周期和双实验离线复验通过。G5.2 正式 PASS，进入 G5.3 Stage 01。不将跨格式更新、跨标签全局互斥、固定实验人为输出溢出或固定测试进程繁忙 deadline 宣称为已验收。

G5.3 第一增量：[Stage 01 固定源码准入与私有制品](docs/audits/g5-stage01-admission-20261212.md)。复用 G2 源码审计器与 G3 Module Builder，核对固定 checkout、全部九个文件、Git blob 与 SHA-256；私有三候选 corpus 从源重建，原有两实验身份保持不变，Stage 01 完整验证摘要与 G3 记录一致。新增五项本地测试通过；本地 Python 3.14.4 非冻结 3.14.11，正式 CI 须按冻结环境复验。CI 新增精确上游 commit 获取与测试，不降低现有门禁。产品 catalog、Runner v2、UI、静态发布不变。[PR #61 正式退出回执](https://github.com/bruceblink/forgelab/pull/61#issuecomment-7650680038)：准确主线 b6d55b10a504ea42c6a25b07064bde269ec036d1 / Tree 2ed8c82357e4b3939853b340633cd82957525968，PR/main 各五项作业通过，冻结 Python 3.14.11 下新增准入回归 5/5。G5.3.1 PASS。

G5.3 第二增量：[Stage 01 正式产品注册候选](docs/audits/g5-stage01-registration-20261212.md) / [机器记录](docs/audits/g5-stage01-registration-20261212.json)。三实验产品 Registry、固定源码及独立 MIT notice、真实产品工作区、Guest 19/19、离线三实验真实运行与两固定缓存损坏拒绝完成本地验证；源码准入 6/6、Web 46/46、制品集合 7/7、离线 6/6、静态构建通过。[PR #62 正式退出回执](https://github.com/bruceblink/forgelab/pull/62#issuecomment-7652039984)：准确主线 765f8ebe4866814bc6cf8dcd519bacd7ee45b576 / Tree 5610ea66241d79cf2af646c8d3d09085a57ef648；PR/main 各五项作业通过，冻结环境下源码准入 6/6、真实 Guest 19/19、产品 30/30、负向 14/14、三实验离线及完整 HTTP 回归通过。Stage 01 主线离线 14346ms、3 编译单元/1 目标/2 检查全部通过；无应用网络请求或成功网络响应。G5.3 正式 PASS。

G5.4 第一增量：[Stage 05 固定源码准入与私有制品](docs/audits/g5-stage05-admission-20261212.md) / [机器记录](docs/audits/g5-stage05-admission-20261212.json)。复用 Stage 01 的准入与构建逻辑；仅允许两个已审核数据库快照，核查 Stage 05 全部 38 个文件，其中 23 个构建输入、15 个审计排除项（含历史 WAL helper）。从源码实际构建四候选，已有三实验身份不变，Stage 05 完整摘要匹配 G3 审计，新增回归 6/6。正式三实验 catalog 与 Runner 契约保持不变。[PR #63 正式退出回执](https://github.com/bruceblink/forgelab/pull/63#issuecomment-7662142974)：准确主线 d605b6185a4e6de7d369f7b7f68ecc0c11bc9e49 / Tree fb2e9fcb94e659d068e7bc262e5262bb3132d9a8；PR/main 各五项作业通过，冻结 Python 3.14.11 源码准入 6/6，G5.4.1 PASS。

G5.4 第二增量：[Stage 05 真实私有 Guest 预验收](docs/audits/g5-stage05-private-guest-20261213.md) / [机器记录](docs/audits/g5-stage05-private-guest-20261213.json)。本地真实 Chromium/Unkernel 五项通过；两次完整运行各 21 编译单元、7 测试目标、47 检查，耗时 96513ms/94673ms，编译及测试二进制摘要一致。实际产品 Worker 拒绝未注册 Stage 05，篡改、编译取消、恢复均符合契约。产品 Registry 仍为三项，原有制品集合测试 7/7。正式 CI 从固定源码重建四候选并保留原有全部门禁。[PR #64 正式退出回执](https://github.com/bruceblink/forgelab/pull/64#issuecomment-7666033286)：准确主线 0c2334f5e50fa5c1f3deb1375fb418d05f3e4472 / Tree 21572cf6da7d5e80e6d4c9d6d355592366caf051；集成 PR/main 各五项作业通过，主线两次私有 Guest 77340ms/78606ms，均 47/47，原有产品及离线矩阵通过。G5.4.2 PASS。

G5.4 第三增量：[Stage 05 正式产品注册候选](docs/audits/g5-stage05-registration-20261213.md) / [机器记录](docs/audits/g5-stage05-registration-20261213.json)。本地四实验 Registry、原有三身份不变、Web 46/46、制品集合 7/7、实际产品 Guest 5/5、四工作区 1/1、离线集合 6/6、实际 Stage 05 加载期限及重跑 1/1；四实验实际离线运行全部 exit 0，Stage 05 47 检查通过。三个固定缓存负例均拒绝，无应用资源网络回退。新增完整产品生命周期矩阵；现有运行时契约与预算不变。[PR #66 正式退出回执](https://github.com/bruceblink/forgelab/pull/66#issuecomment-7668655191)：准确主线 d66495d7a5d28dbf45436bb61d842c623bff3995 / Tree 4e08f12c6b81db57a4c92b451ee0f88ab173357b；PR/main 各五项作业通过，正向 33/33、负向 17/17、原 Guest 19/19、Stage 05 Guest 5/5，四实验离线和生命周期通过。Stage 05 主线完整运行 73845ms/76379ms、工作区 73489ms、离线 74502ms，均 47/47；离线 56 文件/120017723 bytes、17 个 Manifest/chunk 资源、0 应用请求/0 成功响应、19 个被阻断更新探测。G5.4.3 / G5.4 / G5 技术退出 PASS。

退出：首批实验实际共享同一 Builder/Runner，真实浏览器矩阵全部通过。

### G6 — 原子切换与平台核心冻结

退役活动旧执行路径，确认单一 Registry、唯一协议和统一预算；历史结果只读，版本缓存不混用。核对现有离线、鉴权和实际发布边界：不新增产品功能，不降低来源/制品完整性、Access 或权限门禁；许可证与对应源码分发法律风险按负责人决议记录，不作为独立内部门禁。当前生产版本和发布授权仍须实际核对；核心验收不是部署授权。

**G6.1 候选：注册声明与展示数据分离。** [实施与本地证据](docs/audits/g6-reviewed-declarations-20261213.md)。新建 experiments/product-registry.json 作为唯一已审核产品构建选择和展示元数据声明，引用历史候选摘要/参考编辑证据；构建期校验固定来源、身份、重复项、路径及权限，运行时仍仅信任原生成 Registry。四个已验收实验的生成 Registry 完整字节不变；本地 Node 5/5、真实制品集合 7/7、Web 46/46、TypeScript/静态构建、真实 Chromium 展示 1/1 通过。待完整 PR/main CI 及审查。该增量仅解除暂存选择和展示的硬编码；来源准入与源码获取、静态来源/notice 约束、其余产品特定代码与测试仍需收敛。不得提前冻结核心，不启动 B。

**G6 源码选择增量（已验收，PASS）。** 产品构建通过同一已审核声明解析器选择固定 go-sqldb 输入、获取精确 commit，并要求完整 checkout 集合；继续核对 Git tree、逐文件来源和历史 G3 候选身份。保留 G5 历史私有回放接口，不新增产品实验、不改变生成 Registry 或 Runner。[PR #68 最终主线回执](https://github.com/bruceblink/forgelab/pull/68#issuecomment-7670988212) 确认 Rebase 合并后准确主线 `2146f17230366db38d7d7d5aed676533e24497a7` 的原五项 CI 全部通过，真实四候选身份保持、产品34/34、重复负向17/17及完整HTTP离线验收通过。本地 Sprite 传输故障未取得本地复验证据，正式远端 CI 已完成。不据此宣告 CORE_FROZEN。G2 历史 inventory 路径、两种本地 module 准入、静态来源与 notice 仍待通用化。

**CI 独立优化（2026-12-13，PASS）。** 按负责人指令优先收敛重复构建/测试与触发范围，依据 [CI 策略与基线](docs/ci-policy.md) 验收，不改变 G6 退出条件、Runner 或冻结环境。当前候选将原正向全量 suite 与重复负向子集收敛为一次不带过滤的全量 suite，保留所有独立 Guest、契约、工作区、离线和静态检查。PR 只存 inventory、main push 保留完整静态制品；[PR #69 最终主线回执](https://github.com/bruceblink/forgelab/pull/69#issuecomment-7673178298) 确认准确主线四项作业及完整静态归档通过。主线实际累计1309秒，旧基线2448秒（实际差1139秒，非稳定节省率）。文档路径和取消事件行为仅配置审查。

**G6 来源清单绑定增量（PASS）。** 产品声明内部 schema_version 2 绑定四个历史来源 inventory 的相对路径及原始 SHA-256；JS 解析、Python 准入及暂存 Manifest 的 provenance/origin.json 身份一致，保留历史证据原字节和现有制品身份。保留 G3 私有回放接口及两种历史本地 module 材料化适配器，不宣称任意新 module 准入完成。新增路径、符号链接、字节摘要及来源身份拒绝回归；[PR #70 最终主线验收](https://github.com/bruceblink/forgelab/pull/70#issuecomment-7674448314) 已确认准确合并主线 `fff3d2a077a7f511a4048b5b9e6270cb8f28d5f9` 四项 CI 与真实四候选身份保持、完整离线、静态归档均通过。

**G6 材料化与固定依赖声明增量（PASS）。** 产品声明内部 schema_version 3 增加受限材料化类型与依赖归档摘要，产品本地 module 选择不再绑定固定实验 ID；通用固定模块路径/完整 inventory 验证与私有材料化，保留 errgroup 历史适配器及旧回放接口。Builder 接收准确依赖映射，拒绝缺失/额外/冲突/篡改，暂存比对实际 Manifest 依赖集合。[PR #71 最终主线验收](https://github.com/bruceblink/forgelab/pull/71#issuecomment-7675299570) 确认准确主线四项 CI、原四制品身份及完整离线通过。新本地 module 的独立 Git 来源与真实端到端验收仍待完成。

**G6 依赖归档获取增量（PASS）。** 产品构建由唯一产品声明导出确定性依赖集合，按固定 HTTPS Go proxy 获取精确版本；本地覆盖严格核对完整集合与 SHA-256，拒绝缺失、额外、冲突和符号链接。Builder 与安装器重新验证归档集合，历史 positional x/sync 接口保留，现有固定 notices 集合仍 fail closed。新增专项测试9/9、本地真实 HTTPS 下载26990字节及22 ZIP成员验证通过；本地 Python3.14.4，完整源码重建尝试未取得结果。[PR #72 最终主线验收](https://github.com/bruceblink/forgelab/pull/72#issuecomment-7676880875) 确认准确合并主线四项 CI、真实四候选及原身份、完整离线和静态归档通过。

**G6 Runner notices 声明与静态闭包增量（PASS）。** 使用 experiments/runner-notices.json 声明固定 Go 归档、全部已审核依赖归档与外部源码许可覆盖，JS 解析器为安装器和静态验证器提供同一严格计划。五份既有 notice 原字节保持，外部源码 commit 与后置许可记录、Git blob、原始摘要绑定。新增 JS 6/6、Python 真实归档及合成第二依赖 5/5、本地既有四候选静态目录与 Pages 隔离预览回归1/1通过。保持原 opensource.txt 文本，验证其准确 notice 和外部源码引用；后续还需完整产品源码索引生成、独立 Git 来源认证与真实新增模块验收。[PR #73 最终主线验收](https://github.com/bruceblink/forgelab/pull/73#issuecomment-7685021229) 确认准确合并主线四项 CI、原四候选与五份许可证原摘要、完整离线及静态归档通过。

**G6 完整产品源码索引增量（PASS）。** 产品声明内部 schema_version 4 显式绑定历史 errgroup origin_root（必须与固定适配器一致）；完整 opensource.txt 由可信安装器按审核产品/notice 声明、固定环境锁和 Unkernel 来源证据确定性生成，作为同一安装事务内的生成文件，移除旧手工清单。索引覆盖全部已审核实验 commit/tree、准确模块路径、inventory/Manifest/artifact/base module 摘要、依赖及后置许可来源；静态验证器比较完整字节、编译 Registry 与真实制品身份。原制品与五份 notice 原摘要保持；索引字节变化将改变静态及离线 release 身份，不能复用旧验收。新增 JS5/5（连同既有声明/notice 共21/21）、历史路径拒绝 Python1/1、本地真实已验收 corpus 暂存/安装、53文件静态目录、Pages preview1/1（含索引篡改拒绝）通过。[PR #74 最终主线验收](https://github.com/bruceblink/forgelab/pull/74#issuecomment-7687477591) 确认准确主线 d33e7fcd6b1c17a3a4e94307ce78d6d3165fe1d4 四项 CI、原四制品及五份 notice 原身份、53 个静态文件完整归档复验与新离线身份通过。独立 Git 来源认证及新模块真实端到端验收仍需后续增量；不提前 CORE_FROZEN。

**G6 独立 Git 对象来源证明增量（PASS）。** [实施范围与本地证据](docs/audits/g6-git-source-proof-20261214.md)。在共同材料化入口重新读取并计算固定 commit、root tree、模块子树及全部普通 blob 的 Git 对象摘要，与审核 inventory 的路径、字节数、SHA-256 及已有 mode/blob 绑定；拒绝伪造 commit/tree、增删文件、错误内容、符号链接和替换引用。浅克隆缺少历史 commit 时，只向固定仓库获取准确 commit 至临时 bare 对象库，完整验证后删除临时库，不修改调用方 checkout。历史 errgroup 派生与原始 blob、普通本地模块与实际工作区、数据库全树与既有 clean checkout 同时绑定。专项9/9、真实历史两子树16/16及9/9、真实数据库准入9/9及38/38、实际 GitHub HTTPS 浅克隆获取2/2、Stage 01/05 非全量重建回归5/5与12/12通过；本地非冻结 Node/Python 版本，完整四候选制品重建、PR/main 全量 CI、静态与离线复验均已通过，见最终核查。无新实验注册；Git 对象内容证明不等于签名认证或远端所有权证明。

**G6 第五项独立模块产品候选（技术验收通过）：** [实际产品候选验收](docs/audits/g6-sample-summary-product-candidate-20261226.md)；仅增加 sample-summary v2，原四项身份、固定核心、私有 v1 回放及实际验收条件保持。PR #85 Rebase 合并至准确主线 `68db5915457c3741e5c1b98ad5bda28f3a7c8511`；[CI](https://github.com/bruceblink/forgelab/actions/runs/51930345620) 三项及 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/51930345645) 全部成功。独立下载完整 artifact 17906486115，ZIP SHA-256 `fd33e61548a789fd062db4728f4cd038c1475bf8b4f93ae1c2208ae5a39bca1f`；57 个实际静态文件共 144217878 字节、全部逐文件摘要及闭包一致，inventory SHA-256 `75e5fc4316dd6c1fcbe727b312f12e23da3ad76d9006af965f06bb75b3877db2` 与 PR inventory 原字节相等。G6 剩余核心冻结和 Release 技术门禁继续按顺序推进；未授权部署或发布。

**G6 核心文件清单与变更范围检查（历史增量）：** [核心与范围约定](docs/core-inventory.md) 固定共享源码、资源、测试与 CI 的 Git 路径、mode、大小和 SHA-256，并限制普通实验、追加证据、研究和说明文档的变更范围。`68103e7a17424e3f7621c1a29f8b671c502a9f27` 已将检查接入 contract-reference；该准确主线的 [CI](https://github.com/bruceblink/forgelab/actions/runs/51941315235) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/51941315264) 四项作业通过，57 文件静态归档复核见 [发布证据预检研究](research/g6-release-preflight/README.md)。现行核心维护和冻结状态见下方回执。签名、来源证明、Tag 与部署授权由正式发布流程独立验收。

**G6 研究记录。** R2、外部检查点、双人签署及 SQLite 状态转换留作研究。预检对 CI、制品及清单的校验供发布准备参考，运行重跑与制品绑定仍是正式发布的技术问题。见 [签名核心转换研究](research/g6-signed-core-transition/README.md) 和 [发布证据预检](research/g6-release-preflight/README.md)。

#### G6 冻结与维护流程

1. 负责人最终维护代码和合并变更。G6 冻结依据本机验收、现有核心清单以及经负责人合入主线的冻结回执。GitHub 分支规则由负责人自行管理。
2. 普通 PR 在准备合并的准确提交上运行 `python3 -B scripts/check-core-inventory.py --base <准确的主线基线>`。检查绑定核心文件的路径、模式、大小和 SHA-256，并核对整个 PR 的范围。核心变更、清单漂移和混合变更范围都由检查拒绝。见 [核心清单检查原理](docs/core-inventory.md)。
3. 核心确需修改时单开维护 PR，记录原因、准确基线、候选 tree、变更路径及旧、新清单摘要。负责人核对实际 Git 差异和批准范围，在可信 checkout 重新生成并核对候选清单，重跑受影响的测试及产品验收。普通检查继续拒绝核心变更，维护 PR 凭专项记录验收。合并后复核实际 tree 和清单，并记录新基线。
4. 冻结回执绑定准确 Git 提交、核心清单 SHA-256 和静态清单 SHA-256。验收覆盖正常运行、资源缺失和损坏、取消与超时、工作区隔离、离线更新和恢复。静态清单字节一致时，可复用对应的浏览器和离线验收证据。本回执由负责人合入主线后，G6 状态为 CORE_FROZEN。

#### G6 冻结回执

本机验收基线为 `6075b58238ad7c2bf289233ea17bcb3c3b6dd970`，Git Tree `82f44a3fe1eeb155746e9501edc3a3f7508effa8`。核心清单覆盖 262 个文件，SHA-256 为 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`。

本机使用 Python 3.14.11 按固定输入重建 5 个实验，验证 57 个静态文件、144,217,878 字节。静态清单 SHA-256 为 `75e5fc4316dd6c1fcbe727b312f12e23da3ad76d9006af965f06bb75b3877db2`，与前次完整浏览器和离线验收的清单原字节一致。本地归档按该清单逐项复验通过，归档 SHA-256 为 `5b03fd941b669bc88d1d0aa56019c16c259cdc38ae3d4ec08025f8d7f3fed0c1`。

本轮通过核心清单测试 15 项、环境核验 18 项、离线发布门禁 9 项、Web 单测 85 项及 Chromium 实测 4 项。浏览器覆盖五项实验的注册展示、真实 Guest 的 starter 与参考解答、损坏制品拒绝、取消后重跑。工作区隔离、五实验离线和更新失败恢复的完整证据来自同一静态清单的既有验收。正式发布按第 6 节独立验收。

回执复核基线为主线 `ed8546afe45d51df224dfc12dc0e9ded380a153d`，Git Tree `c6eef52b6652b4a7f32bb2f5ab273bc97da16743`。与上面的本机验收基线相比，仅 `DEVELOPMENT_PLAN.md` 和 `README.md` 变化，实测 262 个核心文件的清单摘要一致。负责人已移除 GitHub 分支规则这一冻结条件。本回执经负责人合入 `main` 后，G6 冻结生效。

## 4. F：产品化前端 VNext（2026-12-26 用户新决策）

只重新设计浏览器产品壳。旧 UI 作为回归基线保留；现有运行时、Go/Unkernel、Manifest、生成 Registry、Module Builder、Worker、预算与真实验收门禁不降低。新候选静态应用先在同仓库隔离目录（候选 `web-next/`）开发，不另建远程仓库、不修改生产 Pages 入口。全部产品设计以 [DESIGN.md](DESIGN.md) 为准。

- F0 设计冻结（2026-12-29，DESIGN_FROZEN）：已完成真实用例盘点、六个产品区域、功能范围和失败状态、原创高保真明暗主题及四视口原型。负责人已评审确认 V8.1 视觉、布局和功能边界。见下方 [F0 设计冻结回执](#f0-设计冻结回执)。仅冻结设计和合成交互，不代表真实功能完成。
- F1 技术架构与候选前端（隔离研究已实现并通过本机验证）。评估并固定前端框架和依赖锁，建立界面框架、组件与路由，使用类型化接口读取现有 product wiring。把工作区、运行、存储和授权的现有接口整理为可测适配，不另实现执行器或直接写真实用户历史。独立构建并核验离线和访问边界，初期使用合成数据。完成条件为隔离候选、框架 ADR 和组件、键盘、路由、接口测试。正式产品接线和发布仍未验收。
- F2 真实运行/研究工作流：逐条接入当前真实 Registry 和 Supervisor、授权编辑、保存、取消、真实输出、证据与历史/迁移；实现目录、环境诊断、访问控制与用户可理解的失败恢复；五个既有已准入实验全部保持真实正反向验收。同版/跨版身份隔离、旧结果回读与数据回滚；不创建伪造运行指标。
- F3 完整产品验收：真实浏览器、窄宽/缩放/明暗/无障碍、性能与资源、错误/偏好/状态恢复；真实 Guest 全量、授权、静态资源、license/source、HTTPS/COOP/COEP、Service Worker 离线、真实登录与拒绝边界。新 UI 发行身份与缓存版本不可照搬旧制品；核心摘要若涉及新适配文件，按独立范围审查与全量 CI 记录新准确冻结身份，不降低 G6。
- F4 原子切换：用户确认设计与所有适用验收后，更新默认前端发布入口；独立受保护预览先测新候选，以实际静态归档和运行证据验证发布及旧版本回退。保留原发布和数据，未授权不触发正式部署。F 与 A 完整关闭后再进入 B。

### F0 设计冻结回执

2026-12-29，负责人确认 V8.1 设计并授权提交、推送、合并。归档 [PR #100](https://github.com/bruceblink/Forgelab/pull/100) 已 Rebase 合并，准确主线归档提交 `612368bd9f621fd8b420104147faf575baa8708b`，Git Tree `0e4d36d98aff23dc4c54e151570c84f1c8a355a4`。归档只新增 `research/f0-frontend-prototype-v8-1/` 下 77 个文件，所有既有文件的 Git blob 与 mode 均保持一致；G6 核心清单 262 个文件的 SHA-256 保持 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`。不改变生产入口或触发生产发布。

- 设计基准：[V8.1 HTML 原型](research/f0-frontend-prototype-v8-1/ForgeLab-F0-V8.html)，SHA-256 `833362a78b442d5bef4607641f151f846da917f3969046da687394ce06035fe7`；[令牌](research/f0-frontend-prototype-v8-1/tokens.json)、[组件规范](research/f0-frontend-prototype-v8-1/V8-original-review.md)、[补验报告与复跑说明](research/f0-frontend-prototype-v8-1/README.md)、[实际截图索引](research/f0-frontend-prototype-v8-1/screenshots.html)、[完整性清单](research/f0-frontend-prototype-v8-1/SHA256SUMS)。归档中的原始评审报告保留历史状态，本回执记录后续批准，不修改原始证据。
- Chromium 161.0.8219.4、Playwright 1.66.1，1440×900、1280×800、768×1024、390×844 四个视口，浅色/深色，100%/200% 根字号，六个区域：96/96 布局组合；50/50 主交互、5/5 补充交互，合计 55/55，含五项实验各四种合成运行终态、移动触摸关键操作、键盘焦点以及合成证据导出。56 张实际 PNG。主测试无页面 JavaScript 错误、无 HTTP/HTTPS 外部请求。浏览器验收范围不包括真实浏览器 UI 缩放、全量 WCAG 审计、实体 iOS Safari、Firefox、真实 Guest、真实持久化或生产接线。
- 归档 PR 准确 head `d0f79a563abe71470426db35670a7e9e7605c22e`。该提交的 [CI](https://github.com/bruceblink/Forgelab/actions/runs/52447618719) 中的 native-reference、web、contract-reference 作业和 [Browser Runtime](https://github.com/bruceblink/Forgelab/actions/runs/52447618738) 中的 browser 作业均已通过（4/4）。合并后 Git Tree 与已通过 PR 完全一致。准确归档提交 `612368bd9f621fd8b420104147faf575baa8708b` 的 main push [CI](https://github.com/bruceblink/forgelab/actions/runs/52450826703) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52450826724) 也已通过，共 4/4 作业。
- G6 保持 CORE_FROZEN，F0 DESIGN_FROZEN 是视觉和功能边界决策。F1 隔离研究进度见下方回执。保留唯一 product wiring、五项实际注册实验、真实授权和现有运行验收要求。

### F1 隔离候选进度回执

[候选说明与复验命令](research/f1-frontend-architecture/README.md) 记录架构决策、运行边界和各阶段证据。F1-A 实现只读目录，F1-B 实现运行、工作区和访问适配，F1-C 实现界面框架、导航和目录筛选。三者均在独立研究目录验证，未接入真实执行、用户写入或登录。

- F1-A 主线为 `ac6681f0fe8086fdee8b6993124400524ca66deb`，Tree 为 `203c189ed4c48bffb3e20263ebf8cea5aba71167`。Node 8/8、Chromium 布局 32/32。该准确提交的 [CI](https://github.com/bruceblink/forgelab/actions/runs/52459121576) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52459121626) 共 4/4 作业通过。现有 CI 未调用 F1 候选测试。
- F1-B 主线为 `16f6ff8e97d6ae0ab3183bff648862b15ca9a5d0`，Tree 为 `3890123fc6ce99259e24e08ef7fac4db584208f2`。本机 Node 37/37、Chromium 布局 32/32。准确主线 [CI](https://github.com/bruceblink/forgelab/actions/runs/52544879126) 已通过 3/3 作业，[Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52544879128) 已通过 1/1。
- F1-C 主线为 `a7ca1c0e2f0de8514e73ba5db766b2bcf5b720b2`，Tree 为 `e4021fc5f5826a56f71e2b3d74d2fbc83a311e1f`。本机 Node 41/41、Chromium 布局 96/96。准确主线 [CI](https://github.com/bruceblink/forgelab/actions/runs/52546916537) 已通过 3/3 作业，[Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52546916539) 已通过 1/1。布局覆盖六区域、四视口、明暗主题和 16/32 px 根字号，未测试浏览器界面缩放。
- F1-C 支持按完整摘要恢复选择、筛选和键盘焦点操作。构建时读取真实目录，适配负例使用合成数据和既有记录，页面未接入真实执行。收藏仅在当前标签页内有效。已加载页面可离线导航，候选无存储调用、Worker 或外部请求。首次离线加载和刷新未验收。从 F1-C 准确提交干净导出后，离线安装和构建通过，HTML、JS、CSS 与本机产物一致。Chromium 161.0.8219.4 另跑布局 96/96。
- F1-B 和 F1-C 验证使用 Node.js 24.22.3、pnpm 12.24.0、TypeScript 5.9.3、Vite 8.4.0。浏览器测试使用 Python 3.14.11、Playwright Python 1.65.2 和无头 Chromium 159.0.8154.6。冻结安装、严格类型检查和构建通过。
- F1-B 和 F1-C 的现有主线工作流验证原产品，未包含 F1 候选测试。
- 262 个核心文件的摘要保持不变，核心清单测试 15/15、环境测试 18/18 通过。F1-A 基线 `ac6681f` 的 CI 归档 18120017651 和 F1-C 主线 CI 归档 18155579624 均已分别核验 ZIP 摘要。两份归档解压后，57 个静态文件逐一比较，内容完全相同，共 144,217,878 字节。两份静态清单也逐字节相同。清单 SHA-256 为 `75e5fc4316dd6c1fcbe727b312f12e23da3ad76d9006af965f06bb75b3877db2`。在独立目录以临时端口 14783 复验原产品，Web 单测 85/85，`pnpm run test:browser` 全套 39/39。此结果不能代表新界面的真实 Guest 验收。

### F2 候选范围转换回执

负责人同意使用 `web-next/` 并在 `main` 开发。专项转换分两次推送。主会话与独立只读代理审查了起点、候选范围和实际变更。审查未使用人工签名。[专项记录](docs/audits/f2-web-next-scope-v1.json) 绑定起点和清单摘要，不能证明审查者身份。

- 起点为 `e8e05d9b5c4f479176d86ed983541009aedc287c`，Git Tree 为 `1e4055b96b3b9ee6e9a1a3dcdafac24ccae9d73e`。前置提交 `135f433b75601e591d8dfe83771e550476ae0416` 只新增专项记录。其 Git Tree 为 `0be32bbad4e605a72b0ee9256ffe6304d02e41c7`。去除该记录后的树与起点一致。
- 转换提交 `1e469cf9d97cba917632623a47ca4a59dcffc1f5` 的唯一父提交为前置提交。实际 Git Tree 为 `59ddc5ef9ecc91d5c82572e92057220a03d5fa68`。去除专项记录后的树与预审树 `ee5c2454d6291234bc0c289b2ce1897a28f5e372` 一致。只修改 `scripts/check-core-inventory.py`、`tests/core-inventory.test.py`、`docs/core-inventory.md` 和 `runner/core-inventory.json`。
- 旧清单 SHA-256 为 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`，新清单为 `4a65240685cab52f5f7dfe4a1b2bbe8e9787369049673ca0c318f3cc55fdab6c`。262 个路径及 Git mode 均保持一致。清单内仅检查器、测试和范围说明的内容摘要变化。
- 检查器测试在 Python 普通和 `-O` 模式下各通过 28/28。原产品 Web 单测 85/85、环境检查 18/18 通过。[前置提交 CI](https://github.com/bruceblink/forgelab/actions/runs/52554388158) 和 [转换提交 CI](https://github.com/bruceblink/forgelab/actions/runs/52554551527) 各通过三项作业。核验时 [前置 Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52554388937) 和 [转换 Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52554551258) 仍在运行，远端完整验收尚未完成。

转换后 `web-next/` 可作为独立范围开发。

### F2-A 本机候选回执

F2-A 已推送至 `main`，提交为 `2c7fcd3e16fd2f5d05997e22d49abac49a907236`，Git Tree 为 `420757ad36112453911682454586e9d7f1c40840`。变更仅涉及 `web-next/`。[本机复跑说明](web-next/README.md) 列出构建和浏览器测试命令。

- 本机离线冻结安装、`pnpm test` 46/46、类型检查和构建通过。候选静态目录含 56 个文件，共 142,141,280 字节。候选复用原产品的五项注册身份和一个 Worker 入口。
- 无头 Chromium 159.0.8154.6 完成 96 个布局组合和 14 次真实 Worker 终态检查。五项实验均验证了缺失 Manifest 时拒绝运行及恢复。可编辑实验的起始代码按预期仅通过 1/5 项检查（`TEST_EXIT`），加载参考解答后通过 5/5 项检查。四项固定实验的检查结果分别为 5/5、2/2、47/47 和 2/2。
- 超时和编译期间取消后均可重跑。取消时 `guest_stop` 为 `unconfirmed`，Worker 终止调用已发生。测试未观察到页面异常或外部请求。
- 候选仅在本机受限预览中使用。草稿和最近结果保存在当前标签页内存中。F2 仍只完成部分工作，持久化历史、登录、完整离线和发布尚未验收。F2-A 的远端验收尚未确认。

## 4.1 B：冻结后的唯一日常开发路线

按顺序增加实验，不再推进平台功能路线：

1. DBL 固定实验：Stage 01 Memory KV → Stage 02 B+Tree → Stage 03 Pager/Cache → Stage 04 WAL/Durable KV → Stage 05 Table/Schema/Codec。复用已经真实验收的试点。
2. DBL 授权可编辑版本与 Stage 06+：仅在前一阶段通过后，使用同一冻结契约。go-sqldb 由对应实验任务驱动，不另设平行实现路线。
3. DBR-01 与 DBR-02：在现有能力内完成公平对照、采样、正确性和原始证据；不把 tmpfs 语义解释成物理断电耐久性。
4. 其他已登记 Go 系统工程实验（并发、数据库、性能与网络）：按准入条件逐项转化。TCP/QUIC 如缺现有 Unkernel 网络能力，标记 BLOCKED，不为它改平台或使用宿主替代执行。
5. 持续登记新实验，逐项审查、开发、真实验收及合并。

每个实验必须使用冻结的运行环境。实验可以拥有自己的固定 Go module 依赖、fixture、教学源码、检查和报告，但不得改变共享 Node/pnpm 依赖、Go/Unkernel 版本、资源预算、Runner、协议、构建算法、共享 UI 或存储格式。正式注册必须通过来源、完整源码/依赖、真实 Guest、资源及结果校验，并保留许可及法律风险记录。不能满足条件的课题只保留研究原型。详见 [实验准入](experiments/README.md)。

实验 PR 只修改该实验目录、必要的声明式目录/Registry 输入及由固定构建器生成的制品与证据。合并前用现有核心清单校验文件摘要和 PR 范围。仅安全、正确性或已验证的环境不可用问题允许独立维护 PR，按 [G6 冻结与维护流程](#g6-冻结与维护流程) 记录新的冻结基线。正常版本升级、功能扩张与商业化不再是例行任务。

## 5. 交付与状态纪律

**现行研发责任。** 负责人负责最终维护与合并，协作者可提交单主题变更和本机验收证据。

**历史协同约定（2026-12-10）。** 项目负责人明确：“dot目前只是协同开发，解除这个阻塞”。当时由主线开发会话负责组织 ForgeLab 的实施、测试、验收、代码审查和合并；dot 为协同开发者，不再是唯一运行时代码写入者。此决议替代历史独占研发安排，解除等待 dot 接收回执、私有任务状态或工作树移交的阻塞，详见 [Issue #46 负责人决议](https://github.com/bruceblink/forgelab/issues/46#issuecomment-7576813114)。不要求 dot 停止全部协同活动，也不宣称已核实其不可见私有状态。

**PR #75 最终核查（2026-12-14）：** Rebase 合并至 516a2d9d3279f794b619b6b12f6841ae6ff2ca35 / Tree 1b0701198e871ffe2514aca2ed76c4343240e7cf；[CI](https://github.com/bruceblink/forgelab/actions/runs/49224007069) 及 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/49224007082) 四项通过，四候选 12 个身份摘要、五份 notice 摘要一致，完整离线及工作区验收通过，静态归档 16722349493。G6 仍为 PARTIAL，不宣告 CORE_FROZEN。

**非竞争性联合安全维护：** Keystone Phoenix 联合认证维护（2026-12-14，PR #76 已合并）：服务端 [PR #57](https://github.com/bruceblink/keystone-phoenix/pull/57) 已合并至 ce9b09a18b0eff2b07bc498be93f9e65a7d2c7d0，[CI](https://github.com/bruceblink/keystone-phoenix/actions/runs/49223748943) 测试及 Fly.io 部署成功。ForgeLab 消费端仅在桥接和新鲜 REST 能力校验成功后发布认证状态；503、403、401、超时及非法响应清除令牌、角色和权益，区分不可用与正常退出；绑定消息来源窗口与请求代次，禁止迟到响应恢复旧权限。令牌到期清理、管理员视图退出及重试状态已接入。恢复工作区实际认证专项 27/27、Web 72 通过/1 项缺少产品制品而跳过、TypeScript 通过、真实 Chromium 159.0.8154.6 模拟 HTTPS 跨来源回归 1/1。Node 24.22.1 非冻结 24.22.3，完整远端 PR 门禁通过；不等于生产双站点登录、Cookie 或跨站部署验收。未改 Runner、合同、Go/Unkernel 冻结环境、依赖锁及部署配置。

**PR #76 合并记录：** 准确候选 c619b2955a95077283f6bbda9f34b9fac21ddb47、Tree 735612b3cbce2451d540ab63fd71c3dc58508cac，[CI 49229168903](https://github.com/bruceblink/forgelab/actions/runs/49229168903) / [Browser Runtime 49229168881](https://github.com/bruceblink/forgelab/actions/runs/49229168881) 四项通过；73 项带制品 Web、35 项浏览器，四候选 12 个摘要及五份 notices 一致，PR inventory 16726705085。合并至 4137a51fbbdfeeab708513495b133879cd6d2884，源分支已删除；[主线 CI 49275404424](https://github.com/bruceblink/forgelab/actions/runs/49275404424) 三项通过，[Browser Runtime 49275404463](https://github.com/bruceblink/forgelab/actions/runs/49275404463) 以最终结果为准；G6 PARTIAL。服务端 [Keystone PR #58](https://github.com/bruceblink/keystone-phoenix/pull/58) 已合并，主线 [CI 49275436984](https://github.com/bruceblink/keystone-phoenix/actions/runs/49275436984) 测试及部署成功。

**联合 POST 注销迁移（PR #77 已合并，生产联调仍待完成）：** 客户端使用 credentials:include 的 JSON POST `/forgelab/session/logout`，严格校验响应，5 秒超时终止请求、拒绝重定向、失败不回退 GET；503 保持未确认注销并允许重试。新增 12 项客户端回归；认证专项 39/39、Web 85/85、全量浏览器 36/36、四候选 12 个身份与五份 notice 摘要保持一致，Guest、工作区、离线和 Pages preview 通过。精确合并验收见 [PR #77 回执](https://github.com/bruceblink/forgelab/pull/77#issuecomment-7701250683)：候选 `d3003cd8f2b8031c10a94da841b79b73837b6e0b`，PR CI/Browser Runtime 四项通过；准确上一 main 四项通过并归档静态制品。Keystone PR #59 已合并、准确主线测试与部署成功；正式 dash 域无凭据探针验证允许来源 OPTIONS/POST、拒绝非允许来源及不可信来源旧 GET。尚未验证用户真实 Cookie 与 COOP/COEP 双站点联调；不触发 ForgeLab 新生产部署、不删除旧 GET，也不因此关闭 G6。

**研究归档（PR #78 已合并，非产品实验）：** 2026-12-16 将 LibreDesk Go 规则引擎可靠性研究包放入 `research/libredesk-rule-reliability/`。PR #78 精确头的 Web、native-reference、contract-reference、Browser Runtime 门禁通过；只归档既有研究源码、设计和日志，不代表冻结 Go 1.27.4 复跑或真实 Guest 验收，不进入 Registry、不改变 G6 或 B 的顺序。未来若转成产品实验，仍须从实验准入与完整真实验收重新开始。

WIP=1 约束唯一活动主线实施主题及集成 PR，不限制已协调的非竞争性协同贡献。每次写入前核对实际 main、开放 PR、分支、自己的工作树及可观察的在途变更；若发现同一实现任务或文件存在实际竞争写入，先协调冲突或暂避相应修改。无实际冲突证据时直接推进，不设额外交接门禁。仅保留一个活动 Runner、一个执行契约及一个集成路径。

负责人以本机测试和变更范围检查验收 G6 与日常维护。正式发布继续遵循 Release 规范。

Designed、Implemented、Verified（范围/证据）、Merged、Released 分开记录。以单主题 PR 提交，记录实际验收，交由负责人最终合并。有权限时清理已合并的源分支。发布与部署分别授权，非发布 PR 沿用 [CF-Pages-Skip]。既有工作流的触发范围见 [CI 策略](docs/ci-policy.md)。

冻结状态以 G6 回执为准。G6 通过后推进 F1–F4，F 完成后进入 B。后续计划更新记录实际进度、阻塞与实验顺序。

## 6. Release 治理（2026-12-13）

[Release 规范](docs/release.md) 为唯一发布流程，[CHANGELOG](CHANGELOG.md) 为版本变更记录，[部署手册](docs/cloudflare.md) 为 Cloudflare Pages 操作与回滚说明。发布治理不改变 G6 → F → B 的实施顺序、运行契约或平台冻结范围；F0 可按上述约束并行设计。

首个正式产品版本须在 G6 退出后按 Release 规范走单独的版本准备 PR。发布门禁继续核对准确提交的测试和构建结果、静态制品清单与归档、唯一 Tag、签名、构建来源证明及独立部署授权。版本准备沿用 [CF-Pages-Skip]。合并后先验收准确 main SHA 的 push CI，再创建不可移动的正式 Tag。任何证据缺失或不匹配时停止发布，保留上一已验证部署供回滚。

发布记录分别标记 PREPARING、CI_VERIFIED、TAGGED、ASSETS_VERIFIED、RELEASED 与 DEPLOYED；失败或缺失证据即 BLOCKED。GitHub Release 与实际 Pages 部署分离，生产配置/权限/实际验收和回滚均须独立核验。首次正式版本号尚未选择，不以历史部署、开发进度或未发布日志推断已发布版本。
