from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from project_podcast.audio import export_mp3, export_subtitled_mp4, generate_cover, validate_wav
from project_podcast.config import (
    ALLOWED_CONTENT,
    ALLOWED_FORMAT,
    ALLOWED_STYLE,
    PRESETS,
)
from project_podcast.pronunciation import PronunciationMap
from project_podcast.language import analyze_language
from project_podcast.routing import SpeechStrategy, resolve_speech_route
from project_podcast.runtime_paths import RuntimeLayout
from project_podcast.runtime_status import inspect_runtime
from project_podcast.scanner import ScanBudget, scan_project
from project_podcast.segmenter import segment_script
from project_podcast.subtitles import build_caption_cues, write_srt
from project_podcast.tts import get_backend
from project_podcast.tts.base import generate_voice_previews
from project_podcast.validation import validate_fact_cards, validate_script


class CLIError(Exception):
    def __init__(self, message: str, exit_code: int) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CLIError(f"cannot read {path}: {exc}", 2) from exc
    except json.JSONDecodeError as exc:
        raise CLIError(f"invalid JSON in {path}: {exc}", 2) from exc


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _emit(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _command_options(_: argparse.Namespace) -> dict[str, Any]:
    runtime = inspect_runtime(RuntimeLayout.resolve())
    engines = {
        name: {"status": engine.status, "action": engine.action}
        for name, engine in runtime.engines.items()
    }
    installed = [
        name for name, engine in runtime.engines.items() if engine.status == "ready"
    ]
    return {
        "user_can_choose": True,
        "default_preset": "bedtime",
        "presets": PRESETS,
        "content": sorted(ALLOWED_CONTENT),
        "styles": sorted(ALLOWED_STYLE),
        "formats": ["solo", "dialogue"],
        "installed_backends": installed,
        "output_formats": ["mp3", "mp4"],
        "engines": engines,
        "speech_strategies": [
            {
                "id": "auto",
                "default_for": "automatic language routing",
                "behavior": "mixed Chinese-English uses MeloTTS; Chinese uses Kokoro",
                "trade_off": "best default balance with no silent fallback",
            },
            {
                "id": "melo-mixed",
                "default_for": "mixed Chinese-English",
                "behavior": "one MeloTTS voice speaks both languages",
                "trade_off": "smooth continuity; English is below dedicated English Kokoro",
            },
            {
                "id": "kokoro-bilingual",
                "default_for": "maximum English clarity",
                "behavior": "Kokoro switches between Chinese and English voices",
                "trade_off": "clearer English with a slight voice or accent change",
            },
            {
                "id": "kokoro-zh",
                "default_for": "pure Chinese",
                "behavior": "Kokoro Yunyang Mandarin voice",
                "trade_off": "not intended for mixed English phrases",
            },
        ],
        "voices": {
            "melo": ["ZH"],
            "kokoro_zh": [
                "zf_xiaobei", "zf_xiaoni", "zf_xiaoxiao", "zf_xiaoyi",
                "zm_yunxi", "zm_yunjian", "zm_yunxia", "zm_yunyang",
            ],
            "kokoro_en": ["af_heart", "af_bella", "am_fenrir"],
        },
    }


def _command_scan(args: argparse.Namespace) -> dict[str, Any]:
    try:
        result = scan_project(
            args.project_root,
            ScanBudget(max_files=args.max_files, max_bytes=args.max_bytes),
        )
    except (OSError, ValueError) as exc:
        raise CLIError(str(exc), 3) from exc
    payload = result.to_dict()
    _write_json(args.output_root / "scan.json", payload)
    return payload


def _command_validate_facts(args: argparse.Namespace) -> dict[str, Any]:
    scan = _read_json(args.scan)
    facts_payload = _read_json(args.facts)
    facts = facts_payload.get("facts", []) if isinstance(facts_payload, dict) else facts_payload
    if not isinstance(facts, list):
        raise CLIError("facts JSON must be a list or an object containing a facts list", 5)
    scanned_paths = {
        source["relative_path"]
        for source in scan.get("sources", [])
        if isinstance(source, dict) and isinstance(source.get("relative_path"), str)
    }
    errors = validate_fact_cards(facts, scanned_paths=scanned_paths)
    if errors:
        raise CLIError("fact validation failed:\n" + "\n".join(errors), 5)
    return {"valid": True, "fact_count": len(facts)}


def _command_validate_script(args: argparse.Namespace) -> dict[str, Any]:
    payload = _read_json(args.script)
    segments = payload.get("segments", []) if isinstance(payload, dict) else payload
    if not isinstance(segments, list):
        raise CLIError("script JSON must be a list or an object containing a segments list", 5)
    errors = validate_script(segments, format=args.format)
    if errors:
        raise CLIError("script validation failed:\n" + "\n".join(errors), 5)
    return {"valid": True, "segment_count": len(segments), "format": args.format}


def _command_preview(args: argparse.Namespace) -> dict[str, Any]:
    try:
        backend = get_backend(args.backend)
    except RuntimeError as exc:
        raise CLIError(str(exc), 4) from exc
    except ValueError as exc:
        raise CLIError(str(exc), 2) from exc
    previews = generate_voice_previews(
        backend,
        args.project_name,
        args.output_root,
        language=args.language,
    )
    return {
        "backend": args.backend,
        "backend_version": backend.version(),
        "voices": previews,
        "output_root": str(args.output_root.resolve()),
        "language": args.language,
    }


def _script_segments(path: Path) -> list[dict[str, str]]:
    payload = _read_json(path)
    segments = payload.get("segments", []) if isinstance(payload, dict) else payload
    if not isinstance(segments, list):
        raise CLIError("script JSON must contain a segment list", 5)
    return segments


def _command_synthesize(args: argparse.Namespace) -> dict[str, Any]:
    if args.backend.startswith("cloud") and not args.allow_cloud:
        raise CLIError("cloud synthesis requires --allow-cloud; no local-to-cloud fallback occurred", 2)
    script = _script_segments(args.script)
    errors = validate_script(script, format=args.format)
    if errors:
        raise CLIError("script validation failed:\n" + "\n".join(errors), 5)
    analysis = analyze_language("\n".join(segment["text"] for segment in script))
    requested_strategy = SpeechStrategy(args.speech_strategy)
    route = resolve_speech_route(
        requested_strategy,
        analysis.profile,
        zh_voice=args.voice or "zm_yunyang",
        en_voice=args.english_voice,
        melo_voice=args.melo_voice,
    )
    if args.backend == "auto":
        backend_name = route.backend
        selected_voice = route.voice or f"{route.zh_voice}|{route.en_voice}"
        route_reason = route.reason
    else:
        backend_name = args.backend
        selected_voice = args.voice
        route_reason = "explicit-backend"
    if not selected_voice:
        raise CLIError("the selected backend requires a voice", 2)
    try:
        backend = get_backend(backend_name)
    except RuntimeError as exc:
        raise CLIError(str(exc), 4) from exc
    except ValueError as exc:
        raise CLIError(str(exc), 2) from exc
    pronunciation_path = args.pronunciations
    pronunciations = PronunciationMap.from_file(pronunciation_path) if pronunciation_path else PronunciationMap({})
    speaker_names = {segment["speaker"] for segment in script}
    voice_map = {speaker: selected_voice for speaker in speaker_names}
    segments = segment_script(
        script,
        max_chars=args.max_chars,
        voice_map=voice_map,
        pronunciation_version=args.pronunciation_version,
        pronunciations=pronunciations,
        backend=backend_name,
        backend_version=backend.version(),
        speed=args.speed,
        speech_strategy=requested_strategy.value,
        language_profile=analysis.profile.value,
    )
    segment_directory = args.output_root / "segments"
    segment_directory.mkdir(parents=True, exist_ok=True)
    manifest_segments: list[dict[str, Any]] = []
    for segment in segments:
        audio_path = segment_directory / f"{segment.ordinal:04d}-{segment.cache_key[:12]}.wav"
        validation = validate_wav(audio_path)
        if not validation.ok:
            try:
                backend.synthesize(segment.spoken_text, selected_voice, audio_path, speed=args.speed)
            except Exception as exc:
                raise CLIError(f"synthesis failed for segment {segment.ordinal}: {exc}", 6) from exc
            validation = validate_wav(audio_path)
            if not validation.ok:
                raise CLIError(
                    f"synthesis produced invalid audio for segment {segment.ordinal}: {validation.reason}",
                    6,
                )
        item = segment.to_dict()
        item["audio_path"] = str(audio_path.resolve())
        manifest_segments.append(item)
    payload = {
        "backend": backend_name,
        "backend_version": backend.version(),
        "voice": selected_voice,
        "requested_strategy": requested_strategy.value,
        "resolved_strategy": route.strategy.value,
        "language_profile": analysis.profile.value,
        "route_reason": route_reason,
        "segments": manifest_segments,
    }
    _write_json(args.output_root / "synthesis.json", payload)
    return payload


def _command_export(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _read_json(args.manifest)
    manifest_segments = manifest.get("segments", [])
    segment_paths = [Path(item["audio_path"]) for item in manifest_segments]
    if not segment_paths:
        raise CLIError("synthesis manifest contains no segments", 7)
    expected_suffix = f".{args.output_format}"
    if args.output.suffix.lower() != expected_suffix:
        raise CLIError(
            f"output extension must be {expected_suffix} for {args.output_format} format",
            7,
        )
    cover = args.cover or args.output.with_name("cover.png")
    if not cover.is_file():
        generate_cover(args.project_name, args.preset_label, args.date, cover)
    try:
        if args.output_format == "mp4":
            caption_items: list[tuple[str, float]] = []
            for item, audio_path in zip(manifest_segments, segment_paths):
                validation = validate_wav(audio_path)
                if not validation.ok:
                    raise ValueError(f"invalid segment {audio_path}: {validation.reason}")
                display_text = item.get("display_text")
                if not isinstance(display_text, str):
                    raise ValueError("every MP4 manifest segment requires display_text")
                caption_items.append(
                    (display_text, validation.frames / validation.sample_rate)
                )
            subtitles = write_srt(
                build_caption_cues(caption_items),
                args.output.with_name("captions.srt"),
            )
            output = export_subtitled_mp4(
                segment_paths,
                args.output,
                cover_path=cover,
                subtitle_path=subtitles,
            )
        else:
            output = export_mp3(
                segment_paths,
                args.output,
                title=args.title,
                project_name=args.project_name,
                preset=args.preset,
                date=args.date,
                cover_path=cover,
            )
    except (OSError, RuntimeError, ValueError) as exc:
        raise CLIError(str(exc), 7) from exc
    payload = {
        "output_format": args.output_format,
        "final_file": str(output.resolve()),
        "cover": str(cover.resolve()),
    }
    if args.output_format == "mp4":
        payload["subtitles"] = str(subtitles.resolve())
    else:
        payload["mp3"] = str(output.resolve())
    return payload


def _command_status(args: argparse.Namespace) -> dict[str, Any]:
    expected = ("scan.json", "facts.json", "script.json", "synthesis.json")
    completed = [name.removesuffix(".json") for name in expected if (args.output_root / name).is_file()]
    mp3_files = sorted(str(path.resolve()) for path in args.output_root.glob("*.mp3"))
    mp4_files = sorted(str(path.resolve()) for path in args.output_root.glob("*.mp4"))
    return {
        "completed_stages": completed,
        "mp3_files": mp3_files,
        "mp4_files": mp4_files,
        "final_files": sorted(mp3_files + mp4_files),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="project-podcast")
    subparsers = parser.add_subparsers(dest="command", required=True)

    options = subparsers.add_parser("options")
    options.set_defaults(handler=_command_options)

    scan = subparsers.add_parser("scan")
    scan.add_argument("--project-root", type=Path, required=True)
    scan.add_argument("--output-root", type=Path, required=True)
    scan.add_argument("--max-files", type=int, default=40)
    scan.add_argument("--max-bytes", type=int, default=500_000)
    scan.set_defaults(handler=_command_scan)

    facts = subparsers.add_parser("validate-facts")
    facts.add_argument("--scan", type=Path, required=True)
    facts.add_argument("--facts", type=Path, required=True)
    facts.set_defaults(handler=_command_validate_facts)

    script = subparsers.add_parser("validate-script")
    script.add_argument("--script", type=Path, required=True)
    script.add_argument("--format", choices=sorted(ALLOWED_FORMAT), required=True)
    script.set_defaults(handler=_command_validate_script)

    preview = subparsers.add_parser("preview")
    preview.add_argument("--backend", required=True)
    preview.add_argument("--project-name", required=True)
    preview.add_argument("--output-root", type=Path, required=True)
    preview.add_argument("--language", choices=("zh", "mixed-zh-en"), default="zh")
    preview.set_defaults(handler=_command_preview)

    synthesize = subparsers.add_parser("synthesize")
    synthesize.add_argument("--script", type=Path, required=True)
    synthesize.add_argument("--format", choices=sorted(ALLOWED_FORMAT), required=True)
    synthesize.add_argument("--backend", default="auto")
    synthesize.add_argument("--voice")
    synthesize.add_argument(
        "--speech-strategy",
        choices=tuple(strategy.value for strategy in SpeechStrategy),
        default="auto",
    )
    synthesize.add_argument("--english-voice", default="af_heart")
    synthesize.add_argument("--melo-voice", default="ZH")
    synthesize.add_argument("--output-root", type=Path, required=True)
    synthesize.add_argument("--speed", type=float, default=1.0)
    synthesize.add_argument("--max-chars", type=int, default=800)
    synthesize.add_argument("--pronunciations", type=Path)
    synthesize.add_argument("--pronunciation-version", default="0")
    synthesize.add_argument("--allow-cloud", action="store_true")
    synthesize.set_defaults(handler=_command_synthesize)

    export = subparsers.add_parser("export")
    export.add_argument("--manifest", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--title", required=True)
    export.add_argument("--project-name", required=True)
    export.add_argument("--preset", required=True)
    export.add_argument("--preset-label", default="项目播客")
    export.add_argument("--date", required=True)
    export.add_argument("--cover", type=Path)
    export.add_argument("--output-format", choices=("mp3", "mp4"), default="mp3")
    export.set_defaults(handler=_command_export)

    status = subparsers.add_parser("status")
    status.add_argument("--output-root", type=Path, required=True)
    status.set_defaults(handler=_command_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        payload = args.handler(args)
    except CLIError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    _emit(payload)
    return 0
