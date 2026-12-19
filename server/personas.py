# -*- coding: utf-8 -*-
"""职业分身合集：解析 172 个分身，按任务内容选人格。"""
import os
import re

COLLECTION = r"D:\zhuli\职业分身合集_中文版.md"

_ENTRY = re.compile(
    r"^### 分身：([a-z0-9\.\-]+)\n\n"
    r"---\nname: (?P<name>[a-z0-9\.\-]+)\n"
    r"description: \"(?P<desc>[^\"]*)\"\n"
    r"tools: (?P<tools>[^\n]*)\n"
    r"(?:model: (?P<model>[^\n]*)\n)?"
    r"---\n(?P<body>.*?)(?=\n### 分身：|\Z)",
    re.S | re.M,
)


def load():
    """解析合集，返回 {name: {desc, tools, prompt}}。"""
    try:
        with open(COLLECTION, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return {}
    out = {}
    for m in _ENTRY.finditer(text):
        out[m.group("name")] = {
            "desc": m.group("desc"),
            "tools": m.group("tools"),
            "prompt": m.group("body").strip(),
        }
    return out


_CACHE = None


def personas():
    global _CACHE
    if _CACHE is None:
        _CACHE = load()
    return _CACHE


def pick(goal):
    """按任务内容选一个最匹配的分身人格；无匹配返回 (None, None)。"""
    pool = personas()
    if not pool:
        return None, None
    goal = goal.lower()
    best, best_score = None, 0
    for name, p in pool.items():
        score = 0
        if name in goal:
            score += 3
        # 描述关键词命中（分词后）
        for kw in re.split(r"[\s,，、/]+", p["desc"]):
            if len(kw) >= 2 and kw in goal:
                score += 1
        # 描述整体包含任务关键词（宽松匹配）
        desc = p["desc"].lower()
        for gkw in re.split(r"[\s,，、/]+", goal):
            if len(gkw) >= 2 and gkw in desc:
                score += 1
        if score > best_score:
            best, best_score = name, score
    if best and best_score >= 2:
        p = pool[best]
        return best, p["prompt"] + "\n\n任务目标：" + goal
    return None, None