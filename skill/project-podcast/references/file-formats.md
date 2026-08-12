# Project Podcast File Formats

Read this reference only when creating or repairing project configuration, pronunciation rules, or generated artifacts.

## Project configuration

`.project-podcast.yml`:

```yaml
preset: bedtime
content: auto
style: calm
format: solo
duration:
  mode: auto
  min_minutes: 8
  max_minutes: 30
tts:
  mode: local
  speech_strategy: auto
  speed: 0.80
  voice: zm_yunyang
  english_voice: af_heart
  melo_voice: ZH
  blend_voice: zm_yunxi,zm_yunjian
  dialogue_host_voice: zf_xiaoyi
  dialogue_guest_voice: zm_yunyang
output:
  format: mp3
```

Explicit natural-language instructions override this file.

`tts.speech_strategy` accepts `auto`, `melo-mixed`, `kokoro-bilingual`, or `kokoro-zh`. With `auto`, mixed Chinese-English uses MeloTTS and pure Chinese uses Kokoro. Select `kokoro-bilingual` for maximum English clarity when a slight voice/accent change is acceptable. The original bilingual display text remains unchanged for transcripts and burned subtitles.

## Pronunciation overrides

`.podcast-pronunciations.yml` is a string-to-string map:

```yaml
SCTFormer: "S C T Former"
Nomniglot: "Nom-ni-glot"
```

The written transcript retains the original term. Only TTS receives the spoken replacement.

## Generated files

- `scan.json`: bounded, privacy-filtered source manifest and excerpts
- `facts.json`: claims, sources, confidence, and evidence kind
- `script.json`: speaker-tagged synthesis input
- `transcript.md`: readable final transcript
- `synthesis.json`: segment cache keys and WAV paths
- `cover.png`: 1400×1400 episode cover
- `captions.srt`: internal UTF-8 subtitle audit track when MP4 is selected
- `<project>-<format>.mp3`: phone-friendly finished episode
- `<project>-<format>.mp4`: alternate single final file with 1280×720 cover video, H.264/AAC, and burned Chinese subtitles

`output.format` defaults to `mp3`. Set it to `mp4` only for an explicit subtitle/video request. The bedtime preset resolves `tts.speed` to `0.80`; other presets use `1.0`, and a current request may override it within `0.7` to `1.2`.

## Current-user shared runtime

The default root is `%LOCALAPPDATA%\ProjectPodcast`; `PROJECT_PODCAST_HOME` may override it explicitly.

```text
ProjectPodcast/
├── runtime/                 # dedicated Python environment
├── models/huggingface/     # shared offline Kokoro cache
├── voice-previews/          # reusable local voice samples
├── state.json               # installed component index
├── setup.lock               # setup/repair mutex
└── logs/                    # redacted setup diagnostics only
```

The multi-engine layout also contains `runtimes/melo/`, `models/melo/MeloTTS-Chinese/`, and `models/melo/bert-base-multilingual-uncased/`. Runtime status reports Kokoro and Melo independently. Missing optional Melo components never block pure Chinese Kokoro work, and a selected engine never silently falls back to another engine or to cloud TTS.

`state.json` uses schema version 1 and records runtime versions, model repository/revision/license/path, eight Mandarin voices, preview count, installation and health-check timestamps, and whether the model came from a local import or an explicitly approved download. It is an index only: `runtime-status` also probes the real Python, dependencies, FFmpeg, model files, and every required voice.

Never place README content, source code, facts, transcripts, synthesis segments, or final MP3/MP4 files under this shared root. Those remain in `<project>/project-podcast/...`.
