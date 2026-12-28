# G6 外部签名核心维护转换研究

本目录是独立研究，不是已生效的核心维护入口。只读取 Git 对象，使用合成 Ed25519 密钥进行签名和验证实验，不读取实际 GitHub 或发布签名私钥，不修改现行核心校验器、CI、运行时、发布或部署权限。

## 记录与核验约定

外部签名记录采用确定性 JSON（ASCII、键排序、无空白、拒绝重复成员）。签名覆盖完整原始规范化字节。记录包含格式、仓库、独立审核 ID、用途、单调序号、签名公钥 SHA-256、签发和过期时间，以及：

- 准确 base commit 和候选 Git tree。
- 旧、新核心文件清单原始 SHA-256。
- 全部实际变更路径，每个路径在转换前后的 Git mode、原始大小、SHA-256；增删的一侧为 null。

读取 Git 原始 blob，禁止替换对象。旧、新清单必须分别与实际完整核心路径集合及字节完全相等，拒绝漏项、非普通文件及实验/研究/文档夹带。路径分类来自当前固定核心范围约定，未从候选代码加载；后续若修改规范须单独复核。基线必须是候选的祖先。签名绑定候选 tree 而非可随 Rebase 变化的候选 commit；正式发布仍须绑定准确实际 main commit 及其全部验收。

信任公钥、其 DER 摘要、仓库、独立审核 ID、当前可信 base、下一序号和允许变更的精确路径集合都来自候选树之外的可信状态，而不是记录自带授权。采用固定 Ed25519 SPKI 格式，签名前后使用同一公钥快照。时间窗口最长一小时，仅接受当前时间处于有效期内的记录。错误签名、错误身份、错误用途、未审核路径、清单不一致、混合范围或过期记录均拒绝。

验证器只返回 RESEARCH_SIGNATURE_VERIFIED_ONLY 及建议下一状态。实际可信状态推进后，旧记录因序号不匹配而拒绝。**同一未推进状态下重复验证仍会成功**；本原型没有持久状态、原子消费、多进程竞争控制或组织真实信任根。部署技术门禁前须独立建立这些机制以及实际独立审核和签名策略，不能将此研究替换现行核心校验器。

## 实测

2026-12-26，Python 3.13.18、OpenSSL 4.1.0，使用临时隔离 Git 仓库与一次性合成密钥：

