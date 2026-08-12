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
- Kokoro adapter that runs offline and refuses silent weight downloads
- FFmpeg MP3 export with loudness normalization, cover, and ID3 metadata
- Opt-in 1280×720 H.264/AAC cover video with locally burned Chinese subtitles
- Preset-aware speed: bedtime `0.88`, other presets `1.0`, with `0.7`–`1.2` override
- JSON CLI suitable for reliable Codex orchestration

Version 1 implements local synthesis. The provider boundary reserves cloud support, but no cloud TTS adapter ships yet; local failure never sends content to a remote service.

## Development setup on Windows

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e '.[dev]'
& '.\.venv\Scripts\python.exe' -m pytest
```

Python 3.11 or newer is supported by the core helpers. Kokoro 0.9.4 currently requires Python 3.10–3.12, so use Python 3.12 for real local synthesis. Core development dependencies do not include a speech model.

Check FFmpeg separately:

```powershell
ffmpeg -version
```

If FFmpeg is absent, synthesis can still retain WAV segments, but MP3 export will stop with an actionable error. Installation must be approved before changing the machine.

## Local Kokoro setup

Do not install the optional extra or obtain weights without explicit user approval. After approval:

```powershell
& '.\.venv\Scripts\python.exe' -m pip install -e '.[kokoro]'
```

The selected Mandarin voice weights may require a separate download. Before that download, report the voice identifier, source, approximate size, license reference, and destination. The runtime forces Hugging Face offline mode so a missing weight produces an error instead of an implicit network request.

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
  engine: kokoro
  voice: zm_yunyang
  blend_voice: zm_yunxi,zm_yunjian
  dialogue_host_voice: zf_xiaoyi
  dialogue_guest_voice: zm_yunyang
output:
  format: mp3
```

Natural-language instructions for the current run have the highest priority.
MP3 remains the default single delivery file. An explicit subtitle or video request selects one burned-subtitle MP4 instead.

## Privacy controls

`.podcastignore` uses gitignore-style patterns and is applied before candidate files are opened. Default exclusions cover environment files, credentials, certificates, secrets, datasets, databases, uploads, dependencies, caches, builds, generated podcast output, binary archives, and model weights.

Project-specific pronunciation overrides use `.podcast-pronunciations.yml`:

```yaml
SCTFormer: "S C T Former"
Nomniglot: "Nom-ni-glot"
```

The original term remains in the readable transcript; only the TTS form changes.

## CLI examples

From the repository root:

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
