# ForgeLab F0 V8 交互评审与组件规范

2026 年 12 月 29 日 · 待用户评审，未冻结。双击 ForgeLab-F0-V8.html，在支持 JavaScript 的现代浏览器中打开。沿用 V7 英文界面。直接打开文件即可，不需要服务器。刷新会丢失本标签页的模拟记录。

## 建议评审路径

1. 从 Experiments 进入。按 Ctrl 或 Command 加 K 聚焦目录搜索。搜索 sample，查看来源、版本和检查数，收藏后筛选。清除搜索并取消收藏筛选。
2. 打开 Go errgroup cancellation。修改示例，保存草稿，加载参考示例。切换到 Stage 05 后核实编辑、重置、保存和参考示例均不可用。回到 Home，恢复尚未保存的草稿。Reset code 支持 Escape 取消。
3. 从 Run options 指定失败，启动模拟，在 Output 与 Debug 间切换。Review result 查看 TEST_EXIT、合成检查槽位和历史来源。回到实验，依次体验超时、运行中停止和重新运行通过。选择的场景决定结果，编辑器不编译代码。计时器只演示顺序，不模拟预算消耗。
4. 在 Run history 用实验、UTC 日期、终态筛选。打开记录，对比同一实验及修订的输入文本是否一致、预算和终态。下载合成 JSON，检查 synthetic 为 true、verified 为 false、effective_module_sha256 为 null。正文、草稿和凭据不随记录导出。刷新后再打开旧记录链接，应退回空历史。
5. 在 Settings 进入环境或账户。检查未检测、未连接和禁用原因。切换系统跟随、浅色、深色。在 Prototype inspection 中查看空状态，打开保存故障开关，保存修改后确认失败，关闭开关重试。模拟故障不接触真实存储。

## 来源与版本

