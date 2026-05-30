import os
import threading
from gtts import gTTS

AUDIO_DIR = os.path.join(os.path.dirname(__file__), '..', 'audio')
os.makedirs(AUDIO_DIR, exist_ok=True)

MESSAGES = {
    "Fall Detected":       {"en": "Alert! Person has fallen. Respond immediately.",
                            "hi": "खतरा! कोई व्यक्ति गिर गया है। तुरंत सहायता करें।"},
    "No Helmet":           {"en": "Warning! Worker without helmet detected.",
                            "hi": "चेतावनी! बिना हेलमेट के कर्मचारी पाया गया।"},
    "No Safety Vest":      {"en": "Warning! Worker without safety vest detected.",
                            "hi": "चेतावनी! सुरक्षा जैकेट नहीं पहनी है।"},
    "Fire Detected":       {"en": "Emergency! Fire detected. Evacuate immediately.",
                            "hi": "आपातकाल! आग लगी है। तुरंत बाहर निकलें।"},
    "Restricted Area":     {"en": "Alert! Person in restricted area.",
                            "hi": "खतरा! प्रतिबंधित क्षेत्र में व्यक्ति है।"},
}

_alert_lock = threading.Lock()
_last_alert = {}   # tracks cooldown per incident type

def play_alert(incident_type, lang="hi"):
    """Play voice alert in a background thread with 10s cooldown per type."""
    import time
    with _alert_lock:
        now = time.time()
        if now - _last_alert.get(incident_type, 0) < 10:
            return   # cooldown — skip
        _last_alert[incident_type] = now

    def _play():
        try:
            msg = MESSAGES.get(incident_type, {}).get(lang,
                  f"Alert! {incident_type} detected.")
            path = os.path.join(AUDIO_DIR, "alert_temp.mp3")
            tts = gTTS(text=msg, lang=lang)
            tts.save(path)
            if os.name == 'nt':
                # Play sound silently in background using Windows Media Player COM object
                cmd = f'powershell -WindowStyle Hidden -Command "$m = New-Object -ComObject WMPlayer.OCX; $m.URL = \\"{path}\\"; $m.controls.play(); $c = 0; while($m.playState -ne 1 -and $c -lt 100) {{ Start-Sleep -Milliseconds 100; $c++ }}"'
                os.system(cmd)
            else:
                os.system(f"mpg321 '{path}' 2>/dev/null || afplay '{path}' 2>/dev/null || start '{path}'")
        except Exception as e:
            print(f"[Alert] Audio error: {e}")

    threading.Thread(target=_play, daemon=True).start()