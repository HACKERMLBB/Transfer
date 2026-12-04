import os
import re
import time
import threading
import requests
import yt_dlp
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from flask import Flask, request, jsonify

app = Flask(__name__)

MIXDROP_EMAIL = os.environ.get("MIXDROP_EMAIL")
MIXDROP_KEY = os.environ.get("MIXDROP_KEY")
WEBSITE_URL = os.environ.get("WEBSITE_URL", "")
AUTO_START = os.environ.get("AUTO_START", "true") == "true"

STATUS = {"running": False, "found": 0, "done": 0, "failed": 0, "current": "", "logs": []}

def log(msg):
    print(msg, flush=True)
    STATUS["logs"].append(msg)
    STATUS["logs"] = STATUS["logs"][-100:]

VIDEO_HOSTS = [
    'dood', 'doodstream', 'dood.watch',
    'streamtape', 'strtape',
    'filemoon', 'filemoon.sx',
    'vidhide', 'vidhidepro',
    'voe', 'voe.sx',
    'upstream', 'streamhide',
    'mp4upload', 'uqload',
    '/d/', '/e/', '/v/', 'embed', 'player'
]

def is_video_link(url):
    url_low = url.lower()
    if any(h in url_low for h in VIDEO_HOSTS):
        return True
    if any(url_low.split('?')[0].endswith(ext) for ext in ['.mp4', '.m3u8', '.webm', '.mkv', '.mov']):
        return True
    return False

def find_all_videos(start_url):
    base = f"{urlparse(start_url).scheme}://{urlparse(start_url).netloc}"
    to_visit = [start_url]
    visited = set()
    all_links = set()
    while to_visit:
        url = to_visit.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            html = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=15).text
            soup = BeautifulSoup(html, 'html.parser')
            for a in soup.find_all('a', href=True):
                full = urljoin(url, a['href'])
                if is_video_link(full):
                    all_links.add(full)
                elif full.startswith(base) and full not in visited and len(to_visit) < 500:
                    to_visit.append(full)
            for iframe in soup.find_all('iframe', src=True):
                src = urljoin(url, iframe['src'])
                if is_video_link(src):
                    all_links.add(src)
            for v in soup.find_all('video'):
                if v.get('src'):
                    all_links.add(urljoin(url, v['src']))
                for s in v.find_all('source', src=True):
                    all_links.add(urljoin(url, s['src']))
            for m in re.findall(r'https?://[^\s"\'<>]+', html):
                if is_video_link(m):
                    all_links.add(m)
            log(f"Scan: {url} | Found: {len(all_links)}")
        except Exception as e:
            log(f"Skip {url}: {e}")
    return list(all_links)

def transfer_job(site_url):
    if STATUS["running"]:
        return
    STATUS["running"] = True
    STATUS["done"] = 0
    STATUS["failed"] = 0
    try:
        log(f"🔍 Site Scan: {site_url}")
        links = find_all_videos(site_url)
        STATUS["found"] = len(links)
        log(f"✅ Total Video: {len(links)}")
        for i, video_url in enumerate(links, 1):
            STATUS["current"] = video_url
            try:
                log(f"[{i}/{len(links)}] {video_url}")
                ydl_opts = {'quiet': True, 'no_warnings': True, 'format': 'best'}
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(video_url, download=False)
                    direct_url = info.get('url')
                    title = info.get('title', f'MLBB Video {i}')
                if not direct_url:
                    direct_url = video_url
                    title = f'MLBB Video {i}'
                log(f"🎬 {title} -> Mixdrop...")
                mix_url = f"https://api.mixdrop.ag/remoteupload?email={MIXDROP_EMAIL}&key={MIXDROP_KEY}&url={direct_url}&title={title}"
                res = requests.get(mix_url, timeout=30).json()
                log(f"✅ Mixdrop: {res}")
                STATUS["done"] += 1
            except Exception as e:
                log(f"❌ Error {video_url}: {e}")
                STATUS["failed"] += 1
        log("🎉 ඔක්කොම ඉවරයි!")
    except Exception as e:
        log(f"❌ Job Error: {e}")
    STATUS["running"] = False

