"""Portable structural validation for VoiceLedger multi-agent skill, MCP & marketplace."""

from pathlib import Path


def main() -> int:
    repo = Path(__file__).parents[1]
    root = repo / "skills" / "voiceledger"
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: voiceledger\ndescription:")
    assert "TODO" not in skill
    assert (root / "agents" / "openai.yaml").is_file()
    for meta in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".mcp.json", "server.json", "llms.txt", "action.yml"):
        assert (repo / meta).is_file(), meta
    for name in (
        "analyze.py",
        "build_profile.py",
        "fuse_signals.py",
        "writing_core.py",
        "verify_revision.py",
        "import_arxiv.py",
        "voice_card.py",
        "authorship_mcp.py",
    ):
        assert (root / "scripts" / name).is_file(), name
    for name in ("methodology.md", "workflows.md", "adapters.md", "integrity.md"):
        assert (root / "references" / name).is_file(), name
    print(f"VoiceLedger skill, MCP, and marketplace manifests valid: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
