# Project Podcast GitHub Publication Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the Project Podcast Skill repository safe and understandable for public GitHub publication with equivalent English and Simplified Chinese documentation.

**Architecture:** Treat public documentation as an executable contract. Add focused pytest assertions first, then replace the development-oriented README with a human-facing English guide, add a structurally equivalent Chinese guide, repair the UTF-8 Skill contract, and document third-party runtime licenses. Keep runtime models and generated media outside Git and verify the globally installed Skill from the validated source tree.

**Tech Stack:** Markdown, Python 3.12, pytest, Codex Skills, PowerShell, Git, SHA-256 manifests.

---

## File map

- Create `README.zh-CN.md`: complete Simplified Chinese counterpart to the default English README.
- Replace `README.md`: public English GitHub landing page.
- Create `THIRD_PARTY_NOTICES.md`: runtime and model license/source inventory.
- Modify `.gitignore`: explicit publication exclusions for models, previews, generated media, caches, worktrees, and local environments.
- Modify `skill/project-podcast/SKILL.md`: repair mojibake, tighten trigger-only frontmatter, and retain the approved behavior contract.
- Create `tests/test_publication_docs.py`: bilingual documentation, publication safety, and cross-document consistency contracts.
- Modify `tests/test_skill_contract.py`: readable UTF-8 and Skill discovery assertions.

## Batch 1: Public documentation contract

### Task 1: Add failing bilingual README and release-safety tests

**Files:**
- Create: `tests/test_publication_docs.py`
- Modify: `tests/test_skill_contract.py`

- [ ] **Step 1: Add the bilingual README existence, language-link, and section tests**

Create `tests/test_publication_docs.py` with helpers that load repository files as UTF-8 and these contracts:

```python
from pathlib import Path


ROOT = Path(__file__).parents[1]
ENGLISH = ROOT / "README.md"
CHINESE = ROOT / "README.zh-CN.md"
NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_bilingual_readmes_exist_and_link_to_each_other():
    assert ENGLISH.is_file()
    assert CHINESE.is_file()
    assert "README.zh-CN.md" in _text(ENGLISH)
    assert "README.md" in _text(CHINESE)


def test_both_readmes_cover_public_user_workflow():
    english = _text(ENGLISH)
    chinese = _text(CHINESE)
    for phrase in (
        "Quick start",
        "Speech strategies",
        "Privacy",
        "Installation",
        "Troubleshooting",
        "THIRD_PARTY_NOTICES.md",
    ):
        assert phrase in english
    for phrase in (
        "快速开始",
        "语音策略",
        "隐私",
        "安装",
        "故障排查",
        "THIRD_PARTY_NOTICES.md",
    ):
        assert phrase in chinese
```

- [ ] **Step 2: Add strategy, installation, privacy, and platform contracts**

Append:

```python
def test_both_readmes_expose_choices_and_safe_installation():
    for document in (_text(ENGLISH), _text(CHINESE)):
        for strategy in ("auto", "melo-mixed", "kokoro-bilingual", "kokoro-zh"):
            assert f"`{strategy}`" in document
        for phrase in (
            "%LOCALAPPDATA%\\ProjectPodcast",
            "skill/project-podcast",
            ".podcastignore",
            "MP3",
            "MP4",
            "0.80",
        ):
            assert phrase in document
        assert "C:\\Users\\zijia" not in document
        assert "D:\\Doctor" not in document


def test_readmes_state_windows_first_and_no_silent_cloud_fallback():
    english = _text(ENGLISH)
    chinese = _text(CHINESE)
    assert "Windows-first" in english
    assert "no silent fallback" in english.lower()
    assert "Windows 优先" in chinese
    assert "不会静默" in chinese
```

- [ ] **Step 3: Add third-party notice and `.gitignore` contracts**

Append:

```python
def test_third_party_notices_name_runtime_models_and_license_boundary():
    text = _text(NOTICES)
    for phrase in (
        "hexgrad/Kokoro-82M",
        "myshell-ai/MeloTTS-Chinese",
        "google-bert/bert-base-multilingual-uncased",
        "FFmpeg",
        "MIT",
        "Apache-2.0",
    ):
        assert phrase in text
    assert "retain their own licenses" in text


def test_gitignore_explicitly_excludes_publication_artifacts():
    text = _text(ROOT / ".gitignore")
    for pattern in (
        ".models/",
        "voice-previews/",
        "*.wav",
        "*.mp3",
        "*.mp4",
        "captions.srt",
    ):
        assert pattern in text
```