- 普通及 Python 优化模式各 14 项测试全部通过。使用实际 Ed25519 签名、验签及 Git 对象/提交，非模拟签名。
- 错误签名、信任公钥、签名记录规范化、重复成员、过期、未授权路径、错误 base/tree/摘要、混合实验、非普通文件、清单缺失，以及可信序号推进后的重放均正确拒绝。
- 独立读取实际 main `9355c397a75e71e4cc510f6e8b7d71cfcf09374c` 的全部 262 个核心 Git blob 重新生成原始清单，摘要 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3` 与现行清单完全一致。

```sh
cd research/g6-signed-core-transition
python3 -B -m unittest -v test_verify.py
python3 -B -O -m unittest test_verify.py
```

所有真实签名密钥保留在测试临时目录，测试结束清理；无密钥或批准记录提交仓库。未选择真实信任身份、未实际授权核心转换、未变更 GitHub 保护规则。后续需独立审查一次准确核心机制安装转换及长期信任状态来源，重新完成全量 CI/Guest/静态归档/离线验收；仍不标记 CORE_FROZEN，不发布、部署或进入 F1/B。

## 2026-12-26 增量：外部持久防重放状态

基线：ForgeLab main `f2cfe8a7008273b704d4bfdd39450b1471d29415`。原 `verify.py` 及其 14 项签名核验保持不变。新增 `replay_store.py`，仅在候选目录之外的受信任本地 SQLite 数据库内消耗研究凭证；不修改真实 Git 引用、核心清单、CI、运行时、发布和部署。

- 由可信维护方显式初始化数据库，记录仓库、公钥摘要、当前基线及下一序号。已有文件禁止覆盖，读取缺失数据库直接失败，不自动重新初始化。
- 独立审核 ID 和精确允许路径必须由外部可信调用方提供。签名内容本身不授予审核权限。
- `BEGIN IMMEDIATE` 串行化跨进程读取、验签与写入。获得锁后采样可信时间；验签失败不修改状态。成功时在同一事务写入凭证摘要、基线、候选、清单摘要和审核 ID，再推进基线与序号；提交后才返回 `RESEARCH_RECEIPT_CONSUMED_ONLY`。
- 使用 SQLite DELETE journal 和 FULL synchronous。两进程竞争同一凭证时只有一次提交；如果事务中断，重启后恢复旧状态。如果提交后调用者丢失响应，重放仍拒绝，应先核对消耗记录，而不是重新初始化。

实际环境：Dot 云 Linux、Python 3.12.16、SQLite 3.55.0、OpenSSL 3.5.10；为独立研究环境，不声称冻结产品工具链验收。临时 Git 仓库、真实 SQLite 文件、真实合成 Ed25519 签名；普通与优化模式均为 26/26（原 14 + 新 12）。新测试覆盖缺失数据库、重复初始化、候选内状态路径、重启重放、无效签名、过期、未审核路径、SQLite UPDATE 故障、双独立进程竞争、INSERT 后 UPDATE 前进程退出、COMMIT 后进程退出及连续两次有效转换。

```sh
cd research/g6-signed-core-transition
python3 -B -m unittest -v test_verify.py test_replay_store.py
python3 -B -O -m unittest -v test_verify.py test_replay_store.py
```

边界：仅单机受信任目录及独立调用方，尚无实际身份、目录权限部署策略、备份回退检测、断电/磁盘故障证据、跨机器一致性或真实 Git 引用变更的一致提交协议。进程退出测试不是物理断电测试；外部状态被回滚或替换时仍需独立防护。研究凭证消耗不等于实际核心转换已批准或已合并。正式接入前需确定真实信任根、独立审核、外部持久状态及恢复治理，再审核准确核心安装转换和全量验收。G6 仍 PARTIAL；不进入 F1/B，不发布或生产部署。

## 2026-12-27 增量：Rebase 后的外部状态协调

基线为 main `5a9def921078af41c60f5ed70771f58bd517765e`。已有一次性消耗模型将候选 commit 作为下一可信基线；但 Rebase Merge 可能产生不同 commit，即使 parent 与 tree 一致。新增独立的 `transition_store.py`，保留原研究验证器和一次性模型，不修改生产核心清单及 CI。

新模型限定为单提交、一个准确 parent 的候选转换：

- PREPARED 在外部 SQLite 事务中核验签名、当前基线、下一序号、候选 parent 和 tree、完整文件清单及审核范围。保留凭证原始摘要，不推进可信基线，不修改 Git 引用。只允许一个等待中的转换。
- 独立合并方负责实际 Git 引用变更。若 main 仍在原基线，返回等待；若 main 的唯一 parent 与批准基线一致且 tree 和核心清单摘要一致，FINALIZED 在同一 SQLite 事务记录实际 main commit，推进可信基线和序号。
- 内容或 parent 不符时停止，不自动重签、不自动重放、不修改 Git 引用。响应丢失后仅在外部状态仍准确一致时允许幂等确认。
- 测试使用真实 Git Rebase、实际合成 Ed25519 签名、SQLite 文件及独立进程退出。真实 Git 仓库均在临时目录中；不读取真实签名密钥，不修改远端。

此机制仅是研究原型。SQLite 事务与外部 Git 引用不存在共同原子提交点；重复读取不能证明独立合并方的身份、授权时刻或读后引用不再变化。生产需要独立可信信任根、真实合并事件及权限、外部持久状态防回退、并发写者协调与恢复治理。进程终止不等同物理断电。G6 仍 PARTIAL；不进入 F1/B，不发布、部署或将合成测试视为真实核心冻结。

实测环境：Dot 云 Linux、Python 3.12.16、SQLite 3.55.0、OpenSSL 3.5.10。此环境不代表被冻结的完整产品工具链。

```sh
cd research/g6-signed-core-transition
python3 -B -m unittest -v test_verify.py test_replay_store.py test_transition_store.py
python3 -B -O -m unittest -v test_verify.py test_replay_store.py test_transition_store.py
```

普通与优化模式各 36/36 项通过（原 26 项、新增 10 项）。现行核心清单检查 262 文件，摘要保持 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`，核心清单回归测试 15/15 项通过。

