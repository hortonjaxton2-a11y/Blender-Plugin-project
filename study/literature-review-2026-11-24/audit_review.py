"""Verify local evidence references and hashes, not scientific truth or novelty."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    source_doc = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    evidence_doc = json.loads((HERE / "evidence.json").read_text(encoding="utf-8"))
    sources = source_doc["sources"]
    by_id = {s["id"]: s for s in sources}
    assert len(by_id) == len(sources), "Duplicate source IDs"
    evidence = evidence_doc["evidence"]
    by_evidence = {e["id"]: e for e in evidence}
    assert len(by_evidence) == len(evidence), "Duplicate evidence IDs"
    hashes = {}
    for s in sources:
        if "path" in s:
            path = ROOT / s["path"]
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == s["sha256"], f"Source changed: {s['id']}"
            hashes[s["id"]] = digest
            for page in s["reviewed_pages"] + s["visually_checked_pages"]:
                assert 1 <= page <= s["pdf_pages"], f"Bad page: {s['id']} {page}"
        else:
            assert s["urls"] and s["reviewed_sections"], s["id"]
    for e in evidence:
        s = by_id[e["source"]]
        for page in e.get("pdf_pages", []):
            assert page in s["reviewed_pages"], e["id"]
        for section in e.get("sections", []):
            assert section in s["reviewed_sections"], e["id"]
        if "only" in s["access"]:
            assert e.get("insufficient_fulltext") is True, e["id"]
        assert e["implication_kind"] == "project_inference_not_author_claim"
    for claim in evidence_doc["project_claims"]:
        assert claim["evidence"]
        assert all(e in by_evidence for e in claim["evidence"])
        assert all((ROOT / p).exists() for p in claim["local_basis"])
    links_checked = 0
    for name in ["README.md", "retrieval-log.md"]:
        text = (HERE / name).read_text(encoding="utf-8")
        assert "\ufffd" not in text, f"Replacement character in {name}"
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            path = HERE / unquote(target.split("#")[0])
            if path.name == "audit.json":
                continue  # Produced after validation.
            assert path.exists(), f"Broken link in {name}: {target}"
            links_checked += 1
    downloads = json.loads((ROOT / "papers/related-work-2026-11-24/downloads.json").read_text(encoding="utf-8"))
    assert all(by_id[d["id"]]["sha256"] == d["sha256"] for d in downloads)
    prior = json.loads((ROOT / ".research/verification/2026-11-24-preparation-audit.json").read_text(encoding="utf-8"))["package"]
    baseline = {"dist/CoDesign-0.1.0.zip": prior["archive_sha256"]}
    baseline.update({f"plugin/co_design/{name}": item["sha256"] for name, item in prior["files"].items()})
    preserved = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in baseline}
    assert preserved == baseline, "Original plugin/ZIP changed since preparation audit"
    result = {
        "date": "2026-11-24",
        "status": "pass",
        "verification_scope": "local evidence/source references, declared page bounds, downloaded hashes and local links; no scientific truth/novelty verification",
        "source_count": len(sources),
        "local_pdf_count": len(hashes),
        "new_pdf_count": len(downloads),
        "online_selected_section_count": sum(s["access"] == "online_fulltext_selected_sections" for s in sources),
        "incomplete_fulltext_ids": [s["id"] for s in sources if "only" in s["access"]],
        "evidence_count": len(evidence),
        "project_claim_count": len(evidence_doc["project_claims"]),
        "local_links_checked": links_checked,
        "source_hashes": hashes,
        "plugin_and_zip_sha256": preserved,
        "plugin_and_zip_match_prior_preparation_audit": True,
        "new_algorithm_or_host_experiments_run": False,
    }
    (HERE / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"source_hashes", "plugin_and_zip_sha256"}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
