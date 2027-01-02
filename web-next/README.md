# F2-A 本机复跑

## 范围

本目录是本机受限候选。预览地址固定为 `http://127.0.0.1:4188`，不接入生产。候选从现有 `web/src/runtime/product.mjs` 读取五个实际注册身份，复用现有 Supervisor 和 Runner。只有注册信息允许的文件可以编辑，固定模块只读。

工作区提供 Run 和 Stop。Stop 请求取消后，页面等待 Runner 的真实终态，并显示实际输出和检查结果。选择 Save draft 可将授权文件保存到当前浏览器，刷新后恢复。重置需确认，只有再次保存才会替换已保存的草稿。未保存的编辑和最近一次运行结果只保留在当前标签页内。持久化历史、登录和完整离线功能尚未实现。

## 准备环境

本机复跑使用 Node.js `24.22.3`、pnpm `12.24.0`、Python `3.14.11`、Python Playwright `1.65.2` 和 Chromium `159.0.8154.6`。浏览器测试需要 Chromium 可执行文件的绝对路径。

构建需要一个经过核验的原产品静态目录。可按[仓库原构建流程](../README.md)独立生成 `web/dist`，或使用已核验的参考归档。`FORGELAB_REFERENCE_DIST` 必须是该目录的绝对路径。已有本机参考目录为 `web-next/.cache/reference-18155579624`，该目录不纳入 Git。若本机没有此目录，先准备参考目录，再执行构建。

从仓库根目录进入候选目录。以下示例使用已有本机参考目录。

```sh
cd web-next
export FORGELAB_REFERENCE_DIST="$PWD/.cache/reference-18155579624"
pnpm install --frozen-lockfile
pnpm test
pnpm typecheck
pnpm build
```

如使用独立构建的 `web/dist`，在 `web-next` 目录中设置：

```sh
export FORGELAB_REFERENCE_DIST="$(cd ../web/dist && pwd)"
```

## 预览和浏览器测试

启动本机预览。

```sh
pnpm preview
```

浏览器测试直接启动后台无头 Chromium，并在临时本机端口读取 `dist`。在另一个终端进入 `web-next`，将下面的路径替换为本机 Chromium 可执行文件的绝对路径。

可在本机创建独立 Python 环境并安装指定版本的 Playwright。

```sh
python3 -m venv .cache/browser-venv
source .cache/browser-venv/bin/activate
python3 -m pip install playwright==1.65.2
```

```sh
python3 -B tests/browser.py --chromium /absolute/path/to/chromium
```

可用 `--suite layout` 或 `--suite runs` 单独运行布局或运行测试。默认运行两组。测试证据写入本机 `evidence/`，该目录不纳入 Git。

### F2-B 草稿存储层独立验证

在原版 web 依赖及其锁定的 Playwright Chromium 安装完成后，在 web-next 使用 Node.js 24 执行 `node tests/browser-drafts.mjs`。使用临时浏览器上下文及拦截的测试域名，不读取用户浏览器配置。测试复用编译清单和原工作区请求校验，验证独立 IndexedDB 的刷新恢复、只读实验拒写、旧版本冲突和写请求成功后事务中止再重试。旧版待保存键保留。此脚本只覆盖存储层。上面的浏览器测试另行验证编辑器：切换实验、取消重置、模拟写入失败、保留编辑、重试、刷新恢复和确认重置后再次保存。布局与运行测试使用独立浏览器上下文，避免草稿遮蔽初始文件读取失败。

### F2-C 旧工作区只读验证

沿用上面的 Node.js 与 Playwright 环境，在 web-next 执行 `node tests/browser-history.mjs`。脚本使用隔离的合成记录，验证旧库不存在时不会留下新库、旧记录只能展示、异常历史与损坏的待保存记录分开保留、较新数据库版本不会降级，以及读取结束后连接释放和原记录不变。原产品数据库版本为 1，内部工作区记录版本为 2。读取器尚未接入界面；此测试不证明新运行历史已持久化或支持迁移。

### F2-C 唯一终态存储验证

同一脚本还验证候选库 `forgelab-web-next-runs`。以 run_id 为键，在单个读写事务内检查与插入。相同摘要和终态事件的 JSON 序列化结果一致才算重复；不同内容拒绝覆盖。仅保存来自运行适配器的事件，不保存编辑器输入或整个工作区。并发提交同一合成取消终态时只有一条写入，刷新后仍保留原结果。尚未实现历史列表、容量管理、迁移或导入导出；不能把旧库记录当成新的运行结果。

运行结束后，可在 Run evidence 区域点击 Save run evidence。仅保存当前实验最后一次具有有效终态的运行，不自动保存。运行输出可能包含输入片段或敏感信息，保存前请检查。浏览器拒绝写入时，结果仍可查看和重试。再次保存同一条记录不会增加条数。浏览器测试核对实际取消和成功事件，模拟一次存储拒绝并比较恢复后的本地记录。此功能不向服务器上传记录。

### 运行工作区与完整示例

使用 `pnpm build` 和 `pnpm preview` 预览。构建时按现有注册信息验证每个实验的清单和制品，提取标为 source 的 UTF-8 文件，以及各测试目标实际绑定的只读 testmain 入口。项目目录对应实际实验模块，不是整个上游仓库。编译依赖、其他构建配方和用户草稿不作为示例发布。无需在浏览文件时再下载运行包。

宽屏左侧展开目录，中间显示当前源文件，右侧为 Console。窄屏可收起目录，用 Code 与 Console 切换焦点。编辑时按 Command + Enter 或 Control + Enter 触发原有 Run，仍由原执行器编译、运行和检查。切换文件保留当前草稿。只有标记为 Edit 的文件可以修改，查看其他文件不改变运行目标。未提供断点调试或独立编译入口。

按本页浏览器验证命令使用 `--suite sources`，在两种宽度逐文件对照清单摘要并验证草稿保留。默认完整浏览器测试也包含这项检查。

每个实验以实验名为根，直接列出 go.mod、已有的 go.sum、全部包和测试文件。src/ 是运行包前缀，不是模块子目录。独立的 go test 分组按包展示只读的 main.go（Generated）。这是 go test 生成入口的显示名称，不是新增源文件。点击可查看完整入口与注册清单。切换文件不改变运行目标或可编辑范围。
