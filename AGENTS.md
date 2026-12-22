# Auto Earn Bot · 个人审核工具

以[人工审核流程](README.md)为主。默认中文、结论先行。先看 `git status --short --branch`，保留已有改动。已有授权不重复询问。常规实现自行决定，优先复用现有模块，避免无关重构。仓库小，直接按下表定位。

## 先确认操作影响

| 入口 | 实际影响 |
| --- | --- |
| `python -m src.main --help` | 只解析帮助 |
| `python -m src.main --review`、面板「刷新任务」 | 联网读市场与详情，按配置调用评论模型，重写队列。保持不接单、不发布、不触发浏览器互动 |
| `python -m src.main --once` | 一轮自动调度，可能在取得目标链接前已经接单 |
| `python -m src.main` | 持续自动调度，禁止当作普通启动或试运行 |

真实拉取、付费模型、登录、接单和发布分别按授权执行。建议文案不代表发布许可。自动调度中断后先核对平台记录和本地计数，禁止盲目重试。

## 按症状追查

| 现象 | 核对顺序 |
| --- | --- |
| 队列为空或数量不对 | [配置加载](src/config_loader.py)是否回退到示例 → [账号](src/account_manager.py)是否启用及达到限额 → [任务解析](src/task_parser.py)与平台、粉丝过滤 → [调度器](src/scheduler.py)是否捕获异常后仍写空队列 |
| 拉取失败 | [Python 客户端](src/aitoearn_client.py) → [Node MCP 桥](bridge/mcp_bridge.mjs)。成功时 stdout 只含一个 `ok/result` JSON，失败结合退出码和脱敏错误排查。禁止转贴进程参数、密钥或完整响应 |
| 建议异常 | 查 [评论生成](src/comment_ai.py) 的模型开关与本地回退。出现文案不能证明模型成功 |
| 状态或备注丢失 | 核对任务 ID、账号和输出目录。[面板](src/web_app.py)只更新默认 JSON，[模板](templates/index.html)与调度器生成的静态 HTML 分开维护。外部文本需转义，链接按不可信输入处理 |

- 无 SQL。默认 `data/task_queue.json` 为队列，`data/task_queue.html` 是生成时快照。刷新会覆盖人工状态与备注。另存预览用 CLI 的 `--output-dir`，不要覆盖现有队列。
- 面板无登录保护，只监听 `127.0.0.1:8000`。共享配置仅改[账号示例](config/accounts.example.yaml)和[设置示例](config/settings.example.yaml)。私有 YAML、`.env`、`profiles/`、`logs/` 和 `data/` 留在本机。

## 交付

默认不跑本地测试。仅明确要求离线排查时用项目虚拟环境和模拟账号、MCP、模型及浏览器，验证审核路径没有接单或互动。没有自动部署的公网服务，不为验证打开公网或接单。

遇到异常先查根因与同类调用。长任务记录基线、进度、脱敏证据和下一步，恢复时先核对状态。获准推送时先 fetch，确认 `origin/main`，只提交任务文件，推送后比对完整 SHA。报告改动、真实平台操作和未测项。
