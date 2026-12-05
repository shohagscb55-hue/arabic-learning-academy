# Free Arabic TTS — phase 2 benchmark (Tiny-Voca Arabic, CPU)

Date: 2026-12-05. Model: [oddadmix/tiny-voca-arabic](https://huggingface.co/oddadmix/tiny-voca-arabic)
(Apache-2.0, 4.5 M parameters, ONNX 21 MB, one voice `a000`, MSA only, 24 kHz mono). Diacritizer:
`catt-tashkeel` 1.0.2 (CATT encoder-decoder ONNX, Apache-2.0, 89 MB, downloaded from the abjadai/catt GitHub
release on first use). Benchmark script: `infrastructure/tts/bench_tiny_voca.py`.

## Where it ran

| | production VPS | development PC |
|---|---|---|
| CPU | AMD EPYC 9355P, 2 vCPU (AVX-512) | 12 logical CPUs (Windows) |
| limits | `systemd-run` MemoryMax=1G, CPUQuota=150%, Nice=10, separate venv in `~/tts-bench` | none |
| onnxruntime | 1.32.0, CPUExecutionProvider only | same |

`catt-tashkeel` declares `onnxruntime-gpu` as a dependency; it was installed with `--no-deps` and runs on the
CPU build of onnxruntime. No CUDA, PyTorch or GPU package is needed.

## Results on the VPS (1 inference thread — faster than 2 on this 2-vCPU machine)

| | value |
|---|---|
| TTS model load | 0.14 s, +49 MB |
| CATT load | 0.2 s (5.4 s on the very first start), +137 MB |
| peak memory of the process | 330 MB RSS (≈ 280 MB above the bare interpreter) |
| one word (≈ 1 s of audio) | 0.03 s with CATT, 0.013 s with the text's own tashkeel |
| sentence (≈ 3 s of audio) | 0.07 s with CATT, 0.009 s with own tashkeel |
| paragraph (10.5 s of audio, no tashkeel) | 1.1 s (RTF 0.106) |
| worst first-time real-time factor | 0.106 (≈ 9× faster than real time) |
| repeated texts (CATT result cached in memory) | RTF 0.012 (≈ 86× real time) |
| server load during the run | 1-min load average 0.22 → 0.62; adwatuwiq.com answered in 0.3 s |

The "≈ 200× real time" in the model card was not reached: CATT dominates the time. Without CATT (text already
vowelled) synthesis alone is ≈ 100× real time.

**Safe concurrency:** one worker process, one inference thread, requests queued. At the measured speed one
worker produces about 9–100 s of audio per second, so the whole starter vocabulary (235 words + 85 phrases)
takes well under a minute. Two parallel workers would compete for the 2 vCPUs with the other sites.

## Pronunciation checks that do not need listening (phoneme comparison)

| text | finding |
|---|---|
| مَا اسْمُكَ؟ (vowelled) | **CATT removed the vowel of the suffix**: `m a s m k`. With the lesson's own tashkeel: `m a s m u k` (correct). |
| أدرس اللغة (no tashkeel) | **CATT chose أَدْرَسَ** (wrong); correct is أَدْرُسُ. |
| كِتَابٌ | CATT changed the case ending to كِتَابٍ — no audible effect at a pause. |
| 12.5 ، 25 ، 3 | read as MSA words (اثنا عشر فاصلة خمسة …), masculine forms without agreement, as the card says. |
| وش أخبارك؟ (Saudi) | read with MSA rules (`w a ʃ ʃ`), as expected: **no Saudi dialect**. |

Conclusions:

1. Vowelled lesson text must be synthesised with **its own tashkeel** (CATT bypassed); CATT only for
   unvowelled text, and its output should be reviewable/editable before audio is published.
2. Saudi dialect: not supported by this model — the UI must say so.
3. Voice: one voice. Its perceived gender and the pronunciation quality are **not verified yet** — they
   need a listener (the samples were generated, not reviewed).

## Not done in this phase

- No change to the application code or the live site. The benchmark folder `~/tts-bench` on the VPS
  (venv 201 MB + model 57 MB + CATT 89 MB) is temporary and can be deleted.
- A3S and SILMA are not tested yet (phase 6).
