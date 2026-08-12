# Project Podcast Skill

A local-first Codex skill that turns a software project's README and a bounded set of supporting files into a grounded Chinese podcast.

The installable skill is in `skill/project-podcast/`. Tests, packaging metadata, and this development guide stay at the repository root and are not copied into the installed skill.

## Current capabilities

- README-led, privacy-filtered project scanning
- Five program presets with independent content, style, and solo/dialogue controls
- Evidence-bearing fact cards and conflict handling
- Spoken-form normalization for technical text
- Semantic, resumable audio segmentation
- Local TTS backend interface and consistent voice previews
- One current-user runtime and model cache shared by every local project
- Kokoro adapter that runs offline and refuses silent weight downloads
- Same-voice MeloTTS Chinese-English synthesis through an isolated Python 3.9 worker
- Automatic language routing, plus an explicit Kokoro bilingual mode for maximum English clarity
- FFmpeg MP3 export with loudness normalization, cover, and ID3 metadata
- Opt-in 1280×720 H.264/AAC cover video with locally burned Chinese subtitles
- Preset-aware speed: bedtime `0.80`, other presets `1.0`, with `0.7`–`1.2` override
- JSON CLI suitable for reliable Codex orchestration

Version 1 implements local synthesis. The provider boundary reserves cloud support, but no cloud TTS adapter ships yet; local failure never sends content to a remote service.

## Development setup on Windows

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e '.[dev]'
& '.\.venv\Scripts\python.exe' -m pytest
```

Python 3.11 or newer is supported by the core helpers. Kokoro 0.9.4 currently requires Python 3.10–3.12, so use Python 3.12 for real local synthesis. Core development dependencies do not include a speech model.

The repository virtual environment is for development and tests only. Production synthesis must not install Kokoro into each project.

## Current-user Kokoro runtime

The installed Skill uses one dedicated runtime under `%LOCALAPPDATA%\ProjectPodcast` for every project owned by the current Windows user. Check it from any directory:

```powershell
python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" runtime-status
```

When status is `ready`, use it offline without another installation prompt. When status is `missing` or `broken`, review the printed dependency, source, size, license, and destination manifest before approving `setup-runtime`. Dependency installation requires `--allow-network`; a model download requires the separate `--allow-model-download` approval. Prefer `--model-source` when an approved local Kokoro cache already exists.

The shared directory contains only the dedicated Python runtime, Hugging Face model cache, reusable `voice-previews`, state, lock, and redacted setup diagnostics. README content, source code, scripts, WAV segments, and final MP3/MP4 outputs remain in their project directories.

## Program choices

Presets:

- 睡前了解：通俗、舒缓、单人，默认
- 通勤速听：简短、活力、双人
- 项目交接：完整、严谨、单人
- 技术深潜：专业、严谨或纪录片式、双人
- 轻松导览：通俗、幽默、双人

Advanced dimensions:

- Content: `auto`, `quick`, `accessible`, `complete`, `professional`
- Style: `calm`, `friendly`, `humorous`, `rigorous`, `energetic`, `documentary`
- Format: `solo`, `dialogue`

Default project configuration:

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
  voice: zm_yunyang
  english_voice: af_heart
  melo_voice: ZH
  blend_voice: zm_yunxi,zm_yunjian
  dialogue_host_voice: zf_xiaoyi
  dialogue_guest_voice: zm_yunyang
output:
  format: mp3
```

Natural-language instructions for the current run have the highest priority.
MP3 remains the default single delivery file. An explicit subtitle or video request selects one burned-subtitle MP4 instead.

Speech routing choices:

- `auto` (default): pure Chinese uses Kokoro; mixed Chinese-English uses MeloTTS.
- `melo-mixed`: explicitly keep one MeloTTS voice across Chinese and English.
- `kokoro-bilingual`: switch between Chinese and English Kokoro voices for maximum English clarity, with a possible slight voice/accent change.
- `kokoro-zh`: explicitly select Kokoro Mandarin.

Users can change the strategy, English voice, or Melo voice at any time. A missing selected engine stops with an actionable error; there is no silent fallback and no automatic model download.

## Current-user MeloTTS runtime

MeloTTS uses `%LOCALAPPDATA%\ProjectPodcast\runtimes\melo` and pinned local models under `%LOCALAPPDATA%\ProjectPodcast\models\melo`. Dependency installation and model downloads require separate explicit approvals. The mixed-language runtime uses `myshell-ai/MeloTTS-Chinese` plus `google-bert/bert-base-multilingual-uncased` (about 883 MB combined); it does not need the unrelated Chinese RoBERTa model. The worker forces offline mode, redirects upstream hard-coded tokenizer IDs to the approved local model, and blocks unexpected language-model or NLTK downloads.

## Privacy controls

`.podcastignore` uses gitignore-style patterns and is applied before candidate files are opened. Default exclusions cover environment files, credentials, certificates, secrets, datasets, databases, uploads, dependencies, caches, builds, generated podcast output, binary archives, and model weights.

Project-specific pronunciation overrides use `.podcast-pronunciations.yml`:

```yaml
SCTFormer: "S C T Former"
Nomniglot: "Nom-ni-glot"
```

The original term remains in the readable transcript; only the TTS form changes.

## CLI examples

Development commands from the repository root:

```powershell
& '.\.venv\Scripts\python.exe' -m project_podcast options
& '.\.venv\Scripts\python.exe' -m project_podcast scan --project-root '.\tests\fixtures\small_project' --output-root '.\test-output'
& '.\.venv\Scripts\python.exe' -m project_podcast preview --backend fake --project-name Demo --output-root '.\test-output\voice-preview'
```

The `fake` backend exists only for deterministic tests and must not be presented as a production voice.

## Output

Completed runs use:

```text
project-podcast/
└── YYYY-MM-DD-project-name-solo/
    ├── project-name-solo.mp3
    ├── transcript.md
    ├── sources.md
    ├── facts.json
    ├── script.json
    ├── synthesis.json
    ├── cover.png
    └── segments/
```

Only the selected final MP3 or MP4 needs to be copied to a phone. Supporting artifacts enable review, correction, and partial regeneration.

When subtitle mode is explicitly selected, the run also contains `captions.srt` for auditing and the single file to copy is the MP4. Subtitle timing is derived locally from the verified script and actual WAV durations; it does not use speech recognition or upload project content.

## Version 1 exclusions

- Automatic delivery to a phone or messaging app
- RSS feeds and scheduled generation
- Web UI
- Voice cloning
- Background music
- Automatic model or dependency downloads
- Cloud TTS adapter
