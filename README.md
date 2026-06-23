# Auto Earn Bot

多账号 AiToEarn 任务自动调度器（自用）。

- 通过 **AiToEarn 官方 MCP API** 拉任务、接单
- 通过 **Playwright 持久化浏览器会话** 执行点赞/评论/收藏/关注
- 通过 **大模型 API** 自动生成评论文案
- 支持多账号、每日限额、随机间隔防风控

## 架构

```
Python 调度器 ──► Node MCP Bridge ──► AiToEarn API
      │
      └──► Playwright（各账号独立 browser profile）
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
- 每个账号填写 AiToEarn **API Key**（在 [aitoearn.cn](https://aitoearn.cn) → 设置 → API Key 创建）
- `platform` 填 `douyin` / `xiaohongshu` / `bilibili`

编辑 `config/settings.yaml`：
- `aitoearn.base_url` 中国版用 `https://aitoearn.cn/api`
- `ai.api_key` 填写你的 LLM Key（可用 OpenAI 兼容接口）

### 3. 首次登录（保存浏览器 Cookie）

每个账号执行一次：

```bash
source .venv/bin/activate
python -m src.login_helper --account douyin_01
python -m src.login_helper --account xhs_01
```

浏览器弹出后手动登录，回到终端按 Enter。

### 4. 启动调度器

```bash
# 跑一轮测试
python -m src.main --once

# 持续运行
python -m src.main
```

## 命令说明

| 命令 | 说明 |
|------|------|
| `python -m src.login_helper --account <id>` | 首次登录保存会话 |
| `python -m src.main --once` | 执行一轮：拉任务→接单→执行 |
| `python -m src.main` | 持续轮询调度 |

## 注意事项

1. **不要**把 `accounts.yaml` / `settings.yaml` 提交到 Git（已在 .gitignore）
2. `profiles/` 目录含浏览器 Cookie，勿泄露
3. 批量互动可能违反平台规则，请控制 `daily_limit` 和间隔
4. 部分任务需从 `getTaskDetail` 获取 `target_url`，若缺失需到 AiToEarn 后台手动确认
5. 社媒平台页面结构会变，如执行失败需调整 `browser_executor.py` 选择器

## 目录结构

```
auto-earn-bot/
├── bridge/              # Node MCP 桥接（调用 AiToEarn 官方接口）
├── config/              # 账号与全局配置
├── profiles/            # 浏览器会话（自动生成）
├── src/
│   ├── main.py          # 入口
│   ├── scheduler.py     # 任务调度
│   ├── aitoearn_client.py
│   ├── browser_executor.py
│   ├── comment_ai.py
│   └── login_helper.py
└── requirements.txt
```

## License

MIT