def auto_start():
    time.sleep(5)
    if WEBSITE_URL and AUTO_START:
        log("🚀 Auto Transfer පටන් ගන්නවා...")
        transfer_job(WEBSITE_URL)

if AUTO_START and WEBSITE_URL:
    threading.Thread(target=auto_start, daemon=True).start()

# ---------- BEAUTIFUL MLBB UI ----------
HTML = """
<!DOCTYPE html>
<html lang="si">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MLBB Transfer - Mixdrop</title>
<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#0a0e1a;color:#fff;font-family:'Inter',sans-serif;min-height:100vh;background-image:radial-gradient(circle at 20% 0%, #1e2a5a 0%, transparent 50%),radial-gradient(circle at 90% 20%, #5a1e3a 0%, transparent 45%);padding:16px}
.top{display:flex;justify-content:space-between;align-items:center;max-width:1100px;margin:0 auto 16px}
.logo{font-family:'Orbitron';font-size:26px;font-weight:800;letter-spacing:1px}
.logo span{color:#facc15}
.badge{background:#1e293b;border:1px solid #334155;padding:6px 12px;border-radius:999px;font-size:12px}
.badge.dot::before{content:'● ';color:#22c55e}
.container{max-width:1100px;margin:0 auto}
.hero{background:linear-gradient(135deg,#1e1b4b,#312e81 55%,#0f172a);border:1px solid #3730a3;border-radius:20px;padding:22px;position:relative;overflow:hidden}
.hero h1{font-family:'Orbitron';font-size:32px;line-height:1.1}
.hero h1 em{color:#facc15;font-style:normal}
.hero p{color:#cbd5e1;margin-top:8px;font-size:14px;line-height:1.5}
.hero .site{margin-top:14px;background:rgba(0,0,0,.35);border:1px solid #334155;padding:10px 12px;border-radius:12px;font-size:13px;word-break:break-all}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:14px 0}
@media(max-width:700px){.grid{grid-template-columns:repeat(2,1fr)}.hero h1{font-size:26px}}
.card{background:#111827;border:1px solid #1f2937;border-radius:16px;padding:16px}
.card small{color:#94a3b8;font-size:12px;letter-spacing:.5px}
.card b{font-size:28px;display:block;margin-top:4px}
.card.found b{color:#60a5fa}.card.done b{color:#22c55e}.card.fail b{color:#ef4444}.card.total b{color:#facc15}
.progress{background:#1f2937;height:12px;border-radius:999px;overflow:hidden;margin:6px 0 14px}
.bar{height:100%;background:linear-gradient(90deg,#facc15,#f97316);width:0%;transition:width .5s}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
.btn{border:0;padding:13px 18px;border-radius:12px;font-weight:700;cursor:pointer;font-size:15px}
.btn-main{background:#facc15;color:#111}
.btn-ghost{background:#1f2937;color:#fff;border:1px solid #374151}
.btn:disabled{opacity:.5}
.now{background:#0f172a;border:1px solid #1e293b;border-radius:16px;padding:14px;margin-bottom:14px}
.now small{color:#94a3b8}
.now div{margin-top:6px;font-size:13px;word-break:break-all;color:#e2e8f0}
.logs{background:#020617;border:1px solid #1e293b;border-radius:16px;overflow:hidden}
.logs-head{padding:12px 14px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1e293b}
.logs-head b{font-size:14px}
.logs-head button{background:#1e293b;color:#fff;border:0;padding:7px 10px;border-radius:8px;cursor:pointer}
#logBox{padding:12px 14px;height:280px;overflow:auto;font-family:monospace;font-size:12px;line-height:1.7;color:#cbd5e1}
#logBox div{border-bottom:1px dashed #1e293b;padding:2px 0}
.footer{text-align:center;color:#64748b;font-size:12px;margin:16px 0}
</style>
</head>
<body>
<div class="top">
<div class="logo">MLBB <span>TRANSFER</span></div>
<div class="badge dot" id="statusBadge">LIVE</div>
</div>
<div class="container">
<div class="hero">
<h1>MLBB VIDEOS<br><em>→ MIXDROP</em> AUTO TRANSFER</h1>
<p>ඔයාගේ MLBB Site එකේ තියෙන ඔක්කොම Video ටික Auto Scan කරලා, yt-dlp වලින් Direct Link අරන් Mixdrop එකට යවනවා.</p>
<div class="site">🌐 <span id="siteUrl">__SITE__</span><br>🤖 Auto Start: <b>__AUTO__</b></div>
</div>

<div class="grid">
<div class="card total"><small>TOTAL FOUND</small><b id="cFound">0</b></div>
<div class="card done"><small>✅ DONE</small><b id="cDone">0</b></div>
<div class="card fail"><small>❌ FAILED</small><b id="cFail">0</b></div>
<div class="card found"><small>⚡ RUNNING</small><b id="cRunning">NO</b></div>
</div>

<div class="progress"><div class="bar" id="bar"></div></div>
<div style="display:flex;justify-content:space-between;font-size:12px;color:#94a3b8"><span id="pct">0% Complete</span><span id="remain"></span></div>

<div class="actions">
<button class="btn btn-main" id="startBtn" onclick="startTransfer()">▶ TRANSFER START</button>
<button class="btn btn-ghost" onclick="refresh()">🔄 REFRESH</button>
<a href="/status" target="_blank"><button class="btn btn-ghost">📊 JSON Status</button></a>
</div>

<div class="now"><small>🎬 NOW TRANSFERRING</small><div id="current">කිසිම එකක් යන්නේ නෑ...</div></div>

<div class="logs">
<div class="logs-head"><b>📜 LIVE LOGS</b><button onclick="clearLogs()">Clear</button></div>
<div id="logBox">Loading...</div>
</div>
<div class="footer">MLBB Transfer • Render • Mixdrop Remote Upload • yt-dlp</div>
</div>

<script>
async function refresh(){
  let r = await fetch('/status'); let d = await r.json();
  document.getElementById('cFound').innerText = d.found;
  document.getElementById('cDone').innerText = d.done;
  document.getElementById('cFail').innerText = d.failed;
  document.getElementById('cRunning').innerText = d.running ? 'YES' : 'NO';
  document.getElementById('current').innerText = d.current || 'කිසිම එකක් යන්නේ නෑ...';
  let pct = d.found ? Math.round((d.done+d.failed)/d.found*100) : 0;
  document.getElementById('bar').style.width = pct+'%';
  document.getElementById('pct').innerText = pct+'% Complete';
  document.getElementById('remain').innerText = d.found ? (d.found-d.done-d.failed)+' ඉතිරි' : '';
  document.getElementById('statusBadge').innerText = d.running ? '● TRANSFERRING...' : '● LIVE';
  document.getElementById('startBtn').disabled = d.running;
  document.getElementById('startBtn').innerText = d.running ? '⏳ TRANSFER යනවා...' : '▶ TRANSFER START';
  let box = document.getElementById('logBox');
  box.innerHTML = d.logs.slice(-50).map(x=>'<div>'+x+'</div>').join('') || 'No logs yet...';
  box.scrollTop = box.scrollHeight;
}
async function startTransfer(){
  await fetch('/transfer'); refresh();
}
function clearLogs(){ document.getElementById('logBox').innerHTML=''; }
refresh(); setInterval(refresh, 3000);
</script>
</body>
</html>
"""

@app.route('/')
def home():
    html = HTML.replace("__SITE__", WEBSITE_URL or "Env එකේ WEBSITE_URL දාන්න")
    html = html.replace("__AUTO__", "ON" if AUTO_START else "OFF")
    return html

@app.route('/transfer')
def transfer():
    site = request.args.get('site') or WEBSITE_URL
    if not site:
        return "❌ WEBSITE_URL Env එකේ දාන්න"
    if STATUS["running"]:
        return "⚠️ දැනටමත් Transfer එකක් යනවා"
    t = threading.Thread(target=transfer_job, args=(site,))
    t.start()
    return "✅ Transfer පටන් ගත්තා!"

@app.route('/status')
def status():
    return jsonify(STATUS)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
