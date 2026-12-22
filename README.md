# Auto Earn Bot

个人使用的 AiToEarn 任务审核工具。Python 调度器通过 Node MCP 桥拉取市场任务和详情，按平台、账号和粉丝条件筛选，生成本地队列和评论建议。人工确认任务、账号、链接和平台规则后再决定是否操作。

**生成审核队列请显式使用 `--review`。** 省略参数会启动持续自动调度，`--once` 也可能真实接单。两者都不适合作为安装后的试运行。

## 选择入口

| 目的 | 命令 | 影响 |
| --- | --- | --- |
| 查看帮助 | `python -m src.main --help` | 不拉取任务 |
| 生成审核队列 | `python -m src.main --review` | 联网读取市场与详情，按配置调用评论模型，重写输出文件。不会接单或发布 |
| 查看队列、标记状态、保存备注 | `python -m src.web_app` | 仅监听 [127.0.0.1:8000](http://127.0.0.1:8000)。打开页面读取本地 JSON，点击「刷新任务」才重新拉取 |

## 首次配置

在仓库根目录使用 Python 3.10+、Node.js 和 npm。已有环境可直接激活。下列命令保留已存在的私有配置。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix bridge ci
cp -n config/accounts.example.yaml config/accounts.yaml
cp -n config/settings.example.yaml config/settings.yaml
```

- [账号模板](config/accounts.example.yaml)的 `accounts` 列表按账号填写 `id`、`aitoearn_api_key`、`platform`、`browser_profile` 和 `fan_count`。平台支持 `douyin`、`xiaohongshu`、`bilibili`。暂不用的账号设为 `enabled: false`。
- [设置模板](config/settings.example.yaml)中的 `aitoearn.base_url` 应填 API 根地址，桥接程序会追加 `/unified/mcp`。`task_filter.platforms` 为空时不限平台，仍要有可用账号。
- `ai.enabled` 开启且配置有效密钥后，评论任务可能向所选模型发送任务上下文并消耗额度。关闭、未配置或调用失败时可能返回本地备选文案。看到建议不代表模型调用成功。
- [配置加载器](src/config_loader.py) 在私有 YAML 缺失时读取同名示例。示例中的占位密钥不会拉到真实任务。审核和面板无需下载 Chromium 或登录社交账号。

## 保留审核进度

**刷新会重新生成整个队列。** 当前实现不会合并原来的人工状态和备注。即使拉取失败，也可能写出空队列。保留进度时先备份 `data/task_queue.json`，或用独立目录查看新一批候选任务。

```bash
python -m src.main --review --page-size 50 --output-dir ./data/preview
open data/preview/task_queue.html
```

`open` 适用于 macOS，其他系统可直接打开 HTML。相对路径从仓库根目录解析。每个不同的可用 API Key 只请求市场第一页，`--page-size` 默认 30，筛选后条数可能更少。

| 文件 | 用途 |
| --- | --- |
| `data/task_queue.json` | 默认队列，顶层为数组。每项含任务、平台、目标链接、建议账号、动作、评论、状态、备注和生成时间等。面板固定读写这个路径 |
| `data/task_queue.html` | 生成队列时的静态快照。面板改状态和备注只更新 JSON，已生成的 HTML 不会同步变化 |
| `data/account_state.json` | 自动执行原型的本地完成计数。人工标记「已处理」不会计入该文件，也不会提交到平台 |

面板可按平台、状态、标题、任务 ID 和建议评论筛选。多账号有同一任务 ID 时，状态与备注接口只更新第一个匹配项。请核对建议账号及粉丝条件，尤其是同平台多账号、粉丝门槛无法解析或缺少目标链接时。遇到空队列先看配置、筛选条件及脱敏日志。

## 自动执行原型与限制

仅在明确要使用原型时安装浏览器 `python -m playwright install chromium`，并用 `python -m src.login_helper --account <账号ID>` 为对应账号建立独立会话。账号 ID 必须存在且启用。

`python -m src.main --once` 运行一轮，`python -m src.main` 持续轮询。[调度器](src/scheduler.py) 会先尝试接单再解析目标链接，浏览器失败或没有链接时任务也可能已经接下。重试前先核对平台记录。`daily_limit` 依据本地成功计数判断，不能保证限制真实接单总数。项目没有完整的证明提交、收益查询或提现流程。不要用于刷量、虚假互动或规避平台规则。

## 维护与隐私

- [CLI](src/main.py) → [调度器](src/scheduler.py) → [Python 客户端](src/aitoearn_client.py) → [Node MCP 桥](bridge/mcp_bridge.mjs)。[任务解析](src/task_parser.py)、[账号状态](src/account_manager.py) 和 [评论生成](src/comment_ai.py) 分开维护。
- [面板](src/web_app.py) 使用 [Jinja 模板](templates/index.html) 和 [样式](static/style.css)。它没有登录保护，保持回环监听，不要对公网开放。
- 私有 YAML、`.env`、浏览器会话、队列和日志只留本机。队列含账号标识和密钥后缀，桥接进程参数含密钥，排障时勿分享完整命令行或原始输出。
- 开发约定见 [AGENTS.md](AGENTS.md)。许可证见 [LICENSE](LICENSE)。
