# Bilingual TTS Routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make MeloTTS the local same-voice default for Chinese-English podcast scripts while preserving pure-Chinese Kokoro and offering an explicit Kokoro bilingual high-English-clarity mode.

**Architecture:** Add a pure language-analysis and strategy-resolution layer before synthesis. Keep each engine behind `TTSBackend`; run MeloTTS in a separate current-user environment, and implement Kokoro bilingual synthesis as a composite backend that splits natural-language spans and joins their WAV output. Preserve original display text for subtitles and include every routing input in segment cache keys.

**Tech Stack:** Python 3.11+ core helpers, pytest, Kokoro 0.9.4, MeloTTS 0.1.2, Hugging Face model caches, NumPy, soundfile, FFmpeg, Windows current-user shared runtime.

---

## File map

- Create `skill/project-podcast/scripts/project_podcast/language.py`: deterministic `zh`/`en`/`mixed-zh-en` analysis and bilingual span splitting.
- Create `skill/project-podcast/scripts/project_podcast/routing.py`: strategy enum, precedence, and backend/voice selection.
- Create `skill/project-podcast/scripts/project_podcast/tts/melo.py`: offline MeloTTS adapter.
- Create `skill/project-podcast/scripts/melo_runtime_worker.py`: isolated Python 3.9 worker that loads only the approved mixed-language frontend and local model files.
- Create `skill/project-podcast/scripts/project_podcast/tts/kokoro_bilingual.py`: composite Chinese/English Kokoro adapter and WAV stitching.
- Create `skill/project-podcast/scripts/project_podcast/melo_setup.py`: approval-gated Melo environment/model setup.
- Create `skill/project-podcast/scripts/melo-runtime-requirements.txt`: pinned Melo dependency entry point.
- Modify `models.py`, `config.py`, `segmenter.py`, `cli.py`, `tts/__init__.py`, `tts/kokoro.py`, `runtime_paths.py`, and `runtime_status.py` only for their existing responsibilities.
- Add focused tests in `tests/test_language.py`, `tests/test_routing.py`, `tests/test_melo_tts.py`, `tests/test_kokoro_bilingual.py`, and `tests/test_melo_runtime.py`; extend existing CLI, config, segmenter, runtime, and Skill contract tests.
- Modify `skill/project-podcast/SKILL.md`, `skill/project-podcast/references/file-formats.md`, and `README.md` to document the user choice and runtime dependencies.

## Batch 1: Pure language analysis and routing

### Task 1: Language profiles and natural spans

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/language.py`
- Create: `tests/test_language.py`

- [ ] **Step 1: Write failing classification tests**

```python
from project_podcast.language import LanguageProfile, analyze_language, split_language_spans


def test_language_profiles_cover_chinese_english_and_mixed():
    assert analyze_language("这是项目说明。").profile is LanguageProfile.ZH
    assert analyze_language("This is the project overview.").profile is LanguageProfile.EN
    result = analyze_language("这个模块使用 Temporal Query 处理事件。")
    assert result.profile is LanguageProfile.MIXED_ZH_EN
    assert "Temporal Query" in result.english_terms


def test_url_and_extension_do_not_trigger_mixed_by_themselves():
    assert analyze_language("访问 https://example.com/readme.md 查看说明。").profile is LanguageProfile.ZH


def test_split_keeps_english_phrases_together():
    spans = split_language_spans("我们使用 OverLock Spiking Transformer 处理数据。")
    assert [(item.language.value, item.text) for item in spans] == [
        ("zh", "我们使用 "),
        ("en", "OverLock Spiking Transformer"),
        ("zh", " 处理数据。"),
    ]
```

- [ ] **Step 2: Run the tests and verify the missing-module failure**

Run: `python -m pytest tests/test_language.py -q`

Expected: collection fails because `project_podcast.language` does not exist.

- [ ] **Step 3: Implement immutable analysis results and deterministic regex rules**

```python
class LanguageProfile(str, Enum):
    ZH = "zh"
    EN = "en"
    MIXED_ZH_EN = "mixed-zh-en"


@dataclass(frozen=True)
class LanguageAnalysis:
    profile: LanguageProfile
    english_terms: tuple[str, ...]
    has_han: bool


