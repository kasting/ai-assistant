# 老卡的助理（双助理，从零重写）

协调助理（对话/接单/拆解/召唤分身）+ 监督助理（监督分身/汇总汇报）。不再用 CowAgent。

- **模型**：本地 strata `http://127.0.0.1:3000/v1`，模型 `qwen4-35b-a3b-gsq-rco-iq3_xxs-abliterated`，认证头 `x-api-key`
- **界面**：简洁网页 `http://localhost:9900`
- **分身**：最多 4 个并发；分身人格取自 `D:/zhuli/职业分身合集_中文版.md`（172 个职业分身，按任务内容自动选用）

## 运行

```bat
start.bat
```

浏览器打开 `http://localhost:9900` 即可对话。停止：终端里 `Ctrl+C`。

## 结构

| 文件 | 作用 |
|---|---|
| `config.json` | 模型/地址/密钥/分身上限/端口（不入库，见 `config.example.json`） |
| `server/server.py` | HTTP 服务（对话 API + 静态页面） |
| `server/assistant.py` | 双助理引擎（协调+监督+分身派发） |
| `server/llm.py` | strata 客户端（x-api-key 认证） |
| `server/memory.py` | 记忆层（MEMORY.md / tasks.md / 天级） |
| `server/personas.py` | 职业分身合集解析与选择 |
| `server/static/` | 网页界面 |
| `memory/tasks.md` | 任务历史 |
| `MEMORY.md` | 长期记忆索引 |

## 记忆边界

- 协调助理唯一写 `MEMORY.md` 与 `memory/tasks.md`；天级记录写 `memory/YYYY-MM-DD.md`。
- 监督助理只读共享记忆，监督记录在自己工作区。

## 任务闭环

接单 → 登记 tasks.md → 按难度派发分身（≤4，选职业人格）→ 汇总 → 追加结论到 tasks.md → 对话汇报。`@监督助理` 切到监督助理跟踪。
