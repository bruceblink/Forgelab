# ForgeLab

ForgeLab 是一个浏览器内运行的 Local-first 系统工程实验室。用户可以阅读实验、修改固定 Go module 中经授权的源码、在独立 Linux Guest 中编译和执行程序，并查看可复核的本地运行证据。

Unkernel 是唯一的实验执行引擎。ForgeLab 只发布静态 Web 资源，不部署 Go API、Node Runner、容器执行池、数据库、远程执行服务或 Wisp 代理。

## 开发入口

- [开发计划与验收记录](DEVELOPMENT_PLAN.md)：运行核心已冻结。当前完善候选前端的工作区，尚未切换发布入口。
- [产品与架构设计](DESIGN.md)：从实验目录发起运行，回到工作区查看检查结果与证据。
- [候选前端本机复验](web-next/README.md)：候选复用五项已注册实验。已保存的草稿可在当前浏览器刷新后恢复，未保存的编辑和最近结果仅保留在当前标签页。下方构建命令用于原产品，不是候选发布流程。

## Runner v2 架构

可信构建与浏览器内执行分离。执行语义以 [Runner Contract](runner/contract/contract.md) 为准。版本和资源预算见 [环境锁](runner/platform-environment.lock.json) 与 [冻结说明](docs/platform-environment.md)。

![ForgeLab Runner v2 目标架构：固定源码与冻结工具链经 Module Builder 生成制品；浏览器通过 Host、Worker 和 Unkernel Guest 执行完整 Go Module，验证结果并保存本地历史。](docs/diagrams/runner-v2-target.png)

[查看 SVG 架构图源文件](docs/diagrams/runner-v2-target.svg)

## 本地开发

要求可信 Linux 构建主机、Go `1.27.4`、Node `24.22.3`、pnpm `12.24.0`、Python `3.14.11`、`curl`、`sha256sum`。用户执行仍是 Unkernel，不是构建主机。构建前执行 `python3 scripts/check-platform-environment.py`，完整冻结版本与复跑方式见冻结说明。

```sh
bash scripts/build-browser-assets.sh
cd web
corepack pnpm@12.24.0 install --frozen-lockfile
corepack pnpm@12.24.0 test
corepack pnpm@12.24.0 run build
corepack pnpm@12.24.0 exec playwright install chromium
corepack pnpm@12.24.0 run test:browser
corepack pnpm@12.24.0 run dev
```

唯一构建脚本核对 Unkernel 发行包、全部 SDK 文件、内核、Go ARM64 工具链和 x/sync ZIP 摘要；通过通用 Module Builder 生成已审核候选，核对完整已审核声明选择与编译期 Registry 绑定（errgroup、独立固定多包、Stage 01、Stage 05 和已完成主线技术验收的 sample-summary v2），保留上游原始 notices。Vite 构建后对真实静态文件及完整 Bundle 再验证。静态候选只包含 `web/dist`，不包含旧预编译实验二进制、旧 Go Lab 资源或负向测试制品。浏览器需要支持 JSPI。构建约束和发布检查见 [Cloudflare 静态托管](docs/cloudflare.md)。

正式入口为 `https://lab.likanug.top`；2026-12-13 只读核查的 Pages 生产部署仍绑定历史提交 `935483de34016424a6efdf7d4073358550ab4c15`，不是当前开发主线。远端旧构建命令、默认 Pages 域与预览子域的 Access 策略，须在授权发布验收时重新核对。生产登录和权益仍待真实验收。Keystone 联合授权安全维护 [PR #76](https://github.com/bruceblink/forgelab/pull/76) 与安全 POST 注销迁移 [PR #77](https://github.com/bruceblink/forgelab/pull/77) 均已合并；PR #77 的模拟跨来源、客户端状态与准确候选 CI 通过，但用户真实 Cookie、COOP/COEP 和双站点联调仍待验收，见 [认证契约](docs/auth.md)。Browser Runtime 的 pnpm 缺失及 Cloudflare 的 lockfile 解析故障均已修复。离线机制与源码候选不得作为生产发布审批的替代。

## 贡献流程

从最新 `main` 创建独立分支。用 `python3 -B scripts/check-core-inventory.py --base <准确的主线基线>` 检查普通 PR 的核心字节和变更范围。完成本机验收后，提交 PR 供负责人最终审核与合并。核心维护及冻结状态见 [G6 冻结与维护流程](DEVELOPMENT_PLAN.md#g6-冻结与维护流程)。

统一 Go 工具链固定 `1.27.4`，语言级别来自各固定 module 的 go.mod。上面的命令对应现行 Runner v2 本地参考构建。正式发布按准确提交验收测试及制品，保留签名、来源证明和部署授权。工作流触发与正式发布详见 [CI 策略](docs/ci-policy.md) 和 [Release 规范](docs/release.md)。

## 版本与发布

- [CHANGELOG](CHANGELOG.md)：未发布变更与已发布版本记录。
- [Release 规范](docs/release.md)：版本准备、准确主线 CI、Tag、静态制品、签名、GitHub Release 和部署证据的唯一发布治理入口。
- [部署手册](docs/cloudflare.md)：本地参考构建、Pages 配置核查、预览/生产验收及回滚。

本基线无 ForgeLab 正式 Tag 或 GitHub Release；尚未选定首个版本号。首个版本的 Tag、制品核验及部署授权按 Release 规范分别办理。ForgeLab 交付静态 Web 资源，当前无 OCI 容器镜像；若未来明确授权新增镜像，按 Release 规范另行验证 digest、签名和实际运行。

## 开源许可证

ForgeLab 自有源码自本次许可证更新起采用 [GNU Affero General Public License v3.0（AGPL-3.0-only）](LICENSE)。该声明不重新许可 go-sqldb、Unkernel、Go 工具链或其他第三方代码与资料；它们继续适用各自的许可证与原始声明。此前已授出的许可不因本次更新而撤回。历史许可来源和技术验收记录见 [2026-12-09 许可决议](docs/audits/g2-owner-license-policy-20261209.md)。
