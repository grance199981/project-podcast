# Project Podcast File Formats

Read this reference only when creating or repairing project configuration, pronunciation rules, or generated artifacts.

## Project configuration

`.project-podcast.yml`:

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
  engine: kokoro
  voice: zm_yunyang
  blend_voice: zm_yunxi,zm_yunjian
  dialogue_host_voice: zf_xiaoyi
  dialogue_guest_voice: zm_yunyang
output:
  format: mp3
```

Explicit natural-language instructions override this file.

## Pronunciation overrides

`.podcast-pronunciations.yml` is a string-to-string map:

```yaml
SCTFormer: "S C T Former"
Nomniglot: "Nom-ni-glot"
```

The written transcript retains the original term. Only TTS receives the spoken replacement.

## Generated files

- `scan.json`: bounded, privacy-filtered source manifest and excerpts
- `facts.json`: claims, sources, confidence, and evidence kind
- `script.json`: speaker-tagged synthesis input
- `transcript.md`: readable final transcript
- `synthesis.json`: segment cache keys and WAV paths
- `cover.png`: 1400×1400 episode cover
- `<project>-<format>.mp3`: phone-friendly finished episode
