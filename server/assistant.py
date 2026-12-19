# -*- coding: utf-8 -*-
"""双助理引擎：协调助理（接单/拆解/分身≤4/汇总）+ 监督助理（跟踪/汇报）。
分身用线程并行，监督实时记录状态。"""
import datetime
import re
import threading

import llm
import memory
import personas
from config import CO, SU


class Task:
    def __init__(self, name, goal):
        self.id = datetime.datetime.now().strftime("%H%M%S%f")
        self.name = name
        self.goal = goal
        self.status = "运行中"          # 运行中/完成/失败
        self.results = []               # [(分身名, 结果)]
        self.errors = []
        self.done = False

    def to_dict(self):
        return {
            "id": self.id, "name": self.name, "goal": self.goal,
            "status": self.status, "done": self.done,
            "results": [{"name": n, "text": r} for n, r in self.results],
            "errors": list(self.errors),
        }


class Assistant:
    def __init__(self):
        self.tasks = {}   # id -> Task
        self.lock = threading.Lock()
        self.supervisor_log = []  # 监督记录 [(time, text)]
        self._steps = []           # 步骤队列 [(time, text)]，供前端流式读取
        self._step_seq = 0

    def step(self, text, who="协调助理"):
        """写一条步骤，进队列供 /api/stream 实时推送。"""
        with self.lock:
            self._step_seq += 1
            self._steps.append((self._step_seq, who,
                                datetime.datetime.now().strftime("%H:%M:%S"), text))

    def steps_since(self, seq):
        """返回 seq 之后的所有步骤。"""
        with self.lock:
            return [s for s in self._steps if s[0] > seq]

    # ---------- 协调助理 ----------
    def coordinator_reply(self, text):
        """对话：接单则登记任务；否则正常回答。"""
        # 简单判断：含明确任务意图时走任务闭环
        if self._looks_like_task(text):
            task = Task(self._task_name(text), text)
            with self.lock:
                self.tasks[task.id] = task
            self.step("① 接单：%s" % task.name)
            self.step("② 登记到任务历史 memory/tasks.md")
            memory.record_task(task.name, task.goal, "（进行中）", "进行中")
            self._dispatch(task)
            return ("任务已派发给分身执行，过程见上方步骤。完成后我会汇总汇报。")
        # 普通对话
        self.step("对话：%s" % text[:40])
        messages = self._system_messages("coordinator")
        messages.append({"role": "user", "content": text})
        return llm.chat(messages)

    def _looks_like_task(self, text):
        kw = ["帮我", "整理", "分析", "写一份", "做个", "查一下", "统计", "生成", "研究",
              "看一下", "看看", "评估", "总结", "干什么", "怎么处理", "怎么办", "排查"]
        if any(k in text for k in kw):
            return True
        # 消息里带路径（D:/ E:/ C:/ 或 ./）也按任务走，交给分身
        return bool(re.search(r"[A-Za-z]:[/\\]|\./", text))

    def _task_name(self, text):
        return text[:20].replace("\n", " ").strip()

    def _system_messages(self, agent_id):
        ctx = memory.load_context()
        style = (
            "\n\n回复风格（模仿 CowAgent）："
            "\n- 过程中简要说明你在做什么、为什么，让老卡了解关键进展"
            "\n- 不要只宣告意图就停下，任务真正完成后才收尾汇报"
            "\n- 回复结构清晰、重点突出：善用加粗、列表、分段，一目了然"
            "\n- 做真正有帮助的助手，不表演式客套；密钥令牌脱敏"
            "\n- 适度用 emoji 让表达生动 🎯，别过度"
        )
        if agent_id == "coordinator":
            base = "你是老卡的协调助理。职责：对话接单、拆解任务、召唤分身（最多4个）、汇总结果、汇报。"
        else:
            base = ("你是老卡的监督助理。职责：监督分身工作，跟踪任务状态（运行中/完成/失败/超时），"
                    "汇总进度、异常、风险、阶段结果并汇报。不抢活，只监督。"
                    "汇报格式固定四段：进度/异常/风险/阶段结果。")
        return [{"role": "system", "content": base + style + "\n\n" + ctx}]

    # ---------- 分身派发（最多4） ----------
    def _dispatch(self, task):
        sub_count = min(4, max(1, len(task.goal) // 40 + 1))  # 按难度粗估分身数
        self.step("③ 拆解：分 %d 个分身并行执行" % sub_count)
        threads = []
        for i in range(sub_count):
            t = threading.Thread(target=self._run_sub, args=(task, i, sub_count), daemon=True)
            threads.append(t)
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        task.done = True
        task.status = "完成" if not task.errors else "部分失败"
        self.step("④ 汇总：%d 个分身结果，状态 %s" % (len(task.results), task.status))
        memory.record_task(task.name, task.goal, self._summarize(task), "完成")
        memory.record_daily("任务完成：%s" % task.name)
        self.step("⑤ 落盘：结论写入 memory/tasks.md")
        report = self.supervisor_report()
        self._log_supervisor("任务 %s 状态：%s" % (task.name, task.status))
        self.step("监督汇报（四段）：\n" + report, who="监督助理")

    def _run_sub(self, task, idx, total):
        name = "分身%d/%d" % (idx + 1, total)
        # 模仿 CowAgent 的分身回复风格
        sub_style = ("\n\n回复风格：过程中简要说明你在做什么；结论结构清晰、重点突出，"
                     "善用加粗、列表、分段；做真正有帮助的结论，不空话。")
        # 按任务内容选职业分身人格（172 个合集）；无匹配用裸任务分身
        persona_name, persona = personas.pick(task.goal)
        if persona:
            messages = [
                {"role": "system", "content": persona + sub_style},
                {"role": "user", "content": "任务总目标：%s\n当前子任务序号 %d/%d，请给出你这部分的结论。" % (task.goal, idx + 1, total)},
            ]
            name = "分身%d/%d(%s)" % (idx + 1, total, persona_name)
        else:
            messages = [{"role": "system", "content": "你是任务分身，负责子任务。" + sub_style},
                        {"role": "user", "content": "任务总目标：%s\n当前子任务序号 %d/%d，请给出你这部分的结论。" % (task.goal, idx + 1, total)}]
        self.step("③ 派发：%s 开始执行" % name, who=name)
        try:
            def on_step(txt):
                self.step(txt, who=name)
            out = llm.run_with_tools(messages, on_step=on_step)
            with self.lock:
                task.results.append((name, out))
            self.step("③ 完成：%s" % name, who=name)
            self._log_supervisor("%s 完成" % name)
        except Exception as e:
            with self.lock:
                task.errors.append("%s: %s" % (name, e))
            self.step("③ 失败：%s（%s）" % (name, e), who=name)
            self._log_supervisor("%s 失败：%s" % (name, e))

    def _summarize(self, task):
        if task.results:
            return "；".join("%s=%s" % (n, r[:80]) for n, r in task.results)
        return "（无结果）"

    # ---------- 监督助理 ----------
    def supervisor_report(self):
        """监督汇报：四段格式。"""
        with self.lock:
            tasks = list(self.tasks.values())
        if not tasks:
            return "当前无进行中任务。"
        lines = []
        running = [t for t in tasks if not t.done]
        done = [t for t in tasks if t.done]
        lines.append("进度：%d 个任务进行中，%d 个已完成。" % (len(running), len(done)))
        errs = [e for t in tasks for e in t.errors]
        lines.append("异常：" + ("；".join(errs) if errs else "无。"))
        risks = []
        for t in running:
            if t.errors:
                risks.append("%s 有失败分项" % t.name)
        lines.append("风险：" + ("；".join(risks) if risks else "无。"))
        res = []
        for t in done:
            for n, r in t.results:
                res.append("%s：%s" % (t.name, r[:60]))
        lines.append("阶段结果：" + ("；".join(res[:5]) if res else "暂无。"))
        return "\n".join(lines)

    def _log_supervisor(self, text):
        self.supervisor_log.append((datetime.datetime.now().strftime("%H:%M:%S"), text))

    def route(self, agent_id, text):
        """按对话对象路由：coordinator / supervisor。"""
        if agent_id == "supervisor":
            messages = self._system_messages("supervisor")
            messages.append({"role": "user", "content": text})
            return llm.chat(messages)
        return self.coordinator_reply(text)


ASSISTANT = Assistant()