# ForgeLab 开发计划与验收记录

2027-01-02。唯一执行顺序：核心冻结（已完成）→ 产品前端（当前 F2）→ 实验扩展（暂不启动）。[产品与架构设计](DESIGN.md) 定义交互和模块职责；[Runner Contract](runner/contract/contract.md) 定义执行语义。

## 网站独立部署规则（2027-01-02）

负责人本次授权仅更新现有 ForgeLab 正式网站，不创建 Git 标签、GitHub Release、预览站或额外域名。
以下规则仅替代本次前端切换所涉及的正式版本和独立预览前置要求。
产品发行继续遵循[正式发布规范](docs/release.md)，不把网站更新计为首个正式版本、F3 全部通过或离线授权。

1. 固定代码提交 `afc00317d4dbcf88f5ed88daf7d9afbcc3905537`，确认主线 CI 和 Browser Runtime 全部通过。
   若仅增加本计划说明，逐文件核查差异。检查 262 个冻结文件不变。禁止用开发样例、负向资产或旧网页作为新版入口。
2. 使用核验过的正向参考资源构建 `web-next/dist`，固定依赖锁、生产 Keylo 发行者与已登记的公开客户端。
   仅申请 openid，回调严格为 https://lab.likanug.top/ 。不得携带客户端密钥或授予受限权限。
   先验收无头浏览器布局、源码、实际实验、登录跳转和拒绝回调，记录文件清单、字节数及 SHA-256。
3. 保留已验证的上一部署 ID 与回滚路径。直接更新原 Pages 生产项目，保持 DNS、Access 和预览策略不变。
   只交付核对一致的文件，不启用生产离线或增加公开内容范围。核验正式域名、部署提交、逐项文件摘要、
   HTTPS、COOP/COEP、Wasm MIME、浏览器隔离、真实实验及访客访问。
4. 核对生产登录、回调清理、刷新和退出。当前退出仅清除 ForgeLab 本地身份，不退出 Keylo 其他应用。
   账号验证由用户在站点完成，不记录口令、验证码或令牌。未完成真实登录时明确标注待验收。
   部署或验收出现功能错误时停止切换或回滚到上一已验证部署，然后复核正式入口。

## 1. 当前工作

F2-B 草稿已通过本机候选验收。当前只推进 **F2-C：运行证据与历史**。候选仅在本机受限预览，原产品仍使用 `web/dist`。不开发远程执行、多语言运行时、容器池或付费服务。

### 2027-01-02 进度核对

