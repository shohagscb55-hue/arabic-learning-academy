"""Tiny-Voca Arabic CPU benchmark.

usage: python bench.py <model_dir> <pkg_dir> <out_dir> [threads]
Writes WAV samples, a JSON report and prints a summary. Two diacritization modes:
  catt  - the model's official pipeline (CATT diacritizer adds/overrides tashkeel)
  given - the text's own tashkeel is used as-is (only for fully vowelled lesson text)
"""
import json
import os
import sys
import time
import wave

import numpy as np
import onnxruntime as ort
import psutil
import soundfile as sf

MODEL_DIR, PKG_DIR, OUT_DIR = sys.argv[1:4]
THREADS = int(sys.argv[4]) if len(sys.argv) > 4 else 2
sys.path.insert(0, PKG_DIR)

from tiny_voca_ar import arabic_frontend as af  # noqa: E402
from tiny_voca_ar.numbers import expand_numbers  # noqa: E402
from tiny_voca_ar.text import SYMBOL_TO_ID, phonemize, PUNCTUATION, SP, BOS, EOS, PHONE_SET  # noqa: E402

proc = psutil.Process()
mb = lambda: proc.memory_info().rss / 2**20

# id, kind, text (vowelled where the academy content is vowelled)
SENTENCES = [
    ("w1", "word, vowelled", "كِتَابٌ"),
    ("w2", "word, vowelled", "مَدْرَسَةٌ"),
    ("p1", "phrase, vowelled", "هَذَا كِتَابٌ."),
    ("p2", "greeting, vowelled", "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللهِ وَبَرَكَاتُهُ."),
    ("p3", "question, vowelled", "مَا اسْمُكَ؟"),
    ("s1", "sentence, vowelled", "ذَهَبَ الطَّالِبُ إِلَى الْمَسْجِدِ بَعْدَ الدَّرْسِ."),
    ("s2", "sentence, no tashkeel", "ذهب الطالب إلى المسجد بعد الدرس."),
    ("n1", "numbers", "عندي 3 كتب و25 قلمًا، والسعر 12.5 ريال."),
    ("l1", "lesson paragraph, no tashkeel",
     "أنا طالب في الجامعة الإسلامية. أدرس اللغة العربية كل يوم، وأحب القراءة والكتابة. "
     "في المساء أراجع الدروس مع صديقي."),
    ("sa1", "Saudi colloquial (expected: read as MSA)", "وش أخبارك؟ إن شاء الله تمام."),
]


def is_fully_vowelled(text):
    letters = [c for c in text if "ء" <= c <= "ي"]
    marks = [c for c in text if c in af.MARKS]
    return len(letters) > 0 and len(marks) >= 0.6 * len(letters)


def given_phonemize(text):
    """Same token building as text.phonemize but with the text's own tashkeel instead of CATT."""
    import tiny_voca_ar.text as T
    parts = af.split_phrases(text)
    res = af.phonemize(text, [p for p, _ in parts])
    symbols, stress = [], []
    for x in res.phones:
        if x.p == "^": s = BOS
        elif x.p == "$": s = EOS
        elif x.p == " ": s = SP
        elif x.word < 0: s = T._PUNCT_MAP.get(x.p, ",")
        else: s = x.p
        if s in PUNCTUATION and symbols and symbols[-1] in PUNCTUATION:
            continue
        if s in PUNCTUATION and symbols and symbols[-1] == SP:
            symbols.pop(); stress.pop()
        symbols.append(s); stress.append(x.stress)
    return symbols, [SYMBOL_TO_ID[s] for s in symbols], stress, [p for p, _ in parts]


