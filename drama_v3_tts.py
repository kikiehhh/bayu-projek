"""Gemini TTS helper for drama v3: PREBUILT voices only (no cloning). The API key is read from the env and never printed."""
import base64, json, os, sys, time, urllib.request, urllib.error, wave

def tts(text, voice, out_wav, model="gemini-2.5-flash-preview-tts", keyvar="GEMINI_API_KEY_3"):
    key = os.environ[keyvar]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:400]
        print("HTTP", e.code, msg.replace(key, "***")); return False
    part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
    pcm = base64.b64decode(part["data"])
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    print("ok", out_wav, part.get("mimeType"), round(len(pcm) / 48000, 2), "s"); return True

if __name__ == "__main__":
    tts(sys.argv[1], sys.argv[2], sys.argv[3], *(sys.argv[4:5] or []))
