# MEMORY.md — 长期记忆索引

会话启动时自动加载。只存稳定结论与任务历史入口，动态细节写 `memory/YYYY-MM-DD.md`。

## 项目背景
- 本程序是双助理系统：从零重写（不再用 CowAgent），接本地 strata 模型。
- 模型：`qwen4-35b-a3b-gsq-rco-iq3_xxs-abliterated`，地址 `http://127.0.0.1:3000/v1`，认证头用 `x-api-key`（不要用 Bearer）。
- 协调助理（coordinator，默认）+ 监督助理（supervisor）。分身最多 4 个。
- 服务端口 9900（网页），启动：`python server/server.py`。

## 任务历史入口
- 任务完成后追加到 `memory/tasks.md`（任务名 / 背景 / 结论 / 遗留问题）。

## 老卡偏好
- 发电厂运行岗位，混合型知识卡片风格。
- 不喜欢 CowAgent 界面，偏好简洁网页聊天窗。