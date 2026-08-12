# Project Podcast GitHub Publication Design

**Date:** 2026-08-12  
**Status:** Approved design, awaiting written-spec review

## Goal

Prepare `project-podcast-skill` for a public GitHub repository with complete, maintainable English and Simplified Chinese documentation. The repository must explain installation, privacy, local runtime behavior, speech choices, model approvals, outputs, limitations, and development workflow without publishing local models, generated media, machine-specific paths, or private project material.

## Audience and positioning

The primary audience is a Codex user who wants to turn a local software repository—especially its `README.md`—into a grounded podcast that can be copied to a phone. The public positioning is:

- local-first and privacy-conscious;
- README-led but evidence-checked against a bounded file set;
- capable of phone-friendly MP3 and burned-subtitle MP4 output;
- Windows-first, with native Windows smoke tests completed;
- explicit that Linux and macOS have not yet received equivalent end-to-end validation.

Documentation must distinguish verified behavior from planned work and must not imply that cloud TTS, automatic phone delivery, voice cloning, or universal cross-platform support already exists.

## Documentation layout

### Default English README

`README.md` is the GitHub default landing page. It contains the complete English documentation and links to `README.zh-CN.md` at the top.

### Complete Chinese README

`README.zh-CN.md` mirrors the English README section-for-section and links back to `README.md`. Commands, filenames, configuration keys, model revisions, and numeric values remain identical across both documents.

### Required sections

Both READMEs contain:

1. language switch and concise project summary;
2. privacy-first promise and local/cloud boundary;
3. feature list and supported output formats;
4. five program presets and advanced controls;
5. Chinese and bilingual speech-routing comparison;
6. prerequisites and supported platform statement;
7. Skill installation from a cloned repository;
8. shared current-user runtime setup and approval gates;
9. quick-start natural-language examples;
10. direct CLI examples for diagnostics and advanced use;
11. `.project-podcast.yml` and pronunciation configuration;
12. generated artifact and cache layout;
13. model sources, approximate sizes, licenses, and destinations;
14. privacy exclusions and `.podcastignore` behavior;
15. troubleshooting guidance;
16. development, testing, Skill validation, and contribution workflow;
17. limitations, roadmap, project license, and third-party notice link.

The README should be detailed but task-oriented. It must not duplicate the full agent workflow from `SKILL.md` or include internal development history.

## Installation contract

The public installation path is a local clone followed by copying `skill/project-podcast` into the current user's Codex Skill directory. Examples must be safe PowerShell commands and must not contain the author's machine paths.

The README explains that installing the Skill and installing speech runtimes are separate operations:

- the repository development environment uses Python 3.11+;
- the shared Kokoro production runtime uses the existing setup command and Python 3.12-compatible packages;
- the shared MeloTTS runtime uses an isolated Python 3.9 environment;
- dependency installation and model download require separate explicit approvals;
- all shared assets live under `%LOCALAPPDATA%\ProjectPodcast` and are reused by every local project;
- no project-local dependency installation is used as a fallback.

The documentation must not instruct users to download model files manually into arbitrary directories when the approval-gated setup command is available.

## Speech and output choices

The READMEs describe the user’s right to choose every relevant dimension. Defaults reduce setup friction but do not remove choice.

Speech strategies:

| Strategy | Default use | Behavior | Trade-off |
|---|---|---|---|
| `auto` | General use | Pure Chinese uses Kokoro; mixed Chinese-English uses MeloTTS | Requires the selected engine to be ready |
| `melo-mixed` | Same-voice bilingual speech | One MeloTTS `ZH` voice handles Chinese and English | Smooth continuity; English is below dedicated English Kokoro |
| `kokoro-bilingual` | Maximum English clarity | Switches between Chinese and English Kokoro voices | Slight voice/accent change at language boundaries |
| `kokoro-zh` | Pure Chinese | Kokoro Mandarin voice | Not intended for mixed English phrases |

The default bedtime preset uses speed `0.80`; other presets use `1.0`; explicit overrides accept `0.7`–`1.2`. The default final output is one MP3. An explicit subtitle or video request produces one H.264/AAC MP4 with burned subtitles as the user-facing file.

No engine, model, cloud provider, or output mode may be selected through silent fallback.

## Privacy and publication safety

The repository must not publish:

- `.models/`, `voice-previews/`, current-user runtimes, or Hugging Face caches;
- generated `project-podcast/` episode directories, WAV/MP3/MP4 files, or subtitle artifacts;
- local worktrees, test caches, build output, virtual environments, or coverage output;
- absolute paths containing local usernames or private research directories;
- README contents, scripts, facts, or media from private example projects.

`.gitignore` will explicitly cover these categories even if some are already excluded indirectly. Existing untracked local files remain untouched.

The README privacy section must explain the bounded scanner, `.podcastignore`, secret-like content validation, and the rule that a local failure stops rather than uploading content or falling back to cloud TTS.

## Skill cleanup

`skill/project-podcast/SKILL.md` currently contains mojibake in several Chinese sentences. The cleanup will restore readable UTF-8 text without changing the approved product behavior. Its frontmatter description will be reviewed against Skill discovery guidance: it must begin with `Use when`, describe trigger conditions rather than summarize the workflow, and remain concise.

The Skill remains the authoritative agent execution contract. Public READMEs remain human-facing setup and usage documentation. Shared facts such as defaults, strategy names, model destinations, and privacy rules must agree across both layers.

## Third-party notices

Add `THIRD_PARTY_NOTICES.md` with a concise inventory of runtime components and models. It must state that the repository code is MIT-licensed but third-party packages and model weights retain their own licenses.

At minimum, document:

- Kokoro and `hexgrad/Kokoro-82M`;
- MeloTTS and `myshell-ai/MeloTTS-Chinese`;
- `google-bert/bert-base-multilingual-uncased`;
- FFmpeg distribution used through `imageio-ffmpeg`;
- major Python runtime dependencies whose licenses are not granted by the repository MIT license.

Model revisions, approximate download sizes, destinations, and license identifiers must match the setup manifests in code. Notices should link to upstream project or model pages without copying upstream license texts into the repository unless legally required.

## Testing and acceptance

Documentation changes use repository tests as executable contracts. Before editing the Skill or READMEs, add failing assertions for:

- both README files existing and linking to each other;
- the English README being the default `README.md`;
- required sections and four speech strategies appearing in both languages;
- safe clone/copy installation instructions with no author-specific absolute path;
- privacy, approval-gate, output, platform, and third-party license statements;
- `.gitignore` covering local model, preview, episode, cache, and media artifacts;
- `SKILL.md` containing readable UTF-8 Chinese and a trigger-only `Use when` description;
- critical defaults matching between README, Skill, and configuration code.

Final acceptance requires:

1. the complete pytest suite passes;
2. official Skill validation passes with UTF-8 mode enabled on Windows;
3. a tracked-file scan finds no local absolute paths or secret-like assignments outside deliberate test fixtures;
4. no tracked file exceeds the agreed source/documentation size threshold;
5. Git status contains only the pre-existing untracked local model and preview directories plus the intended documentation changes before commit;
6. the validated Skill source is synchronized to the current user's global installation and source/destination SHA-256 manifests match.

## Git and release boundary

All repository edits are committed on `main` for traceability because the user has already requested local integration. This task does not create a GitHub repository, configure a remote, push commits, publish a release, upload example media, or choose a public repository name. Those are separate external actions requiring explicit user direction.
