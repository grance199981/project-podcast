---
name: project-podcast
description: Turn a local software project or README into a grounded Chinese solo or dialogue podcast and export a phone-friendly MP3 or burned-subtitle MP4. Use when the user asks to listen to, narrate, explain, summarize, subtitle, or make a podcast/audio/video episode from a local code project, repository, README.md, or project documentation.
---

# Project Podcast

Create a listening-first explanation of a local project. Use the README as the narrative backbone, verify important claims against a bounded set of project files, keep processing local by default, and preserve reviewable facts and transcripts.

Resolve all paths relative to this skill directory. Run the deterministic helper with:

```powershell
python scripts/project_podcast.py <command> <arguments>
```

## Interaction contract

先提醒用户拥有选择权；只有用户没有明确指定某个维度时，才使用默认值。

Tell the user they have a choice before describing any default. The user may change the preset, content depth, style, solo/dialogue format, voice, speed, and MP3/MP4 output. Defaults apply only when that dimension was not specified.

When the user does not specify options, proceed without a questionnaire and say:

> 将使用“睡前了解”预设：通俗内容、舒缓风格、单人讲解、本地 Yunyang 音色，时长根据项目规模自动控制在 8–30 分钟。你也可以随时切换节目预设、内容深度、表达风格、节目结构或音色。

Defaults reduce friction; they do not remove choice.

Output defaults to one MP3. Only when the user explicitly asks for subtitles, video, visible text, or equivalent behavior, output one MP4 with 烧录字幕 instead; do not also create a user-facing MP3. Both paths keep all project content and media processing 本地 by default.

The bedtime preset uses speed `0.80`. Other presets use `1.0`. If the user mentions that speech is too fast or slow, offer or apply an explicit speed in the supported `0.7` to `1.2` range.

Current user voice preferences are: solo `zm_yunyang`; blended solo `zm_yunxi,zm_yunjian`; dialogue host `zf_xiaoyi` with guest `zm_yunyang`. Explicit instructions override these values.

## Bilingual speech routing

Users always retain the choice of speech engine and voice strategy. The default is convenience, not a restriction:

- `auto` is the default. Pure Chinese uses Kokoro Yunyang; mixed Chinese-English uses the same-voice MeloTTS `ZH` voice.
- `melo-mixed` explicitly selects MeloTTS for mixed Chinese-English and favors voice continuity.
- `kokoro-bilingual` selects Kokoro bilingual Chinese/English voice switching for maximum English clarity. The default pair is `zm_yunyang|af_heart`; a slight voice or accent change can occur at language boundaries.
- `kokoro-zh` explicitly keeps pure Chinese on Kokoro.

If the user asks to switch, compare every relevant strategy instead of showing only the default. Advanced overrides are `speech_strategy`, `english_voice`, and `melo_voice`; a current natural-language request has highest priority. Voice preview supports `zh` and `mixed-zh-en`, and the mixed sample includes representative project terms.

There is no silent fallback. If the selected local engine, frontend, voice, or model is unavailable, preserve upstream artifacts and stop with an actionable message. Never switch engines, download another language model, or use cloud TTS without the matching explicit user choice and approval.

- If the user asks to change, compare, customize, or see choices, show every option relevant to that dimension.
- Preserve all unchanged dimensions when changing one value.
- Interpret natural language. Do not require internal parameter names.
- Remember a chosen voice when practical, but allow an override on every run.
- If the user requests 音色试听, generate equivalent 10–15 second samples before full synthesis.

Offer these presets:

| Preset | content | style | format | speed |
|---|---|---|---|---|
| 睡前了解（默认） | auto/accessible | calm | solo | 0.80 |
| 通勤速听 | quick | energetic | dialogue | 1.0 |
| 项目交接 | complete | rigorous | solo | 1.0 |
| 技术深潜 | professional | rigorous/documentary | dialogue | 1.0 |
| 轻松导览 | accessible | humorous | dialogue | 1.0 |

When advanced controls are requested, show:

- `content`: `auto`, `quick`, `accessible`, `complete`, `professional`
- `style`: `calm`, `friendly`, `humorous`, `rigorous`, `energetic`, `documentary`
- `format`: `solo`, `dialogue`
- speed: `0.7` to `1.2`
- output: default `MP3`, or explicit burned-subtitle `MP4`
- voice: every installed local voice, or curated voice pairs for dialogue

## Privacy rules

Apply privacy filtering before reading candidate content.

- Respect `.podcastignore`.
- Exclude `.env*`, secrets, credentials, certificates, datasets, databases, uploads, dependencies, caches, build output, generated podcast output, archives, binaries, and model weights.
- Skip suspicious files when classification is uncertain. Record only their path and skip reason; do not expose content.
- Never read outside the resolved project root.
- Do not install dependencies or download models without explicit approval that names the artifact, source, approximate size, license reference, and destination.
- Do not edit `.gitignore` without approval.
- Keep project sources, facts, scripts, and audio local by default.
- 不得自动切换到云端. A local failure must preserve artifacts and stop with an actionable message.
- A future cloud TTS adapter may receive final spoken lines only after explicit selection; never send README files, source code, source paths, or `facts.json`.