@dataclass(frozen=True)
class LanguageSpan:
    language: LanguageProfile
    text: str
```

Use one English-token expression that accepts `OverLock`, `Q/K/V`, `API`, hyphenated English, and multiword English phrases. Mask `https://...`, Windows/POSIX paths, and bare extensions before classification. Merge adjacent spans with the same language and attach whitespace/punctuation to the neighboring natural phrase.

- [ ] **Step 4: Run focused tests**

Run: `python -m pytest tests/test_language.py -q`

Expected: all tests pass.

- [ ] **Step 5: Commit Batch 1a**

```powershell
git add skill/project-podcast/scripts/project_podcast/language.py tests/test_language.py
git commit -m "feat: classify bilingual podcast text"
```

### Task 2: Strategy precedence and configuration

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/models.py`
- Modify: `skill/project-podcast/scripts/project_podcast/config.py`
- Create: `skill/project-podcast/scripts/project_podcast/routing.py`
- Create: `tests/test_routing.py`
- Modify: `tests/test_config.py`

- [ ] **Step 1: Write failing precedence tests**

```python
from project_podcast.language import LanguageProfile
from project_podcast.routing import SpeechStrategy, resolve_speech_route


def test_auto_routes_mixed_to_melo_and_chinese_to_kokoro():
    assert resolve_speech_route(SpeechStrategy.AUTO, LanguageProfile.MIXED_ZH_EN).backend == "melo"
    assert resolve_speech_route(SpeechStrategy.AUTO, LanguageProfile.ZH).backend == "kokoro"


def test_explicit_kokoro_bilingual_overrides_mixed_default():
    route = resolve_speech_route(SpeechStrategy.KOKORO_BILINGUAL, LanguageProfile.MIXED_ZH_EN)
    assert route.backend == "kokoro-bilingual"
    assert route.zh_voice == "zm_yunyang"
    assert route.en_voice == "af_heart"
```

Extend `test_config.py` to assert `speech_strategy == "auto"`, reject unknown strategies, and prove request overrides project and user configuration.

- [ ] **Step 2: Run focused tests and verify failures**

Run: `python -m pytest tests/test_routing.py tests/test_config.py -q`

Expected: failures for missing strategy fields and routing module.

- [ ] **Step 3: Add the route types and resolver**

```python
class SpeechStrategy(str, Enum):
    AUTO = "auto"
    MELO_MIXED = "melo-mixed"
    KOKORO_BILINGUAL = "kokoro-bilingual"
    KOKORO_ZH = "kokoro-zh"


@dataclass(frozen=True)
class SpeechRoute:
    strategy: SpeechStrategy
    backend: str
    voice: str | None
    zh_voice: str | None
    en_voice: str | None
```

Add `speech_strategy`, `english_voice`, and `melo_voice` to `ResolvedConfig`. Keep the existing merge order unchanged so request configuration remains last. Route `AUTO + MIXED_ZH_EN` to `melo`, `AUTO + ZH` to `kokoro`, explicit bilingual to `kokoro-bilingual`, and explicit pure Chinese to `kokoro`.

- [ ] **Step 4: Run focused tests**

Run: `python -m pytest tests/test_routing.py tests/test_config.py -q`

Expected: all tests pass.

- [ ] **Step 5: Commit Batch 1b and report checkpoint**

```powershell
git add skill/project-podcast/scripts/project_podcast/models.py skill/project-podcast/scripts/project_podcast/config.py skill/project-podcast/scripts/project_podcast/routing.py tests/test_routing.py tests/test_config.py
git commit -m "feat: route podcast speech strategies"
```

Checkpoint: run `python -m pytest tests/test_language.py tests/test_routing.py tests/test_config.py -q` and report results before Batch 2.

## Batch 2: Synthesis metadata and Kokoro bilingual mode

### Task 3: Cache and manifest language metadata

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/models.py`
- Modify: `skill/project-podcast/scripts/project_podcast/segmenter.py`
- Modify: `skill/project-podcast/scripts/project_podcast/cli.py`
- Modify: `tests/test_segmenter.py`
- Modify: `tests/test_cli_e2e.py`

- [ ] **Step 1: Write failing cache and subtitle-preservation tests**

