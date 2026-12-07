import hashlib
import json

from slack_evidence_exporter.security.integrity import sha256_file, write_manifest


def test_sha256_file_matches_standard_library(tmp_path):
    source = tmp_path / "conversation.json"
    source.write_text('{"messages": []}\n', encoding="utf-8")

    expected = hashlib.sha256(source.read_bytes()).hexdigest()
    assert sha256_file(source) == expected


def test_manifest_records_hash_and_file_size(tmp_path):
    source = tmp_path / "conversation.json"
    source.write_text('{"messages": []}\n', encoding="utf-8")
    destination = tmp_path / "manifest.json"

    write_manifest([source], destination)
    manifest = json.loads(destination.read_text(encoding="utf-8"))

    assert manifest["algorithm"] == "SHA-256"
    assert manifest["files"][0]["file_name"] == source.name
    assert manifest["files"][0]["sha256"] == sha256_file(source)
    assert manifest["files"][0]["size_bytes"] == source.stat().st_size
