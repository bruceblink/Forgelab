# ForgeLab 产品与架构设计

[V8.1 高保真原型](research/f0-frontend-prototype-v8-1/ForgeLab-F0-V8.html) 是已确认的视觉和功能基准，不代表全部功能已实现。本文定义目标行为；交付顺序和实际结果见[唯一开发计划](DEVELOPMENT_PLAN.md)。执行语义见 [Runner Contract](runner/contract/contract.md)。

## 1. 产品定位

ForgeLab 是面向系统工程师、后端工程师、基础设施开发者和进阶技术学习者的浏览器原生实验与验证工作台。用户能够发现系统工程实验，理解核心机制，阅读和编辑已授权 Go 源码，在真实 Unkernel Guest 内执行完整 module，并以结构化验收证据、可复跑结果和清晰的实验进度形成研究闭环。

SaaS 风格描述的是产品完成度、现代信息架构、可信交互和视觉语言；不是将 Local-first 变为在线执行服务。保持 Guest 本地免费实验、Unkernel-only、独立静态部署与既有可选身份服务。不引入多租户远程任务、容器服务、付费能力、云端数据库、任意用户代码执行或未经授权的数据同步。任何未来商业化能力另行进行产品、安全和服务端权限决策。

## 2. 模块职责与重写边界

默认进入实验目录。先展示可用实验，再提示进行中的工作。打开实验后，用户可以查看说明、编辑授权文件、运行、根据真实检查结果定位问题，或在确认后恢复起始代码。恢复代码不能抹除已保存的运行证据。

原产品 `web/` 保留现有静态发布与回归入口。候选 `web-next/` 使用 TypeScript 和 Vite；两个入口共用 [product.mjs](web/src/runtime/product.mjs) 的实际执行路径。下图说明运行关系；持久化与身份接入另行验收。

![可信构建、浏览器与 Guest 的执行关系](docs/diagrams/runner-v2-target.svg)

- Browser Workspace：新前端仅以类型化接口使用当前真实 Registry/Host Supervisor/Worker，真实运行核不重写，不直接启动 Guest、不自行授予 accepted。
- Experiment Registry：固定实验身份、Manifest、授权编辑范围、制品摘要与资源根。只能从经校验的构建产物生成。
- Host Supervisor / Result Validator：统一请求、终态 latch、取消/deadline、证据集合与结果重算、Worker terminate。只接受固定身份，不从输入拼接命令。
- Dedicated Web Worker / Unkernel Guest：一次运行一次隔离；验证同源资源、只读输入与私有临时工作区。完整 module 的自有 package 在 Guest 编译、链接和测试，固定标准库/外部 archive 可预制。正常终态先 Guest stop，再 Worker terminate；强制结束不能冒充 OS 资源回收证明。
- Trusted Module Builder：在可信构建阶段联网核验固定来源、依赖、许可证、Go 工具链；生成 inventory、DAG、配方、Manifest、制品、registry。用户运行不联网下载依赖、不调用宿主命令、不挂载主机目录。
- 本地数据：候选使用独立的 IndexedDB 数据库 `forgelab-web-next-drafts` 保存授权文件的草稿。用户可明确将当前运行的终态保存至独立的 `forgelab-web-next-runs`。旧工作区只读，候选历史列表按实验摘要过滤、按运行编号分页，仅展示本机保存的终态摘要；不据此推断学习进度已持久化。缓存按发行身份隔离，不能保存令牌。当前候选的内存状态不能作为持久化证据。
- 身份与权益由[认证服务](docs/auth.md)核验；Cloudflare Pages 仅静态托管。界面隐藏入口不能代替服务端授权。

Local-first、Unkernel-only、Go 1.27.4、linux/arm64、单 vCPU、CGO_ENABLED=0；固定预算以契约为准。禁止旧固定二进制、单文件或兼容执行分支作为目标实现。诊断/原生参考不属于用户后端，不可作为 v2 成功判定。WebAssembly/Worker 隔离不等于已认证多租户沙箱，客户端证据不是服务端可信证明。tmpfs 内恢复不等于物理持久性。公开分发前核验实际 release 的许可及对应源码、真实 Access/鉴权、静态资源和缓存；不绕过既有门禁。

## 3. 产品信息架构

### Workspace Home（主页）

帮助用户立即恢复研究。主操作为打开最近实验、浏览实验目录、查看本机上次运行和离线可用状态。显示真实可验证的本机进度、运行结果、最近保存草稿；没有记录显示空状态，不伪造数字、研究排名、在线人数或成功率。

### Experiment Catalog（实验目录）

