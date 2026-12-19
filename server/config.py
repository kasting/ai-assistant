# -*- coding: utf-8 -*-
"""配置与记忆路径。模型走 strata（OpenAI 兼容）。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config.json")

# 双助理定义
CO = {
    "id": "coordinator",
    "name": "协调助理",
    "desc": "与老卡对话、接单、拆解任务、召唤分身、协调执行",
}
SU = {
    "id": "supervisor",
    "name": "监督助理",
    "desc": "监督分身工作、跟踪任务状态、汇总进度/异常/风险/阶段结果并汇报",
}
AGENTS = [CO, SU]


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


# ---- 记忆层 ----
def memory_root():
    return os.path.join(ROOT, "memory")


def long_term_path():
    return os.path.join(ROOT, "MEMORY.md")


def tasks_path():
    return os.path.join(memory_root(), "tasks.md")


def daily_path(date_str):
    return os.path.join(memory_root(), date_str + ".md")


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def append_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)