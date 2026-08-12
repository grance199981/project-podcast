# Project Podcast Skill

简体中文 | [English](README.md)

> 把本地未公开的软件项目变成一档有依据、可以带到手机上随时收听的语音博客。

Project Podcast 是一个本地优先的 Codex Skill。它以项目的 `README.md` 为叙事主线，在限定范围内核对重要结论，编写适合听觉理解的讲稿，并导出一个方便发送到手机的 MP3，或一个带烧录字幕的封面视频。

## 为什么做 Project Podcast

README 和架构说明适合坐在电脑前阅读，却不适合散步、通勤或睡前收听。Project Podcast 不会机械朗读 Markdown 语法，而是把项目材料改写成一段解释，并保留文字稿和证据卡，方便后续复核。

这个 Skill 首先面向本地未公开项目：

- 项目源码、事实卡、讲稿、字幕和媒体默认留在本机；
- 在打开候选文件前先执行隐私过滤；
- 本地失败时给出可操作错误，不会静默切换到其他引擎或云端 TTS；
- 未经明确批准，不安装依赖，也不下载模型权重。

## 它会生成什么

默认交付一个 112 kbps 的口语 MP3，包含响度归一化、封面和元数据。只有用户明确要求字幕或视频时，才改为交付一个 1280×720、H.264/AAC 编码、带永久烧录字幕的 MP4。

每次运行还会在项目目录保留以下复核材料：

- `scan.json`：经过隐私过滤的限定来源清单；
- `facts.json`：带来源、置信度和证据类型的事实卡；
- `script.json` 与 `transcript.md`：合成输入和可读文字稿；
- `synthesis.json`：语音路由、缓存键和音频片段路径；
- `segments/`：支持断点续作的 WAV 片段；
- `captions.srt`：MP4 模式下的内部字幕审计文件；
- `cover.png` 与 `latest.txt`。

需要发送到手机的只有最终选中的 MP3 或 MP4。

## 核心能力

- 以 README 为主线，并用限定数量的项目文件核对事实
- 支持 `.podcastignore`，默认排除密钥、数据集、缓存、构建物、压缩包、二进制和模型权重
- 五种节目预设，同时允许独立调整内容、风格、单人/双人、音色、语速和输出格式
- 根据材料规模自动控制在 8–30 分钟，不用空话填充小项目
- 本地 Kokoro 中文语音和本地 MeloTTS 中英混合语音
- 可选 Kokoro 中英文双音色切换，以获得更好的英文发音
- 每个 Windows 用户只安装一套共享运行时和模型缓存，供所有项目复用
- 确定性的片段缓存，修改音色、语速或发音后只重生成受影响片段
- 根据原始讲稿和真实 WAV 时长在本地生成烧录字幕
- 明确失败边界：不自动安装包、不自动下载模型、不上传云端、不静默切换语音引擎

## 节目预设

默认值用于减少操作步骤，不会剥夺用户的选择权。

| 预设 | 内容 | 风格 | 结构 | 语速 |
|---|---|---|---|---:|
| 睡前了解（默认） | 通俗 / 自动 | 舒缓 | 单人 | `0.80` |
| 通勤速听 | 精简 | 活力 | 双人 | `1.0` |
| 项目交接 | 完整 | 严谨 | 单人 | `1.0` |
| 技术深潜 | 专业 | 严谨 / 纪录片 | 双人 | `1.0` |
| 轻松导览 | 通俗 | 诙谐 | 双人 | `1.0` |

高级覆盖项：

- 内容：`auto`、`quick`、`accessible`、`complete`、`professional`
- 风格：`calm`、`friendly`、`humorous`、`rigorous`、`energetic`、`documentary`
- 结构：`solo`、`dialogue`
- 语速：`0.7`–`1.2`
- 输出：默认 MP3，或用户明确指定的烧录字幕 MP4
- 音色：所有已安装的本地音色，以及经过整理的双人搭配

## 语音策略

| 策略 | 推荐场景 | 行为 | 取舍 |
|---|---|---|---|
| `auto` | 一般使用 | 纯中文使用 Kokoro；中英混合使用 MeloTTS | 所选择的引擎必须已经安装且健康 |
| `melo-mixed` | 希望中英文保持同一音色 | 使用 MeloTTS `ZH` 音色同时朗读中文和英文 | 衔接自然；英文质量低于专用英文 Kokoro |
| `kokoro-bilingual` | 最重视英文发音 | 在 Kokoro 中文和英文音色之间切换 | 语言边界可能出现轻微音色或口音变化 |
| `kokoro-zh` | 纯中文 | 使用 Kokoro 中文音色 | 不适合包含较多英文短语的讲稿 |

默认中文音色是 `zm_yunyang`，默认英文 Kokoro 音色是 `af_heart`。MeloTTS 当前公开经过验证的中英混合音色是 `ZH`。

## 隐私

扫描范围被限制在解析后的项目根目录内。Skill 会先应用隐私规则，再打开候选文件，并且不会读取项目根目录之外的内容。