```python
def test_cache_key_changes_with_strategy_and_language_profile():
    first = segment_script(SCRIPT, speech_strategy="melo-mixed", language_profile="mixed-zh-en")
    second = segment_script(SCRIPT, speech_strategy="kokoro-bilingual", language_profile="mixed-zh-en")
    assert first[0].cache_key != second[0].cache_key


def test_display_text_is_not_replaced_by_engine_input():
    [segment] = segment_script(
        [{"speaker": "narrator", "text": "使用 Temporal Query。"}],
        speech_strategy="melo-mixed",
        language_profile="mixed-zh-en",
    )
    assert segment.display_text == "使用 Temporal Query。"
```

Add a CLI assertion that `synthesis.json` records `requested_strategy`, `resolved_strategy`, `language_profile`, and `route_reason`.

- [ ] **Step 2: Run tests and verify missing-argument/manifest failures**

Run: `python -m pytest tests/test_segmenter.py tests/test_cli_e2e.py -q`

Expected: new assertions fail while existing behavior remains green.

- [ ] **Step 3: Add routing fields to cache payload and synthesis manifest**

Keep `display_text` untouched. Analyze the whole script after validation, resolve one episode route, pass the language profile and strategy into `segment_script`, and add them to `_cache_key`. Add CLI arguments `--speech-strategy`, `--english-voice`, and `--melo-voice`; retain `--backend` for explicit low-level compatibility during this release.

- [ ] **Step 4: Run focused tests**

Run: `python -m pytest tests/test_segmenter.py tests/test_cli_e2e.py -q`

Expected: all tests pass.

- [ ] **Step 5: Commit metadata changes**

```powershell
git add skill/project-podcast/scripts/project_podcast/models.py skill/project-podcast/scripts/project_podcast/segmenter.py skill/project-podcast/scripts/project_podcast/cli.py tests/test_segmenter.py tests/test_cli_e2e.py
git commit -m "feat: record bilingual synthesis routing"
```

### Task 4: Offline Kokoro English and composite stitching

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/tts/kokoro.py`
- Create: `skill/project-podcast/scripts/project_podcast/tts/kokoro_bilingual.py`
- Modify: `skill/project-podcast/scripts/project_podcast/tts/__init__.py`
- Create: `tests/test_kokoro_bilingual.py`
- Modify: `tests/test_tts.py`

- [ ] **Step 1: Write failing composite-backend tests with fake pipelines**

```python
def test_bilingual_backend_sends_phrases_to_matching_pipeline(tmp_path):
    zh = RecordingBackend(24000)
    en = RecordingBackend(24000)
    backend = KokoroBilingualBackend(zh_backend=zh, en_backend=en)
    output = backend.synthesize("使用 Temporal Query 处理数据。", "zm_yunyang|af_heart", tmp_path / "out.wav")
    assert zh.texts == ["使用 ", " 处理数据。"]
    assert en.texts == ["Temporal Query"]
    assert validate_wav(output).ok


