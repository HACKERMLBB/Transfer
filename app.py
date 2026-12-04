import os
import re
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

STATUS = {"running": False, "found": 0, "done": 0, "failed": 0, "current": "", "logs": []}

def log(msg):
    print(msg, flush=True)
    STATUS["logs"].append(msg)
    STATUS["logs"] = STATUS["logs"][-100:]

# ඔක්කොම Video Host ටික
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
    STATUS["running"] = True
    STATUS["done"] = 0
    STATUS["failed"] = 0
    STATUS["logs"] = []
    try:
        log(f"🔍 Site Scan: {site_url}")
        links = find_all_videos(site_url)
        STATUS["found"] = len(links)
        log(f"✅ Total Video: {len(links)}")

        for i, video_url in enumerate(links, 1):
            STATUS["current"] = video_url
            try:
                log(f"[{i}/{len(links)}] {video_url}")
                # yt-dlp වලින් Direct Link + Title ගන්නවා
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

@app.route('/')
def home():
    return f"""
    <h1>🎬 MLBB Transfer to Mixdrop</h1>
    <p>Site: {WEBSITE_URL}</p>
    <p>Found: {STATUS['found']} | Done: {STATUS['done']} | Failed: {STATUS['failed']}</p>
    <p>Running: {STATUS['running']}</p>
    <p>Current: {STATUS['current']}</p>
    <a href="/transfer?site={WEBSITE_URL}"><button style="padding:15px;font-size:18px;">▶ Transfer Start කරන්න</button></a>
    <br><br><a href="/status">Status</a>
    <hr><pre>{'<br>'.join(STATUS['logs'][-30:])}</pre>
    """

@app.route('/transfer')
def transfer():
    site = request.args.get('site') or WEBSITE_URL
    if not site:
        return "❌ WEBSITE_URL Env එකේ දාන්න"
    if STATUS["running"]:
        return "⚠️ දැනටමත් Transfer එකක් යනවා"
    t = threading.Thread(target=transfer_job, args=(site,))
    t.start()
    return "✅ Transfer පටන් ගත්තා! /status බලන්න"

@app.route('/status')
def status():
    return jsonify(STATUS)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
