# Auto Earn Bot

多账号 AiToEarn 任务助手（自用）。

> 推荐使用 **半自动人工审核模式**：拉取任务、生成 AI 评论建议和审核看板，由人工确认后再操作。  
> 不建议使用自动批量接单/自动评论/自动互动方式，可能违反小红书、Bilibili、抖音等平台规则，并带来封号、资金冻结或合规风险。

## 当前能力

- 通过 **AiToEarn 官方 MCP API** 拉取任务市场和任务详情
- 根据账号平台、粉丝限制等条件过滤任务
- 通过 **大模型 API** 生成简短评论建议
- 生成本地人工审核队列：
  - `data/task_queue.json`
  - `data/task_queue.html`
- 保留原自动执行原型：Playwright 尝试点赞/评论/收藏/关注

## 推荐工作流：半自动人工审核模式

```text
AiToEarn 拉任务
      ↓
过滤平台/粉丝限制
      ↓
AI 生成评论建议
      ↓
生成 HTML 审核看板
      ↓
人工打开链接、确认任务要求、手动执行/提交
```

该模式不会自动接单、不会自动发布评论、不会自动提现。

## 架构

```text
Python 调度器 ──► Node MCP Bridge ──► AiToEarn API
      │
      ├──► AI 评论生成
      ├──► JSON 任务队列
      └──► HTML 人工审核看板
```

自动执行原型额外使用：

```text
Python 调度器 ──► Playwright（各账号独立 browser profile）
```

## 快速开始

### 1. 安装依赖

```bash
cd auto-earn-bot

# Python
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Node MCP 桥接
cd bridge && npm install && cd ..
```

### 2. 配置文件

```bash
cp config/accounts.example.yaml config/accounts.yaml
cp config/settings.example.yaml config/settings.yaml
```

编辑 `config/accounts.yaml`：

- 每个 AiToEarn 账号填写 API Key
- `platform` 填 `douyin` / `xiaohongshu` / `bilibili`
- `browser_profile` 用于保存对应平台账号的浏览器会话
- `daily_limit` 用于本地限制每日处理数量

编辑 `config/settings.yaml`：

- `aitoearn.base_url` 中国版用 `https://aitoearn.cn/api`
- `ai.api_key` 填写你的 LLM Key，可使用 OpenAI 兼容接口
- `task_filter.platforms` 可限制平台，例如 `[xiaohongshu, bilibili]`

### 3. 生成半自动审核队列，推荐

```bash
source .venv/bin/activate
python -m src.main --review
```

生成结果：

```text
data/task_queue.json
data/task_queue.html
```

打开 HTML 看板：

```bash
open data/task_queue.html
```

或者指定任务数量和输出目录：

```bash
python -m src.main --review --page-size 50 --output-dir ./data
```

HTML 看板包含：

- 任务 ID
- 平台
- 建议账号
- 任务标题
- 推断动作
- AI 评论建议
- 目标链接
- 人工审核状态

请人工确认任务要求、平台规则、账号授权和评论内容后再手动操作。

### 4. 首次登录，自动执行原型才需要

如果你要测试 Playwright 自动执行原型，每个账号需要先执行一次：

```bash
source .venv/bin/activate
python -m src.login_helper --account douyin_01
python -m src.login_helper --account xhs_01
```

浏览器弹出后手动登录，回到终端按 Enter。

### 5. 自动执行原型，不推荐生产使用

```bash
# 跑一轮测试：拉任务 → 接单 → 尝试执行
python -m src.main --once

# 持续轮询调度
python -m src.main
```

注意：自动执行原型仅做技术验证，页面选择器较粗糙，不保证真实完成任务，也没有完整的证明提交、审核、提现闭环。

## 命令说明

| 命令 | 说明 |
|------|------|
| `python -m src.main --review` | 推荐：生成半自动人工审核队列，不接单、不发布 |
| `python -m src.main --review --page-size 50` | 拉取更多候选任务并生成看板 |
| `python -m src.login_helper --account <id>` | 首次登录保存浏览器会话 |
| `python -m src.main --once` | 自动执行原型：执行一轮，可能接单和浏览器互动 |
| `python -m src.main` | 自动执行原型：持续轮询调度 |

## 输出文件

### `data/task_queue.json`

机器可读的任务队列，示例字段：

```json
{
  "task_id": "xxx",
  "title": "任务标题",
  "platform": "xiaohongshu",
  "target_url": "https://...",
  "actions": ["comment", "like"],
  "suggested_comment": "写得很实用",
  "account_id": "xhs_01",
  "status": "待人工审核"
}
```

### `data/task_queue.html`

人工审核看板，可直接用浏览器打开。

## 注意事项

1. 不要把 `accounts.yaml` / `settings.yaml` 提交到 Git。
2. `profiles/` 目录含浏览器 Cookie，勿泄露。
3. 推荐优先使用 `--review` 半自动模式。
4. 自动批量互动可能违反平台规则，请不要用于刷量、虚假互动或规避风控。
5. 当前项目没有实现提现、收益查询、任务证明上传等完整闭环。
6. 部分任务可能缺少 `target_url`，需要到 AiToEarn 后台人工确认。
7. 社媒平台页面结构会变化，自动执行原型的选择器可能失效。

## 目录结构

```text
auto-earn-bot/
├── bridge/              # Node MCP 桥接（调用 AiToEarn 官方接口）
├── config/              # 账号与全局配置
├── data/                # 审核队列输出目录
├── profiles/            # 浏览器会话（自动生成）
├── src/
│   ├── main.py          # 入口
│   ├── scheduler.py     # 调度与审核队列生成
│   ├── aitoearn_client.py
│   ├── browser_executor.py
│   ├── comment_ai.py
│   └── login_helper.py
└── requirements.txt
```

## License

MIT

## 个人本地 Web 面板

如果只是个人使用，可以启动一个本地 Web 面板：

```bash
source .venv/bin/activate
pip install -r requirements.txt
python -m src.web_app
```

然后访问：

```text
http://127.0.0.1:8000
```

面板功能：

- 查看 `data/task_queue.json` 中的任务；
- 点击「刷新任务」重新拉取任务并生成评论建议；
- 按平台、状态、关键词筛选；
- 一键复制 AI 评论建议；
- 一键打开目标链接；
- 标记任务状态：待人工审核 / 已处理 / 跳过；
- 保存个人备注。

数据仍然保存在本地 JSON 文件：

```text
data/task_queue.json
```

这个面板只监听本机地址 `127.0.0.1:8000`，不需要部署，不需要登录系统。
