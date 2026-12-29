# ForgeLab F1：独立前端架构候选

2026-12-29。F1-A、F1-B 已合入主线。F1-C 在独立研究目录内验证组件、键盘、路由和架构决策。候选不能作为正式执行入口。

## F1-A 历史基线

- F1-A 开始时的主线为 `971b50ddd39ce10979f5dd722290c6a3077ef00b`，Tree 为 `e1c926f7323c2b28287e601d0cebc18807788143`。
- G6 已冻结；F0 V8.1 已批准并归档。原型 SHA-256 `833362a78b442d5bef4607641f151f846da917f3969046da687394ce06035fe7`。
- [现行计划](../../DEVELOPMENT_PLAN.md)、[设计](../../DESIGN.md)、[原型令牌](../f0-frontend-prototype-v8-1/tokens.json)、[唯一产品接线](../../web/src/runtime/product.mjs)、[运行约定](../../runner/contract/contract.md)。
- 原冻结清单 262 个文件，SHA-256 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`。

## F1 架构决策记录（ADR）

术语说明

- ADR（Architecture Decision Record，架构决策记录）记录候选方案、选择依据和重新评估的条件。
- 注册表（Registry）保存可用实验身份。现有 product wiring（产品接线）连接注册表、工作区选择和运行组件。
- Supervisor（运行协调组件）负责实际运行生命周期。UI 的路由与显示组件不授予编辑或运行权限。
- 只读视图（read-only view）供界面展示已校核的注册信息。它不能代替运行时的权限检查。

### 决定和依据

采用浏览器原生语义 HTML、严格模式 TypeScript 5.9.3 和 Vite 8.4.0。候选使用独立 pnpm 锁文件。既有生产前端已使用相同的 TypeScript 和 Vite 版本。六个区域的导航、目录筛选和只读详情可以用原生元素及明确的状态处理实现，当前不增加运行时框架。

- 原生链接和 hash 路由保留浏览器前进、后退与直接访问。路由根据完整 manifest SHA-256 查找实验。未知身份显示错误。未选择实验时，工作区导航打开列表。选择后，导航链接指向该实验的完整摘要。直接访问 `#workspace` 始终显示列表。
- 组件分别负责导航、主题、设置和目录。键盘可访问导航、搜索及设置，路由切换后焦点移到页面标题。目录筛选、收藏和最近选择只保留在当前页面内，刷新后清除。
- 构建脚本从现有 product wiring 的 `catalog.registry` 和 `workspaces.resolve` 读取数据，核对实验版本、摘要、来源和可编辑文件。生成的 JSON 仅供展示。执行注册表继续由现有产品接线维护。
- 生成静态制品并提供本地静态资源后，候选页面内导航和筛选无需访问外部网络。候选没有 Service Worker，也没有保证断网后首次加载或刷新可用。安装依赖可能需要网络。

### 备选方案和重新评估

React + Vite 可提供成熟的组件和状态管理工具。复杂多面板界面可能受益，但需要评估新增依赖、更新方式、编辑器接入和包体。Vue 或 Svelte + Vite 可使用声明式组件，也会增加工具链和维护工作。当前没有同等功能的框架实测，无法给出性能排名。

后续单文件编辑先以原生 `textarea` 为起点，核验授权范围、键盘、焦点、保存和重置行为。若实际代码编辑需求无法满足，再用相同数据比较 CodeMirror 和 Monaco 的无障碍、移动端、离线和包体表现。F1 未接入编辑器，也未测量这些编辑器的性能。

### 组件和运行边界

F1-C 的单一导航树适应侧栏和顶部布局。主题支持系统、浅色和深色。设置面板支持 Escape 关闭和焦点归还。目录筛选、收藏和详情跳转均使用实际注册信息。其余区域明确显示尚未连接的功能。

F1-B 的运行适配同时只允许一个活动请求，通过 AbortSignal 传递取消请求。适配忽略迟到事件，身份不符时报告运行不可用。存储适配只读取传入接口提供的记录。权限显示适配重新读取现有认证状态。F1-C 没有把这些适配接入页面，也没有执行 Guest、写入用户数据或完成登录验收。

### 风险和回退

原生组件减少了当前依赖，但复杂工作区、编辑体验和辅助技术支持仍需验证。页内状态会在刷新后丢失。正式离线、授权、运行和恢复能力须在后续阶段单独验收。研究候选与生产入口隔离，候选验证失败时可停止使用研究构建，现有生产入口和用户数据保持不变。

独立研究通过后，F2 正式接线仍需负责人专项审查 `web-next/` 等候选路径、核心清单迁移及验收范围，并使用独立受限预览。现有 `scripts/check-core-inventory.py` 的 `category` 函数把未知顶层路径归为核心文件，普通 PR 会拒绝新增 `web-next/`。此次保持检查器、CI、核心清单和冻结身份不变。不得从研究目录直接发布产品或绕过验收。

