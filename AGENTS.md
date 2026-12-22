# Auto Earn Bot 开发指南

以[人工审核流程](README.md)为主。先运行 `git status --short --branch`，保留已有改动。集成前核对远端分支。只提交任务相关文件，推送需获授权。

## 先分清执行模式

| 入口 | 实际影响 |
| --- | --- |
| `python -m src.main --help` | 只解析帮助，适合离线检查 |
| `python -m src.main --review`、面板「刷新任务」 | 联网拉取任务，按配置调用评论模型，重写队列。不得接单、发帖或触发浏览器互动 |
| `python -m src.main --once` | 运行一轮自动调度，可能真实接单和互动 |
| `python -m src.main` | 持续自动调度，无参数会反复执行 |

- 日常测试用模拟账号、任务和模型返回。真实拉取、模型调用、登录、接单和发布均按授权范围执行，生成建议不代表同意发布。
- 默认输出 `data/task_queue.json` 和 `data/task_queue.html`。刷新可能覆盖人工状态与备注，测试用临时目录。CLI 可用 `--output-dir`，面板固定读写 `data/`。
- 无登录保护的面板仅监听 `127.0.0.1:8000`。真实账号、密钥和浏览器会话只留在本机。共享配置改动写入 `config/*.example.yaml`，勿提交私有 YAML、`.env`、`profiles/`、`logs/` 或 `data/`。

## 按改动找代码

- 调度入口在 [main.py](src/main.py) 和 [scheduler.py](src/scheduler.py)。审核走 `collect_review_queue`。任务解析、账号匹配、评论建议分别见 `src/task_parser.py`、`src/account_manager.py`、`src/comment_ai.py`。
- [Python 客户端](src/aitoearn_client.py) 通过子进程调用 [Node MCP 桥](bridge/mcp_bridge.mjs)。成功时 stdout 只输出一个 JSON 对象，保留 `ok/result` 结构。失败时检查非零退出码和 stderr，避免输出完整参数、密钥或原始响应。
- [FastAPI 面板](src/web_app.py) 使用 [Jinja 模板](templates/index.html) 和 [样式](static/style.css)。独立 HTML 看板由调度器生成。改队列字段时核对两处展示以及状态、备注的读写。外部任务文本需转义，链接按不可信输入处理。

## 离线验证

在仓库根目录使用项目虚拟环境。首次准备依赖见 [README](README.md)、[Python 依赖](requirements.txt) 和 [桥接依赖](bridge/package.json)。

```bash
.venv/bin/python -m compileall -q src
.venv/bin/python -B -m src.main --help
node --check bridge/mcp_bridge.mjs
git diff --check
```

以上只验证语法和入口。改审核逻辑时模拟 MCP、评论模型和浏览器，覆盖空队列、任务过滤与失败分支，断言没有接单或互动。检查输出内容，调度器可能捕获异常后仍写出空队列。报告中区分离线检查与真实平台执行。