可搜索、筛选、收藏和按学习路线浏览实验。目录按 concurrency、database/storage、performance、network 等领域和前置知识组织。活动/待准入/研究原型严格区分，Runner 仅能启动已在实际 Registry 注册且已授予的实验版本。目录卡包含标题、目标、难度或预计学习时间（如有明确文档标记为估计）、版本、前置、可编辑范围、缓存状态及官方验收来源。实验列表由审核声明衍生，不写死四项或误将研究候选列为可运行。

### Experiment Workspace（实验工作区）

以一页闭环完成学习、编辑、运行和验证。上方保持明确实验及版本、草稿保存状态、参数预算和运行/停止。左侧实验说明、步骤和文件树；中央编辑区支持已授权文件、测试/只读源、starter/solution 区分；右侧可折叠运行检查、结果概要与事实详情；底部日志与任务状态。小窗口采用可访问的标签式折叠，不遮挡 Run/Stop。切换实验、版本、导入和 reset 必须遵守实际身份、权限和待保存草稿隔离；不能将不同实验或 revision 的结果混用。多文件编辑、保存和 import/export 以当前 Runner/存储合同实际支持范围为准，未支持先保留禁用解释，不通过 UI 假装支持。

### Runs & Evidence（运行与证据）

本地运行历史、终态和精确 run/experiment/revision/module/manifest/artifact 身份，结果可展开到 check、Guest 阶段、已验证证据和有界日志。点击已完成运行打开证据；筛选通过/失败/取消/超时、按时间和实验查找；对同一版本的运行允许有据比较，不把不同硬件、输入、版本的时延作同质排名。无数据缺口明确“未知/未采集”，没有真实轨迹则不渲染假 trace，不以进度百分比推断执行阶段。导出原始可读证据与来源摘要，不称为服务器认证，不输出未经授权数据。

### Environment & System（环境与系统）

提供独立、清晰的环境准备和故障诊断：浏览器特性、COOP/COEP、SharedArrayBuffer、固定 Unkernel/Go 版本、平台预算、资源验证、缓存发行身份和相应帮助。故障原因和下一步可操作；没有证据时不显示虚假绿色。离线已准备和需要联网获取分开，保留真实离线边界。用户可查看并显式管理本机草稿/历史/缓存，删除或迁移只授权对应范围，不能用改 UI 的方式自动删 IndexedDB。

### Account & Access / Administrator（账户与管理）

个人偏好、主题、语言、可选登录状态、本机数据说明，以及可验证的权益与账号访问。有权限才显示 Administrator；它是目录/来源、发行清单、安全与许可检查、真实 capability 的管理视图，不伪称提供服务器写操作、角色配置或收费管理。未配置身份服务依旧可以使用公开本地实验。真实登录、刷新、注销、权限拒绝由现有桥接合同及生产安全验收验证；不将管理员 UI 当可信权限边界。

帮助中心、失败排障、来源/许可证与运行原理与上述流程连接，不另造营销页替代实际产品工作区。

## 4. SaaS 风格设计系统及体验原则

- 新视觉以专业、现代、紧凑清晰的产品界面为目标。完整框架为侧栏、全局实验搜索、主工作区、上下文工具栏、可读数据行、状态与辅助面板；默认浅色和可选深色候选都需独立设计。不延用旧石墨色/固定卡片布局为硬约束。
- 清晰设计令牌：背景、面板、线框、主操作、反馈状态、字重与数据字号、间隔与密度、焦点与图标。代码、摘要、日志采用易读等宽字体，其他使用一致界面字体。视觉强调由关键操作和真实状态产生，避免装饰堆叠。
- 统一组件：导航、选择器、命令搜索、按钮、输入、资源列表、实验卡、步骤、编辑区、状态 badge、日志、数据表、错误/空状态、提示、确认与信息面板。统一语义与键盘操作；语义 HTML、焦点可见、弹窗归还焦点、错误解释、长日志不溢出、减少动画；窄屏按任务优先级重排而非缩小至不可读。
- VNext 高保真原型须覆盖主页、实验目录、一个工作区和一次证据查询五种状态（空白/加载/执行/通过/失败或取消），提供明暗主题方向和实际窄宽布局。原型合成数据明确标注，用户先评审视觉、布局和工作流，不合并为默认产品入口。
- 页面/组件不是功能完成证据。设计、合成演示、真实浏览器可用性、真实 Guest/持久化、真实发布必须分别验收。

### F0 冻结设计基准（2026-12-29）