## 后续增量：独立可信检查点与备份回退检测

基线 main `546c2f44c2441cc4ae0895477620ff9bb5cdf76f`。原 PREPARED/FINALIZED 研究能处理 Git Rebase 与数据库事务中断，但旧 SQLite 备份恢复后，若 Git main 仍在原基线，旧凭证可再次通过原研究入口。单独依赖数据库内序号不能发现这类回退。

新增研究入口 `prepare_anchored` 和 `finalize_anchored`。调用方必须提供已独立信任的检查点摘要；在同一 SQLite 写事务内核验完整逻辑状态（仓库、公钥摘要、可信 base、序号及全部按序转换记录，含 PREPARED），而非比较数据库文件或仅比较序号。成功变更在提交事务前计算下一摘要，提交后才返回。调用方应在独立可信设施中持久记录该摘要并完成核对，才允许后续操作；原研究入口仍用于对照，不提供备份回退保护。

旧备份、同序号记录篡改、数据库比外部锚更新、缺失/格式错误的锚均拒绝。不自动采用当前数据库计算的摘要，不自动初始化、重签或修复。即使响应丢失时数据库比外部记录更新，也保持阻塞，直到独立审核实际历史。该研究只检测与独立可信检查点不同的数据库状态，不实现检查点设施自身的身份验证、原子更新、跨机器一致性或防回退策略。若检查点与数据库同时回退，无法检测；不得将 `checkpoint` 读回值直接视为可信批准。

测试使用真实 Git、SQLite backup API、合成 Ed25519 签名；明确复现旧入口恢复备份后接受同一凭证。新增 6 项测试覆盖两种备份/引用回退、响应丢失、同序号篡改、正常等待与幂等确认以及缺失/非法锚。普通及优化模式均运行既有 36 项和新增 6 项测试。仍为 G6 独立研究，不修改 CORE 清单、CI、运行时、真实信任根、Tag、Release 或部署，不进入 F1/B。

```sh
cd research/g6-signed-core-transition
python3 -B -m unittest -v test_verify.py test_replay_store.py test_transition_store.py test_anchored_transition.py
python3 -B -O -m unittest -v test_verify.py test_replay_store.py test_transition_store.py test_anchored_transition.py
```

## 本机研究增量：响应丢失后的只读恢复证据

基线为 main `f428f5ca538c59f8c1b38e187054bc881afa44f6`。`recovery_evidence.py` 的 `inspect` 供受信任调用方对一次状态变化生成 `RESEARCH_MANUAL_REVIEW_ONLY` 报告：分别接受旧数据库快照、当前数据库、独立可信旧检查点、候选 commit、原始凭证及签名、公钥、外部审核范围和待核验的历史时间。旧快照必须匹配旧检查点，旧状态须匹配外部信任输入。通过真实签名及 Git 对象核查后，只接受一次 PREPARED 或一次 PREPARED→FINALIZED 的精确逻辑变化，保留其他历史记录；Rebase 后核对实际 main 的唯一 parent、tree 和核心清单。额外核查两库的 SQLite 完整性、预期 schema、状态与连续历史一致性，拒绝正在观察期间检测到的库内容、文件身份或 main 变化。

返回结果列明凭证摘要、仓库、公钥摘要、审核 ID、允许路径、候选 tree、核心清单摘要及观察到的状态。**观察到的检查点不是新的可信授权**；报告不更新数据库、检查点或 Git ref，也不能批准恢复。历史时间为调用方提供的断言，不能证明凭证实际被接受的时间或合并者身份。前后读取和文件身份检查无法排除中途变化后恢复；旧锚及其独立性、审核范围、密钥、Git ref 的权威性均需外部验证。SQLite 以 `mode=ro` 与只读事务读取，但活动 WAL 可能涉及 SQLite sidecar 及共享内存，不能将此描述为对文件系统绝无副作用。数据库与外部检查点或 Git 引用不存在共同原子提交；报告也不能证明物理断电行为或外部设施不会同时回退。

