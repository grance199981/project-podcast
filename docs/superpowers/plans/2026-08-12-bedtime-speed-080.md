# Bedtime Speed 0.80 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Change the Project Podcast bedtime preset's default narration speed from `0.88` to `0.80`, verify the slower real output, synchronize the installed Skill, and merge the completed feature branch into `main`.

**Architecture:** Keep the existing preset-resolution and synthesis pipeline unchanged; modify only the bedtime preset value and its documented contract. Validate at the unit, full-suite, real-media, installed-copy, and merged-branch boundaries.

**Tech Stack:** Python 3.12, pytest, Kokoro 0.9.4 offline TTS, FFmpeg, Git

---

### Task 1: Change the bedtime default with TDD

**Files:**
- Modify: `tests/test_config.py`
- Modify: `tests/test_skill_contract.py`
- Modify: `skill/project-podcast/scripts/project_podcast/config.py`
- Modify: `skill/project-podcast/SKILL.md`
- Modify: `skill/project-podcast/references/file-formats.md`
- Modify: `README.md`

- [ ] **Step 1: Change tests first to require `0.80`**

```python
def test_bedtime_uses_slower_default_speed():
    assert resolve_config().speed == 0.80
```

Change the Skill contract phrase list from `"0.88"` to `"0.80"`. Leave the tests for non-bedtime `1.0`, explicit `0.75`, and the `0.7–1.2` range unchanged.

- [ ] **Step 2: Run the focused tests and observe the expected failures**

Run:

```powershell
& 'D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe' -m pytest tests/test_config.py::test_bedtime_uses_slower_default_speed tests/test_skill_contract.py::test_skill_explains_subtitle_and_speed_choices -q
```

Expected: both tests fail because the implementation and Skill still contain `0.88`.

- [ ] **Step 3: Apply the minimal implementation and documentation change**

Change the bedtime preset in `config.py` to:

```python
"bedtime": {"content": "auto", "style": "calm", "format": "solo", "speed": 0.80},
```

Replace every bedtime-default `0.88` statement with `0.80` in `SKILL.md`, `references/file-formats.md`, and the development `README.md`. Do not change the other preset speeds or the supported override range.

- [ ] **Step 4: Verify focused and complete tests**

Run:

```powershell
& 'D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe' -m pytest tests/test_config.py tests/test_skill_contract.py -q
& 'D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe' -m pytest -q
& 'D:\Doctor\杂七杂八\.venv_pp312\Scripts\python.exe' -X utf8 'C:\Users\zijia\.codex\skills\.system\skill-creator\scripts\quick_validate.py' 'skill\project-podcast'
```

Expected: all tests pass and the validator prints `Skill is valid!`.

- [ ] **Step 5: Commit the behavior change**

```powershell
git add tests/test_config.py tests/test_skill_contract.py skill/project-podcast/scripts/project_podcast/config.py skill/project-podcast/SKILL.md skill/project-podcast/references/file-formats.md README.md
git commit -m "feat: slow bedtime narration to 0.80"
```

### Task 2: Regenerate and verify the real acceptance sample

**Files:**
- Generated outside Git: `D:\Doctor\杂七杂八\project-podcast-skill\project-podcast\2026-08-12-tiny-weather-cache-subtitled-080\`

- [ ] **Step 1: Synthesize with the resolved bedtime speed**

Run Kokoro with `HF_HUB_OFFLINE=1`, voice `zm_yunyang`, speed `0.80`, and the existing verified Tiny Weather Cache script. Write to the new `subtitled-080` run directory so the earlier `0.88` artifact remains available for comparison.

- [ ] **Step 2: Export and decode the burned-subtitle MP4**

Export `tiny-weather-cache-subtitled-080.mp4` with `--output-format mp4`. Decode it with FFmpeg `-v error -i <mp4> -f null NUL`, inspect metadata with `imageio_ffmpeg`, and extract a frame during a subtitle interval.

Expected: codec `h264`, size `[1280, 720]`, duration greater than `115.08`, zero decode errors, and visible burned subtitles in the extracted frame.

- [ ] **Step 3: Update the local acceptance pointer**

Write `episode.json` with voice `zm_yunyang`, speed `0.80`, measured duration, and final MP4 name. Update `project-podcast/latest.txt` to the absolute new MP4 path.

### Task 3: Synchronize the global install and merge locally

**Files:**
- Synchronize: `skill/project-podcast/` to `C:\Users\zijia\.codex\skills\project-podcast\`
- Merge: `feature/project-podcast-v1` into `main`

- [ ] **Step 1: Synchronize only changed formal Skill files**

Copy the installable Skill contents to the existing global directory. Exclude model weights, tests, development docs, worktree metadata, previews, generated media, `.pyc`, and `__pycache__`.

- [ ] **Step 2: Verify the installed copy**

Run official `quick_validate.py` against the installed directory. Compare recursive SHA-256 manifests of the source and installed Skill, excluding only `.pyc` and `__pycache__`.

Expected: `Skill is valid!`, equal file counts, and zero hash differences.

- [ ] **Step 3: Merge into `main` from the main repository checkout**

Confirm both the feature worktree and main checkout are clean. From `D:\Doctor\杂七杂八\project-podcast-skill`, checkout `main` and run:

```powershell
git merge feature/project-podcast-v1
```

Do not run `git pull` because this repository may have no remote and the requested operation is local-only.

- [ ] **Step 4: Reinstall the merged source and verify on `main`**

Install from `D:\Doctor\杂七杂八\project-podcast-skill\skill\project-podcast`, repeat SHA-256 comparison, then run the complete pytest suite and official Skill validator from the merged `main` checkout.

Expected: tests pass, `Skill is valid!`, and installed hashes match merged source.

- [ ] **Step 5: Clean up the merged feature worktree and branch**

Only after the merged verification passes, run from the main checkout:

```powershell
git worktree remove 'D:\Doctor\杂七杂八\project-podcast-skill\.worktrees\project-podcast-v1'
git worktree prune
git branch -d feature/project-podcast-v1
```

Report the `main` HEAD commit, test count, installed Skill path, and final MP4 path.
