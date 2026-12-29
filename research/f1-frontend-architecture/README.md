# ForgeLab F1-A：独立前端架构与只读实验目录验证

日期：2026-12-29。状态：独立研究候选，F1 尚未完成；不得作为正式执行入口。

## 基线

- 现行主线 `971b50ddd39ce10979f5dd722290c6a3077ef00b`，Tree `e1c926f7323c2b28287e601d0cebc18807788143`。
- G6 已冻结；F0 V8.1 已批准并归档。原型 SHA-256 `833362a78b442d5bef4607641f151f846da917f3969046da687394ce06035fe7`。
- [现行计划](../../DEVELOPMENT_PLAN.md)、[设计](../../DESIGN.md)、[原型令牌](../f0-frontend-prototype-v8-1/tokens.json)、[唯一产品接线](../../web/src/runtime/product.mjs)、[运行契约](../../runner/contract/contract.md)。
- 原冻结清单 262 个文件，SHA-256 `4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3`。

## F1 架构决策候选

当前先采用 TypeScript + Vite + 浏览器原生语义 HTML。原因不是某框架绝对更快，而是现有生产前端已使用这一构建方式；现有执行、编辑权限、身份、保存、恢复、取消与终态逻辑都不是 UI 框架的职责。F1-A 通过一个最小独立目录验证编译的注册表向前端视图提供数据。暂不为六个路由和只读视图引入新的运行时框架。

其他可选方案：

- React + Vite：组件、状态管理生态成熟，复杂多面板界面可能受益。需要增加框架和运行依赖，并评估更新边界、编辑器集成、初始包体与锁文件。尚未做同等功能实测，不能判定性能。
- Vue / Svelte + Vite：声明式组件可改善模板维护，但会增加新工具链和维护成本。尚未做同等功能、无障碍、离线、实际包体对照，不作胜负结论。
- 原生 HTML textarea：下一切片可用它验证实际授权编辑、焦点、保存和重置契约；不满足专业代码编辑需求时，再在相同数据、键盘、移动端、离线和包体条件比较 CodeMirror/Monaco。不在 F1-A 增加编辑器或依赖。

采用逐层结构，不把业务权限下放给路由或组件：

1. 构建期：直接读取既有 product wiring 的 catalog.registry 和 workspaces.resolve，匹配 reviewed declarations 中的标题、说明及来源，并校核完整 experiment/revision、digest、来源、编辑文件范围。生成只读 JSON 视图；不另建执行注册表。
2. 表示层：类型化 Experiment 和 Route。默认实验目录；工作区按完整 manifest SHA-256 查找；无效身份拒绝，不自动替换为默认实验。路由不授予编辑/执行权限。
3. 应用界面：全部六个区域有导航；目录及工作区只读详情是本切片真实实现，其余区域明确未知/未连接。复用冻结原型的明暗令牌；没有改变 F0 设计基准。
4. 后续独立集成：F1-B 先提取真实请求、事件、生命周期、存储和权限的类型化适配边界及负例测试，不引入第二套 Runner。F2 再按计划接入实际编辑、运行、停止、取消、历史、并发和恢复。F3/F4 验收及切换另行执行。

## 与冻结机制的冲突和处理

现有 `scripts/check-core-inventory.py` 的 category 函数把未知顶层路径（包括未来 `web-next/`）分类为 core，普通 PR 会拒绝新增该路径；不会擅改检查器、CI、核心清单或冻结身份。此次位于独立 `research/`，属于本来允许的非生产研究验证，不将研究分类当作正式产品入口。待隔离候选成熟，专门审查如何为 VNext 建立独立版本与验收范围；需要新的受审查核心清单迁移或正式候选路径约定。不得借用 research 路径发布产品或绕过验收。

## 复验

工具固定于本候选：Node.js 实测 24.24.0、pnpm 12.24.0、Vite 8.4.0、TypeScript 5.9.3。使用与既有生产前端相同 Vite/TypeScript 固定版本。现有 Node 24.22.3 和其他冻结环境锁不变。独立 pnpm lock，不调整 core 的依赖或工作流。

```sh
cd research/f1-frontend-architecture
pnpm install --frozen-lockfile
pnpm test
pnpm build
python tests/browser.py --chromium /path/to/chromium
```

浏览器测试需要 Python Playwright 与实际 Chromium，可使用官方 Playwright 浏览器或已经安装的独立 Chromium。仅绑定环回临时端口，关闭后清理测试实例；不访问真实用户数据库、系统配置或生产网页。

## 本轮实际证据

- 测试：Node 8/8，检查五项实际注册身份、编辑范围、检查项数量、来源漂移、重复/缺失注册、非法路由、检索及默认目录。
- TypeScript 严格检查、Vite build 和冻结安装通过；静态 JS 8.38 kB / gzip 3.74 kB，CSS 2.71 kB / gzip 0.96 kB，HTML 1.49 kB / gzip 0.68 kB。仅本切片，不等于完整产品包体，也没有与框架方案的同工作量性能对照。
- 真实 Chromium 158.0.8127.0：32/32 布局组合（四视口 × 两主题 × 两根字号 × 目录和只读详情）。真实搜索、空状态、历史后退、无效身份拒绝、焦点和跳转、六区域导航均通过。
- 无页面 JavaScript 错误、无对外请求、0 Worker、0 Service Worker、0 IndexedDB 数据库、localStorage/sessionStorage 均无记录。浏览器脚本仅验证候选实际行为，未调用真实 Runner。
- 不将根字号 200% 等同于浏览器 UI 缩放，不将 Chromium 结果等同于实体 iOS Safari、Firefox、辅助技术或完整 WCAG 验收。F0 已完成的完整原型验收不重复执行。
- 生产 `web/dist`、发布入口、Cloudflare 配置、既有产品接线、冻结核心与原型均不修改。未部署。

下一步：F1-B 类型化运行/存储/授权适配合同与确定性测试；按当前唯一计划推进，先完成独立候选的实际远端 CI 验收。