- [ ] **Step 4: Tighten the Skill discovery and UTF-8 tests**

In `tests/test_skill_contract.py`, replace the narrow mojibake check with:

```python
def test_skill_is_readable_utf8_and_uses_trigger_only_description():
    text = SKILL.read_text(encoding="utf-8")
    frontmatter = yaml.safe_load(text.split("---", 2)[1])
    assert frontmatter["description"].startswith("Use when ")
    assert "export" not in frontmatter["description"].lower()
    for phrase in (
        "先提醒用户拥有选择权",
        "睡前了解（默认）",
        "不得自动切换到云端",
        "所有项目复用",
    ):
        assert phrase in text
    for broken in ("鍏", "鐫", "涓嶅", "鈫", "脳"):
        assert broken not in text
```

- [ ] **Step 5: Run the focused tests and verify RED**

Run:

```powershell
$env:PYTHONPATH='skill\project-podcast\scripts'
python -m pytest tests\test_publication_docs.py tests\test_skill_contract.py -q
```

Expected: failures because `README.zh-CN.md` and `THIRD_PARTY_NOTICES.md` do not exist, the current README lacks the public sections, `.gitignore` lacks explicit media/model patterns, and `SKILL.md` contains mojibake.

- [ ] **Step 6: Commit the RED contract**

```powershell
git add tests/test_publication_docs.py tests/test_skill_contract.py
git commit -m "test: define public documentation contract"
```

## Batch 2: Bilingual GitHub landing pages

### Task 2: Write the English default README

**Files:**
- Replace: `README.md`
- Test: `tests/test_publication_docs.py`

- [ ] **Step 1: Replace the README with the approved public structure**

Write `README.md` in concise technical English with this exact section order:

```markdown
# Project Podcast Skill

[简体中文](README.zh-CN.md) | English

> Turn a private local software project into a grounded podcast you can carry on your phone.

## Why Project Podcast
## What it produces
## Key features
## Program presets
## Speech strategies
## Privacy
## Requirements
## Installation
## Runtime and model setup
## Quick start
## Voice previews
## Configuration
## Generated files
## CLI reference
## Troubleshooting
## Development
## Limitations and roadmap
## License and third-party components
```

The content must state:

- local-first behavior and bounded README-led evidence scanning;
- five presets and the user's right to override content/style/format/voice/speed/output;
- MP3 default and explicit burned-subtitle MP4 behavior;
- the four strategy rows and their trade-offs from the approved spec;
- Windows-first status and unverified Linux/macOS end-to-end support;
- a clone-and-copy PowerShell installation using `$env:USERPROFILE` and `Copy-Item`;
- separate Skill, dependency, and model installation boundaries;
- model destinations under `%LOCALAPPDATA%\ProjectPodcast`;
- natural-language examples and diagnostic CLI examples;
- `.project-podcast.yml`, `.podcast-pronunciations.yml`, and `.podcastignore` examples;
- no silent engine/cloud fallback;
- links to `LICENSE` and `THIRD_PARTY_NOTICES.md`.

- [ ] **Step 2: Run the English-specific tests**

Run:

```powershell
python -m pytest tests\test_publication_docs.py -q
```

Expected: English assertions pass; Chinese README and notice assertions still fail.

### Task 3: Write the complete Chinese README

**Files:**
- Create: `README.zh-CN.md`
- Test: `tests/test_publication_docs.py`

- [ ] **Step 1: Create a section-equivalent Simplified Chinese guide**

Use the same order and facts as `README.md`, translated under these headings:

```markdown
# Project Podcast Skill

简体中文 | [English](README.md)

> 把本地未公开的软件项目变成一档有依据、可以带到手机上随时收听的语音博客。

## 为什么做 Project Podcast
## 它会生成什么
## 核心能力
## 节目预设
## 语音策略
## 隐私
## 环境要求
## 安装
## 运行时与模型设置
## 快速开始
## 音色试听
## 配置
## 生成文件
## CLI 参考
## 故障排查
## 开发
## 当前限制与路线图
## 许可证与第三方组件
```

