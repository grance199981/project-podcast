from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from project_podcast.tts.kokoro import KokoroBackend


BLENDS = (
    ("09-blend-female-xiaobei-xiaoni.wav", "zf_xiaobei,zf_xiaoni"),
    ("10-blend-male-yunxi-yunjian.wav", "zm_yunxi,zm_yunjian"),
)

DIALOGUE_PAIRS = (
    ("11-dialogue-warm-friendly.wav", "zf_xiaobei", "zm_yunxi"),
    ("12-dialogue-clear-deep.wav", "zf_xiaoni", "zm_yunjian"),
    ("13-dialogue-gentle-energetic.wav", "zf_xiaoyi", "zm_yunyang"),
)


def generate(output_directory: Path) -> list[Path]:
    output_directory.mkdir(parents=True, exist_ok=True)
    backend = KokoroBackend()
    common = (
        "你好，这是项目播客混合音色试听。我们将用轻松自然的方式，"
        "介绍项目的核心设计、使用方法和重要限制。"
    )
    generated: list[Path] = []
    for filename, voice in BLENDS:
        generated.append(backend.synthesize(common, voice, output_directory / filename))

    first_line = "你好，我负责介绍这个项目的核心设计，以及它解决了什么问题。"
    second_line = "很好，我会从听众角度追问：它为什么这样实现，又有哪些使用限制？"
    with TemporaryDirectory() as temporary_directory:
        temporary = Path(temporary_directory)
        for filename, first_voice, second_voice in DIALOGUE_PAIRS:
            first = backend.synthesize(first_line, first_voice, temporary / "first.wav")
            second = backend.synthesize(second_line, second_voice, temporary / "second.wav")
            first_audio, first_rate = sf.read(first, dtype="float32")
            second_audio, second_rate = sf.read(second, dtype="float32")
            if first_rate != second_rate:
                raise RuntimeError("dialogue voices produced different sample rates")
            silence = np.zeros(int(first_rate * 0.35), dtype=np.float32)
            output_path = output_directory / filename
            sf.write(output_path, np.concatenate([first_audio, silence, second_audio]), first_rate)
            generated.append(output_path)
    return generated


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    for path in generate(args.output_root):
        print(path.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