默认排除：

- `.env*`、凭据、证书、密钥文件和 secrets 目录；
- 数据集、数据库、上传目录和生成的播客输出；
- 依赖目录、缓存、构建物和版本控制内部文件；
- 压缩包、二进制、媒体文件和模型权重。

可以在 `.podcastignore` 中使用 gitignore 风格规则补充项目专属排除项：

```gitignore
docs/internal/**
benchmarks/private-results.csv
customer-demos/**
```

讲稿验证器还会拒绝类似 API key 的敏感赋值文本。未来若增加云端适配器，也只能在用户明确选择后接收最终朗读文本；不得接收原始 README、源码、源码路径或 `facts.json`。当前仓库没有提供云端 TTS 适配器。

## 环境要求

- Windows 10/11，用于当前已验证的完整流程
- 支持本地 Skill 的 Codex
- Git，用于克隆仓库
- Python 3.11+，用于仓库开发和确定性工具
- Python 3.12 解释器，用于共享 Kokoro 安装流程
- 安装隔离的 MeloTTS Python 3.9 运行时时需要 Conda
- 足够存放运行时和已批准模型文件的磁盘空间

本项目采用 **Windows 优先** 策略。Linux 和 macOS 经过适配后可能可用，但尚未进行同等级别的原生端到端烟测。MeloTTS 上游建议在 Windows 使用 Docker；本仓库改用已经验证的原生隔离 worker，不会安装 Docker 或 WSL。

## 安装

克隆仓库，然后只把可安装 Skill 目录复制到当前用户的 Codex Skills 目录：

仓库中的可安装源目录是 `skill/project-podcast`。

```powershell
git clone https://github.com/YOUR-ACCOUNT/project-podcast-skill.git
Set-Location project-podcast-skill

$skillDestination = Join-Path $env:USERPROFILE '.codex\skills\project-podcast'
New-Item -ItemType Directory -Force (Split-Path $skillDestination) | Out-Null
Copy-Item -LiteralPath 'skill\project-podcast' -Destination $skillDestination -Recurse -Force
```

如果目标目录已经存在，请先只删除或备份准确的 `project-podcast` 目录，再复制一个干净版本。不要把 `.models/`、`voice-previews/`、测试或开发计划复制到 Skills 目录。

安装 Skill 不等于安装语音引擎，也不会自动下载模型权重。

## 运行时与模型设置

所有项目共用一个当前用户级运行时根目录：

```text
%LOCALAPPDATA%\ProjectPodcast
```

经过批准的模型会下载到这个根目录下，不会提交到本仓库：

| 引擎 | 模型 | 固定修订版本 | 大致下载量 | 许可证 | 目标目录 |
|---|---|---|---:|---|---|
| Kokoro | `hexgrad/Kokoro-82M` | `f3ff3571791e39611d31c381e3a41a3af07b4987` | 331 MB | Apache-2.0 | `models/huggingface/` |
| MeloTTS | `myshell-ai/MeloTTS-Chinese` | `af5d207a364ea4208c6f589c89f57f88414bdd16` | 208 MB | MIT | `models/melo/MeloTTS-Chinese/` |
| MeloTTS 前端 | `google-bert/bert-base-multilingual-uncased` | `d11aae01352cff41b1deab96882a87b9e4d13862` | 675 MB | Apache-2.0 | `models/melo/bert-base-multilingual-uncased/` |

大小来自安装清单中的近似值，最终以上游许可证与条款为准。

可以从任意目录检查状态：

```powershell
python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" runtime-status
```

某个引擎显示 `ready` 后，应在离线模式下直接复用，不再重复请求安装。如果显示 `missing` 或 `broken`，先不带批准参数运行设置命令，阅读其清单。依赖安装和模型下载属于两次独立批准。

审阅清单后安装 Kokoro 依赖：

```powershell
python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" setup-runtime `
  --base-python "C:\path\to\python.exe" `
  --allow-network
```

Kokoro 模型需要单独批准，可以使用经过审阅的本地模型来源，或明确指定 `--allow-model-download`。

MeloTTS 的依赖和模型也使用两个独立开关：

```powershell
python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" setup-melo-runtime `
  --allow-dependencies `
  --conda-executable conda

python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" setup-melo-runtime `
  --allow-model-download
```

在获得批准前，设置命令会先打印来源、修订版本、大致大小、许可证和目标目录。它们不会把当前项目的 Python 环境当作回退安装位置。

## 快速开始

正常使用方式是在 Codex 中直接用自然语言调用，例如：

```text
使用 project-podcast，把这个仓库做成一个音频播客。
```

```text
做成 0.80 倍速、舒缓、单人讲解的睡前版本，所有内容保持本地。
```

```text
生成一个完整严谨、带烧录字幕的 MP4；中英混合术语使用 MeloTTS。
```

```text
我最重视英文发音。使用 Kokoro 中英文双音色切换，先让我试听音色。
```

如果用户没有指定选项，Skill 会先说明“睡前了解”默认值，同时提醒节目预设、内容、风格、结构、音色、语速和输出格式都可以切换。

## 音色试听

可以在完整合成前要求 Codex 生成音色试听。中英混合试听文本包含 `OverLock Spiking Transformer`、`Temporal Query` 和 `Q/K/V` 等代表性术语。

高级用户也可以直接调用：

```powershell
python "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py" preview `
  --backend melo `
  --language mixed-zh-en `
  --project-name Demo `
  --output-root "$env:LOCALAPPDATA\ProjectPodcast\voice-previews\melo"