## 复验

本次候选复验使用 Node.js 24.22.3、pnpm 12.24.0、Vite 8.4.0、TypeScript 5.9.3。浏览器验证使用 Python 3.14.11、Playwright Python 1.65.2、Chromium 159.0.8154.6。候选使用独立 pnpm 锁文件，不调整核心依赖或工作流。

```sh
cd research/f1-frontend-architecture
pnpm install --frozen-lockfile
pnpm test
pnpm build
python3 -B tests/browser.py --chromium /path/to/chromium
```

浏览器测试需要 Python Playwright 与实际 Chromium，可使用官方 Playwright 浏览器或已经安装的独立 Chromium。仅绑定环回临时端口，关闭后清理测试实例；不访问真实用户数据库、系统配置或生产网页。

## F1-A 历史验证证据

- 当时实测 Node.js 24.24.0。该版本只用于记录 F1-A 的历史验证环境。
- 测试：Node 8/8，检查五项实际注册身份、编辑范围、检查项数量、来源漂移、重复/缺失注册、非法路由、检索及默认目录。
- TypeScript 严格检查、Vite build 和冻结安装通过；静态 JS 8.38 kB / gzip 3.74 kB，CSS 2.71 kB / gzip 0.96 kB，HTML 1.49 kB / gzip 0.68 kB。仅本切片，不等于完整产品包体，也没有与框架方案的同工作量性能对照。
- 真实 Chromium 158.0.8127.0：32/32 布局组合（四视口 × 两主题 × 两根字号 × 目录和只读详情）。真实搜索、空状态、历史后退、无效身份拒绝、焦点和跳转、六区域导航均通过。
- 无页面 JavaScript 错误、无对外请求、0 Worker、0 Service Worker、0 IndexedDB 数据库、localStorage/sessionStorage 均无记录。浏览器脚本仅验证候选实际行为，未调用真实 Runner。
- 不将根字号 200% 等同于浏览器 UI 缩放，不将 Chromium 结果等同于实体 iOS Safari、Firefox、辅助技术或完整 WCAG 验收。F0 已完成的完整原型验收不重复执行。
- 生产 `web/dist`、发布入口、Cloudflare 配置、既有产品接线、冻结核心与原型均不修改。未部署。

F1-A 合入后的准确 main 提交为 `ac6681f0fe8086fdee8b6993124400524ca66deb`，Tree 为 `203c189ed4c48bffb3e20263ebf8cea5aba71167`。[CI](https://github.com/bruceblink/forgelab/actions/runs/52459121576) 和 [Browser Runtime](https://github.com/bruceblink/forgelab/actions/runs/52459121626) 共 4/4 作业通过。现有 CI 没有调用 F1 候选测试。

## F1-B 适配范围

- `src/run-adapter.ts` 通过传入的工作区选择和唯一 Supervisor 创建请求。工作区选择核对摘要、可编辑文件和请求限制。适配检查事件身份、阶段和终态顺序。取消通过 AbortSignal 交给 Supervisor。忙碌时拒绝新请求。迟到事件不能改变后续运行。
- 事件格式错误、身份不符、重复或缺失终态会返回 `unavailable`。运行组件抛出异常时也返回 `unavailable`。适配不生成运行结果。历史记录回放只检查原记录的显示和身份，不证明发生了新的运行。
- `src/storage.ts` 通过传入的读取接口读取现有工作区记录。它保留无法识别的旧记录供显示，不写入存储，不迁移数据。历史记录只用于显示。
- `src/access-adapter.ts` 从现有认证状态读取权限显示。权限检查会重新读取当前状态。身份或套餐名称不能授予权限。适配不读取令牌。
- 这些模块尚未接入候选界面。实际编辑、运行、保存、迁移、恢复和认证交互留待后续阶段。没有启动真实 Guest，也没有写入用户存储。F1-B 的实际验证结果记录在[现行计划](../../DEVELOPMENT_PLAN.md)。

定向复验在候选目录执行。

```sh
node --test tests/run*.test.mjs tests/storage.test.mjs tests/access-adapter.test.mjs
pnpm test
pnpm build
```

F1-B 本地复验基线为 `16f6ff8e97d6ae0ab3183bff648862b15ca9a5d0`，Tree 为 `3890123fc6ce99259e24e08ef7fac4db584208f2`。Node 测试 37/37，Chromium 布局组合 32/32。该结果只覆盖当时的独立候选，不代表真实 Guest、用户存储或生产登录验收。

F1-C 的组件、键盘、路由和架构验证结果记录在[现行计划](../../DEVELOPMENT_PLAN.md)。研究目录不能作为产品发布入口。
