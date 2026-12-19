# -*- coding: utf-8 -*-
"""记忆层：长期记忆 MEMORY.md、任务历史 memory/tasks.md、天级记录。"""
import datetime
from config import long_term_path, tasks_path, daily_path, read_text, append_text


def load_context():
    """给 LLM 的系统上下文：长期记忆 + 任务历史。"""
    parts = []
    lt = read_text(long_term_path()).strip()
    if lt:
        parts.append("## 长期记忆\n" + lt)
    tk = read_text(tasks_path()).strip()
    if tk:
        parts.append("## 任务历史\n" + tk)
    return "\n\n".join(parts)


def record_task(name, background, conclusion, status="进行中"):
    """任务闭环：登记/完结都写任务历史。"""
    date = datetime.date.today().isoformat()
    entry = (
        f"\n## {date} {name}\n"
        f"- 状态：{status}\n"
        f"- 背景：{background}\n"
        f"- 结论：{conclusion}\n"
    )
    append_text(tasks_path(), entry)


def record_daily(text):
    date = datetime.date.today().isoformat()
    append_text(daily_path(date), f"\n{text}\n")