from project_podcast.validation import validate_fact_cards, validate_script


def test_verified_fact_requires_at_least_one_scanned_source():
    errors = validate_fact_cards(
        [
            {
                "claim": "Uses FastAPI",
                "sources": ["missing.md"],
                "confidence": "high",
                "kind": "verified",
            }
        ],
        scanned_paths={"README.md"},
    )
    assert any("missing.md" in error for error in errors)


def test_inference_requires_spoken_qualifier():
    errors = validate_fact_cards(
        [
            {
                "claim": "The cache may reduce requests",
                "sources": ["README.md"],
                "confidence": "low",
                "kind": "inference",
            }
        ],
        scanned_paths={"README.md"},
    )
    assert errors == []


def test_unqualified_inference_is_rejected():
    errors = validate_fact_cards(
        [
            {
                "claim": "The cache reduces all requests",
                "sources": ["README.md"],
                "confidence": "low",
                "kind": "inference",
            }
        ],
        scanned_paths={"README.md"},
    )
    assert any("qualifier" in error for error in errors)


def test_conflict_requires_note():
    errors = validate_fact_cards(
        [
            {
                "claim": "The framework differs",
                "sources": ["README.md", "pyproject.toml"],
                "confidence": "high",
                "kind": "conflict",
            }
        ],
        scanned_paths={"README.md", "pyproject.toml"},
    )
    assert any("conflict_note" in error for error in errors)


def test_dialogue_requires_two_known_speakers():
    errors = validate_script(
        [{"speaker": "host", "text": "你好"}, {"speaker": "guest", "text": "你好"}],
        format="dialogue",
    )
    assert errors == []
    assert validate_script([{"speaker": "host", "text": "只有一个人"}], format="dialogue")


def test_script_rejects_secret_like_content():
    errors = validate_script(
        [{"speaker": "narrator", "text": "API_KEY=not-a-real-key"}],
        format="solo",
    )
    assert any("secret-like" in error for error in errors)


def test_solo_rejects_dialogue_speaker():
    errors = validate_script([{"speaker": "host", "text": "你好"}], format="solo")
    assert any("speaker" in error for error in errors)
