from pathlib import Path
import sys
from faster_whisper import WhisperModel

folder = Path(sys.argv[1])
lang = (folder / "语言.txt").read_text(encoding="utf-8")
model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=6)
import av, numpy as np

with av.open(str(next(folder.glob("录音.*")))) as source:
    resample = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = [
        y.to_ndarray().reshape(-1)
        for frame in source.decode(audio=0)
        for y in resample.resample(frame)
    ]
    chunks.extend(y.to_ndarray().reshape(-1) for y in resample.resample(None))
    samples = np.concatenate(chunks).astype(np.float32) / 32768
    del chunks
segs, info = model.transcribe(
    samples,
    language=None if lang == "auto" else lang,
    vad_filter=True,
    beam_size=3,
    condition_on_previous_text=False,
)
out = folder / "转写中.tmp"
with out.open("w", encoding="utf-8") as f:
    for seg in segs:
        n = int(seg.start)
        f.write(f"[{n // 3600:02}:{n // 60 % 60:02}:{n % 60:02}] {seg.text.strip()}\n")
        f.flush()
if not out.stat().st_size:
    raise RuntimeError("No speech detected")
out.replace(folder / "转写.txt")
