---
name: project-podcast
description: Turn a local software project or README into a grounded Chinese solo or dialogue podcast and export a phone-friendly MP3. Use when the user asks to listen to, narrate, explain, summarize, or make a podcast/audio episode from a local code project, repository, README.md, or project documentation.
---

# Project Podcast

Create a listening-first explanation of a local project. Use the README as the narrative backbone, verify important claims against a bounded set of project files, keep processing local by default, and preserve reviewable facts and transcripts.

Resolve all paths relative to this skill directory. Run the deterministic helper with:

```powershell
python scripts/project_podcast.py <command> <arguments>
```

## Interaction contract

When the user does not specify options, proceed without a questionnaire and say:

> 将使用“睡前了解”预设：通俗内容、舒缓风格、单人讲解、本地 Yunyang 音色，时长根据项目规模自动控制在 8–30 分钟。你也可以随时切换节目预设、内容深度、表达风格、节目结构或音色。

Defaults reduce friction; they do not remove choice.

Current user voice preferences are: solo `zm_yunyang`; blended solo `zm_yunxi,zm_yunjian`; dialogue host `zf_xiaoyi` with guest `zm_yunyang`. Explicit instructions override these values.

- If the user asks to change, compare, customize, or see choices, show every option relevant to that dimension.
- Preserve all unchanged dimensions when changing one value.
- Interpret natural language. Do not require internal parameter names.
- Remember a chosen voice when practical, but allow an override on every run.
- If the user requests 音色试听, generate equivalent 10–15 second samples before full synthesis.

Offer these presets:

| Preset | content | style | format |
|---|---|---|---|
| 睡前了解（默认） | auto/accessible | calm | solo |
| 通勤速听 | quick | energetic | dialogue |
| 项目交接 | complete | rigorous | solo |
| 技术深潜 | professional | rigorous/documentary | dialogue |
| 轻松导览 | accessible | humorous | dialogue |

When advanced controls are requested, show:

- `content`: `auto`, `quick`, `accessible`, `complete`, `professional`
- `style`: `calm`, `friendly`, `humorous`, `rigorous`, `energetic`, `documentary`
- `format`: `solo`, `dialogue`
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

### 1. Resolve settings and output directory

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

### 2. Scan bounded project material

Run `scan` with the project root and run directory. Prefer README, architecture and contributor docs, package metadata, selected docs, then a small number of entry/source files. Do not expand budgets merely because a repository is large.

Inspect `scan.json`. If it contains too little useful material, explain the limitation rather than inventing content.

### 3. Create and validate facts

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

### 4. Edit and validate the script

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

### 5. Resolve local voice

Run `options` and check installed backends. The `fake` backend is for tests only; never present it as a production voice.

If no production local backend is installed, preserve the transcript and ask for approval before installing Kokoro or downloading a named Mandarin voice. Do not begin a download in the same message as the request.

If the user asks to choose a voice, run `preview`, present every generated audio file, and wait for the selection. For dialogue, offer curated complementary pairs.

### 6. Synthesize and export

Run `synthesize` only after facts and script validate. Reuse valid cached WAV segments. If pronunciation changes, regenerate affected segments only.

Run `export` to create a 112 kbps spoken-word MP3 with normalized loudness, title, date, preset, and cover art. If FFmpeg is missing, preserve WAV files and ask before installing it.

After validating the final file, update `latest.txt` and report the absolute MP3 path. In Codex desktop, render the local MP3 so it can be played directly.

## Failure behavior

- Keep every valid upstream artifact after failure.
- Retry only the failed segment.
- Reuse scan and facts after a voice change.
- Reuse scan after a style change; regenerate script and audio.
- Never mark an episode complete until the MP3 exists and metadata can be read.
- State clearly when source material is insufficient, documentation conflicts, a model is missing, or FFmpeg is unavailable.
