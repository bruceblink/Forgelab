# G6 独立发布证据预检研究

本目录为独立研究，不是发布入口，不修改现行核心清单、CI、生产配置或运行时。不签名、不生成 Tag 或 Release，不使用发布权限。

## 实际预检

使用 GH CLI 读取真实 GitHub API，不访问凭据内容。固定仓库 ID、两套工作流 ID、实际工作流原字节 SHA-256，核验准确 main push 的运行、全部四项作业、必要步骤与完整实际成功状态。仅 Browser Runtime 的 PR 专用归档步骤允许跳过。GitHub artifact 元数据目前没有 attempt 字段，因此本研究保守拒绝重跑 attempt；后续应建立独立 attempt 与归档绑定凭证，不放宽检查。

归档检查绑定准确 Browser Runtime run ID、SHA、仓库和完整 artifact 名称；验证下载 ZIP 摘要、成员唯一性、普通文件类型、有限解压大小、清单完整集合及每个文件的大小和 SHA-256。不执行或解包其中程序。最终再次核验 main SHA，防止处理中目标变化。全部通过只输出 TECHNICAL_CANDIDATE_EVIDENCE_ONLY，不代表 Release CI_VERIFIED 或 CORE_FROZEN。现行产品静态验证器对源码、Runner 与 notice 的独立复核仍不可替代。

2026-12-26 实测：main `68103e7a17424e3f7621c1a29f8b671c502a9f27`，tree `74cfca0fac3e604aa30ddae2d3e2be615b705a81`。[CI 51941315235](https://github.com/bruceblink/forgelab/actions/runs/51941315235) 和 [Browser Runtime 51941315264](https://github.com/bruceblink/forgelab/actions/runs/51941315264) 均 attempt 1，通过实际 4 项作业、78 项步骤（含预期跳过的 PR 专用步骤）。Artifact 17910587909 的 ZIP SHA-256 为 `e480b1fd8b3b029e8c9b5aa9ac1f637613e0c776dc7996697f52731bdf7f5a2b`。实际 57 文件/144217878 字节全部复验，inventory SHA-256 `75e5fc4316dd6c1fcbe727b312f12e23da3ad76d9006af965f06bb75b3877db2`。Python 3.13.18 执行 5 项测试（含多个否定子用例）及优化模式均通过；不代表冻结 Python 3.14.11 或新增产品运行测试。

```sh
cd research/g6-release-preflight
python3 -B -m unittest -v test_preflight.py
python3 -B preflight.py \
  --sha 68103e7a17424e3f7621c1a29f8b671c502a9f27 \
  --ci 51941315235 --browser 51941315264 \
  --artifact 17910587909 --zip /path/to/verified-artifact.zip
```

这个历史示例仅在 SHA 仍是 main 且制品仍存在时成功。如果 main 改变或制品过期，必须重新获取准确 main 的 CI 和归档；不复用旧绿色结果。工作流源字节若发生变化，必须独立审查更新本研究固定摘要。

## 核心清单维护机制的实施前置条件

核心清单自身排除自己的哈希，但校验器、CI 与下一版维护机制都需纳入核心文件清单。若在校验器源代码中硬编码包含该文件的新清单摘要，就产生自引用；如果仅在同一 PR 添加一份可任意重写的“批准”文件，则作者可以同时重写批准和清单，不能作为独立授权。

建议将转换批准记录置于候选 Git tree 之外，采用可信维护身份签名的严格结构化记录，绑定：仓库 ID、唯一序号和用途、准确 base commit/旧清单 SHA-256、候选 tree/新清单 SHA-256、逐路径旧/新状态和摘要（含 mode）、审核凭证、明确批准范围及有效期。独立核验必须使用已信任的签名公钥或工作流签名身份，不从候选 PR 引入信任根。版本化转换只匹配该记录，不接受任意维护标志，不允许夹带实验、研究、生产部署或 Release。签名及批准记录不得改写候选 tree；签名后再有任何字节或 base 变化都需重新签署。重放、签名错误、未批准路径、清单回退、过期、审查缺失和核心路径遗漏必须拒绝。

必须先单独明确维护签名身份、信任根及授权记录的持久来源，再审批一次安装维护机制的精确转换方案，独立从既有 base 复核。仓库内的 checker 只是技术验证，并非不可绕过的服务端保护；保护规则与独立批准仍需实际落实。本研究没有改变现行 gate，也不伪造维护签名。

## 后续仍阻塞

发布版本、签名信任、Tag 唯一性、构建来源证明、发布资产签名与重下校验、独立部署授权仍待真正落实。当前不得正式发布、部署或标记 CORE_FROZEN，也不推进 F1/B。