Do not translate command names, paths, configuration keys, model repositories, revisions, or voice IDs. Preserve the same caveats, sizes, defaults, and approval boundaries as the English README.

- [ ] **Step 2: Run bilingual documentation tests**

Run:

```powershell
python -m pytest tests\test_publication_docs.py -q
```

Expected: README assertions pass; only `.gitignore`, notices, or Skill-cleanup assertions remain red.

- [ ] **Step 3: Commit the bilingual landing pages**

```powershell
git add README.md README.zh-CN.md
git commit -m "docs: add bilingual GitHub guides"
```

Checkpoint: report README section parity and focused test status before Batch 3.

## Batch 3: Publication safety and license boundary

### Task 4: Add explicit ignore rules and third-party notices

**Files:**
- Modify: `.gitignore`
- Create: `THIRD_PARTY_NOTICES.md`
- Test: `tests/test_publication_docs.py`

- [ ] **Step 1: Extend `.gitignore` without deleting local files**

Append grouped rules:

```gitignore
# Local speech models and reusable previews
.models/
voice-previews/

# Generated podcast media and subtitle artifacts
*.wav
*.mp3
*.mp4
captions.srt
latest.txt

# Current-user runtime exports must never be vendored
ProjectPodcast/
```

Retain the existing `/project-podcast/` run-output rule, build rules, test caches, environments, and worktree exclusion. Do not remove `.models/` or `voice-previews/` from disk.

- [ ] **Step 2: Create `THIRD_PARTY_NOTICES.md`**

Use a table with columns `Component`, `Purpose`, `Pinned source/version`, `License`, and `Installed by this repository?`. Include:

- repository code: MIT, distributed by this repository;
- Kokoro package and `hexgrad/Kokoro-82M`: pinned/runtime-resolved source, Apache-2.0 as recorded by setup metadata;
- MeloTTS commit `abf885acf7c8322af07e6584099748cba09e3909`: MIT;
- `myshell-ai/MeloTTS-Chinese` revision `af5d207a364ea4208c6f589c89f57f88414bdd16`: MIT;
- `google-bert/bert-base-multilingual-uncased` revision `d11aae01352cff41b1deab96882a87b9e4d13862`: Apache-2.0;
- FFmpeg/imageio-ffmpeg: identify that FFmpeg license depends on the bundled build configuration and link to upstream notices;
- Python packages: state that transitive packages retain their own licenses and are installed only after approval.

End with: “Third-party packages and model weights are not relicensed under this repository's MIT license; they retain their own licenses and terms.”

- [ ] **Step 3: Run focused tests and verify GREEN for publication files**

Run:

```powershell
python -m pytest tests\test_publication_docs.py -q
```

Expected: all publication-document tests pass.

- [ ] **Step 4: Commit publication safety files**

```powershell
git add .gitignore THIRD_PARTY_NOTICES.md tests/test_publication_docs.py
git commit -m "docs: add publication safety notices"
```

## Batch 4: Repair and verify the Skill contract

### Task 5: Restore readable UTF-8 Skill instructions

**Files:**
- Modify: `skill/project-podcast/SKILL.md`
- Test: `tests/test_skill_contract.py`

- [ ] **Step 1: Establish a skill-application baseline**

Use the existing real failure as the RED baseline: without readable instructions, a fresh agent misinterpreted “项目播客” as a text answer and did not deliver the required audio file. Record this behavior in the commit context; do not add session-specific narrative to `SKILL.md`.

- [ ] **Step 2: Replace the frontmatter description**

Use trigger-only discovery text:

```yaml
---
name: project-podcast
description: Use when a user wants to listen to, narrate, explain, summarize, subtitle, or create a podcast from a local software repository, README.md, project documentation, or source tree.
---
```

- [ ] **Step 3: Repair every mojibake sequence without changing behavior**

Restore these contract concepts in readable UTF-8:

- “先提醒用户拥有选择权；只有用户没有明确指定某个维度时，才使用默认值。”
- the default “睡前了解” statement, 8–30 minute range, local Yunyang voice, and choice reminder;
- local processing, burned subtitles, voice preview, and no-cloud-fallback statements;
- five Chinese preset labels;
- readable arrows in precedence order;
- evidence qualifiers, example script text, duration range, 1280×720 output, and remaining Chinese phrases.

