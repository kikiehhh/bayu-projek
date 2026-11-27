import sys, numpy as np, librosa, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, '/workspace/fbreels-drama')
from faster_whisper import WhisperModel
m = WhisperModel("medium", device="cpu", compute_type="float32", cpu_threads=8)
for f in sys.argv[1:]:
    y, sr = librosa.load(f, sr=16000)
    pad = np.zeros(16000, np.float32)
    segs, _ = m.transcribe(np.concatenate([pad, y, pad]), language="id", beam_size=5, condition_on_previous_text=False, vad_filter=True)
    txt = " ".join(s.text.strip() for s in segs)
    f0, vf, _ = librosa.pyin(y, fmin=65, fmax=500, sr=16000, frame_length=1024)
    f0 = f0[~np.isnan(f0)]
    st = 12 * np.log2(f0 / np.median(f0)) if len(f0) else np.array([0])
    print(f"{f.split('/')[-1]:34s} dur={len(y)/16000:5.2f} medF0={np.median(f0) if len(f0) else 0:5.0f}Hz  F0sd={st.std():4.2f}st  range={np.percentile(st,95)-np.percentile(st,5):4.1f}st\n    asr: {txt}", flush=True)
