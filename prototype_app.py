from __future__ import annotations

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


BASE = Path(__file__).resolve().parent
KB_PATH = BASE / "prototype_knowledge_base_reviewed.jsonl"
ROWS = [json.loads(line) for line in KB_PATH.read_text(encoding="utf-8").splitlines()]
ROWS = [row for row in ROWS if row["quality"]["approved_for_prototype"]]

KNOWN_TERMS = sorted(
    {
        keyword
        for row in ROWS
        for keyword in row["labels"].get("keywords", [])
        if keyword
    },
    key=len,
    reverse=True,
)


def tokens(text: str) -> set[str]:
    text = text.lower()
    result = set(re.findall(r"[a-z0-9]+", text))
    result.update(term for term in KNOWN_TERMS if term.lower() in text)
    chinese = re.sub(r"[^\u4e00-\u9fff]", "", text)
    result.update(chinese[i : i + 2] for i in range(max(0, len(chinese) - 1)))
    return result


def retrieve(query: str, mode: str, top_k: int = 4) -> list[dict]:
    q = tokens(query)
    preferred = {
        "title": {"商品展示", "询盘回复"},
        "service": {"物流说明", "售后处理", "询盘回复"},
    }.get(mode, set())
    scored = []
    for row in ROWS:
        label = row["labels"]
        doc = tokens(row["retrieval_text"])
        overlap = len(q & doc)
        score = overlap / max(1, len(q))
        if label["scene"] in preferred:
            score += 0.12
        if row["labels"].get("usage_mode", "").startswith("规则"):
            score -= 0.05
        if overlap:
            scored.append((score, overlap, row))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [row for _, _, row in scored[:top_k]]


def title_generation(query: str, hits: list[dict]) -> dict:
    raw = re.sub(r"[，,。；;：:、/\\]+", " ", query).strip()
    product_terms = [
        term for term in ["蓝牙耳机", "耳机", "防晒衣", "阳伞", "手链", "榨汁杯", "手机壳", "服装", "设备"]
        if term in raw
    ]
    product = product_terms[-1] if product_terms else (raw.split()[0] if raw.split() else "跨境电商商品")
    attrs = []
    for term in ["轻薄", "便携", "防晒", "透气", "无线", "蓝牙", "降噪", "时尚", "多功能", "户外", "运动"]:
        if term in raw and term not in attrs:
            attrs.append(term)
    if not attrs:
        attrs = ["实用", "优选"]
    suggestion = "".join(attrs[:3]) + product
    if len(suggestion) < 12:
        suggestion += " 适合日常使用"
    suggestion = suggestion[:30]
    return {
        "mode": "本地规则+RAG原型模式",
        "result": suggestion,
        "feedback": [
            "保留一个明确的产品词，避免同一标题重复堆砌产品名称。",
            "优先保留与商品实际属性相关的词语。",
            "正式版本可进一步接入大模型，让模型根据学习者水平解释修改理由。",
        ],
        "hits": hits,
    }


def service_generation(query: str, hits: list[dict]) -> dict:
    if any(term in query for term in ["没收到", "没到", "延迟", "物流", "包裹"]):
        response = "非常抱歉给您带来不便。我们会尽快为您核实物流信息，请您耐心等待，我们会继续跟进包裹状态。"
        feedback = ["先表达歉意", "再说明核查动作", "最后提供后续处理承诺"]
    elif any(term in query for term in ["退款", "退货", "破损", "换货"]):
        response = "非常抱歉给您带来不便。请您提供订单和商品情况，我们核实后会尽快为您处理退货退款或换货事宜。"
        feedback = ["使用‘为您处理’体现客服服务语体", "补充核实所需信息", "避免直接承诺未经确认的结果"]
    else:
        response = "您好，感谢您的咨询。我们会先核实相关订单和商品信息，再尽快为您提供处理方案。"
        feedback = ["称呼和语气较为礼貌", "信息不足时先确认情况", "避免编造订单、物流或平台规则"]
    return {"mode": "本地模板+RAG原型模式", "result": response, "feedback": feedback, "hits": hits}


def card(row: dict) -> str:
    source = row["source"]
    labels = row["labels"]
    excerpt = row["text"].replace("\n", " ")[:260]
    return (
        '<div class="evidence">'
        f'<div class="evidence-title">{source["source_id"]} · {labels["scene"]} · {source["source_file"]}</div>'
        f'<div class="evidence-tags">关键词：{"、".join(labels.get("keywords", [])[:6])}</div>'
        f'<div class="evidence-text">{excerpt}</div>'
        "</div>"
    )