已读取 [开发计划](https://github.com/bruceblink/Forgelab/blob/cbebcfd3711f173d1934cf4203e2ccf8623e77e8/DEVELOPMENT_PLAN.md) 和 [设计](https://github.com/bruceblink/Forgelab/blob/cbebcfd3711f173d1934cf4203e2ccf8623e77e8/DESIGN.md)。主线 cbebcfd3711f173d1934cf4203e2ccf8623e77e8 已包含 G6 冻结回执。回执本机基线 6075b58238ad7c2bf289233ea17bcb3c3b6dd970，复核基线 ed8546afe45d51df224dfc12dc0e9ded380a153d。262 个核心文件及 57 个静态文件属于仓库既有核验，本次未重新构建。G6 核心冻结与 F0 评审分开。

已读取文件库 ForgeLab-F0-V7-Interactive.html 与 ForgeLab-F0-V7-响应式与夜间模式评审包.zip 中的评审说明。继承目录优先、单击打开、代码居中、桌面右侧指南、移动折叠、底部检查面板和主题跟随。新增独立 Home，保留目录为初始路由。采用侧栏和顶部导航的响应式组合。V7 的四实验和旧候选提示已更新。未沿用其测试结论。

[注册声明](https://github.com/bruceblink/Forgelab/blob/cbebcfd3711f173d1934cf4203e2ccf8623e77e8/experiments/product-registry.json) 及各项 candidate.record 给出下列快照。HTML 内嵌来源 commit、tree、历史 manifest、artifact、base module 摘要。检查数来自审核记录，槽位名称为合成示例。

- go-errgroup-cancellation@v2，5 项检查，仅 src/taskgroup/run.go 可编辑。
- g3-real-module-reference@candidate-20261209，5 项检查，只读。
- go-sqldb-stage01@candidate-20261209，2 项检查，只读。
- go-sqldb-stage05@candidate-20261209，47 项检查，只读。
- go-sample-summary@v2，2 项检查，只读。仅注册 v2。

## 唯一接线边界

[产品接线](https://github.com/bruceblink/Forgelab/blob/cbebcfd3711f173d1934cf4203e2ccf8623e77e8/web/src/runtime/product.mjs) 使用 catalog.generated.mjs → createAssetCatalog → catalog.registry。createWorkspaceSelection 与 createSupervisor 共享该 Registry。Supervisor 使用 readManifest、readChunks 与唯一 worker-v2.mjs。真实入口通过 workspaces.requestFor 绑定请求，supervisor.run 接收事件，AbortSignal 请求取消。不得另建执行器或根据 UI 检查状态签发成功。

[Runner Contract v2](https://github.com/bruceblink/Forgelab/blob/cbebcfd3711f173d1934cf4203e2ccf8623e77e8/runner/contract/contract.md) 要求有效请求 queued → running → 单一终态。无效请求可以直接失败。观察取消优先于同一观察点的超时。固定 Go 1.27.4、Unkernel v0.3.0-261129-61519ce、Linux ARM64、1 vCPU、768 MiB、输出上限 65536 字节。真实超时还必须受 Registry 与 Manifest 中较小值限制。

V8 的 initializing 为展示状态。定时回放只演示 succeeded、failed、cancelled、timeout，不生成可提交的 Runner 回执。每个实验只有一个修订，内存键为实验 ID，页面内冻结一份声明。未来接线必须按实验、修订及 manifest 摘要隔离，并按 run_id 丢弃过期事件。历史对比不跨修订，不排名。合成源码、参考模式、检查槽位及日志均不得作为实际源码或执行凭证。导出的 reference_only 只说明来源。

## 组件规范

- 导航与检索。宽屏目录和主页使用侧栏。其他布局使用可换行的顶部导航。未选择实验时禁用 Current lab。页面切换聚焦一级标题。当前页使用 aria-current。搜索、领域、路线和收藏取交集。
- 实验列表。标题和目标优先。版本和编辑权限常显。来源折叠区展示完整 ID、检查数量、许可编辑路径、缓存未知和建议背景。收藏仅影响标签页。运行时锁定其他实验。
- 运行工具栏。主按钮用于启动或重跑，执行中原位替换为停止。配置和编辑同时锁定。状态始终使用文本。加载、队列和模拟运行各自显示。当前运行只能结束一次。
- 编辑器与指南。系统等宽字体，桌面 0.875rem，移动输入至少 16px。只读模块仅展示范围摘要。示例文本限制为非空且至多 64 KiB。重置需确认。保存失败保留当前草稿。
- 诊断与证据。Output 和 Debug 使用方向键、Home、End 切换。日志仅使用固定短消息。详情先给结论与下一步，再逐层展开检查、日志和来源。未观察字段保留未知。使用文本节点显示数据。
- 环境与访问。COOP、COEP、SharedArrayBuffer、JSPI、缓存和发行状态不推断成功。匿名可浏览。身份桥未连接，管理员操作不可用。导入、清理缓存和真实登录禁用。无授权模拟提权入口。
- 设计令牌。tokens.json 与 HTML 内联 CSS 对应。paper、surface、line 定义层次。accent 为主操作，soft 为当前选项，good、bad、warn 与文本共同反馈。焦点描边 3px，偏移 2px。正文使用系统字体，数据字号 0.875rem。间距 1rem，密度 0.75rem，图标容器 3rem。尊重减少动态效果偏好。

## 验收与复跑

在解压目录执行以下命令。Node.js 22 或更新版本可运行逻辑检查。浏览器检查需要 Python 3、Playwright 和 Chromium。可设置 CHROMIUM 为现有浏览器可执行文件的绝对路径，跳过浏览器安装。

```bash
node logic.cjs
python -m pip install playwright
python -m playwright install chromium
SHOTS=1 python verify.py
```

已执行 logic.cjs。它使用 DOM 替身和可控时钟运行 HTML 中的实际脚本。五项实验各四种场景，校验重复启动、切换锁、迟到终态、身份摘要格式、筛选、草稿、保存失败与重试、重置和主题。结果见 results.txt。16 组令牌前景与背景按相对亮度计算，最低 5.22:1。该结果只适用于指定色值组合。

verify.py 已通过 Python 语法编译。实际执行时本地 Chromium 缺失，浏览器安装未成功，云端浏览器无法访问工作区页面。以下为待执行检查，未产生截图或浏览器通过记录。

- Chromium 实际点击、Escape 焦点归还、筛选、下载内容、同版比较及网络请求检查。
- 1440×900、1280×800、768×1024、390×844，浅色及深色，根字号 100% 和 200%，六区共 96 个布局组合。脚本检查根横向溢出。根字号模拟与原生缩放须分开验收。
- 人工逐项检查首屏运行和停止可发现性、长名、错误、弹层遮挡、触摸尺寸、键盘顺序、真实 200% 缩放和屏幕阅读器。脚本无法替代视觉判断。

尚未接入真实 Guest、权限、IndexedDB、离线更新、重载恢复、真实导入导出或发布链路。无 Core Web Vitals 或生产性能结论。未修改远程仓库、web/dist、部署配置和冻结核心。F0 仍待视觉与功能边界确认。