```

## 配置

可以用 `.project-podcast.yml` 保存项目默认值：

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
  speech_strategy: auto
  speed: 0.80
  voice: zm_yunyang
  english_voice: af_heart
  melo_voice: ZH
output:
  format: mp3
```

优先级为：当前自然语言请求 → 项目配置 → 记住的用户偏好 → Skill 默认值。

项目专属发音替换写在 `.podcast-pronunciations.yml`：

```yaml
SCTFormer: "S C T Former"
Nomniglot: "Nom-ni-glot"
```

可读文字稿保留原词，只有传给 TTS 的文本会被替换。

## 生成文件

运行结果保存在源项目中，而不是共享运行时目录：

```text
<project>/project-podcast/
└── YYYY-MM-DD-project-name-solo/
    ├── project-name-solo.mp3       # 或一个最终 .mp4
    ├── latest.txt
    ├── transcript.md
    ├── sources.md
    ├── scan.json
    ├── facts.json
    ├── script.json
    ├── synthesis.json
    ├── cover.png
    ├── captions.srt                # MP4 内部审计文件
    └── segments/
```

只修改音色、语速或发音时，不需要重新扫描项目，只会使受影响的音频片段失效。修改风格会重新生成讲稿和音频，但保留扫描结果。失败后所有有效的上游产物都会保留。

## CLI 参考

确定性辅助程序主要用于 Codex 编排和诊断：

```powershell
$projectPodcast = "$env:USERPROFILE\.codex\skills\project-podcast\scripts\project_podcast.py"

python $projectPodcast runtime-status
python $projectPodcast options
python $projectPodcast scan --project-root . --output-root .\project-podcast\manual-run
python $projectPodcast validate-facts --scan .\project-podcast\manual-run\scan.json --facts .\project-podcast\manual-run\facts.json
python $projectPodcast validate-script --script .\project-podcast\manual-run\script.json --format solo
```

使用 `--help` 查看各子命令的完整参数。`fake` 后端只用于确定性测试，不得作为正式音色展示给用户。

## 故障排查

### Skill 要求在每个项目里安装语音包

请通过已安装的 wrapper 运行 `runtime-status`。健康的当前用户级运行时必须直接复用，不能回退到项目内安装。

### 中文正常，但英文技术词发音不对

希望中英文保持同一音色时使用 `melo-mixed`；最重视英文质量、可以接受轻微音色切换时使用 `kokoro-bilingual`。建议先生成试听。

### MeloTTS 报告模型缺失

确认共享 Melo 模型目录里同时存在 `MeloTTS-Chinese` 和 `bert-base-multilingual-uncased`。不要用 `chinese-roberta-wwm-ext-large` 替代；Melo 中英混合前端需要多语言 BERT。

### MP4 导出失败

导出器需要 FFmpeg 和 Microsoft YaHei、SimHei 等受支持的中文字体。失败后 WAV 片段、文字稿和 SRT 会被保留。

### 语速太快

明确指定 `0.7`–`1.2` 范围内的语速。“睡前了解”默认是 `0.80`。

### 缓存片段没有更新

修改发音版本、语音策略、音色或语速。这些值都会进入确定性缓存键。

## 开发

在仓库根目录创建开发环境：

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e '.[dev]'
& '.\.venv\Scripts\python.exe' -m pytest
```

验证可安装 Skill：

```powershell
$env:PYTHONUTF8 = '1'
python "$env:USERPROFILE\.codex\skills\.system\skill-creator\scripts\quick_validate.py" skill\project-podcast
```

贡献代码时应保持本地优先原则，在修改行为前先增加测试，不要提交模型或生成媒体，并为任何新增外部依赖补充许可证说明。

## 当前限制与路线图

当前限制：

- 原生运行时设置以 Windows 为优先
- 没有自动发送到手机、RSS 或定时生成功能
- 没有 Web UI、背景音乐或声音克隆
- 没有随仓库提供的云端 TTS 适配器
- 生成的项目说明不能代替代码审查或安全审查

后续可能增加经过验证的 Linux/macOS 安装流程、更多离线音色、发音管理工具、可选的手机发送集成，以及更高效的 MeloTTS 常驻 worker。

## 许可证与第三方组件

仓库代码和文档采用 [MIT License](LICENSE)。语音包、模型权重、FFmpeg 构建和传递依赖保留各自的许可证与条款。重新分发前请阅读 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

模型与运行时只会在用户明确批准后下载，不包含在本 Git 仓库中。
