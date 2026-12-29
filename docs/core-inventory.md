# G6 核心文件清单与变更范围

## 术语与范围

| 名称 | 含义与边界 |
| --- | --- |
| 核心清单（Core Inventory） | `runner/core-inventory.json` 记录受保护文件的路径、Git mode、字节数和 SHA-256。清单自身不记录自身摘要。 |
| 独立候选（Independent Candidate） | 仓库根目录 `web-next/` 下的前端候选。候选代码不改变现有生产入口，也不提供执行许可。 |
| 专项转换记录（Scope Transition Record） | 限定一次核心范围转换的版本化 JSON。记录不证明审查者身份，也不能代替实际 Git tree 和文件差异核验。 |
| 冻结回执（Freeze Receipt） | 负责人确认准确提交、核心清单及适用产品证据的记录。一次范围审查不能证明前端功能已通过验收。 |

## 固定内容

`runner/core-inventory.json` 由 `scripts/check-core-inventory.py --generate` 根据 Git index 中受保护路径确定性生成。此命令只输出候选，不执行验收。每行绑定路径、Git 普通文件 mode（100644 或 100755）、原始字节大小及 SHA-256。清单整体摘要由验收输出提供，后续通过准确主线与外部回执绑定。

路径默认属于核心，包括新的未知文件、Runner、Builder、共享 Web、依赖锁、CI、测试及技术治理文件。现有 262 个核心文件继续受保护。清单对受保护文件新增、删除、模式和字节变化均失败。明确的非核心范围如下。

- 与现行 CI paths-ignore 完全一致的说明文档和图表，不包括所有 Markdown。
- `experiments/<slug>/...` 独立实验文件，以及两份既有声明数据 `experiments/product-registry.json`、`experiments/runner-notices.json`。
- `docs/audits/` 下受限命名的 JSON、JSONL、Markdown 与 TXT 记录，仅新增。历史证据不可修改或删除。其他路径默认核心。
- `research/` 下独立研究原型，不是已准入产品。
- 在专项转换获批后，根目录 `web-next/` 单独归为 `web-next` 类别。其他路径仍按原规则分类。转换前该目录仍按核心处理。

既有声明解析、来源验证、原始清单摘要、完整 Guest、离线、工作区及全部四项 CI 作业保持原要求。允许候选目录变化不能代替实验准入和人工审查，也不能证明新界面已完成真实接线。

## 实际变更范围

在 PR 的准确 base 和实际 checkout、main push 的上一 SHA 与实际 checkout 上，检查完整 Git diff。跨范围重命名按删除和新增处理。普通变更只能属于独立实验（含声明及新增证据）、纯说明文档、独立研究或经专项转换后启用的 `web-next` 之一。拒绝混合范围、核心变更、非普通文件、删除共享声明以及修改既有证据。未知路径继续按核心处理。候选目录改动不得同时修改现有生产入口、CI、脚本依赖或签名研究。

已有核心清单必须与 base 原字节一致。初次生成只允许在已核验的准确主线 `68db5915457c3741e5c1b98ad5bda28f3a7c8511` 上完成原固定范围的治理变更，没有任意初始化或维护绕过开关。普通实验和候选变更无需重新生成核心清单。

## 前端候选范围的专项转换

本次转换以 `e8e05d9b5c4f479176d86ed983541009aedc287c` 为准确起点。此流程限定一次路径分类调整，不授权修改生产入口、现有 CI、脚本依赖或签名研究。审查和实施按以下顺序进行。

1. 主会话和独立只读代理审查起点、清单和拟调整范围。按负责人指定在 `main` 上开发。本次采用两次独立推送。第一次提交只能新增 `docs/audits/f2-web-next-scope-v1.json`。JSON 仅含 `format`、`baseline_commit`、`old_inventory_sha256`、`new_inventory_sha256`、`candidate_tree` 五个字段。检查器从记录提交的树中剔除该文件，核对剩余树与准确起点的固定 Git tree `1e4055b96b3b9ee6e9a1a3dcdafac24ccae9d73e` 一致。
2. 第二次转换提交必须以记录提交为唯一父提交。变更仅限 `scripts/check-core-inventory.py`、`tests/core-inventory.test.py`、本文件和重新生成的 `runner/core-inventory.json`。检查器使用隔离的临时 Git 索引核对实际变更及新旧清单摘要，并从转换提交的树中剔除唯一记录，核对所得树与 `candidate_tree` 一致。此检查不依赖浅克隆中的祖父提交。该转换只适用于本次版本化记录，不提供通用开关。
3. 主会话和独立只读代理核对实际候选 Git tree 与父提交，确认除目录分类和相应检查、测试、说明及清单外没有其他变更。重新生成清单后，核对原有 262 个核心文件仍受保护，且仅有已审查的内容变化。旧、新清单摘要和准确主线 tree 在独立回执中另行记录，避免摘要自引用。
4. 专项转换须完成检查器回归和适用产品验收。最终主线回执在 `DEVELOPMENT_PLAN.md` 另列审查依据、角色、范围、准确提交和 Git tree。JSON 不声明人工审查或密码学签署，也不能证明审查者身份。任何路径、父提交、摘要或树不匹配时拒绝转换。

该流程是本次变更的验收要求，完成前不得将候选标记为已验证。后续核心维护或回退须另行专项审查，记录准确基线、候选 tree、允许路径及新旧摘要。不得擅自切换生产入口或直接改写清单。Release 的版本、签名、来源证明、Tag 唯一性和部署授权仍须独立核验。

## 边界

核心清单限定 Git 跟踪文件。CI 使用实际清洁 checkout，并验证普通文件、父目录非符号链接、已跟踪模式与实际字节。未跟踪的本机或构建产物不是清单输入，生产静态闭包由已有静态清单和 Guest 验收单独核验。

可能影响执行的工作流或检查器本身也属于核心。仓库当前没有强制服务器保护，单靠仓库内检查不能防止作者同时篡改或删除检查、直接绕过 CI 或伪造发布记录。独立审查、准确提交和现行操作授权仍必需。不得擅自修改分支保护。

四项既有作业全部保留，contract-reference 运行核心检查及小型临时 Git 仓库测试。现有 web 作业验证 `web/`，不运行 `web-next/` 的测试。候选须另行执行适用的构建、测试与产品验收。准确主线及适用的 PR CI 结果须单独核对，不能提前标记通过。手动检查只证明当前 checkout 的核心字节。

## 本地复验命令

将 `CORE_BASE` 设为待核对的准确主线提交 SHA 后运行。

```sh
python3 -B scripts/check-core-inventory.py
python3 -B scripts/check-core-inventory.py --base "$CORE_BASE"
python3 -B tests/core-inventory.test.py
```

测试使用独立临时 Git 仓库、真实提交、文件字节和 Git mode。测试不执行用户 Guest，也不能代替真实 Linux CI、静态与离线验收。