HTML = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>跨境中文教学AI原型</title>
<style>
  :root{--ink:#18212f;--muted:#6b7280;--line:#dbe3ec;--blue:#2463eb;--soft:#f4f7fb;--green:#0f766e}
  *{box-sizing:border-box}body{margin:0;background:#f7f9fc;color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
  .wrap{max-width:1100px;margin:0 auto;padding:38px 22px 70px}.hero{display:flex;justify-content:space-between;gap:24px;align-items:flex-end;margin-bottom:24px}.eyebrow{color:var(--blue);font-weight:700;letter-spacing:.08em;font-size:13px}.hero h1{font-size:32px;margin:8px 0 8px}.hero p{color:var(--muted);margin:0;line-height:1.7}.badge{background:#e8f1ff;color:#1d4ed8;border-radius:999px;padding:9px 13px;font-size:13px;white-space:nowrap}
  .panel{background:white;border:1px solid var(--line);border-radius:18px;box-shadow:0 8px 28px rgba(25,45,80,.06);padding:22px;margin-bottom:18px}.tabs{display:flex;gap:8px;margin-bottom:16px}.tab{border:1px solid var(--line);background:white;border-radius:10px;padding:10px 15px;cursor:pointer;color:#435066}.tab.active{background:var(--blue);border-color:var(--blue);color:white}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.field label{display:block;font-size:14px;font-weight:700;margin-bottom:8px}.field textarea{width:100%;min-height:118px;resize:vertical;border:1px solid var(--line);border-radius:12px;padding:13px;font:inherit;line-height:1.6}.actions{display:flex;align-items:center;gap:10px;margin-top:14px}.primary{border:0;border-radius:10px;background:var(--blue);color:white;font-weight:700;padding:11px 17px;cursor:pointer}.example{border:1px solid var(--line);border-radius:10px;background:white;padding:10px 12px;cursor:pointer;color:#435066}.hint{font-size:13px;color:var(--muted)}
  .result{min-height:190px;background:var(--soft);border-radius:14px;padding:17px}.result h3{font-size:17px;margin:0 0 12px}.answer{font-size:20px;line-height:1.7;background:white;border-left:4px solid var(--green);padding:13px 15px;border-radius:10px;margin-bottom:13px}.feedback{margin:0;padding-left:20px;line-height:1.8;color:#344054}.evidence-title{font-weight:700;font-size:14px}.evidence-tags{font-size:12px;color:var(--blue);margin:6px 0}.evidence-text{color:#4b5563;line-height:1.65;font-size:13px}.evidence{background:#fff;border:1px solid var(--line);border-radius:11px;padding:12px;margin-top:10px}.footer{color:var(--muted);font-size:12px;line-height:1.7;margin-top:16px}@media(max-width:780px){.grid{grid-template-columns:1fr}.hero{display:block}.badge{display:inline-block;margin-top:16px}}
</style>
</head>
<body><main class="wrap">
  <section class="hero"><div><div class="eyebrow">CROSS-BORDER CHINESE · RAG MVP</div><h1>跨境中文教学 AI 原型</h1><p>用跨境电商语料支持商品标题优化与物流/售后客服回复训练。</p></div><div class="badge">本地知识库 · 73条片段</div></section>
  <section class="panel"><div class="tabs"><button class="tab active" data-mode="title">商品标题优化</button><button class="tab" data-mode="service">物流 / 售后回复</button></div>
    <div class="grid"><div class="field"><label id="inputLabel">输入商品信息</label><textarea id="query">蓝牙耳机，轻巧，降噪，适合运动</textarea><div class="actions"><button class="primary" id="run">检索并生成</button><button class="example" id="fill">换一个示例</button></div><p class="hint">系统会先召回相关语料，再生成原型结果。</p></div>
    <div class="result" id="result"><h3>等待输入</h3><p class="hint">点击“检索并生成”查看结果。</p></div></div>
  </section>
  <section class="panel"><h2 style="font-size:20px;margin:0 0 6px">检索依据</h2><p class="hint" style="margin-top:0">这里展示RAG检索到的语料片段，便于教师检查生成结果是否有依据。</p><div id="evidence"><p class="hint">生成后显示相关语料。</p></div></section>
  <p class="footer">当前为课程作业原型：生成部分采用本地规则/模板回退，检索部分使用JSONL知识库。后续可将generation函数替换为大语言模型API，并保留检索依据和教学反馈模块。</p>
</main>
<script>
let mode='title';
const examples={title:'夏季女士防晒衣，轻薄透气，适合户外运动',service:'客户说包裹一直没有收到，我应该怎么回复？'};
document.querySelectorAll('.tab').forEach(btn=>btn.addEventListener('click',()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));btn.classList.add('active');mode=btn.dataset.mode;document.getElementById('inputLabel').textContent=mode==='title'?'输入商品信息':'输入客户问题或学习者回复';document.getElementById('query').value=examples[mode];}));
document.getElementById('fill').addEventListener('click',()=>document.getElementById('query').value=examples[mode]);
document.getElementById('run').addEventListener('click',async()=>{const q=document.getElementById('query').value.trim();if(!q)return;document.getElementById('result').innerHTML='<h3>正在检索…</h3><p class="hint">正在召回相关语料。</p>';const res=await fetch('/api?mode='+mode+'&query='+encodeURIComponent(q));const data=await res.json();document.getElementById('result').innerHTML='<h3>'+data.mode+'</h3><div class="answer">'+data.result+'</div><ul class="feedback">'+data.feedback.map(x=>'<li>'+x+'</li>').join('')+'</ul>';document.getElementById('evidence').innerHTML=data.hits.length?data.hits.map(x=>x.card).join(''):'<p class="hint">没有召回到足够相关的语料。</p>';});
</script></body></html>'''


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api":
            params = parse_qs(parsed.query)
            query = params.get("query", [""])[0]
            mode = params.get("mode", ["title"])[0]
            hits = retrieve(query, mode)
            result = title_generation(query, hits) if mode == "title" else service_generation(query, hits)
            result["hits"] = [{"id": h["id"], "card": card(h)} for h in result["hits"]]
            payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        payload = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args) -> None:
        return


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Prototype running on port {port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