以[第 111 号变更](https://github.com/bruceblink/Forgelab/pull/111)合并后的主线 `e1d6114bb3c97ed6a4118c988b438e4d4821f058` 为准。[CI](https://github.com/bruceblink/Forgelab/actions/runs/53230596668)和[浏览器运行时](https://github.com/bruceblink/Forgelab/actions/runs/53230596652)通过，不代表部署。

- **数据层已合入**：[存储实现](web-next/src/storage.ts)只读旧工作区，隔离异常记录。候选运行库按运行编号保存唯一终态；同一内容不重复计数，不同内容拒绝覆盖。
- **候选界面可用**：[工作区](web-next/src/workspace-view.ts)由用户明确保存当次终态。写入失败保留结果并允许重试；不自动保存，不将取消请求当成取消完成。
- **只读列表已接入候选**：[浏览器回归](web-next/tests/browser-history.mjs)覆盖摘要过滤和按键分页。每页最多处理十条记录，额外读取一个键判断是否还有下一页，空页也可能有下一页。不能按键推断时间，不能把历史摘要标为刚验证的运行。

- **[第 119 号变更](https://github.com/bruceblink/Forgelab/pull/119)已合并**：[当前实验历史列表](web-next/src/run-list.ts)按运行编号分页，区分未保存、当前页无匹配、读取失败和末页。[隔离浏览器用例](web-next/tests/browser-run-list.mjs)覆盖连续翻页、刷新、重试、切换后迟到结果、窄屏、明暗主题及键盘操作。历史摘要不代表重新运行验证，F2-C 尚未完成。

### F2-C 剩余顺序

1. 增加可核对的时间、退出状态、检查、日志和制品详情。无时间的历史记录显示未知，不补造时间。先确认数据保留上限和满额处理，不静默删除。验证同编号冲突、重复回放、取消与超时。
2. 在隔离浏览器验证显式导入导出、范围校验、跨版本迁移中断与回退，比较原数据未变。完整记录候选与旧库的读写边界后再判断 F2-C 是否完成。不得改写 G6 冻结核心。

## 2. 实施与验收

每次只推进一项。限定在 `web-next/`，按[本机复验说明](web-next/README.md)执行冻结安装、单元测试、类型检查、构建及无头 Chromium 复验。每次保留准确提交、环境、步骤、结果和失败样例；新增检查不得代替原有布局与真实运行覆盖。

1. **F2-B：草稿（本机候选已通过）。** 沿用既有工作区存储接口。按实验、修订和清单摘要隔离。只允许保存授权文件，重置前确认。验证刷新恢复、跨实验切换、取消重置、写入失败时保留编辑内容并提示重试。以隔离浏览器配置测试，不写真实用户记录。
2. **F2-C：运行证据与历史。** 按运行标识保存唯一终态、检查、日志和制品身份。重复回放不得重复计数；取消时保留真实停止状态。验证只读旧记录、显式导入导出、越权文件拒绝、跨版本迁移中断及回退。保留旧数据，不在两个入口同时写入。
3. **F2-D：环境与访问。** 显示资源、版本和浏览器能力，区分尚未检查、不可用和拒绝访问。验证缺失资源、离线、登录过期及无权限场景的提示和恢复。模拟登录不得计入真实授权验收。
4. **F2 退出。** 按[设计验收要求](DESIGN.md#6-验收要求)逐项核对六区工作流。五个实验须分别保留正常与拒绝路径，验证取消、超时、重跑以及错误恢复。未解决的数据丢失、越权或证据错配问题阻止进入 F3。

- F3 完整产品验收：真实浏览器、窄宽/缩放/明暗/无障碍、性能与资源、错误/偏好/状态恢复；真实 Guest 全量、授权、静态资源、license/source、HTTPS/COOP/COEP、Service Worker 离线、真实登录与拒绝边界。新 UI 发行身份与缓存版本不可照搬旧制品；核心摘要若涉及新适配文件，按独立范围审查与全量 CI 记录新准确冻结身份，不降低 G6。
- F4 原子切换：用户确认设计与所有适用验收后，更新默认前端发布入口；独立受保护预览先测新候选，以实际静态归档和运行证据验证发布及旧版本回退。保留原发布和数据，未授权不触发正式部署。前端与核心均验收后再进入 B。

任一阶段未通过时，保留原入口、数据和上一已验证制品。缺少授权或真实环境时单列未验收项。若需修改冻结核心，停止该切片并走独立维护流程。

## 3. 已完成的平台与冻结边界

G0–G5 已通过。G6 本机验收和核心清单复核已通过，[PR #99](https://github.com/bruceblink/forgelab/pull/99) 于 2026-12-29 合并至 `cbebcfd3711f173d1934cf4203e2ccf8623e77e8`，冻结回执生效：CORE_FROZEN。见 [G6 冻结回执](#g6-冻结回执)。

[既往逐项实施及审查记录](https://github.com/bruceblink/Forgelab/blob/cc8904b09dd7ebdf2961b1bda7eaf7e9f585d6e6/DEVELOPMENT_PLAN.md)仅供追溯，不作为待办。G0–G3 覆盖环境、数据规范、[来源清单](docs/audits/g2-inventory-20261209/README.md)与[构建图](docs/audits/g3-module-graph-20261209.md)。

### G4 — 完成统一 Runner v2

[G4 退出验收](docs/audits/g4-exit-acceptance-20261211.md)记录统一执行路径。环境锁不等于执行核心验收。

### G5 — 完成首批真实验收

[G5 回执](https://github.com/bruceblink/forgelab/pull/66#issuecomment-7668655191)覆盖 errgroup、独立多包、Stage 01 与 Stage 05。第五项 sample-summary v2 在后续冻结前完成注册与验证。

### G6 — 执行核心已冻结

原始回执中的摘要对应当时的清单。现行清单以 [F2 范围转换](#f2-候选范围转换回执)为准；262 个核心文件未变。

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

## 4. 前端阶段验收记录与后续实验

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

- 检查器测试在 Python 普通和 `-O` 模式下各通过 28/28。原产品 Web 单测 85/85、环境检查 18/18 通过。[前置提交 CI](https://github.com/bruceblink/forgelab/actions/runs/52554388158) 和 [转换提交 CI](https://github.com/bruceblink/forgelab/actions/runs/52554551527) 各通过三项作业。[前置 Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52554388937) 和 [转换 Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52554551258) 均已通过。

转换后 `web-next/` 可作为独立范围开发。

### F2-A 本机候选回执

F2-A 已推送至 `main`，提交为 `2c7fcd3e16fd2f5d05997e22d49abac49a907236`，Git Tree 为 `420757ad36112453911682454586e9d7f1c40840`。变更仅涉及 `web-next/`。[本机复跑说明](web-next/README.md) 列出构建和浏览器测试命令。

- 本机离线冻结安装、`pnpm test` 46/46、类型检查和构建通过。候选静态目录含 56 个文件，共 142,141,280 字节。候选复用原产品的五项注册身份和一个 Worker 入口。
- 无头 Chromium 159.0.8154.6 完成 96 个布局组合和 14 次真实 Worker 终态检查。五项实验均验证了缺失 Manifest 时拒绝运行及恢复。可编辑实验的起始代码按预期仅通过 1/5 项检查（`TEST_EXIT`），加载参考解答后通过 5/5 项检查。四项固定实验的检查结果分别为 5/5、2/2、47/47 和 2/2。
- 超时和编译期间取消后均可重跑。取消时 `guest_stop` 为 `unconfirmed`，Worker 终止调用已发生。测试未观察到页面异常或外部请求。
- 候选仅在本机受限预览中使用。草稿和最近结果保存在当前标签页内存中。F2 仍只完成部分工作，持久化历史、登录、完整离线和发布尚未验收。

- F2-A 同一提交的 [CI 三项作业](https://github.com/bruceblink/Forgelab/actions/runs/52557126866)与 [Browser Runtime](https://github.com/bruceblink/Forgelab/actions/runs/52557126948)均成功。工作流验证原产品，未运行候选专项测试。

### B：仅在 F4 通过后扩展实验

- DBL-0 技术来源证据闭包已验收；go-sqldb Stage 01/05 已在 G5 产品主线注册和验收。PR #32 的 SQLite 宿主机探索、#33 Guest 诊断、#34 DBR-01 原型均为历史研究证据。DBR-01 修复 source ID 前的原始日志只绑定旧源码。DBR-02 未实施，TCP/QUIC 600 次正式 Guest 矩阵未执行。统一保留在研究储备。

按下列顺序核对并补齐缺口。Stage 01 和 Stage 05 复用已验收结果，不重复实现。

1. DBL 固定实验：Stage 01 Memory KV → Stage 02 B+Tree → Stage 03 Pager/Cache → Stage 04 WAL/Durable KV → Stage 05 Table/Schema/Codec。复用已经真实验收的试点。
2. DBL 授权可编辑版本与 Stage 06+：仅在前一阶段通过后，使用同一冻结契约。go-sqldb 由对应实验任务驱动，不另设平行实现路线。
3. DBR-01 与 DBR-02：在现有能力内完成公平对照、采样、正确性和原始证据；不把 tmpfs 语义解释成物理断电耐久性。
4. 其他已登记 Go 系统工程实验（并发、数据库、性能与网络）：按准入条件逐项转化。TCP/QUIC 如缺现有 Unkernel 网络能力，标记 BLOCKED，不为它改平台或使用宿主替代执行。
5. 持续登记新实验，逐项审查、开发、真实验收及合并。

每个实验必须使用冻结的运行环境。实验可以拥有自己的固定 Go module 依赖、fixture、教学源码、检查和报告，但不得改变共享 Node/pnpm 依赖、Go/Unkernel 版本、资源预算、Runner、协议、构建算法、共享 UI 或存储格式。正式注册必须通过来源、完整源码/依赖、真实 Guest、资源及结果校验，并保留许可及法律风险记录。不能满足条件的课题只保留研究原型。详见 [实验准入](experiments/README.md)。

实验 PR 只修改该实验目录、必要的声明式目录/Registry 输入及由固定构建器生成的制品与证据。合并前用现有核心清单校验文件摘要和 PR 范围。仅安全、正确性或已验证的环境不可用问题允许独立维护 PR，按 [G6 冻结与维护流程](#g6-冻结与维护流程) 记录新的冻结基线。正常版本升级、功能扩张与商业化不再是例行任务。

## 5. 交付与状态纪律

**现行研发责任。** 负责人负责最终维护与合并，协作者可提交单主题变更和本机验收证据。

WIP=1 约束唯一活动主线实施主题及集成 PR，不限制已协调的非竞争性协同贡献。每次写入前核对实际 main、开放 PR、分支、自己的工作树及可观察的在途变更；若发现同一实现任务或文件存在实际竞争写入，先协调冲突或暂避相应修改。无实际冲突证据时直接推进，不设额外交接门禁。仅保留一个活动 Runner、一个执行契约及一个集成路径。

负责人以本机测试和变更范围检查验收 G6 与日常维护。正式发布继续遵循 Release 规范。

Designed、Implemented、Verified（范围/证据）、Merged、Released 分开记录。以单主题 PR 提交，记录实际验收，交由负责人最终合并。有权限时清理已合并的源分支。发布与部署分别授权，非发布 PR 沿用 [CF-Pages-Skip]。既有工作流的触发范围见 [CI 策略](docs/ci-policy.md)。

## 6. Release 治理（2026-12-13）

[Release 规范](docs/release.md) 为唯一发布流程，[CHANGELOG](CHANGELOG.md) 为版本变更记录，[部署手册](docs/cloudflare.md) 为 Cloudflare Pages 操作与回滚说明。发布治理不改变 G6 → F → B 的实施顺序、运行契约或平台冻结范围。

首个正式产品版本须在 G6 退出后按 Release 规范走单独的版本准备 PR。发布门禁继续核对准确提交的测试和构建结果、静态制品清单与归档、唯一 Tag、签名、构建来源证明及独立部署授权。版本准备沿用 [CF-Pages-Skip]。合并后先验收准确 main SHA 的 push CI，再创建不可移动的正式 Tag。任何证据缺失或不匹配时停止发布，保留上一已验证部署供回滚。

发布记录分别标记 PREPARING、CI_VERIFIED、TAGGED、ASSETS_VERIFIED、RELEASED 与 DEPLOYED；失败或缺失证据即 BLOCKED。GitHub Release 与实际 Pages 部署分离，生产配置/权限/实际验收和回滚均须独立核验。首次正式版本号尚未选择，不以历史部署、开发进度或未发布日志推断已发布版本。

### F2-B 本机候选回执

[草稿存储层](https://github.com/bruceblink/Forgelab/pull/104)与[编辑器接入](https://github.com/bruceblink/Forgelab/pull/105)已合并。验收提交为 `9a359aea193a6e2dfc4d4e3c5e64b1dde795c038`，Git Tree 为 `118da49ad9b3e5130f96a8c1621708e98a73f2fc`。

- macOS ARM64，按[本机复验说明](web-next/README.md)完成类型检查、47 项测试、构建和隔离无头 Chromium 验证。保留 96 项布局检查和五项实验的实际运行覆盖。
- 可编辑实验的草稿可跨刷新恢复。切换实验不混用草稿。取消重置保留编辑；确认重置后仍须显式保存才能替换旧草稿。模拟写入失败后编辑内容仍在，重试保存后刷新可恢复。固定模块不允许写入。
- 存储层另验事务中止与版本冲突。旧版待保存记录保持不变。未保存的内容和最近运行结果仍只在当前标签页内有效。
- [CI](https://github.com/bruceblink/Forgelab/actions/runs/53192540498)和 [Browser Runtime](https://github.com/bruceblink/Forgelab/actions/runs/53192540442)验证原产品，不替代候选专项测试。262 个冻结核心文件未变。未切换生产入口，未部署。
