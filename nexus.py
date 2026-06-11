"""
nexus.py — NEXUS v4.2 — Fast startup, low memory
- All heavy imports deferred to background threads
- Window shows instantly, AI loads in background
- TTS uses PowerShell SAPI (no pywin32 DLL dependency)
- Python voice recognition (no browser permission)
- Ctrl+Space: show/hide | Ctrl+M: voice
"""
import os, sys, threading, time
from pathlib import Path
from datetime import datetime

if getattr(sys, 'frozen', False):
    BASE = APP_DIR = Path(sys.executable).parent
else:
    BASE = APP_DIR = Path(__file__).parent

sys.path.insert(0, str(APP_DIR))

_window   = None
_visible  = True
_api      = None
_listening = False


def get_greeting():
    h = datetime.now().hour
    if   5  <= h < 12: return "Good morning, Shivam."
    elif 12 <= h < 17: return "Good afternoon, Shivam."
    elif 17 <= h < 21: return "Good evening, Shivam."
    else:              return "Working late, Shivam. NEXUS is online."


# ── TTS — Native Python SAPI ──────────────────────────────────────────────────
_tts_lock = threading.Lock()
_speaker = None

def get_speaker():
    global _speaker
    if _speaker is None:
        try:
            import win32com.client
            import pythoncom
            pythoncom.CoInitialize()
            _speaker = win32com.client.Dispatch("SAPI.SpVoice")
            _speaker.Rate = 2
            _speaker.Volume = 95
        except Exception as e:
            print(f"[TTS INIT] {e}")
    return _speaker

def speak(text: str):
    def _run():
        with _tts_lock:
            clean = text.replace("'","''")
            for ch in ['**','*','`','#']: clean = clean.replace(ch,'')
            clean = ' '.join(clean.split())[:400]
            try:
                import pythoncom
                pythoncom.CoInitialize()
                spk = get_speaker()
                if spk:
                    spk.Speak(clean, 1) # 1 = SVSFlagsAsync
            except Exception as e:
                print(f"[TTS] {e}")
    threading.Thread(target=_run, daemon=True).start()


# ── Voice input — Whisper via OpenRouter (Google fallback) ────────────────────
def _transcribe_whisper(audio_data):
    """Transcribe audio using OpenRouter Whisper API. Returns text or None."""
    import os, io, wave, struct
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_key_here":
        return None
    try:
        # Convert audio_data to WAV bytes
        raw = audio_data.get_raw_data(convert_rate=16000, convert_width=2)
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(raw)
        wav_bytes = buf.getvalue()

        # Build multipart form-data
        import urllib.request, uuid as _uuid
        boundary = _uuid.uuid4().hex
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="voice.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n"
        ).encode() + wav_bytes + (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="model"\r\n\r\n'
            f"openai/whisper-1"
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="language"\r\n\r\n'
            f"en"
            f"\r\n--{boundary}--\r\n"
        ).encode()

        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/audio/transcriptions",
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "HTTP-Referer": "http://localhost:5050",
                "X-Title": "NEXUS Desktop",
            },
            method="POST",
        )
        import json
        resp = urllib.request.urlopen(req, timeout=15)
        result = json.loads(resp.read())
        text = result.get("text", "").strip()
        if text:
            print(f"[STT] Whisper: {text}")
            return text
    except Exception as e:
        print(f"[STT] Whisper failed ({e}), falling back to Google")
    return None


