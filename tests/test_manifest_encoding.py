import codecs
import pytest

from codedrift.dependency.text_encoding import (
    decode_manifest,
    encode_manifest,
)
from codedrift.dependency.manifest_parser import (
    extract_dependencies,
)
from codedrift.updates.manifest_editor import (
    update_requirement,
)


@pytest.mark.parametrize("encoding", [
    "utf-8",
    "utf-8-sig",
    "utf-16-le-bom",
    "utf-16-be-bom",
    "utf-32-le-bom",
    "utf-32-be-bom",
])
def test_encoding_roundtrip(encoding):
    content = "Flask==2.3.2\r\nrequests==2.31.0\r\n"
    raw = encode_manifest(content, encoding)

    decoded, detected = decode_manifest(raw)

    assert decoded == content
    assert detected == encoding
    assert encode_manifest(decoded, detected) == raw


def test_utf16_requirements(tmp_path):
    content = "flask==2.3.2\nrequests==2.31.0\n"

    (tmp_path / "requirements.txt").write_bytes(
        codecs.BOM_UTF16_LE
        + content.encode("utf-16-le")
    )

    result = extract_dependencies(tmp_path)

    assert result["dependency_count"] == 2
    assert result["warnings"] == []


def test_mixed_encoding_repository(tmp_path):
    (tmp_path / "requirements.txt").write_bytes(
        "flask==2.3.2\n".encode("utf-16")
    )

    dashboard = tmp_path / "dashboard"
    dashboard.mkdir()

    (dashboard / "package.json").write_text(
        '{"dependencies":{"react":"18.2.0"}}',
        encoding="utf-8"
    )

    result = extract_dependencies(tmp_path)

    assert result["dependency_count"] == 2

    assert {
        item["ecosystem"]
        for item in result["dependencies"]
    } == {"pypi", "npm"}


def test_utf16_update_preserves_encoding():
    original = "Flask==2.3.2\r\n"

    raw = encode_manifest(
        original,
        "utf-16-le-bom"
    )

    content, encoding = decode_manifest(raw)

    updated = update_requirement(
        content,
        "flask",
        "2.3.2",
        "3.1.3"
    )

    result = encode_manifest(updated, encoding)

    assert result.startswith(codecs.BOM_UTF16_LE)
    assert result.decode("utf-16") == "Flask==3.1.3\r\n"
