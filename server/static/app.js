// 老卡的助理前端：双助理对话 + 实时步骤流
let agent = "coordinator";
const chat = document.getElementById("chat");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const stateEl = document.getElementById("state");

function addMsg(cls, who, text){
  const d = document.createElement("div");
  d.className = "msg " + cls;
  if (who){ const w = document.createElement("span"); w.className="who"; w.textContent=who; d.appendChild(w); }
  d.appendChild(document.createTextNode(text));
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

// 实时步骤流（SSE）：协调/分身/监督每一步写进对话
function connectStream(){
  const es = new EventSource("/api/stream");
  es.onmessage = (ev) => {
    const d = JSON.parse(ev.data);
    addMsg("ai", d.who + " " + d.t, d.msg);
  };
  es.onerror = () => { es.close(); setTimeout(connectStream, 2000); };
}

async function send(){
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  addMsg("user", "", text);
  sendBtn.disabled = true;
  try{
    const r = await fetch("/api/chat", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({agent, text})
    });
    const d = await r.json();
    addMsg("ai", agent === "coordinator" ? "协调助理" : "监督助理", d.reply || "（无回复）");
  }catch(e){
    addMsg("ai", "系统", "请求失败：" + e);
  }finally{
    sendBtn.disabled = false;
    refreshState();
  }
}

async function refreshState(){
  try{
    const r = await fetch("/api/state");
    const d = await r.json();
    const running = d.tasks.filter(t=>!t.done).length;
    stateEl.textContent = `任务：进行中 ${running}，共 ${d.tasks.length}`;
  }catch(e){}
}

sendBtn.onclick = send;
input.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey){ e.preventDefault(); send(); } };
document.querySelectorAll(".tab").forEach(t => t.onclick = () => {
  document.querySelectorAll(".tab").forEach(x=>x.classList.remove("on"));
  t.classList.add("on");
  agent = t.dataset.agent;
});
connectStream();
refreshState();