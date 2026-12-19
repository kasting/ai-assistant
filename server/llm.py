# -*- coding: utf-8 -*-
"""模型客户端：strata，OpenAI 兼容 /chat/completions，纯标准库 urllib。"""
import json
import urllib.request

from config import load_config


def _post(messages, model=None, tools=None):
    """调 strata，返回完整 choice message。"""
    cfg = load_config()
    base = cfg["open_ai_api_base"].rstrip("/")
    model = model or cfg["model"]
    payload = {"model": model, "messages": messages, "temperature": 0.6,
               "max_tokens": 2048}
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": cfg.get("open_ai_api_key", ""),
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]


def chat(messages, model=None):
    """普通对话，返回回复文本。"""
    msg = _post(messages, model)
    return msg.get("content") or ""


# ---- 分身工具：读文件能力 ----
TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "list_dir",
        "description": "列出目录下的文件和子目录",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "目录路径"}},
            "required": ["path"]},
    }},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "读取一个文本文件的内容",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "文件路径"}},
            "required": ["path"]},
    }},
]


def run_with_tools(messages, max_steps=8, on_step=None):
    """带工具循环：模型可请求 list_dir/read_file，执行后回喂，直到给出结论。
    on_step(text)：每步动作实时回调，供步骤流推送。"""
    import os
    msgs = list(messages)
    for step in range(1, max_steps + 1):
        msg = _post(msgs, tools=TOOL_SPECS)
        calls = msg.get("tool_calls")
        if not calls:
            if on_step:
                on_step("思考完成，准备结论")
            return msg.get("content") or ""
        msgs.append(msg)
        for c in calls:
            fn = c["function"]["name"]
            args = json.loads(c["function"].get("arguments") or "{}")
            if on_step:
                on_step("第%d步：调用 %s %s" % (step, fn, args.get("path", "")))
            try:
                if fn == "list_dir":
                    out = "\n".join(os.listdir(args["path"]))
                elif fn == "read_file":
                    with open(args["path"], encoding="utf-8", errors="replace") as f:
                        out = f.read(20000)
                else:
                    out = "unknown tool"
            except Exception as e:
                out = "error: %s" % e
            if on_step:
                on_step("第%d步：%s 返回 %d 字符" % (step, fn, len(out)))
            msgs.append({"role": "tool", "tool_call_id": c["id"],
                         "content": out})
    if on_step:
        on_step("达到 %d 步上限，未得出结论" % max_steps)
    return "(达到步数上限，未得出结论)"