def start_listening():
    global _listening
    if _listening: return
    _listening = True

    def _listen():
        global _listening
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            r.energy_threshold = 300
            r.dynamic_energy_threshold = True
            if _window: _window.evaluate_js("onVoiceStart&&onVoiceStart()")
            with sr.Microphone() as src:
                r.adjust_for_ambient_noise(src, duration=0.3)
                try:
                    audio = r.listen(src, timeout=8, phrase_time_limit=15)
                except sr.WaitTimeoutError:
                    if _window: _window.evaluate_js("onVoiceError&&onVoiceError('No speech detected.')")
                    return
            if _window: _window.evaluate_js("onVoiceProcessing&&onVoiceProcessing()")

            # Try Whisper first, then Google fallback
            text = _transcribe_whisper(audio)
            if not text:
                try:
                    text = r.recognize_google(audio, language='en-IN')
                    print(f"[STT] Google: {text}")
                except sr.UnknownValueError:
                    if _window: _window.evaluate_js("onVoiceError&&onVoiceError('Could not understand. Speak clearly.')")
                    return
                except Exception as e:
                    if _window: _window.evaluate_js(f"onVoiceError&&onVoiceError('STT error: {str(e)[:60]}')")
                    return

            if text:
                safe = text.replace("'","\\'").replace('"','\\"')
                if _window: _window.evaluate_js(f"onVoiceResult&&onVoiceResult('{safe}')")
        except Exception as e:
            if _window: _window.evaluate_js(f"onVoiceError&&onVoiceError('Mic error: {str(e)[:60]}')")
        finally:
            _listening = False
            if _window: _window.evaluate_js("onVoiceEnd&&onVoiceEnd()")

    threading.Thread(target=_listen, daemon=True).start()


# ── Tray ──────────────────────────────────────────────────────────────────────
def start_tray():
    try:
        import pystray
        from pystray import MenuItem as Item, Menu
        from PIL import Image

        ico = APP_DIR / "nexus.ico"
        img = Image.open(ico).convert("RGBA").resize((64,64), Image.LANCZOS) if ico.exists() else _fallback_icon()

        def on_toggle(i,it): toggle_window()
        def on_voice(i,it):  start_listening()
        def on_quit(i,it):
            i.stop()
            try: _window and _window.destroy()
            except: pass
            os._exit(0)

        _tray = pystray.Icon('nexus', img, "⚡ NEXUS — Shivam's Agent", Menu(
            Item('⚡ NEXUS v4.2', None, enabled=False),
            Menu.SEPARATOR,
            Item('Show / Hide  (Ctrl+Space)', on_toggle, default=True),
            Item('Voice Chat  (Ctrl+M)', on_voice),
            Menu.SEPARATOR,
            Item('Quit NEXUS', on_quit),
        ))
        _tray.run()
    except Exception as e:
        print(f"[TRAY] {e}")

def _fallback_icon():
    from PIL import Image, ImageDraw
    img = Image.new('RGBA',(64,64),(0,0,0,0))
    d = ImageDraw.Draw(img)
    d.ellipse([4,4,60,60], outline=(0,200,255,200), width=2)
    d.polygon([(22,52),(22,12),(28,12),(28,34),(36,12),(42,12),(42,52),(36,52),(36,30),(28,52)], fill=(0,200,255,255))
    return img


# ── Hotkeys ───────────────────────────────────────────────────────────────────
def start_hotkeys():
    try:
        import keyboard
        keyboard.add_hotkey('ctrl+space', toggle_window)
        keyboard.add_hotkey('ctrl+m', lambda: start_listening() if not _listening else None)
        keyboard.wait()
    except Exception as e:
        print(f"[HOTKEY] {e}")


def toggle_window():
    global _visible
    if not _window: return
    try:
        if _visible: _window.hide(); _visible = False
        else:        _window.show(); _window.restore(); _visible = True
    except: pass


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    global _window, _api

    # Import api_bridge (loads brain lazily)
    from api_bridge import NexusAPI
    _api = NexusAPI()
    _api.set_speak_fn(speak)
    _api.set_listen_fn(start_listening)

    html = APP_DIR / "static" / "index.html"
    if not html.exists():
        print(f"ERROR: {html} not found"); sys.exit(1)

    # Start background services
    threading.Thread(target=start_tray,    daemon=True).start()
    threading.Thread(target=start_hotkeys, daemon=True).start()

    # Greeting after window shows
    def _greet():
        time.sleep(1.2)
        speak(get_greeting())
    threading.Thread(target=_greet, daemon=True).start()

    import webview
    _window = webview.create_window(
        title="⚡ NEXUS",
        url=f"file:///{html}",
        js_api=_api,
        width=1280, height=820, min_size=(900,600),
        resizable=True, background_color="#020509",
    )
    _api.set_window(_window)

    def on_closing():
        global _visible; _visible = False
        _window.hide(); return False
    _window.events.closing += on_closing

    webview.start(debug=False, private_mode=False)
    os._exit(0)

if __name__ == "__main__":
    main()
