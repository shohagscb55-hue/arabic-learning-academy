# Free Arabic text-to-speech (self-hosted, CPU)

The `backend/arabic_tts` app speaks Arabic with **Tiny-Voca Arabic** (Apache-2.0) on the server's CPU.
No paid or cloud TTS service is called. Measurements: [TTS_BENCHMARK.md](TTS_BENCHMARK.md).

## What it can and cannot do

| | |
|---|---|
| voices | one: `tiny-voca-a000`, male (the owner listened and confirmed it on 2026-12-05) |
| dialect | Modern Standard Arabic only. Saudi text is **refused** (`dialect_unsupported`), never read as MSA |
| vowels | text that has its own tashkeel (lesson text) is read as written; unvowelled text is vowelled by CATT, which makes mistakes, so `diacritized` is stored for review |
| A3S, SILMA | listed as experimental, switched off, "not installed" until phase 6 |

## Pieces

- `engines/tiny_voca.py`: the engine (model files checked by sha256 before loading, 1 inference thread,
  long text split into sentences, 16-bit 24 kHz WAV). `engines/tiny_voca_ar/` is the model's own Arabic front
  end, copied unchanged (Apache-2.0).
- `providers.py`: one interface for every model (`generate_speech`, `get_available_voices`,
  `get_supported_dialects`, `get_model_status`, `benchmark_model`).
- Models: `TTSModelConfig` and `TTSVoice` (switch on/off in Django admin), `TTSAudio` (generated speech, also the
  cache: one row per text + dialect + voice + model version + speed + format), `SpeechRequest` (who asked).
- `manage.py tts_worker`: the only process that loads the model. It answers learners' requests first, then makes
  lesson audio (words and phrases, `audio` app, provider `tiny_voca`) when idle. Web requests only queue.
- `audio.tts.TinyVocaProvider`: the same engine for the existing lesson-audio pipeline (`generate_audio`,
  `enqueue_audio`, `run_tts_jobs`); Saudi-dialect words/phrases are skipped.

## API (`/api/v1/tts/`)

| endpoint | who | what |
|---|---|---|
| `GET voices/` | anyone | usable voices; gender is `unknown` unless verified |
| `GET models/` | anyone | models and their real status |
| `GET health/` | anyone | model installed, worker running, queue length |
| `POST generate/` | signed in (guests too), `THROTTLE_TTS` | `{text, dialect=msa, voice?, speed 0.7–1.3}` → 200 if cached, else 202 |
| `GET jobs/{id}/` | the requester, staff | status and `audio_url` when done |
| `GET history/` | signed in | the user's own requests |
| `GET audio/{signed}/` | anyone with the link | the WAV; links expire after `TTS_URL_MAX_AGE` |

## Settings (`.env`)

`TTS_MODEL_DIR` (default `backend/tts_models`), `TTS_THREADS=1`, `TTS_MAX_CHARS=500`, `TTS_URL_MAX_AGE=86400`,
`TTS_KEEP_DAYS=60`, `THROTTLE_TTS=60/hour`, `TTS_PROVIDER=tiny_voca` (lesson audio), `SERVE_AUDIO_MEDIA=1`
when Nginx cannot read the media folder and proxies `/media/audio/` to Django.

## Install

```bash
pip install -r requirements.txt
pip install --no-deps -r requirements-nodeps.txt   # catt-tashkeel (it declares onnxruntime-gpu)
python manage.py migrate
python manage.py tts_download_models               # ≈ 110 MB, checksums verified; --check only verifies
python manage.py tts_worker                        # service: infrastructure/deployment/arabic-tts.service
python manage.py tts_cleanup                       # daily from cron
```