def run(session, ids, stress):
    one = lambda v: np.array([v], dtype=np.float32)
    audio, durations = session.run(None, {
        "tokens": np.array([ids], dtype=np.int64), "stress": np.array([stress], dtype=np.int64),
        "voice": np.array([0], dtype=np.int64), "speed": one(1.0), "pitch_shift": one(0.0), "pitch_range": one(1.0)})
    return audio[0]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    report = {"threads": THREADS, "cpu": f"{psutil.cpu_count(logical=True)} logical CPUs", "onnxruntime": ort.__version__}
    base = mb()
    t = time.perf_counter()
    so = ort.SessionOptions()
    so.intra_op_num_threads = THREADS
    so.inter_op_num_threads = 1
    session = ort.InferenceSession(os.path.join(MODEL_DIR, "onnx", "model.onnx"), so, providers=["CPUExecutionProvider"])
    report["tts_load_s"] = round(time.perf_counter() - t, 3)
    report["rss_after_tts_mb"] = round(mb() - base, 1)
    t = time.perf_counter()
    phonemize("مرحبا")  # loads CATT (downloads it the first time)
    report["catt_load_s"] = round(time.perf_counter() - t, 3)
    report["rss_after_catt_mb"] = round(mb() - base, 1)
    run(session, *(lambda p: (p.ids, p.stress))(phonemize("مرحبا")))  # warm-up
    peak = mb()

    rows = []
    for sid, kind, text in SENTENCES:
        modes = ["catt"] + (["given"] if is_fully_vowelled(text) else [])
        entry = {"id": sid, "kind": kind, "text": text}
        for mode in modes:
            t0 = time.perf_counter()
            if mode == "catt":
                ph = phonemize(expand_numbers(text))
                symbols, ids, stress, dia = list(ph.symbols), list(ph.ids), list(ph.stress), list(ph.diacritized)
            else:
                symbols, ids, stress, dia = given_phonemize(expand_numbers(text))
            t1 = time.perf_counter()
            audio = run(session, ids, stress)
            t2 = time.perf_counter()
            peak = max(peak, mb())
            dur = len(audio) / 24000
            path = os.path.join(OUT_DIR, f"{sid}-{mode}.wav")
            sf.write(path, audio, 24000, subtype="PCM_16")
            with wave.open(path) as w:
                assert w.getframerate() == 24000 and w.getnchannels() == 1
            entry[mode] = {
                "frontend_s": round(t1 - t0, 3), "synth_s": round(t2 - t1, 3), "audio_s": round(dur, 2),
                "rtf": round((t2 - t0) / dur, 4) if dur else None, "phonemes": len(ids),
                "diacritized": " | ".join(dia), "phones": " ".join(s for s in symbols if s in PHONE_SET or s == SP),
                "peak_abs": round(float(np.max(np.abs(audio))), 3), "file": os.path.basename(path),
            }
        if "given" in entry:
            entry["same_phones_both_modes"] = entry["catt"]["phones"] == entry["given"]["phones"]
        rows.append(entry)

    # throughput: the whole list 5x in a row
    t = time.perf_counter(); total_audio = 0.0
    for _ in range(5):
        for _, _, text in SENTENCES:
            ph = phonemize(expand_numbers(text)); a = run(session, list(ph.ids), list(ph.stress)); total_audio += len(a) / 24000
    wall = time.perf_counter() - t
    report.update(rows=rows, peak_rss_mb=round(peak - base, 1), process_rss_mb=round(mb(), 1),
                  throughput={"audio_s": round(total_audio, 1), "wall_s": round(wall, 2), "rtf": round(wall / total_audio, 4),
                              "x_realtime": round(total_audio / wall, 1)})
    with open(os.path.join(OUT_DIR, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False))
    for r in rows:
        c = r["catt"]
        g = r.get("given")
        print(f'{r["id"]:4} audio {c["audio_s"]:5}s  catt rtf {c["rtf"]:.4f} (front {c["frontend_s"]}s)'
              + (f'  given rtf {g["rtf"]:.4f}  same-phones={r["same_phones_both_modes"]}' if g else ""))


if __name__ == "__main__":
    main()