本机在 Python 3.12.14、SQLite 3.53.1 和 OpenSSL 3.5.7 下执行真实临时 Git、SQLite 和合成签名测试。普通与优化模式各 56/56 项通过，包含既有回归及 14 项恢复证据场景。工作区 Python 3.14.11 缺少 `_sqlite3`，无法运行 SQLite 相关测试；这不是冻结产品环境或 G6 整体验收。

```sh
cd research/g6-signed-core-transition
python3 -B -m unittest -q test_verify.py test_replay_store.py test_transition_store.py test_anchored_transition.py test_recovery_evidence.py
python3 -B -O -m unittest -q test_verify.py test_replay_store.py test_transition_store.py test_anchored_transition.py test_recovery_evidence.py
```

正式接入仍需选定真实信任根、独立审核主体、受保护的检查点设施和恢复治理，审查准确核心安装转换并完成产品验收。研究报告不能替代这些条件。

### 离线命令行

受信调用方可以使用 `python3 -B recovery_evidence.py --help` 查看必填参数。`--root` 指向本地 Git 仓库；`--old-snapshot` 和 `--current-db` 指向工作树外的旧快照与当前库；`--old-anchor` 是独立可信的旧检查点摘要。`--candidate` 是完整候选 commit，`--receipt`、`--signature` 和 `--public-key` 指向原始凭证、64 字节二进制签名和公钥。`--trust` 指向工作树外独立审核的 JSON 文件，包含且仅包含 `repository`、`key_sha256`、`current_base`、`next_sequence`、`review_id`、`allowed_paths`；`--asserted-time` 是明确提供的正整数 UTC Unix 秒，表示待核验的历史时间，而不是可信时间证明。

信任文件和凭证按有界普通文件读取，不接受最终路径为符号链接或命名管道；公钥读取一次后固定。检查成功时 stdout 输出单份 JSON，状态为 `RESEARCH_MANUAL_REVIEW_ONLY`；失败时 stderr 输出有限长度原因、stdout 不输出成功报告。CLI 不更新数据库、检查点或 Git ref，不提供自动修复选项。CLI 仅接受可识别的 Git 2.56.1 或更新的三段正式版本号；版本无法识别时拒绝。Git 子进程禁用懒加载和交互提示，并隔离调用方 `GIT_*` 环境及系统/全局 Git 配置。仓库本地配置仍可能引用外部文件或对象库；调用方仍须独立保障仓库与网络隔离的可信性。验签使用临时文件，活动 SQLite WAL 可能使用 sidecar；两者不代表可信状态已获批准或持久化。

本机以 Git 2.56.1、Python 3.12.14、SQLite 3.53.1、OpenSSL 3.5.7 验证命令行与既有研究回归，普通和优化模式各 62/62 项通过；包含真实临时 Git 和 SQLite、合成签名、非法或超限文件、信任文件位置、伪造 Git 环境及成功前后状态未变。缺失 promisor 对象的检查使用本地临时 bare 仓库：CLI 拒绝自动获取缺失对象，允许懒加载的对照成功获取，全程无公网访问。签名检查与文件系统行为的结果仅适用于记录的环境，仍不是完整冻结环境验收。

### Python 3.14 SQLite 连接清理

本机使用已校验发行包的 Python 3.14.11（SQLite 3.46.1）复跑时，发现研究测试以 SQLite 连接作为事务上下文后没有显式关闭，且 `_open` 初始化语句异常时未关闭已建立连接。研究实现现会在初始化失败时关闭连接并重抛；测试在保留原有事务提交与回滚语义的同时显式关闭连接。新增 PRAGMA 和 BEGIN 故障注入，验证异常后连接无法继续使用。普通和优化模式各 63/63 项通过，启用 ResourceWarning 后两次日志均无 SQLite 未关闭警告。本增量只针对研究代码及其测试，不授予核心转换或发布权限。
