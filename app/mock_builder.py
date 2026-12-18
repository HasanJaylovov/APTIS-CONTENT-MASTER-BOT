import html
import json
from typing import Any

def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

def build_mock_html(kind: str, payload: dict) -> str:
    titles = {
        "reading": "APTIS-STYLE READING MOCK",
        "listening": "APTIS-STYLE LISTENING MOCK",
        "writing": "APTIS-STYLE WRITING MOCK",
        "speaking": "APTIS-STYLE SPEAKING MOCK",
        "grammar": "APTIS-STYLE GRAMMAR MOCK",
        "vocabulary": "APTIS-STYLE VOCABULARY MOCK",
    }
    if kind not in titles:
        raise ValueError(f"Unsupported mock type: {kind}")
    title = titles[kind]
    data = _safe_json(payload)
    common = """
:root{color-scheme:light;--ink:#172033;--muted:#64748b;--line:#dbe3ee;--accent:#2855d9;--bg:#f4f7fb}
*{box-sizing:border-box}body{margin:0;background:var(--bg);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink)}
header{background:#101d39;color:#fff;padding:26px max(20px,calc((100% - 920px)/2))}
main{max-width:920px;margin:24px auto;padding:0 16px}.card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:22px;margin:16px 0;box-shadow:0 4px 16px #16264a0b}
h1{font-size:24px;margin:0 0 6px}h2{font-size:20px;margin:0 0 12px}.muted{color:var(--muted)}button{border:0;border-radius:10px;background:var(--accent);color:#fff;padding:11px 16px;font-weight:650;cursor:pointer;margin:5px 5px 5px 0}
button.secondary{background:#e8eefb;color:#203a78}input,textarea{font:inherit;width:100%;border:1px solid var(--line);border-radius:9px;padding:10px;margin:6px 0 12px}
textarea{min-height:150px}label{display:block;margin:8px 0}.timer{font-size:22px;font-weight:750;font-variant-numeric:tabular-nums}
.question{padding:14px 0;border-top:1px solid var(--line)}.option{display:block;padding:6px 0}.pill{display:inline-block;background:#e8eefb;padding:4px 10px;border-radius:99px;font-size:13px}
footer{max-width:920px;margin:30px auto;padding:0 16px 30px;color:var(--muted);font-size:13px}
@media(max-width:600px){header{padding:20px}h1{font-size:20px}.card{padding:16px}}
"""
    if kind in {"reading", "listening", "grammar", "vocabulary"}:
        script = """
const data=MOCK_DATA;let seconds=Number(data.time_minutes||25)*60,remaining=seconds,interval=null;
const timer=document.getElementById('timer');function showTime(){timer.textContent=String(Math.floor(remaining/60)).padStart(2,'0')+':'+String(remaining%60).padStart(2,'0')}
document.getElementById('start').onclick=()=>{if(interval)return;interval=setInterval(()=>{remaining=Math.max(0,remaining-1);showTime();if(!remaining){clearInterval(interval);interval=null}},1000)};
document.getElementById('pause').onclick=()=>{clearInterval(interval);interval=null};document.getElementById('reset').onclick=()=>{clearInterval(interval);interval=null;remaining=seconds;showTime()};
if(data.passage){const p=document.getElementById('passage');if(p)p.textContent=data.passage}if(data.transcript){const t=document.getElementById('transcript');if(t)t.textContent=data.transcript}
const root=document.getElementById('questions');data.questions.forEach((q,i)=>{const box=document.createElement('div');box.className='question';const p=document.createElement('p');p.textContent=(i+1)+'. '+q.question;box.append(p);q.options.forEach((o,j)=>{const lab=document.createElement('label');lab.className='option';const radio=document.createElement('input');radio.type='radio';radio.name='q'+i;radio.value=String(j);radio.style.width='auto';lab.append(radio,document.createTextNode(' '+o));box.append(lab)});root.append(box)});
document.getElementById('check').onclick=()=>{let score=0;const review=document.getElementById('review');review.replaceChildren();data.questions.forEach((q,i)=>{const chosen=document.querySelector('input[name=q'+i+']:checked');const ok=chosen&&Number(chosen.value)===Number(q.answer);if(ok)score++;const p=document.createElement('p');p.textContent=(i+1)+'. '+(ok?'Correct':'Incorrect')+' — Answer: '+q.options[q.answer]+(q.explanation?' | '+q.explanation:'');review.append(p)});const total=document.createElement('h3');total.textContent='Your score: '+score+'/'+data.questions.length;review.prepend(total)};
showTime();
"""
        body = """
<section class="card"><span class="pill">Timed practice</span><p class="timer" id="timer">25:00</p><button id="start">Start</button><button class="secondary" id="pause">Pause</button><button class="secondary" id="reset">Reset</button></section>
<section class="card" id="passage-card"><h2>Reading text</h2><div id="passage"></div></section><section class="card"><h2>Questions</h2><div id="questions"></div><button id="check">Check answers</button><div id="review"></div></section>
"""
        if kind != "reading":
            body = body.replace('<section class="card" id="passage-card"><h2>Reading text</h2><div id="passage"></div></section>', "")
        if kind == "listening":
            body = body.replace('<section class="card"><h2>Questions</h2>', '<section class="card"><h2>Listening audio</h2><p class="muted">Listen to the complete recording before answering. You can replay it as needed.</p><audio id="listening-audio" controls preload="metadata"></audio></section><section class="card"><h2>Questions</h2>')
            body += '<section class="card"><h2>Audio transcript</h2><details><summary>Reveal transcript after completing the task</summary><p id="transcript"></p></details></section>'
        init = ""
    elif kind == "writing":
        script = """
const data=MOCK_DATA;const area=document.getElementById('response'),count=document.getElementById('count');area.addEventListener('input',()=>{const n=area.value.trim()?area.value.trim().split(/\\s+/).length:0;count.textContent=n+' words'});
let left=Number(data.time_minutes||50)*60,timer=null;const display=document.getElementById('timer');function paint(){display.textContent=String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0')}
document.getElementById('start').onclick=()=>{if(timer)return;timer=setInterval(()=>{left=Math.max(0,left-1);paint();if(!left){clearInterval(timer);timer=null}},1000)};document.getElementById('pause').onclick=()=>{clearInterval(timer);timer=null};document.getElementById('reset').onclick=()=>{clearInterval(timer);timer=null;left=Number(data.time_minutes||50)*60;paint()};
document.getElementById('task').textContent=data.task;document.getElementById('criteria').textContent=(data.criteria||[]).join(' • ');document.getElementById('model').textContent=data.model_answer||'No model answer provided.';
paint();
"""
        body = """
<section class="card"><span class="pill">Writing practice</span><p class="timer" id="timer"></p><button id="start">Start</button><button class="secondary" id="pause">Pause</button><button class="secondary" id="reset">Reset</button></section>
<section class="card"><h2>Your task</h2><p id="task"></p><p class="muted">Assessment focus: <span id="criteria"></span></p><label for="response">Your response</label><textarea id="response" placeholder="Write your answer here..."></textarea><p class="muted">Word count: <strong id="count">0 words</strong></p></section>
<section class="card"><h2>Sample C1 response</h2><details><summary>Reveal sample answer</summary><p id="model"></p></details></section>
"""
        init = ""
    else:
        script = """
const data=MOCK_DATA;document.getElementById('prompt').textContent=data.prompt;document.getElementById('sample').textContent=data.sample_answer||'Sample response is not available.';
let prep=Number(data.preparation_seconds||60),speak=Number(data.response_seconds||90),left=prep,timer=null,mode='Preparation';const display=document.getElementById('timer'),modeEl=document.getElementById('mode');
function paint(){display.textContent=String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0');modeEl.textContent=mode}
document.getElementById('start').onclick=()=>{if(timer)return;timer=setInterval(()=>{left=Math.max(0,left-1);paint();if(!left){clearInterval(timer);timer=null}},1000)};document.getElementById('next').onclick=()=>{clearInterval(timer);timer=null;mode='Response';left=speak;paint()};document.getElementById('reset').onclick=()=>{clearInterval(timer);timer=null;mode='Preparation';left=prep;paint()};
let recorder,parts=[];const record=document.getElementById('record'),stop=document.getElementById('stop'),audio=document.getElementById('audio');
record.onclick=async()=>{try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});recorder=new MediaRecorder(stream);parts=[];recorder.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};recorder.onstop=()=>{audio.src=URL.createObjectURL(new Blob(parts,{type:recorder.mimeType}));stream.getTracks().forEach(t=>t.stop())};recorder.start();record.disabled=true;stop.disabled=false}catch(e){alert('Microphone unavailable or permission denied.')}};
stop.onclick=()=>{if(recorder&&recorder.state!=='inactive'){recorder.stop();record.disabled=false;stop.disabled=true}};stop.disabled=true;paint();
"""
        body = """
<section class="card"><span class="pill">Speaking practice</span><h2 id="mode">Preparation</h2><p class="timer" id="timer"></p><button id="start">Start timer</button><button class="secondary" id="next">Start response time</button><button class="secondary" id="reset">Reset</button></section>
<section class="card"><h2>Speaking prompt</h2><p id="prompt"></p><button id="record">Start audio recording</button><button class="secondary" id="stop">Stop recording</button><audio id="audio" controls></audio><p class="muted">Recording stays in this browser tab. Download it from the audio player if needed.</p></section>
<section class="card"><h2>Sample C1 response</h2><details><summary>Reveal sample answer</summary><p id="sample"></p></details></section>
"""
        init = ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Original Aptis-style English practice mock"><title>{html.escape(title)}</title><style>{common}</style></head><body><header><h1>{html.escape(title)}</h1><p>Original practice material • Aptis Master × APTIS_FOR_TEACHERSS</p><small>Not an official Aptis examination paper.</small></header><main>{body}<section class="card"><h2>Study note</h2><p class="muted">This is original educational practice material. It is not an official or guaranteed exam paper.</p></section></main><footer>Prepared for learning and self-assessment.</footer><script>const MOCK_DATA={data};{init}{script}</script></body></html>"""


def attach_listening_audio(html_content: str, audio_bytes: bytes, mime_type: str = "audio/mpeg") -> str:
    """Embed an administrator-supplied MP3 in a self-contained Listening HTML file."""
    import base64

    if mime_type != "audio/mpeg":
        raise ValueError("Listening audio must be an MP3 file (audio/mpeg).")
    if not audio_bytes:
        raise ValueError("The uploaded MP3 file is empty.")
    marker = '<audio id="listening-audio" controls preload="metadata"></audio>'
    if marker not in html_content:
        raise ValueError("This HTML document is not a Listening mock.")
    encoded = base64.b64encode(audio_bytes).decode("ascii")
    replacement = (
        '<audio id="listening-audio" controls preload="metadata" '
        f'src="data:audio/mpeg;base64,{encoded}"></audio>'
    )
    return html_content.replace(marker, replacement, 1)
