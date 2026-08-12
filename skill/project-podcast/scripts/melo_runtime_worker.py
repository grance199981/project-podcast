from __future__ import annotations

import json
import importlib.util
import os
import pickle
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace


MODEL_ID = "bert-base-multilingual-uncased"


def _distribute_phone(n_phone: int, n_word: int) -> list[int]:
    phones_per_word = [0] * n_word
    for _ in range(n_phone):
        index = phones_per_word.index(min(phones_per_word))
        phones_per_word[index] += 1
    return phones_per_word


def _unused_frontend(*_args, **_kwargs):
    raise RuntimeError("an unused MeloTTS language frontend was invoked")


def build_mixed_frontend_stubs() -> dict[str, ModuleType]:
    names = (
        "melo.text.japanese",
        "melo.text.korean",
        "melo.text.french",
        "melo.text.spanish",
        "melo.text.japanese_bert",
        "melo.text.english_bert",
        "melo.text.french_bert",
        "melo.text.spanish_bert",
    )
    stubs: dict[str, ModuleType] = {}
    for name in names:
        module = ModuleType(name)
        module.text_normalize = _unused_frontend
        module.g2p = _unused_frontend
        module.get_bert_feature = _unused_frontend
        stubs[name] = module
    stubs["melo.text.japanese"].distribute_phone = _distribute_phone
    return stubs


def install_mixed_frontend_compatibility(bert_path: Path) -> None:
    for name, module in build_mixed_frontend_stubs().items():
        sys.modules[name] = module

    from transformers import AutoTokenizer

    original_loader = AutoTokenizer.from_pretrained
    local_path = str(bert_path)
    allowed_ids = {"bert-base-uncased", MODEL_ID, local_path}

    def load_local(cls, model_id, *args, **kwargs):
        if str(model_id) not in allowed_ids:
            raise RuntimeError(f"blocked unexpected tokenizer request: {model_id}")
        kwargs["local_files_only"] = True
        return original_loader(local_path, *args, **kwargs)

    AutoTokenizer.from_pretrained = classmethod(load_local)


def load_packaged_cmudict(cache_path: Path) -> dict[str, object]:
    with cache_path.open("rb") as source:
        payload = pickle.load(source)
    if not isinstance(payload, dict) or not payload:
        raise RuntimeError("MeloTTS packaged CMU dictionary is invalid")
    return payload


def install_packaged_nltk_compatibility(
    cmu_dictionary: dict[str, object],
    nltk_module,
    corpus_module,
    *,
    resource_root: Path,
) -> None:
    original_find = nltk_module.data.find
    packaged_resources = {
        "corpora/cmudict",
        "corpora/cmudict.zip",
        "taggers/averaged_perceptron_tagger",
        "taggers/averaged_perceptron_tagger.zip",
    }

    def find_resource(name, *args, **kwargs):
        if str(name) in packaged_resources:
            return resource_root
        return original_find(name, *args, **kwargs)

    def block_download(name, *_args, **_kwargs):
        raise RuntimeError(f"blocked unexpected NLTK download: {name}")

    nltk_module.data.find = find_resource
    nltk_module.download = block_download
    nltk_module.pos_tag = lambda words: [(word, "NN") for word in words]
    corpus_module.cmudict = SimpleNamespace(dict=lambda: cmu_dictionary)


def main() -> int:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    payload = json.load(sys.stdin)
    output_path = Path(payload["output_path"])
    output_path.parent.mkdir(parents=True, exist_ok=True)

    bert_path = Path(payload["bert_path"])
    melo_spec = importlib.util.find_spec("melo")
    if melo_spec is None or not melo_spec.submodule_search_locations:
        raise RuntimeError("installed MeloTTS package cannot be located")
    melo_package = Path(next(iter(melo_spec.submodule_search_locations)))
    cmu_cache = melo_package / "text" / "cmudict_cache.pickle"

    import nltk
    import nltk.corpus

    install_packaged_nltk_compatibility(
        load_packaged_cmudict(cmu_cache),
        nltk,
        nltk.corpus,
        resource_root=cmu_cache.parent,
    )
    install_mixed_frontend_compatibility(bert_path)

    from transformers import AutoModelForMaskedLM, AutoTokenizer

    from melo.api import TTS
    from melo.text import chinese_bert

    chinese_bert.models[MODEL_ID] = AutoModelForMaskedLM.from_pretrained(
        str(bert_path),
        local_files_only=True,
    ).to("cpu")
    chinese_bert.tokenizers[MODEL_ID] = AutoTokenizer.from_pretrained(
        str(bert_path),
        local_files_only=True,
    )
    model = TTS(
        language="ZH",
        device="cpu",
        use_hf=False,
        config_path=payload["config_path"],
        ckpt_path=payload["checkpoint_path"],
    )
    speaker_id = model.hps.data.spk2id["ZH"]
    model.tts_to_file(
        payload["text"],
        speaker_id,
        str(output_path),
        speed=float(payload["speed"]),
        quiet=True,
    )
    print(json.dumps({"ok": True, "output_path": str(output_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