- 以 [V8.1 原型](research/f0-frontend-prototype-v8-1/ForgeLab-F0-V8.html)、[设计令牌](research/f0-frontend-prototype-v8-1/tokens.json)、[组件与交互规范](research/f0-frontend-prototype-v8-1/V8-original-review.md) 和 [浏览器补验报告](research/f0-frontend-prototype-v8-1/README.md) 构成统一设计基准；组件规范中历史待验证描述以补验报告和本冻结回执为准。原型文件沿用测试包文件名，字节 SHA-256 为 `833362a78b442d5bef4607641f151f846da917f3969046da687394ce06035fe7`。
- 初始路由为 Experiment Catalog，保留独立 Workspace Home 和其余四个产品区域：Experiment Workspace、Runs & Evidence、Environment & System、Account & Access / Administrator。桌面、平板、手机按任务重排；明暗主题和系统跟随、键盘焦点、错误及空状态以实际评审原型为准。
- 固定注册快照为 `go-errgroup-cancellation@v2`、`g3-real-module-reference@candidate-20261209`、`go-sqldb-stage01@candidate-20261209`、`go-sqldb-stage05@candidate-20261209`、`go-sample-summary@v2`。仅首项的 `src/taskgroup/run.go` 可编辑，其他四项只读。未来实现应读取真实注册和授权，不复制原型硬编码快照作为实际授权源。
- 合成运行及证据只能用于交互预览。原型导出标记 `synthetic=true`、`verified=false`、`effective_module_sha256=null`；不写真实用户历史、不执行真实 Guest、不推断真实环境、登录或管理员权限。
- [真实 Chromium 截图索引](research/f0-frontend-prototype-v8-1/screenshots.html)、[96 项布局与 50 项主交互结果](research/f0-frontend-prototype-v8-1/evidence/acceptance.json)、[5 项补充交互结果](research/f0-frontend-prototype-v8-1/evidence/supplemental.json) 和 [完整性清单](research/f0-frontend-prototype-v8-1/SHA256SUMS) 保留评审原始证据。原型测试通过范围为指定视口和根字号模拟，不代表原生浏览器缩放、全部 WCAG 审核、真实 Guest 或生产验收。
- F1–F4 必须保留唯一 product wiring、运行契约、现有发布入口和冻结核心，逐阶段独立验收。不得将归档 HTML 直接用作生产入口。

## 5. 交互与前端架构边界

前端应有独立的表示层、可用性状态、类型化的 UI-to-runtime 接口、视图模型、查询/路由、存储适配和授权显示，不重写单一运行核心。

- Registry/manifest/asset catalog 只通过已有产品 wiring；构建时验证 source、许可及分发，不从任意 URL 动态加载未授权执行制品。
- 前端使用明确的 idle/initializing/recovering/queued/running/terminal 状态及真实 Runner event；UI 不另造 accepted，正常/取消/超时依据唯一 Supervisor 终态。日志、结果、证据和阶段有界，未知拒绝映射为成功。Run/Stop 重复点击、切换、重载、旧事件、Worker close、存储失败要有确定行为。
- 工作区按实验 manifest digest 与 revision 隔离；界面列表/搜索只是视图。保留旧内容可读取、新授权范围验证后显式迁移。存储适配先验证现行 IndexedDB 结构和历史读回，使用可回退的版本化 schema；不在两前端并存时双写真实数据。
- 生产登录与权益仍由现有服务端能力证明。浏览器不保存隐私令牌或缓存 auth/entitlement。未授权管理和付费入口应拒绝，而非仅隐藏按钮。

- 构建工具版本以 [候选包声明](web-next/package.json) 和锁文件为准。新增编辑器或路由依赖前，比较包体、离线可用性、键盘可访问性和真实运行开销。
- 保留原产品的 `web/dist` 和 Cloudflare Pages 配置。候选仅在隔离环境验收。若改动冻结文件，必须独立审查，不能以候选验收替代核心维护流程。

## 6. 验收要求

- 视觉：真实 1440/1280/768/390 视口及明暗主题、200% 文本缩放；首屏可发现主要操作、无根横向溢出、键盘导航、焦点归还、长名和错误，不能仅固定像素快照。目标操作可见反馈及对比度按实际测量，Core Web Vitals 与实际主线程任务、资源/代码拆分、包体不退化；候选目标非当前测量事实。
- 业务：实验目录只显示正确可操作身份；授权编辑、运行/取消、切换、不重复、错误恢复、数据库失败/刷新、导出导入和工件/历史对账；五个现有已准入实验均保持真实正/反向行为。所有未支持能力注明不适用。
- 运行时：使用既有 G4/G5/G6 真实 Guest、契约、来源与版本隔离检查；新 UI 不降低业务门禁、不把伪造或模拟结果当真实运行。原始证据包括准确 SHA/Tree、环境、操作、时间和结果。
- 发布：现行静态发布与实际受限预览分开；验证实际制品、license/source、COOP/COEP、Service Worker、真实离线、登录/刷新/登出及权限负例。全量通过、回归与用户批准后再切换。无权或环境缺失写明未验收。

历史原 UI 设计和样式可回读 [固定旧设计版本](https://github.com/bruceblink/forgelab/blob/0759bc7d02641dc25d7ca6137971ae07a966f2d3/DESIGN.md) 作为现有产品回归证据，不是 VNext 强制参考。