Do not alter strategy names, voice IDs, command names, privacy exclusions, approval boundaries, or failure semantics.

- [ ] **Step 4: Run focused Skill tests**

Run:

```powershell
python -m pytest tests\test_skill_contract.py tests\test_publication_docs.py -q
```

Expected: all tests pass.

- [ ] **Step 5: Run official Skill validation**

Run:

```powershell
$env:PYTHONUTF8='1'
python "$env:USERPROFILE\.codex\skills\.system\skill-creator\scripts\quick_validate.py" skill\project-podcast
```

Expected: `Skill is valid!`

- [ ] **Step 6: Commit the repaired Skill**

```powershell
git add skill/project-podcast/SKILL.md tests/test_skill_contract.py
git commit -m "docs: restore readable project podcast skill"
```

Checkpoint: report Skill validation and explain that behavior was preserved while encoding was repaired.

## Batch 5: Full release audit and global synchronization

### Task 6: Verify the public repository and installed Skill

**Files:**
- Verify: all tracked repository files
- Sync after validation: `%USERPROFILE%\.codex\skills\project-podcast\`

- [ ] **Step 1: Run the complete suite**

Run:

```powershell
$env:PYTHONPATH='skill\project-podcast\scripts'
python -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 2: Scan tracked files for publication hazards**

Run a PowerShell loop over `git ls-files` and fail when a tracked text file contains `C:\Users\zijia`, `D:\Doctor`, a secret-like assignment, or a tracked binary/media/model extension. Exclude deliberate secret-like test fixture strings from the assignment check but not absolute paths.

Expected: zero hazards. Verify no tracked file has an extension `.wav`, `.mp3`, `.mp4`, `.pth`, `.pt`, `.bin`, `.onnx`, or `.safetensors`.

- [ ] **Step 3: Check documentation parity and repository status**

Verify both README files contain all four strategies, five presets, MP3/MP4, `0.80`, the shared runtime root, privacy rules, installation, troubleshooting, development, and notice links. Confirm `.models/` and `voice-previews/` are ignored and still exist locally if they existed before.

- [ ] **Step 4: Synchronize the validated Skill globally**

Compare sorted relative-path SHA-256 manifests for `skill/project-podcast` and `%USERPROFILE%\.codex\skills\project-podcast`, excluding `__pycache__`. Copy only source files into the installed Skill directory; do not touch `%LOCALAPPDATA%\ProjectPodcast` models, runtimes, or previews.

- [ ] **Step 5: Validate the installed Skill and manifests**

Run the official validator on the installed path with `PYTHONUTF8=1`, run installed `runtime-status`, and require zero SHA-256 differences between source and installed formal files.

- [ ] **Step 6: Commit any final consistency correction**

If verification required a consistency correction in the publication files, stage only the known publication paths and commit the correction:

```powershell
git add README.md README.zh-CN.md THIRD_PARTY_NOTICES.md .gitignore skill/project-podcast/SKILL.md tests/test_publication_docs.py tests/test_skill_contract.py
git commit -m "docs: finalize GitHub publication guide"
```

If no correction was required, do not create an empty commit.

- [ ] **Step 7: Report the publication-ready boundary**

Report:

- English and Chinese README paths;
- test count and Skill validation result;
- publication hazard scan result;
- global source/installed manifest equality;
- the latest commit;
- that no remote, GitHub repository, push, release, or media upload was performed.

## Final verification checklist

- [ ] `README.md` is complete English documentation and links to Chinese.
- [ ] `README.zh-CN.md` is complete Chinese documentation and links to English.
- [ ] Both documents describe identical defaults, strategies, approvals, model destinations, privacy boundaries, and limitations.
- [ ] `THIRD_PARTY_NOTICES.md` distinguishes repository MIT code from third-party packages and models.
- [ ] `.gitignore` explicitly protects models, previews, generated media, subtitles, and runtime exports.
- [ ] `SKILL.md` is valid UTF-8, has trigger-only discovery text, and contains no mojibake.
- [ ] The complete test suite passes.
- [ ] Official validation passes for source and globally installed Skill.
- [ ] No tracked local path, model, media file, runtime, secret, or private project artifact exists.
- [ ] No external GitHub action has been taken without a separate explicit request.