def test_bilingual_backend_never_initializes_an_online_g2p(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    backend = make_fake_bilingual_backend()
    backend.synthesize("查询 Q/K/V。", "zm_yunyang|af_heart", tmp_path / "out.wav")
    assert backend.network_attempts == []
```

- [ ] **Step 2: Run tests and verify missing composite backend**

Run: `python -m pytest tests/test_kokoro_bilingual.py tests/test_tts.py -q`

Expected: collection fails for the missing module/class.

- [ ] **Step 3: Generalize Kokoro pipeline construction**

Allow `KokoroBackend(language="zh")` and `KokoroBackend(language="en")`. The English instance uses `lang_code="a"`, lists `af_heart` plus any later installed official English voices, and constructs only under forced offline environment variables. If the required English frontend or voice is missing, raise an actionable error instead of letting Misaki install spaCy data.

- [ ] **Step 4: Implement the composite backend**

Split with `split_language_spans`, synthesize each non-empty span into an internal WAV, resample only when rates differ, insert a deterministic 60 ms pause at language boundaries, peak-normalize the concatenated float array, and write one valid WAV. Always clean only backend-owned temporary files after a successful join.

- [ ] **Step 5: Run focused and regression tests**

Run: `python -m pytest tests/test_kokoro_bilingual.py tests/test_tts.py tests/test_audio.py -q`

Expected: all tests pass and no network process is started.

- [ ] **Step 6: Commit Batch 2 and report checkpoint**

```powershell
git add skill/project-podcast/scripts/project_podcast/tts/kokoro.py skill/project-podcast/scripts/project_podcast/tts/kokoro_bilingual.py skill/project-podcast/scripts/project_podcast/tts/__init__.py tests/test_kokoro_bilingual.py tests/test_tts.py
git commit -m "feat: synthesize bilingual Kokoro spans"
```

Checkpoint: report code-test results. Before real English Kokoro synthesis, request model approval for official `af_heart.pt` from `hexgrad/Kokoro-82M`, approximately 523 KB, Apache-2.0, stored under `%LOCALAPPDATA%\ProjectPodcast\models\huggingface`.

## Batch 3: Separate MeloTTS shared runtime

### Task 5: Multi-engine runtime status

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/runtime_paths.py`
- Modify: `skill/project-podcast/scripts/project_podcast/runtime_status.py`
- Modify: `tests/test_runtime_paths.py`
- Modify: `tests/test_runtime_status.py`

- [ ] **Step 1: Write failing layout and independent-status tests**

```python
def test_layout_separates_kokoro_and_melo_runtime(tmp_path):
    layout = RuntimeLayout.from_root(tmp_path)
    assert layout.kokoro_runtime == tmp_path / "runtimes" / "kokoro"
    assert layout.melo_runtime == tmp_path / "runtimes" / "melo"
    assert layout.melo_models == tmp_path / "models" / "melo"


def test_missing_melo_does_not_break_ready_kokoro(ready_kokoro_layout):
    status = inspect_runtime(ready_kokoro_layout, probe=successful_kokoro_probe)
    assert status.engines["kokoro"].status == "ready"
    assert status.engines["melo"].status == "missing"
    assert status.status == "partial"
```

- [ ] **Step 2: Run focused tests and verify failures**

Run: `python -m pytest tests/test_runtime_paths.py tests/test_runtime_status.py -q`

Expected: failures for missing per-engine paths and status payload.

- [ ] **Step 3: Add per-engine layout without breaking the installed legacy runtime**

Expose `kokoro_runtime`, `melo_runtime`, `melo_python`, `melo_models`, and per-engine preview directories. During migration, recognize the current `%LOCALAPPDATA%\ProjectPodcast\runtime` as the Kokoro runtime until setup atomically records the new path; do not move or delete it automatically.

- [ ] **Step 4: Return aggregate plus per-engine health**

Use `ready`, `partial`, `missing`, or `broken` for the aggregate. Each engine retains `ready`, `missing`, or `broken`, with exact component details. `runtime-status --require-engine melo` exits nonzero unless Melo is ready; the default status command remains informational.

- [ ] **Step 5: Run focused tests**

Run: `python -m pytest tests/test_runtime_paths.py tests/test_runtime_status.py tests/test_launcher.py -q`

Expected: all tests pass, including legacy Kokoro routing.

- [ ] **Step 6: Commit runtime status changes**

```powershell
git add skill/project-podcast/scripts/project_podcast/runtime_paths.py skill/project-podcast/scripts/project_podcast/runtime_status.py tests/test_runtime_paths.py tests/test_runtime_status.py
git commit -m "feat: report podcast runtimes per engine"
```

### Task 6: Approval-gated Melo setup and native Windows smoke gate

**Files:**
- Create: `skill/project-podcast/scripts/project_podcast/melo_setup.py`
- Create: `skill/project-podcast/scripts/melo-runtime-requirements.txt`
- Modify: `skill/project-podcast/scripts/project_podcast/cli.py`
- Create: `tests/test_melo_runtime.py`

- [ ] **Step 1: Write failing approval-boundary tests**

```python
def test_melo_dependency_plan_is_read_only_without_approval(layout):
    plan = build_melo_setup_plan(layout, allow_dependencies=False, allow_models=False)
    assert plan.commands == ()
    assert plan.dependencies.source == "github.com/myshell-ai/MeloTTS@abf885acf7c8322af07e6584099748cba09e3909"


def test_model_download_needs_separate_flag(layout):
    with pytest.raises(PermissionError, match="model download"):
        build_melo_model_commands(layout, allow_model_download=False)
```

Also assert the plan reports both model artifacts and never invokes Docker.

- [ ] **Step 2: Run the tests and verify the missing setup module**

Run: `python -m pytest tests/test_melo_runtime.py -q`

Expected: collection fails for the missing module.

- [ ] **Step 3: Pin the dependency and model manifest**

Use MeloTTS commit `abf885acf7c8322af07e6584099748cba09e3909` (`melotts` 0.1.2, MIT) and create a Python 3.9 environment at `%LOCALAPPDATA%\ProjectPodcast\runtimes\melo`. Pin `myshell-ai/MeloTTS-Chinese` revision `af5d207a364ea4208c6f589c89f57f88414bdd16` (MIT, 208 MB checkpoint, checkpoint SHA-256 `a74e9eadffff065c75eb6dfa040efa72cad23e72cfea70d39190bc174fb97093`). For Melo's `ZH_MIX_EN` frontend, pin `google-bert/bert-base-multilingual-uncased` revision `d11aae01352cff41b1deab96882a87b9e4d13862` (Apache-2.0, approximately 675 MB including PyTorch weights and tokenizer files). Do not use `hfl/chinese-roberta-wwm-ext-large`; Melo's mixed-language frontend requests the multilingual model by ID.

- [ ] **Step 4: Implement dry-run, dependency, and model gates**

`setup-melo-runtime` prints the full manifest without flags. `--allow-dependencies` may create the isolated Python environment and install packages but cannot download model weights. `--allow-model-download` downloads only the two pinned repositories into the Melo cache, validates required files and the Melo checkpoint digest, and writes state only after the smoke test passes.

- [ ] **Step 5: Run unit tests**

Run: `python -m pytest tests/test_melo_runtime.py tests/test_runtime_status.py -q`

Expected: all tests pass without network access.

- [ ] **Step 6: Commit setup code**

```powershell
git add skill/project-podcast/scripts/project_podcast/melo_setup.py skill/project-podcast/scripts/melo-runtime-requirements.txt skill/project-podcast/scripts/project_podcast/cli.py tests/test_melo_runtime.py
git commit -m "feat: gate shared MeloTTS setup"
```

- [ ] **Step 7: Request dependency approval and run the native Windows compatibility smoke test**

Before executing, report: isolated Python 3.9 environment, MeloTTS 0.1.2 from the pinned GitHub commit, transitive PyPI/Conda packages, resolver-dependent download size, MIT plus transitive package licenses, destination `%LOCALAPPDATA%\ProjectPodcast\runtimes\melo`, and that upstream officially recommends Docker on Windows. Run only after explicit approval.

Expected smoke test: the isolated interpreter imports `melo.api.TTS` without accessing model repositories. If native installation fails, preserve the diagnostic log, mark Melo `broken`, report the exact incompatibility, and stop this batch. Do not install Docker, WSL, or another TTS engine.

- [ ] **Step 8: Request separate model approval**

Report the pinned Melo checkpoint (208 MB, MIT) and multilingual uncased BERT model (approximately 675 MB including tokenizer files, Apache-2.0), Hugging Face source, pickle-based weight format, hashes/revisions, and `%LOCALAPPDATA%\ProjectPodcast\models\melo` destination. Download only after explicit approval.

## Batch 4: Melo backend, preview, and end-to-end CLI

### Task 7: Offline Melo backend

**Files:**
- Create: `skill/project-podcast/scripts/melo_runtime_worker.py`
- Create: `skill/project-podcast/scripts/project_podcast/tts/melo.py`
- Modify: `skill/project-podcast/scripts/project_podcast/tts/__init__.py`
- Create: `tests/test_melo_tts.py`

- [ ] **Step 1: Write failing backend tests using an injected fake model**

```python
import os


def test_melo_lists_only_verified_mixed_voice():
    backend = MeloBackend(model=FakeMeloModel())
    voices = backend.list_voices("mixed-zh-en")
    assert [voice.id for voice in voices] == ["ZH"]
    assert "mixed-zh-en" in voices[0].languages


def test_melo_writes_valid_wav_and_keeps_offline(tmp_path, monkeypatch):
    backend = MeloBackend(model=FakeMeloModel())
    output = backend.synthesize("我使用 Temporal Query。", "ZH", tmp_path / "mixed.wav", speed=0.80)
    assert validate_wav(output).ok
    assert backend.model.calls == [("我使用 Temporal Query。", 1, 0.80)]
    assert os.environ["HF_HUB_OFFLINE"] == "1"
```

- [ ] **Step 2: Run tests and verify missing backend**

Run: `python -m pytest tests/test_melo_tts.py -q`

Expected: collection fails for the missing backend.

- [ ] **Step 3: Implement injected and production construction paths**

Production construction verifies the per-engine runtime status and pinned local model paths, then invokes an isolated Python 3.9 worker with Hugging Face/Transformers offline variables. The worker redirects Melo's hard-coded tokenizer IDs to the approved local multilingual BERT, loads only the Chinese-English frontend, reuses Melo's packaged CMU dictionary and OOV model, and blocks every unexpected model/data download. It then creates `TTS(language="ZH", device="cpu", config_path=..., ckpt_path=...)`. Synthesis validates voice `ZH`, delegates speed unchanged, and validates the resulting WAV.

- [ ] **Step 4: Run tests and one approved local smoke synthesis**

Run: `python -m pytest tests/test_melo_tts.py tests/test_tts.py -q`

After models are approved and present, synthesize exactly: `这个项目使用 OverLock Spiking Transformer 和 Temporal Query。` at speed `0.80` into the shared preview directory. Expected: valid 44.1 kHz WAV, no network access.

- [ ] **Step 5: Commit backend**

```powershell
git add skill/project-podcast/scripts/melo_runtime_worker.py skill/project-podcast/scripts/project_podcast/tts/melo.py skill/project-podcast/scripts/project_podcast/tts/__init__.py tests/test_melo_tts.py
git commit -m "feat: add offline MeloTTS backend"
```

### Task 8: Options, bilingual previews, and Skill contract

**Files:**
- Modify: `skill/project-podcast/scripts/project_podcast/tts/base.py`
- Modify: `skill/project-podcast/scripts/project_podcast/cli.py`
- Modify: `skill/project-podcast/SKILL.md`
- Modify: `skill/project-podcast/references/file-formats.md`
- Modify: `README.md`
- Modify: `tests/test_cli_e2e.py`
- Modify: `tests/test_skill_contract.py`

- [ ] **Step 1: Write failing interaction tests**

Assert `options` lists all four strategies with defaults and installed state. Assert bilingual preview text contains Chinese plus `OverLock Spiking Transformer`, `Temporal Query`, and `Q/K/V`. Assert the Skill says users have a choice, defaults mixed scripts to MeloTTS, selects Kokoro bilingual for maximum English clarity, and prohibits silent fallback.

- [ ] **Step 2: Run interaction tests and verify failures**

Run: `python -m pytest tests/test_cli_e2e.py tests/test_skill_contract.py -q`

Expected: new contract assertions fail.

- [ ] **Step 3: Implement options and preview output**

Add a UTF-8 bilingual preview template and `preview --language mixed-zh-en`. Return strategy descriptions, `default_for`, trade-offs, per-engine status, and available voices. Do not request installation merely because an optional strategy is missing.

- [ ] **Step 4: Update documentation**

Document the choice reminder, routing precedence, runtime separation, two approval gates, 1.5+ GB approximate Melo model footprint, offline behavior, exact configuration keys, and subtitle/display-text boundary. Retain default speed `0.80` and existing output defaults.

- [ ] **Step 5: Run full automated suite and Skill validation**

Run: `python -m pytest -q`

Run: `python C:\Users\zijia\.codex\skills\.system\skill-creator\scripts\quick_validate.py skill\project-podcast`

Expected: all tests pass and Skill validation reports success.

- [ ] **Step 6: Commit Batch 4 and report checkpoint**

```powershell
git add skill/project-podcast/scripts/project_podcast/tts/base.py skill/project-podcast/scripts/project_podcast/cli.py skill/project-podcast/SKILL.md skill/project-podcast/references/file-formats.md README.md tests/test_cli_e2e.py tests/test_skill_contract.py
git commit -m "docs: expose bilingual podcast choices"
```

## Batch 5: Global installation and OverLock acceptance

### Task 9: Sync and verify the global Skill

**Files:**
- Modify destination after approval: `C:\Users\zijia\.codex\skills\project-podcast\`
- Verify only: `%LOCALAPPDATA%\ProjectPodcast\`

- [ ] **Step 1: Compare source and installed trees**

Generate sorted relative-path SHA-256 manifests excluding `__pycache__` and temporary files. Preserve shared models and previews outside the Skill tree.

- [ ] **Step 2: Replace the installed Skill from the validated source copy**

Copy only `skill/project-podcast` into the installed Skill directory after filesystem approval. Do not alter unrelated Skills.

- [ ] **Step 3: Re-run validation and global runtime status**

Run the installed `quick_validate.py` command and installed `project_podcast.py runtime-status`. Expected: Skill valid; Kokoro ready; Melo ready only if the approved native setup and models passed.

- [ ] **Step 4: Verify source/installed equality**

Compare SHA-256 manifests and require zero differences.

- [ ] **Step 5: Commit installation metadata only if repository files changed**

Do not commit `%LOCALAPPDATA%` or the installed Skill directory. Record no user paths or model files in git.

### Task 10: Two-stage OverLock media acceptance

**Files:**
- Read existing script: `D:\Doctor\OverLock_SNN\code\Overlock_SpikingTransformer-v0.2\project-podcast\2026-08-12-overlock-spatial-query-solo\script.json`
- Create acceptance artifacts under the same approved project's `project-podcast` output tree.

- [ ] **Step 1: Recheck the managed-project approval gate**

Run `python "D:\Doctor\ARIS\scripts\project_approval.py" status --project-root "D:\Doctor\OverLock_SNN\code\Overlock_SpikingTransformer-v0.2"`. Expected: `approved`. If not approved, stop before writing.

- [ ] **Step 2: Generate a 20–30 second Melo bilingual preview**

Use the existing verified script text containing `OverLock Spiking Transformer`, `Temporal Query`, `Spatial Query`, and `Q/K/V`, speed `0.80`, and the installed `melo-mixed` strategy. Write one clearly named preview WAV or MP4 without overwriting the original sample.

- [ ] **Step 3: Decode and present the preview checkpoint**

Run bundled FFmpeg with `-v error -i <preview> -f null NUL`. Expected: exit code zero. Present the local media and wait for user confirmation of pronunciation and continuity.

- [ ] **Step 4: Regenerate the full burned-subtitle MP4 after confirmation**

Reuse scan, facts, script, cover, and valid caches. Regenerate only speech affected by the new strategy. Keep original `display_text` for `captions.srt` and create one phone-ready H.264/AAC 1280×720 MP4.

- [ ] **Step 5: Verify final media and latest pointer**

Decode the full MP4 with FFmpeg, verify burned subtitles, confirm duration and stream codecs, then update `latest.txt` to the absolute final file. Do not expose an additional MP3 as a user-facing result.

- [ ] **Step 6: Run final repository checks and commit traceable project metadata**

Run the full project-podcast test suite again. In the OverLock repository, commit only newly generated review metadata that is already tracked or explicitly intended for version control; do not add large generated media unless that repository already tracks such outputs. In `project-podcast-skill`, require a clean status except the pre-existing untracked `.models/` and `voice-previews/` directories.

## Final verification checklist

- [ ] `python -m pytest -q` passes.
- [ ] Official Skill validation passes for source and installed copies.
- [ ] `runtime-status` reports engines independently and never requests an optional install for pure Chinese synthesis.
- [ ] With network disabled, pure Chinese Kokoro, Melo mixed, and approved Kokoro bilingual smoke tests produce valid WAV files.
- [ ] No test or normal synthesis starts pip, conda, Hugging Face download, spaCy download, Docker, WSL, or cloud TTS.
- [ ] Source and globally installed Skill SHA-256 manifests match.
- [ ] The user approves the short OverLock bilingual preview before full video generation.
- [ ] The final OverLock MP4 decodes cleanly and retains the original bilingual burned subtitles.