## Workflow

### 1. Check the shared local runtime

Run `runtime-status` before requesting any TTS installation. The current-user runtime lives at `%LOCALAPPDATA%\ProjectPodcast` and is available for 所有项目复用.

- When status is `ready`, proceed offline without asking again; a healthy, previously approved runtime must 不再重复请求批准.
- When status is `missing` or `broken`, report the exact failed components and request explicit approval before `setup-runtime`.
- 不得安装到当前项目 as a fallback. Do not use the current project's Python package state to decide whether the shared runtime exists.
- Reuse `%LOCALAPPDATA%\ProjectPodcast\voice-previews` when the user wants to select a voice. Regenerate previews only when the user requests new voices.
- Dependency installation and model download are separate approvals. A local model import does not authorize network access.
- Inspect Kokoro and MeloTTS independently. Pure Chinese work does not require MeloTTS, while mixed Chinese-English `auto` requires MeloTTS to be ready.
- MeloTTS dependencies and its two pinned model repositories use separate approval gates. A ready shared Melo runtime is reused by all projects without repeat approval.

### 2. Resolve settings and output directory

Run `options` to inspect supported values. Resolve precedence as:

```text
current natural-language request
→ project .project-podcast.yml
→ remembered user preference
→ skill default
```

Create one run directory under:

```text
<project>/project-podcast/YYYY-MM-DD-<project>-<format>/
```

### 3. Scan bounded project material

Run `scan` with the project root and run directory. Prefer README, architecture and contributor docs, package metadata, selected docs, then a small number of entry/source files. Do not expand budgets merely because a repository is large.

Inspect `scan.json`. If it contains too little useful material, explain the limitation rather than inventing content.

### 4. Create and validate facts

Write `facts.json` as a JSON list. Each item must contain:

```json
{
  "claim": "The project exposes an HTTP API.",
  "sources": ["README.md", "pyproject.toml"],
  "confidence": "high",
  "kind": "verified",
  "conflict_note": null
}
```

Use `kind`: `verified`, `documentation_claim`, `inference`, or `conflict`.

- Attribute documentation-only claims with language such as “根据项目说明”.
- Qualify inference with “可能”, “从目录结构看”, or equivalent language.
- For conflicts, prefer current verifiable evidence and explain the discrepancy in `conflict_note`.
- Omit unsupported performance, novelty, quality, and security claims.

Run `validate-facts`. Repair every error before script writing.

### 5. Edit and validate the script

Write structured `script.json` plus readable `transcript.md`.

Solo segments use `narrator`. Dialogue segments use both `host` and `guest`:

```json
[
  {"speaker": "narrator", "text": "欢迎收听……"}
]
```

Cover orientation, supported motivation, core workflow, important modules, usage, material limitations, and a recap. Transform Markdown, code, paths, tables, and links into spoken explanations instead of reading syntax aloud.

For dialogue, make the host explain and the guest ask useful questions. Avoid filler banter and invented disagreement. Humor may change phrasing, never facts.

Choose useful length automatically, normally 8–30 minutes. Do not pad sparse material or exceed 30 minutes without an explicit request.

Run `validate-script`. Repair every error before `synthesize`.

### 6. Resolve local voice

Use the preceding `runtime-status` result, then run `options` through the shared runtime. The `fake` backend is for tests only; never present it as a production voice.

If the shared production backend is missing or broken, preserve the transcript and ask for approval before `setup-runtime`. Name the dependencies, source, approximate size, license, and destination. Do not begin dependency installation or model download in the same message as the request, and never suggest project-local `pip install` commands.

If the user asks to choose a voice, run `preview`, present every generated audio file, and wait for the selection. For dialogue, offer curated complementary pairs.

### 7. Synthesize and export

Run `synthesize` only after facts and script validate. Pass the resolved speed. Reuse valid cached WAV segments. If pronunciation or speed changes, regenerate affected segments only.

For the default audio path, run `export` to create a 112 kbps spoken-word MP3 with normalized loudness, title, date, preset, and cover art.

For an explicit subtitle/video request, run `export --output-format mp4` with an `.mp4` output. It creates a 1280×720 H.264/AAC cover video with always-visible burned Chinese subtitles. `captions.srt` remains an internal review artifact; identify the MP4 as the one final file to send to the phone. Subtitle timing uses verified display text and real WAV durations and does not use speech recognition or a cloud service.

If FFmpeg or a Chinese font is missing, preserve WAV, transcript, and SRT artifacts and report the actionable error. Do not silently export a video without subtitles.

After validating the final file, update `latest.txt` and report the absolute MP3 or MP4 path. In Codex desktop, render the local media so it can be played directly.

## Failure behavior

- Keep every valid upstream artifact after failure.
- Retry only the failed segment.
- Reuse scan and facts after a voice change.
- Reuse scan after a style change; regenerate script and audio.
- Never mark an episode complete until the selected MP3 or MP4 exists and can be decoded.
- State clearly when source material is insufficient, documentation conflicts, a model is missing, or FFmpeg is unavailable.
