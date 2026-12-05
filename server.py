from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
import base64
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import sqlite3

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # .env support is provided by python-dotenv (see requirements.txt).
    pass

ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
FIELDS = {f["id"]: f for page in SCHEMA.values() for f in page["fields"]}

DB = os.getenv("SURPRISE_DB", str(ROOT / "surprises.sqlite3"))
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
ENABLE_RESPONSE_TRACKING = os.getenv("ENABLE_RESPONSE_TRACKING", "true").lower() == "true"
ENABLE_RESPONSE_DASHBOARD = os.getenv("ENABLE_RESPONSE_DASHBOARD", "true").lower() == "true"
ENABLE_BACKGROUND_MUSIC = os.getenv("ENABLE_BACKGROUND_MUSIC", "true").lower() == "true"
ENABLE_SOUND_EFFECTS = os.getenv("ENABLE_SOUND_EFFECTS", "true").lower() == "true"
MUSIC_URL = os.getenv("MUSIC_URL", "").strip() or (
    "/static/romantic.mp3" if (ROOT / "static" / "romantic.mp3").is_file() else ""
)
LIMIT = 24_000_000
RESPONSE_TYPES = {
    "gift_opened", "envelope_choice", "quiz_choice",
    "flip_card", "date_confirmation", "blush_meter", "reply_note"
}
# These hold one "latest value" per surprise instead of a new row on every change
LATEST_ONLY = {"blush_meter", "reply_note"}


def digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def init_db():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS surprises (
                id TEXT PRIMARY KEY,
                secret TEXT NOT NULL,
                data TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                surprise_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_responses_surprise
            ON responses(surprise_id, id)
        """)


def validate(values):
    if not isinstance(values, dict):
        raise ValueError("Expected a JSON object")
    for key, value in values.items():
        if key not in FIELDS or not isinstance(value, str):
            raise ValueError("Invalid field")
        field = FIELDS[key]
        if field["kind"] == "image" and value != field["value"]:
            if not value:
                continue
            match = re.fullmatch(
                r"data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)", value
            )
            if not match or len(value) > 4_200_000:
                raise ValueError("Use JPEG, PNG or WebP under 3 MB")
            raw = base64.b64decode(match[2], validate=True)
            valid = (
                match[1] == "jpeg" and raw.startswith(b"\xff\xd8\xff")
                or match[1] == "png" and raw.startswith(b"\x89PNG\r\n\x1a\n")
                or match[1] == "webp" and raw.startswith(b"RIFF") and raw[8:12] == b"WEBP"
            )
            if not valid:
                raise ValueError("Invalid image format")
        elif field["kind"] == "choice" and value not in ("1", "2", "3"):
            raise ValueError("Choose 1, 2 or 3")
        elif field["kind"] != "image" and len(value) > 3000:
            raise ValueError("Text must be at most 3,000 characters")
    return values


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, body):
        self.send_bytes(code, json.dumps(body).encode("utf-8"), "application/json; charset=utf-8")

    def send_bytes(self, code, data, content_type, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        headers = dict(headers or {})
        if "Cache-Control" not in headers:
            headers["Cache-Control"] = "no-store"
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def read_json(self, max_bytes=LIMIT):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Expected application/json")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= max_bytes:
            raise ValueError("Invalid request size")
        return json.loads(self.rfile.read(size))

    def row(self, share_id):
        with sqlite3.connect(DB) as db:
            return db.execute(
                "SELECT secret, data FROM surprises WHERE id=?", (share_id,)
            ).fetchone()

    def authorized(self, row):
        auth = self.headers.get("Authorization", "")
        return bool(
            row and auth.startswith("Bearer ")
            and hmac.compare_digest(row[0], digest(auth[7:]))
        )

    def do_GET(self):
        if self.path == "/":
            return self.send_bytes(
                200, (ROOT / "editor.html").read_bytes(), "text/html; charset=utf-8"
            )

        if self.path == "/api/schema":
            return self.send_json(200, SCHEMA)

        if self.path == "/api/config":
            return self.send_json(200, {
                "response_tracking": ENABLE_RESPONSE_TRACKING,
                "response_dashboard": ENABLE_RESPONSE_DASHBOARD,
                "background_music": ENABLE_BACKGROUND_MUSIC and bool(MUSIC_URL),
                "sound_effects": ENABLE_SOUND_EFFECTS,
                "music_url": MUSIC_URL if ENABLE_BACKGROUND_MUSIC else ""
            })

        static_match = re.fullmatch(r"/static/(.+)", urlsplit(self.path).path)
        if static_match:
            relative = unquote(static_match.group(1))
            static_root = (ROOT / "static").resolve()
            target = (static_root / relative).resolve()
            if static_root not in target.parents or not target.is_file():
                return self.send_json(404, {"error": "Static file not found"})
            data = target.read_bytes()
            content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
            if target.suffix.lower() == ".mp3":
                content_type = "audio/mpeg"
            headers = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=86400"}
            byte_range = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", self.headers.get("Range", ""))
            if byte_range and any(byte_range.groups()):
                first, last = byte_range.groups()
                size = len(data)
                start = int(first) if first else max(0, size - int(last))
                end = min(int(last), size - 1) if first and last else size - 1
                if start > end or start >= size:
                    headers["Content-Range"] = f"bytes */{size}"
                    return self.send_bytes(416, b"", content_type, headers)
                headers["Content-Range"] = f"bytes {start}-{end}/{size}"
                return self.send_bytes(206, data[start:end + 1], content_type, headers)
            return self.send_bytes(200, data, content_type, headers)

        match = re.fullmatch(r"/api/surprise/([0-9a-f]{32})/responses", self.path)
        if match:
            if not ENABLE_RESPONSE_DASHBOARD:
                return self.send_json(404, {"error": "Response dashboard is disabled"})
            row = self.row(match[1])
            if not self.authorized(row):
                return self.send_json(403, {"error": "Invalid sender edit token"})
            with sqlite3.connect(DB) as db:
                db.row_factory = sqlite3.Row
                rows = db.execute("""
                    SELECT event_type, question, answer, created_at
                    FROM responses
                    WHERE surprise_id=?
                    ORDER BY id DESC
                """, (match[1],)).fetchall()
            return self.send_json(200, {"responses": [dict(item) for item in rows]})

        match = re.fullmatch(r"/api/surprise/([0-9a-f]{32})", self.path)
        if match:
            row = self.row(match[1])
            if not self.authorized(row):
                return self.send_json(403, {"error": "Invalid sender edit token"})
            return self.send_json(200, json.loads(row[1]))

        match = re.fullmatch(r"/([0-9a-f]{32})/([ap][1-9])", self.path)
        if not match:
            return self.send_json(404, {"error": "Not found"})
        row = self.row(match[1])
        if not row:
            return self.send_json(404, {"error": "Surprise not found"})

        values = json.loads(row[1])

        def render(token):
            key = token[1]
            if key == "share":
                return match[1]
            field = FIELDS[key]
            value = values.get(key, field["value"])
            if field["kind"] == "choice":
                return str(int(value) - 1)
            if field["kind"] == "js":
                return json.dumps(value).replace("<", "\\u003c")
            return html.escape(value, quote=True)

        # A normal visit gets a thin shell page that owns the music; the real page
        # loads inside it as an iframe, so the audio never stops between pages.
        if ENABLE_BACKGROUND_MUSIC and MUSIC_URL and self.headers.get("Sec-Fetch-Dest", "") == "document":
            shell_config = {"music": MUSIC_URL, "effects": ENABLE_SOUND_EFFECTS}
            shell = SHELL_HTML.replace("__CONFIG__", json.dumps(shell_config).replace("<", "\\u003c"))
            return self.send_bytes(200, shell.encode("utf-8"), "text/html; charset=utf-8")

        template_path = ROOT / "templates" / (match[2] + ".html")
        template = template_path.read_text(encoding="utf-8")
        result = re.sub(r"\{\{(share|[ap]\d_\d+)\}\}", render, template)

        config = {
            "shareId": match[1],
            "tracking": ENABLE_RESPONSE_TRACKING,
            "music": MUSIC_URL if ENABLE_BACKGROUND_MUSIC else "",
            "effects": ENABLE_SOUND_EFFECTS
        }
        script = RECIPIENT_SCRIPT.replace(
            "__CONFIG__", json.dumps(config).replace("<", "\\u003c")
        )
        result = result.replace("</body>", script + "</body>")
        result = result.replace(
            "</head>",
            HEAD_FIX + "</head>"
        )
        return self.send_bytes(200, result.encode("utf-8"), "text/html; charset=utf-8")

    def save(self, share_id=None):
        if share_id and not self.authorized(self.row(share_id)):
            return self.send_json(403, {"error": "Invalid sender edit token"})
        try:
            values = validate(self.read_json())
            serialized = json.dumps(values)
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return self.send_json(400, {"error": str(error)})

        with sqlite3.connect(DB) as db:
            if share_id:
                db.execute(
                    "UPDATE surprises SET data=? WHERE id=?",
                    (serialized, share_id)
                )
                return self.send_json(200, {"id": share_id})

            share_id = secrets.token_hex(16)
            secret = secrets.token_urlsafe(32)
            db.execute(
                "INSERT INTO surprises(id, secret, data) VALUES(?,?,?)",
                (share_id, digest(secret), serialized)
            )
        return self.send_json(201, {"id": share_id, "secret": secret})

    def do_POST(self):
        if self.path == "/api/surprise":
            return self.save()

        match = re.fullmatch(
            r"/api/surprise/([0-9a-f]{32})/responses", self.path
        )
        if not match:
            return self.send_json(404, {"error": "Not found"})
        if not ENABLE_RESPONSE_TRACKING:
            return self.send_json(403, {"error": "Response tracking is disabled"})
        if not self.row(match[1]):
            return self.send_json(404, {"error": "Surprise not found"})

        try:
            data = self.read_json(8000)
            event_type = data.get("event_type")
            question = data.get("question")
            answer = data.get("answer")
            if event_type not in RESPONSE_TYPES:
                raise ValueError("Unsupported response event")
            if not isinstance(question, str) or not isinstance(answer, str):
                raise ValueError("Question and answer must be text")
            question, answer = question.strip(), answer.strip()
            if not question or not answer or len(question) > 300 or len(answer) > 1000:
                raise ValueError("Question or answer is empty or too long")
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            return self.send_json(400, {"error": str(error)})

        with sqlite3.connect(DB) as db:
            if event_type in LATEST_ONLY:
                found = db.execute(
                    "SELECT id FROM responses WHERE surprise_id=? AND event_type=? ORDER BY id DESC LIMIT 1",
                    (match[1], event_type)
                ).fetchone()
                if found:
                    db.execute(
                        "UPDATE responses SET question=?, answer=?, created_at=CURRENT_TIMESTAMP WHERE id=?",
                        (question, answer, found[0])
                    )
                    return self.send_json(200, {"success": True})
            db.execute("""
                INSERT INTO responses(surprise_id, event_type, question, answer)
                VALUES(?,?,?,?)
            """, (match[1], event_type, question, answer))
        return self.send_json(201, {"success": True})

    def do_PUT(self):
        match = re.fullmatch(r"/api/surprise/([0-9a-f]{32})", self.path)
        if not match:
            return self.send_json(404, {"error": "Not found"})
        return self.save(match[1])


HEAD_FIX = """<style>
img[src=""]{display:none!important}
html.woi-pre body{opacity:0}
body{transition:opacity .35s ease}
#flip-btn,.flip-card-inner{-webkit-transform-style:preserve-3d;transform-style:preserve-3d}
.flip-face{-webkit-backface-visibility:hidden;backface-visibility:hidden}
.unwrapped .gift-bow{position:absolute}
</style>
<script>
(function(){
  var d=document.documentElement;
  d.classList.add('woi-pre');
  var shown=false;
  function show(){ if(shown) return; shown=true; requestAnimationFrame(function(){ d.classList.remove('woi-pre'); }); }
  window.addEventListener('load', function(){
    var f = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    f.then(function(){ setTimeout(show, 60); }, show);
  });
  setTimeout(show, 1800);
})();
</script>"""


SHELL_HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Surprise</title>
<style>
html,body{margin:0;height:100%;background:#FFF8F5;overflow:hidden}
iframe{position:fixed;inset:0;width:100%;height:100%;border:0;background:#FFF8F5}
#woiwoi-sound-controls{position:fixed;right:16px;bottom:16px;z-index:99999;display:flex;gap:8px}
#woiwoi-sound-controls button{display:none;padding:11px 16px;border:0;border-radius:30px;background:#854f5b;color:#fff;font:600 14px sans-serif}
</style></head><body>
<iframe id="page" allow="autoplay"></iframe>
<div id="woiwoi-sound-controls">
  <button id="woiwoi-music-toggle" type="button">♫ Play music</button>
  <button id="woiwoi-sound-toggle" type="button" aria-pressed="true">Sound on</button>
</div>
<script>
(function () {
  const config = __CONFIG__;
  const frame = document.getElementById('page');
  const musicButton = document.getElementById('woiwoi-music-toggle');
  const soundButton = document.getElementById('woiwoi-sound-toggle');
  let soundOn = true;
  window.woiSoundOn = function () { return soundOn; };

  // keep the address bar and title in sync with the page inside the frame
  window.addEventListener('message', function (event) {
    if (event.origin !== location.origin || !event.data || event.data.woi !== 'nav') return;
    try { history.replaceState(null, '', event.data.path); } catch (e) {}
    if (event.data.title) document.title = event.data.title;
  });

  const KEY_TIME = 'woi_music_time', KEY_ON = 'woi_music_on';
  const store = {
    get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }
  };
  const wantsMusic = () => store.get(KEY_ON) !== '0';
  const music = document.createElement('audio');
  music.src = config.music;
  music.loop = true;
  music.preload = 'auto';
  music.setAttribute('playsinline', '');
  document.body.appendChild(music);
  musicButton.style.display = 'inline-block';
  const setLabel = () => { musicButton.textContent = music.paused ? '♫ Play music' : '♫ Pause music'; };

  const savedTime = parseFloat(store.get(KEY_TIME) || '0');
  music.addEventListener('loadedmetadata', function () {
    if (savedTime > 0 && savedTime < music.duration - 1) { try { music.currentTime = savedTime; } catch (e) {} }
  }, { once: true });
  setInterval(function () { if (!isNaN(music.currentTime)) store.set(KEY_TIME, String(music.currentTime)); }, 500);
  music.addEventListener('play', setLabel);
  music.addEventListener('pause', setLabel);

  let started = false;
  async function startMusic() {
    if (started || !wantsMusic()) return;
    try { await music.play(); started = true; removeGestureListeners(); } catch (error) {}
    setLabel();
  }
  // called by the page inside the frame (same origin) on the first tap
  window.woiGesture = startMusic;

  const gestureEvents = ['pointerdown', 'touchend', 'click', 'keydown'];
  function onGesture(event) {
    if (event && musicButton.contains(event.target)) return;
    startMusic();
  }
  function removeGestureListeners() { gestureEvents.forEach(e => document.removeEventListener(e, onGesture, true)); }
  gestureEvents.forEach(e => document.addEventListener(e, onGesture, true));

  musicButton.addEventListener('click', async function () {
    if (music.paused) {
      store.set(KEY_ON, '1');
      try { await music.play(); started = true; removeGestureListeners(); }
      catch (error) { musicButton.textContent = '♫ Retry music'; return; }
    } else {
      store.set(KEY_ON, '0');
      music.pause();
    }
    setLabel();
  });

  if (config.effects) {
    soundButton.style.display = 'inline-block';
    soundButton.addEventListener('click', function () {
      soundOn = !soundOn;
      soundButton.textContent = soundOn ? 'Sound on' : 'Sound off';
      soundButton.setAttribute('aria-pressed', String(soundOn));
    });
  }

  frame.src = location.pathname;
  startMusic();
})();
</script></body></html>"""


RECIPIENT_SCRIPT = r"""
<div id="woiwoi-sound-controls" style="position:fixed;right:16px;bottom:16px;z-index:99999;display:flex;gap:8px">
  <button id="woiwoi-music-toggle" type="button" style="display:none;padding:11px 16px;border:0;border-radius:30px;background:#854f5b;color:white;font:600 14px sans-serif">♫ Play music</button>
  <button id="woiwoi-sound-toggle" type="button" style="display:none;padding:11px 16px;border:0;border-radius:30px;background:#854f5b;color:white;font:600 14px sans-serif" aria-pressed="true">Sound on</button>
</div>
<script>
(function () {
  const config = __CONFIG__;
  // Inside the shell page the music/sound buttons live in the parent, so this page only tracks and chimes
  let framed = false;
  try { framed = window.top !== window.self && typeof parent.woiGesture === 'function'; } catch (e) {}
  if (framed) {
    document.getElementById('woiwoi-sound-controls').style.display = 'none';
    try { parent.postMessage({woi: 'nav', path: location.pathname, title: document.title}, location.origin); } catch (e) {}
  }
  const musicButton = document.getElementById('woiwoi-music-toggle');
  const soundButton = document.getElementById('woiwoi-sound-toggle');
  let soundOn = true;
  let audioContext = null;
  let music = null;

  async function record(eventType, question, answer) {
    if (!config.tracking) return;
    try {
      await fetch('/api/surprise/' + config.shareId + '/responses', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          event_type: eventType,
          question: question,
          answer: answer
        }),
        keepalive: true
      });
    } catch (error) {
      console.warn('Could not save recipient response', error);
    }
  }

  function chime() {
    if (!config.effects) return;
    if (framed ? !parent.woiSoundOn() : !soundOn) return;
    try {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextClass) return;
      audioContext = audioContext || new AudioContextClass();
      if (audioContext.state === 'suspended') audioContext.resume();
      const oscillator = audioContext.createOscillator();
      const gain = audioContext.createGain();
      oscillator.connect(gain);
      gain.connect(audioContext.destination);
      oscillator.type = 'sine';
      oscillator.frequency.setValueAtTime(660, audioContext.currentTime);
      oscillator.frequency.exponentialRampToValueAtTime(880, audioContext.currentTime + 0.12);
      gain.gain.setValueAtTime(0.07, audioContext.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioContext.currentTime + 0.22);
      oscillator.start();
      oscillator.stop(audioContext.currentTime + 0.23);
    } catch (error) {}
  }

  if (config.music && !framed) {
    const KEY_TIME = 'woi_music_time', KEY_ON = 'woi_music_on';
    const store = {
      get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
      set(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }
    };
    const wantsMusic = () => store.get(KEY_ON) !== '0';   // on by default; off only if the user paused it
    const setLabel = () => {
      musicButton.textContent = music.paused ? '♫ Play music' : '♫ Pause music';
    };

    music = document.createElement('audio');
    music.src = config.music;
    music.loop = true;
    music.preload = 'auto';
    music.setAttribute('playsinline', '');
    document.body.appendChild(music);
    musicButton.style.display = 'inline-block';

    // Continue from where the previous page stopped
    const savedTime = parseFloat(store.get(KEY_TIME) || '0');
    music.addEventListener('loadedmetadata', function () {
      if (savedTime > 0 && savedTime < music.duration - 1) {
        try { music.currentTime = savedTime; } catch (e) {}
      }
    }, { once: true });

    const saveTime = () => { if (!isNaN(music.currentTime)) store.set(KEY_TIME, String(music.currentTime)); };
    setInterval(saveTime, 500);
    window.addEventListener('pagehide', saveTime);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) saveTime();
    });
    music.addEventListener('play', setLabel);
    music.addEventListener('pause', setLabel);

    let started = false;
    async function startMusic() {
      if (started || !wantsMusic()) return;
      try {
        await music.play();
        started = true;
        removeGestureListeners();
      } catch (error) {
        // Browser blocked autoplay: wait for the first tap/click/key on this page
      }
      setLabel();
    }

    const gestureEvents = ['pointerdown', 'touchend', 'click', 'keydown'];
    function onGesture(event) {
      if (event && musicButton.contains(event.target)) return;   // the button handles its own taps
      startMusic();
    }
    function removeGestureListeners() {
      gestureEvents.forEach(e => document.removeEventListener(e, onGesture, true));
    }
    gestureEvents.forEach(e => document.addEventListener(e, onGesture, true));

    musicButton.addEventListener('click', async function (event) {
      event.stopPropagation();
      if (music.paused) {
        store.set(KEY_ON, '1');
        try { await music.play(); started = true; removeGestureListeners(); }
        catch (error) { musicButton.textContent = '♫ Retry music'; return; }
      } else {
        store.set(KEY_ON, '0');
        music.pause();
      }
      setLabel();
    });

    startMusic();   // try right away; falls back to the first tap if blocked
  }

  if (config.effects && !framed) {
    soundButton.style.display = 'inline-block';
    soundButton.addEventListener('click', function () {
      soundOn = !soundOn;
      soundButton.textContent = soundOn ? 'Sound on' : 'Sound off';
      soundButton.setAttribute('aria-pressed', String(soundOn));
    });
  }

  // ---- Blush meter + reply note (latest value is kept; sender sees the final one) ----
  const slider = document.getElementById('blush-slider');
  if (slider) {
    let sliderSent = '';
    const sendBlush = function () {
      const label = (document.getElementById('blush-val')?.innerText || '').trim();
      const answer = label || (slider.value + '%');
      if (answer === sliderSent) return;
      sliderSent = answer;
      record('blush_meter', 'Blush meter', answer);
    };
    let blushTimer;
    slider.addEventListener('input', function () {
      clearTimeout(blushTimer);
      blushTimer = setTimeout(sendBlush, 600);
    });
    slider.addEventListener('change', sendBlush);
    // if they just continue without touching it, still report the value they left it at
    window.addEventListener('pagehide', sendBlush);
  }

  const note = document.getElementById('reply-note');
  if (note) {
    let noteSent = '';
    const sendNote = function () {
      const text = note.value.trim().slice(0, 1000);
      if (!text || text === noteSent) return;
      noteSent = text;
      record('reply_note', 'Reply note', text);
    };
    let noteTimer;
    note.addEventListener('input', function () {
      clearTimeout(noteTimer);
      noteTimer = setTimeout(sendNote, 1000);
    });
    note.addEventListener('blur', sendNote);
    window.addEventListener('pagehide', sendNote);
    document.addEventListener('visibilitychange', function () { if (document.hidden) sendNote(); });
  }

  if (framed) {
    // let the shell start the music inside this tap's user-gesture
    ['pointerdown', 'touchend', 'click', 'keydown'].forEach(function (name) {
      document.addEventListener(name, function () {
        try { parent.woiGesture(); } catch (e) {}
      }, true);
    });
  }

  document.addEventListener('click', function (event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const button = target.closest('.quiz-opt, .envelope-card, .flip-card, #confirm-btn, #gift-box');
    if (!button) return;

    let type = '';
    let question = '';
    let answer = '';

    if (button.matches('.quiz-opt')) {
      type = 'quiz_choice';
      question = document.getElementById('q-text')?.innerText || 'Couple quiz';
      answer = button.innerText.trim();
    } else if (button.matches('.envelope-card')) {
      type = 'envelope_choice';
      question = 'Mystery envelope selection';
      const revealed = button.querySelector('.env-title');
      answer = revealed?.innerText.trim() || button.querySelector('.env-sealed')?.innerText.trim() || 'Envelope selected';
    } else if (button.matches('.flip-card')) {
      type = 'flip_card';
      question = 'Mystery card opened';
      const cards = Array.from(document.querySelectorAll('.flip-card'));
      answer = 'Card ' + (cards.indexOf(button) + 1);
      const back = button.querySelector('.flip-back');
      if (back) answer += ': ' + back.innerText.trim();
    } else if (button.id === 'confirm-btn') {
      type = 'date_confirmation';
      question = 'Date invitation';
      answer = 'Date confirmed';
    } else if (button.id === 'gift-box') {
      type = 'gift_opened';
      question = 'Gift opening';
      answer = 'Gift opened';
    }

    if (type) record(type, question, answer);
    chime();
  });
})();
</script>
"""


if __name__ == "__main__":
    init_db()
    print(f"WOIWOI running at http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
