# ForgeLab F0 V8.1 浏览器补验报告

日期：2026 年 12 月 29 日（UTC+8）。状态：原型浏览器补验通过，待用户评审。F0 尚未冻结。

## 1. 结论

原 V8 的本地 Chromium 安装目录为空，官方浏览器下载请求被拒绝（HTTP 403）。既有 ForgeLab Sprite 存储连续返回 503。新增专用、私有测试环境 forgelab-f0-v8-browser-20261229，安装前检查点 v2。环境配置为 Ubuntu 26.04.1 LTS（x86_64），Playwright 1.66.1，Chromium 161.0.8219.4。使用官方 Playwright 安装程序下载 Chromium 及 headless shell。首次启动缺少 libglib-2.0.so.0，执行 playwright install-deps chromium 安装缺失依赖后成功启动。

测试仅打开独立 HTML 文件，未暴露服务端口、未改动仓库、未访问生产入口或 G6 冻结核心。云环境保留以便后续复验。

## 2. 原型身份和修复

原 V8 HTML SHA-256
4a0a4972b9d11c08942b5cc6b9f4be0218a3e8b623a51857350ee482bdbb78e6

修复后 V8.1 HTML SHA-256
833362a78b442d5bef4607641f151f846da917f3969046da687394ce06035fe7

包内 ForgeLab-F0-V8.html 是修改后与独立交付的 ForgeLab-F0-V8.1.html 字节一致的文件，保留原名以兼容运行脚本。

第一轮 96 项布局检查记录 70 项通过和 26 项未通过。34 项交互检查通过。24 个失败组合来自 390 像素视口两种主题、两档字号、六个区域，设置菜单子控制边界超出视口。其中闭合 disclosure 的子控制也被几何检查采集，故不能将全部失败断言解释为肉眼可见溢出。另两项首页首次主题校验被标记失败，原报告未分别记录请求主题与观察主题。通过显式等待主题就绪和分别记录两者消除时序歧义；不将这两项归为已证明的产品缺陷。

修改范围：
- 明确隐藏闭合菜单内容，防止无效控制参与布局或焦点操作。
- 窄屏设置菜单相对完整顶部区域定位，限制展开宽度，允许按钮名称换行。
- 页面切换关闭设置菜单，Escape 键关闭当前菜单并归还焦点到 summary。
- 保留原来的注册实验、权限、运行时模拟、数据标记及设计令牌。

详见 prototype-fix.diff 和 baseline/。未更改真实运行时、Registry、Manifest、Worker、Runner Contract 或生产部署文件。

## 3. 真实执行结果

最终测试已实际运行，以下计数来自 evidence/acceptance.json 和 evidence/supplemental.json。
- 96/96 布局组合通过。四视口为 1440×900、1280×800、768×1024、390×844。每种浅色、深色，根字号 100% 和 200%，六个区域各一次，共 96 个独立键。
- 50/50 主交互检查及 5/5 补充交互检查通过。共 55 项。50 项包含 16 个展开设置菜单和 Escape 焦点归还测试（4 视口 × 2 主题 × 2 字号）。
- 20 条合成运行路径，五项实验各通过、失败、取消、超时。全部通过。
- 实际键盘覆盖 Ctrl+K、Escape、Enter、左右方向键、Home、停止后焦点恢复、证据标题焦点。实际浏览器下载 JSON 已验证 synthetic=true、verified=false、effective_module_sha256=null。
- 390 像素触摸环境检查指南折叠、运行配置、运行及停止、证据入口；测量关键控件达到 44×44 CSS 像素。
- 验证空白源码拒绝、重复启动、运行期间切换锁、取消后迟到事件、参考示例确认和取消、重置、草稿保存失败重试、刷新旧记录不得生成证据。
- 主测试记录无页面 JavaScript 错误、无 HTTP/HTTPS 外部请求。Node DOM 替身回归再次通过。

根字号实测为 16px 和 32px。每个组合核对 innerWidth、scrollWidth、页面、观察主题、根字号及可见交互控件横向边界。矩阵通过意味着这些已定义检查项通过。它不等同于全部 WCAG 审核、真正浏览器 UI 缩放、实体 iOS Safari、Firefox 或真实 Guest 验收。768 和 390 视口使用 touch/mobile 浏览器上下文。测试页面导航使用实际页面函数，交互工作流使用浏览器控件操作，未把 DOM 替身作为布局证据。

## 4. 实际截图

打开 screenshots.html，按四种分辨率查看。所有图片均为实际 Chromium 原始 PNG，未作内容编辑。48 张标准字号截图覆盖 4 视口 × 2 主题 × 6 区域；8 张专项截图覆盖 390 像素、两主题、100% / 200% 根字号的菜单展开及 Escape 焦点返回。共 56 张。标准截图采集在运行一个真实 UI 触发的合成预览之后。截图为首屏视口，其他内容可纵向滚动。用户仍需确认视觉和交互方向。

## 5. 复验

在包目录中运行：

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install playwright==1.66.1
python -m playwright install --with-deps chromium
python acceptance.py
python supplemental.py
node logic.cjs
```

如果需要保留原验收 JSON 和截图，先复制 evidence 目录再运行。没有运行真实 Guest 或持久存储，本次不涉及 F1 接线或生产发布。

## 6. 证据索引

- evidence/acceptance.json：96 个布局组合和 50 个交互检查的逐项记录。
- evidence/supplemental.json：五项补充检查。
- evidence/synthetic-export.json：下载的原始合成证据。
- evidence/screenshots/：56 张实际截图。
- final.log、supplemental.log：浏览器执行日志。
- baseline/：原始失败矩阵、脚本、原始原型、基线截图与日志。
- acceptance.py、supplemental.py：实际运行的浏览器验收脚本。
- logic.cjs、logic-results.txt：逻辑回归。
- tokens.json、V8-original-review.md：已有令牌和组件说明。旧说明中的浏览器待验证状态由本报告更新。
- SHA256SUMS：本包文件完整性清单。

F0 冻结决策仍须用户明确确认。G6 保持 CORE_FROZEN。
