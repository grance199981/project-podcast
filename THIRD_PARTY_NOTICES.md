# Third-Party Notices

Project Podcast repository code and documentation are distributed under the repository [MIT License](LICENSE). The project can install or use third-party packages, model weights, and media tools after explicit user approval. Those third-party materials are not included in this Git repository and are not relicensed by the repository license.

This file is an attribution and redistribution aid, not legal advice. Upstream license files, model cards, package metadata, and build-specific notices are authoritative. Review them before redistributing runtimes, model weights, or generated bundles.

## Runtime components and models

| Component | Purpose | Pinned source/version | License recorded by Project Podcast | Installed by this repository? |
|---|---|---|---|---|
| Project Podcast code and documentation | Skill orchestration, privacy filtering, artifacts, caching, subtitles, and export | This repository | MIT | Yes; source only |
| `kokoro` Python package | Local neural text-to-speech runtime | `kokoro>=0.9.4,<1` in `runtime-requirements.txt` | Apache-2.0 in the setup manifest; verify installed package metadata | Installed only after explicit dependency approval |
| `misaki[zh]` | Mandarin frontend used by Kokoro | `misaki[zh]>=0.9,<1` | Upstream package license applies | Installed only after explicit dependency approval |
| `hexgrad/Kokoro-82M` | Kokoro acoustic model and local voices | Revision `f3ff3571791e39611d31c381e3a41a3af07b4987`; approximately 331 MB | Apache-2.0 in the setup manifest | Downloaded or imported only after separate model approval |
| MeloTTS | Same-voice Chinese-English synthesis runtime | Commit `abf885acf7c8322af07e6584099748cba09e3909`; package `melotts` 0.1.2 | MIT | Installed into an isolated Python 3.9 environment only after explicit dependency approval |
| `myshell-ai/MeloTTS-Chinese` | MeloTTS Chinese-English acoustic model | Revision `af5d207a364ea4208c6f589c89f57f88414bdd16`; approximately 208 MB | MIT | Downloaded only after separate model approval |
| `google-bert/bert-base-multilingual-uncased` | Local linguistic features for the MeloTTS mixed-language frontend | Revision `d11aae01352cff41b1deab96882a87b9e4d13862`; approximately 675 MB | Apache-2.0 | Downloaded only after separate model approval |
| `imageio-ffmpeg` | Locates a bundled FFmpeg executable for audio/video export | `imageio-ffmpeg>=0.6,<1` | BSD-2-Clause for `imageio-ffmpeg`; the FFmpeg binary has its own build-dependent license | Installed as a Python dependency; its bundled executable is not committed here |
| FFmpeg | MP3 encoding, loudness normalization, H.264/AAC video, and burned subtitles | Executable supplied by `imageio-ffmpeg` or the user's system | LGPL/GPL obligations depend on the exact build configuration; see upstream build information | Not distributed directly by this repository |
| `mutagen` | MP3 metadata and cover art | `mutagen>=1.47,<2` | GPL-2.0-or-later according to upstream package metadata; verify the installed version | Installed as a Python dependency |
| Pillow | Cover image generation | `Pillow>=10,<13` | MIT-CMU according to the current upstream license file and package metadata | Installed as a Python dependency |
| PyYAML | Project and pronunciation configuration | `PyYAML>=6,<7` | MIT according to upstream project metadata | Installed as a Python dependency |
| `pathspec` | Gitignore-style privacy patterns | `pathspec>=0.12,<1` | MPL-2.0 according to upstream project metadata | Installed as a Python dependency |
| `soundfile`, PyTorch, Transformers, NLTK, MeCab, UniDic, and other transitive packages | Audio I/O, inference, language processing, and native runtime compatibility | Resolved by approved runtime setup | Each package retains its own upstream license | Installed only as runtime dependencies; not vendored in this repository |

## Model and runtime locations

Approved current-user assets are stored outside source repositories under:

```text
%LOCALAPPDATA%\ProjectPodcast
```

The setup code records exact repositories, revisions, expected files, approximate sizes, destinations, and relevant hashes before downloading. A healthy runtime is reused by all local projects. Project README contents, facts, scripts, source paths, generated WAV segments, MP3 files, and MP4 files are not stored in the shared model cache.

## Redistribution boundary

Cloning or redistributing this Git repository does not grant permission to redistribute separately downloaded model weights, speech runtimes, or FFmpeg binaries. If you publish a prebuilt bundle, inspect every included artifact and satisfy its upstream license, attribution, source-offer, and notice requirements.

Third-party packages and model weights are not relicensed under this repository's MIT license; they retain their own licenses and terms.

## Upstream references

- Kokoro model: <https://huggingface.co/hexgrad/Kokoro-82M>
- MeloTTS: <https://github.com/myshell-ai/MeloTTS>
- MeloTTS Chinese model: <https://huggingface.co/myshell-ai/MeloTTS-Chinese>
- Multilingual BERT: <https://huggingface.co/google-bert/bert-base-multilingual-uncased>
- FFmpeg legal information: <https://ffmpeg.org/legal.html>
- imageio-ffmpeg: <https://github.com/imageio/imageio-ffmpeg>
