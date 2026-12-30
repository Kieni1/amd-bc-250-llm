from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "cmd/benchmark"
sys.path.insert(0, str(BENCH))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


common = load_module("benchmark_common_test", BENCH / "benchmark_common.py")
generation = load_module("generation_benchmark_test", BENCH / "generation-benchmark.py")
category = load_module("category_benchmark_test", BENCH / "category-benchmark.py")
runtime_workflow = load_module("runtime_benchmark_test", BENCH / "runtime-benchmark.py")
openwebui_workflow = load_module("openwebui_benchmark_test", BENCH / "openwebui-benchmark.py")
quality_campaign = load_module("quality_campaign_test", BENCH / "quality-campaign.py")


class QualityCampaignFoundationTests(unittest.TestCase):
    def test_translation_benchmark_rejects_stale_display(self):
        message = {"role": "assistant", "content": "Translation withheld",
                   "output": [{"type": "message", "content": [{"type": "output_text", "text": "CHF 152"}]}]}
        with self.assertRaisesRegex(openwebui_workflow.Failure, "displayed output"):
            openwebui_workflow.completed_response_text({"messages": [message]})

    def test_matched_documents_replay(self):
        role = quality_campaign.product_models()["bc250-office-documents"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "bundle.json"
            bundle.write_text(json.dumps({"schema": 1, "cases": [{"id": "q", "question": "Frist?",
                               "evidence": [], "answer_oracle": {"required": ["10"]}}]}))
            with patch.object(quality_campaign, "OllamaClient") as ctor:
                client = ctor.return_value
                client.digest.return_value = "sample"
                client.json_request.return_value = {"message": {"content": "10"}, "done_reason": "stop"}
                for value in (0.3, 0.5, 1.0):
                    args = SimpleNamespace(bundle=str(bundle), models=[role["base_model_id"]],
                            ollama_url="mock", timeout=1, output_dir=str(root / str(value)),
                            documents_temperature=value, num_predict=1024)
                    self.assertEqual(quality_campaign.run_fixed_replay(args), 0)
                    request = client.json_request.call_args.args[1]
                    self.assertEqual(request["options"]["temperature"], value)
                    self.assertEqual(request["options"]["num_keep"], 1024)
                    self.assertNotIn("think", request)
                    self.assertEqual(request["messages"][0]["role"], "system")
                    self.assertNotIn("{{CURRENT_DATE}}", request["messages"][0]["content"])
                args.models = ["unrelated"]
                with self.assertRaises(quality_campaign.BenchmarkError):
                    quality_campaign.run_fixed_replay(args)

    def test_campaign_audit_matches_current_package_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(manifest=None, output_dir=str(Path(tmp) / "audit"))
            self.assertEqual(quality_campaign.run_audit(args), 0)
            summary = json.loads((Path(tmp) / "audit" / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["qualification_counts"]["pass"], 10)
            self.assertEqual(summary["qualification_counts"]["quality-fail"], 0)
            self.assertEqual(quality_campaign.load_object(quality_campaign.DEFAULT_CAMPAIGN, "campaign")["retrieval_control"]["top_k"], 6)

    def test_campaign_manifest_tracks_managed_challengers_and_source_integrated_sampler(self) -> None:
        manifest = json.loads((ROOT / "examples/benchmark/quality-campaign.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["language_weights"], {"de": 0.45, "fr": 0.45, "en": 0.10})
        by_id = {row["id"]: row for row in manifest["challengers"]}
        self.assertEqual(by_id["lfm3-1.7b"]["package_state"], "package-managed")
        self.assertEqual(by_id["nemotron-3.5-bolt-e4b"]["package_state"], "package-managed")
        self.assertEqual(by_id["qwen3-embedding-0.6b"]["package_state"], "already-packaged")
        self.assertEqual(manifest["setting_hypotheses"][0]["status"], "device-long-run-review")
        by_hypothesis = {row["id"]: row for row in manifest["setting_hypotheses"]}
        candidate = by_hypothesis["qwen35-upstream-thinking-sampler-20261101"]
        self.assertEqual(candidate["status"], "device-comparison-complete-retain-control")
        self.assertIs(candidate["request_policy"]["think"], True)
        self.assertEqual(candidate["request_policy"]["temperature"], 1.0)
        self.assertEqual(candidate["request_policy"]["top_p"], 0.95)
        self.assertEqual(candidate["decision"], "retain-current-control")
        self.assertEqual(candidate["device_evidence"]["semantic_pass_control"], "72/72")
        self.assertEqual(candidate["device_evidence"]["semantic_pass_candidate"], "72/72")
        self.assertEqual(candidate["request_policy"]["presence_penalty"], 1.5)
        self.assertEqual(candidate["request_policy"]["repeat_penalty"], 1.0)
        self.assertEqual(candidate["request_policy"]["max_tokens"], 6144)

    def test_corpus_inventory_records_external_pdf_provenance_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            nested = corpus / "nested"
            nested.mkdir(parents=True)
            first = corpus / "Richtlinie 01.pdf"
            duplicate = nested / "copie.pdf"
            invalid = corpus / "not-really.pdf"
            ignored = corpus / "notes.txt"
            first.write_bytes(b"%PDF-1.7\nsynthetic\n")
            duplicate.write_bytes(first.read_bytes())
            invalid.write_bytes(b"not a pdf")
            ignored.write_text("ignore me", encoding="utf-8")
            output = root / "inventory"
            args = SimpleNamespace(
                corpus_dir=str(corpus),
                corpus_id="public-office-pdfs",
                description="Synthetic inventory test",
                output_dir=str(output),
            )
            self.assertEqual(quality_campaign.run_corpus_inventory(args), 0)
            inventory = json.loads(
                (output / "corpus-inventory.json").read_text(encoding="utf-8")
            )
            self.assertEqual(inventory["corpus_id"], "public-office-pdfs")
            self.assertEqual(len(inventory["documents"]), 3)
            by_file = {row["file"]: row for row in inventory["documents"]}
            self.assertTrue(by_file["Richtlinie 01.pdf"]["pdf_header_valid"])
            self.assertFalse(by_file["not-really.pdf"]["pdf_header_valid"])
            duplicate_rows = [
                row for row in inventory["documents"] if "duplicate_of" in row
            ]
            self.assertEqual(len(duplicate_rows), 1)
            duplicate_row = duplicate_rows[0]
            original_ids = {
                by_file["nested/copie.pdf"]["id"],
                by_file["Richtlinie 01.pdf"]["id"],
            }
            self.assertIn(duplicate_row["id"], original_ids)
            self.assertIn(duplicate_row["duplicate_of"], original_ids)
            self.assertNotEqual(duplicate_row["id"], duplicate_row["duplicate_of"])
            self.assertIsNone(by_file["Richtlinie 01.pdf"]["annotation"]["language"])
            self.assertTrue(
                all(
                    quality_campaign.SAFE_LOGICAL_ID.fullmatch(row["id"])
                    for row in inventory["documents"]
                )
            )
            summary = json.loads(
                (output / "inventory-summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["byte_identical_duplicates"], 1)
            self.assertEqual(summary["invalid_pdf_headers"], 1)

    def test_corpus_inventory_rejects_symlinked_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            target = root / "outside.pdf"
            target.write_bytes(b"%PDF-1.7\n")
            (corpus / "linked.pdf").symlink_to(target)
            with self.assertRaisesRegex(quality_campaign.BenchmarkError, "symlink"):
                quality_campaign.inventory_external_pdfs(corpus)

    def test_corpus_manifest_allows_empty_questions_before_gold_phase(self) -> None:
        manifest = {
            "schema": 1,
            "corpus_id": "step4",
            "documents": [
                {
                    "id": "doc",
                    "file": "doc.pdf",
                    "sha256": "0" * 64,
                    "size_bytes": 0,
                    "language": "de",
                    "document_type": "pdf",
                }
            ],
            "questions": [],
        }
        documents, questions = quality_campaign.validate_manifest_shape(manifest)
        self.assertEqual(list(documents), ["doc"])
        self.assertEqual(questions, [])

    def test_external_corpus_manifest_runtime_matches_declared_scalar_types(self) -> None:
        base = {
            "schema": 1,
            "corpus_id": "strict-types",
            "documents": [
                {
                    "id": "doc",
                    "file": "doc.pdf",
                    "sha256": "0" * 64,
                    "size_bytes": 0,
                    "language": "de",
                    "document_type": "pdf",
                }
            ],
            "questions": [
                {
                    "id": "q",
                    "question": "Welche Angabe gilt?",
                    "query_language": "de",
                    "supported": True,
                    "required_evidence": [
                        {"document_id": "doc", "contains": "Angabe", "page": 1}
                    ],
                }
            ],
        }
        cases = (
            ("schema", lambda value: value.__setitem__("schema", True), "schema must be 1"),
            (
                "size_bytes",
                lambda value: value["documents"][0].__setitem__("size_bytes", True),
                "size_bytes must be a non-negative integer",
            ),
            (
                "evidence_page",
                lambda value: value["questions"][0]["required_evidence"][0].__setitem__(
                    "page", True
                ),
                "evidence page must be >= 1",
            ),
            (
                "acceptable_evidence_null",
                lambda value: value["questions"][0].__setitem__(
                    "acceptable_evidence", None
                ),
                "acceptable_evidence must be an array",
            ),
            (
                "conflicting_evidence_null",
                lambda value: value["questions"][0].__setitem__(
                    "conflicting_evidence", None
                ),
                "conflicting_evidence must be an array",
            ),
        )
        for label, mutate, expected in cases:
            with self.subTest(label=label):
                manifest = json.loads(json.dumps(base))
                mutate(manifest)
                with self.assertRaisesRegex(quality_campaign.BenchmarkError, expected):
                    quality_campaign.validate_manifest_shape(manifest)

    def test_external_corpus_manifest_rejects_path_escape(self) -> None:
        manifest = {
            "schema": 1,
            "corpus_id": "x",
            "documents": [
                {
                    "id": "doc", "file": "../escape.pdf", "sha256": "0" * 64,
                    "size_bytes": 0, "language": "de", "document_type": "pdf",
                }
            ],
            "questions": [
                {
                    "id": "q", "question": "?", "query_language": "de",
                    "supported": True,
                    "required_evidence": [{"document_id": "doc", "contains": "x"}],
                }
            ],
        }
        with self.assertRaisesRegex(quality_campaign.BenchmarkError, "safe relative path"):
            quality_campaign.validate_manifest_shape(manifest)

    def test_external_corpus_manifest_rejects_unsafe_logical_ids(self) -> None:
        manifest = {
            "schema": 1,
            "corpus_id": "x",
            "documents": [
                {
                    "id": "../doc",
                    "file": "doc.pdf",
                    "sha256": "0" * 64,
                    "size_bytes": 0,
                    "language": "de",
                    "document_type": "pdf",
                }
            ],
            "questions": [
                {
                    "id": "q",
                    "question": "?",
                    "query_language": "de",
                    "supported": True,
                    "required_evidence": [
                        {"document_id": "../doc", "contains": "x"}
                    ],
                }
            ],
        }
        with self.assertRaisesRegex(
            quality_campaign.BenchmarkError, "safe logical IDs"
        ):
            quality_campaign.validate_manifest_shape(manifest)

        manifest["documents"][0]["id"] = "doc"
        manifest["questions"][0]["required_evidence"][0]["document_id"] = "doc"
        manifest["questions"][0]["id"] = "question/one"
        with self.assertRaisesRegex(
            quality_campaign.BenchmarkError, "safe logical IDs"
        ):
            quality_campaign.validate_manifest_shape(manifest)

    def test_external_corpus_manifest_rejects_control_characters_in_filename(self) -> None:
        manifest = {
            "schema": 1,
            "corpus_id": "x",
            "documents": [
                {
                    "id": "doc", "file": "bad\nname.pdf", "sha256": "0" * 64,
                    "size_bytes": 0, "language": "de", "document_type": "pdf",
                }
            ],
            "questions": [
                {
                    "id": "q", "question": "?", "query_language": "de",
                    "supported": True,
                    "required_evidence": [{"document_id": "doc", "contains": "x"}],
                }
            ],
        }
        with self.assertRaisesRegex(quality_campaign.BenchmarkError, "control characters"):
            quality_campaign.validate_manifest_shape(manifest)

    def test_tika_extraction_crosses_rootful_namespace_without_rooting_campaign(self) -> None:
        quality_campaign.rootful_podman_command.cache_clear()
        completed = subprocess.CompletedProcess
        with patch.object(quality_campaign.os, "geteuid", return_value=1000), patch.object(
            quality_campaign.subprocess,
            "run",
            side_effect=[
                completed(["sudo", "-n", "true"], 1, b"", b"credential required"),
                completed(["sudo", "-v"], 0, b"", b""),
                completed(["sudo", "-n", "podman", "inspect", "open-webui"], 0, b"{}", b""),
            ],
        ) as run:
            self.assertEqual(
                quality_campaign.rootful_podman_command("open-webui"),
                ("sudo", "-n", "podman"),
            )
        self.assertEqual(run.call_args_list[0].args[0], ["sudo", "-n", "true"])
        self.assertEqual(run.call_args_list[1].args[0], ["sudo", "-v"])
        self.assertEqual(
            run.call_args_list[2].args[0],
            ["sudo", "-n", "podman", "inspect", "open-webui"],
        )
        quality_campaign.rootful_podman_command.cache_clear()

    def test_tika_extraction_rejects_no_text_placeholder_as_quality_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            source = corpus / "document.pdf"
            source.write_bytes(b"synthetic-pdf")
            manifest = {
                "schema": 1,
                "corpus_id": "synthetic",
                "documents": [
                    {
                        "id": "doc",
                        "file": source.name,
                        "sha256": quality_campaign.sha256_file(source),
                        "size_bytes": source.stat().st_size,
                        "language": "de",
                        "document_type": "pdf",
                    }
                ],
                "questions": [
                    {
                        "id": "q",
                        "question": "Ist Text vorhanden?",
                        "query_language": "de",
                        "supported": False,
                        "required_evidence": [],
                    }
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output = root / "tika"
            args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                container="open-webui",
                tika_url="http://tika:9998/tika/json/md",
                output_dir=str(output),
            )
            raw = json.dumps(
                {"tk:content": quality_campaign.NO_TEXT_PLACEHOLDER}
            ).encode()
            with patch.object(quality_campaign, "tika_extract", return_value=raw):
                self.assertEqual(quality_campaign.run_tika(args), 3)
            row = json.loads(
                (output / "results.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
            self.assertEqual(row["outcome"], "quality-fail")
            self.assertFalse(row["checks"]["usable_content"])
            self.assertEqual(
                (output / "extraction" / "doc.txt").read_text(encoding="utf-8"),
                "",
            )

    def test_tika_extraction_reports_invalid_json_as_runtime_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            source = corpus / "document.pdf"
            source.write_bytes(b"synthetic-pdf")
            manifest = {
                "schema": 1,
                "corpus_id": "synthetic",
                "documents": [
                    {
                        "id": "doc",
                        "file": source.name,
                        "sha256": quality_campaign.sha256_file(source),
                        "size_bytes": source.stat().st_size,
                        "language": "de",
                        "document_type": "pdf",
                    }
                ],
                "questions": [
                    {
                        "id": "q",
                        "question": "Ist Text vorhanden?",
                        "query_language": "de",
                        "supported": False,
                        "required_evidence": [],
                    }
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output = root / "tika"
            args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                container="open-webui",
                tika_url="http://tika:9998/tika/json/md",
                output_dir=str(output),
            )
            with patch.object(
                quality_campaign, "tika_extract", return_value=b"not-json"
            ):
                self.assertEqual(quality_campaign.run_tika(args), 2)
            row = json.loads(
                (output / "results.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
            self.assertEqual(row["outcome"], "infra-fail")
            self.assertIn("invalid JSON/UTF-8", row["diagnostics"][0])

    def test_gold_validation_binds_questions_to_exact_tika_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            source = corpus / "policy.pdf"
            source.write_bytes(b"synthetic-pdf")
            manifest = {
                "schema": 1,
                "corpus_id": "gold-synthetic",
                "documents": [
                    {
                        "id": "policy",
                        "file": source.name,
                        "sha256": quality_campaign.sha256_file(source),
                        "size_bytes": source.stat().st_size,
                        "language": "de",
                        "document_type": "pdf",
                    }
                ],
                "questions": [],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            tika_output = root / "tika"
            tika_args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                container="open-webui",
                tika_url="http://tika:9998/tika/json/md",
                output_dir=str(tika_output),
            )
            raw = json.dumps(
                {"tk:content": "Richtlinie P-17 gilt ab 4. September 2026."}
            ).encode()
            with patch.object(quality_campaign, "tika_extract", return_value=raw):
                self.assertEqual(quality_campaign.run_tika(tika_args), 0)

            manifest["questions"] = [
                {
                    "id": "q1",
                    "question": "Welche Richtlinie gilt?",
                    "query_language": "fr",
                    "answer_language": "fr",
                    "supported": True,
                    "required_evidence": [
                        {"document_id": "policy", "contains": "Richtlinie P-17"}
                    ],
                    "exact_values": {"identifiers": ["P-17"]},
                }
            ]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            output = root / "gold"
            args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                tika_results=str(tika_output),
                output_dir=str(output),
            )
            self.assertEqual(quality_campaign.run_gold_validate(args), 0)
            summary = json.loads(
                (output / "gold-summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["by_language_pair"], {"fr->de": 1})
            self.assertEqual(summary["supported_questions"], 1)

            manifest["questions"][0]["required_evidence"][0]["contains"] = "NICHT VORHANDEN"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            failed = root / "gold-failed"
            args.output_dir = str(failed)
            self.assertEqual(quality_campaign.run_gold_validate(args), 3)
            row = json.loads(
                (failed / "results.jsonl").read_text(encoding="utf-8").splitlines()[0]
            )
            self.assertEqual(row["outcome"], "quality-fail")
            self.assertIn("anchor not found", row["diagnostics"][0])

    def test_retrieval_case_scores_required_exact_and_conflicting_evidence(self) -> None:
        question = {
            "supported": True,
            "required_evidence": [{"document_id": "d1", "contains": "REF-81"}],
            "acceptable_evidence": [],
            "conflicting_evidence": [{"document_id": "d2", "contains": "archived"}],
            "exact_values": {"identifiers": ["REF-81"], "dates": ["4. September 2026"]},
        }
        chunks = [
            {"chunk_id": "c0", "document_id": "d2", "text": "archived old rule"},
            {"chunk_id": "c1", "document_id": "d1", "text": "REF-81 gilt am 4. September 2026"},
        ]
        score = quality_campaign.retrieval_case(question, chunks, 2)
        self.assertEqual(score["first_relevant_rank"], 2)
        self.assertFalse(score["recall_at_1"])
        self.assertTrue(score["recall_at_3"])
        self.assertTrue(score["required_support_recovered"])
        self.assertTrue(score["exact_values_ok"])
        self.assertEqual(score["conflicting_chunks"], 1)

    def test_retrieval_rankings_require_explicit_arm_identity(self) -> None:
        schema = json.loads(
            (ROOT / "examples/benchmark/retrieval-rankings.schema.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertIn("arm_id", schema["required"])
        with tempfile.TemporaryDirectory() as tmp:
            rankings = Path(tmp) / "rankings.jsonl"
            rankings.write_text(
                json.dumps(
                    {
                        "question_id": "q",
                        "ranked_chunks": [],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                quality_campaign.BenchmarkError, "arm_id must be non-empty text"
            ):
                quality_campaign.load_rankings(rankings)

    def test_retrieval_runner_excludes_unsupported_questions_from_recall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            document = corpus / "policy.txt"
            document.write_text(
                "Richtlinie P-17 gilt ab 4. September 2026.\n",
                encoding="utf-8",
            )
            digest = quality_campaign.sha256_file(document)
            manifest = {
                "schema": 1,
                "corpus_id": "synthetic",
                "documents": [
                    {
                        "id": "policy",
                        "file": "policy.txt",
                        "sha256": digest,
                        "size_bytes": document.stat().st_size,
                        "language": "de",
                        "document_type": "text",
                    }
                ],
                "questions": [
                    {
                        "id": "supported",
                        "question": "Welche Richtlinie gilt?",
                        "query_language": "de",
                        "supported": True,
                        "required_evidence": [
                            {"document_id": "policy", "contains": "P-17"}
                        ],
                        "exact_values": {"identifiers": ["P-17"]},
                    },
                    {
                        "id": "unsupported",
                        "question": "Wie hoch ist die Vertragsstrafe?",
                        "query_language": "fr",
                        "supported": False,
                        "required_evidence": [],
                    },
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            rankings_path = root / "rankings.jsonl"
            rankings_path.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "question_id": "supported",
                                "arm_id": "control-jina-dense-k4-1500-200",
                                "ranked_chunks": [
                                    {
                                        "chunk_id": "policy:0",
                                        "document_id": "policy",
                                        "text": "Richtlinie P-17 gilt ab 4. September 2026.",
                                        "score": 0.9,
                                    }
                                ],
                            }
                        ),
                        json.dumps(
                            {
                                "question_id": "unsupported",
                                "arm_id": "control-jina-dense-k4-1500-200",
                                "ranked_chunks": [
                                    {
                                        "chunk_id": "policy:1",
                                        "document_id": "policy",
                                        "text": "Richtlinie P-17 gilt ab 4. September 2026.",
                                        "score": 0.4,
                                    }
                                ],
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            output = root / "retrieval"
            args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                rankings=str(rankings_path),
                arms=None,
                arm="control-jina-dense-k4-1500-200",
                output_dir=str(output),
            )
            self.assertEqual(quality_campaign.run_retrieval_score(args), 0)
            summary = json.loads(
                (output / "retrieval-summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["questions"], 2)
            self.assertEqual(summary["recall_eligible_questions"], 1)
            self.assertEqual(summary["recall_at_1"], 1.0)
            self.assertEqual(
                summary["by_language_pair"]["fr->none"]["recall_eligible_questions"],
                0,
            )

            wrong_arm_rankings = root / "rankings-wrong-arm.jsonl"
            wrong_arm_rankings.write_text(
                rankings_path.read_text(encoding="utf-8").replace(
                    "control-jina-dense-k4-1500-200",
                    "small-chunk-jina-dense-k4-1000-100",
                ),
                encoding="utf-8",
            )
            wrong_arm_args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                rankings=str(wrong_arm_rankings),
                arms=None,
                arm="control-jina-dense-k4-1500-200",
                output_dir=str(root / "retrieval-wrong-arm"),
            )
            with self.assertRaisesRegex(
                quality_campaign.BenchmarkError, "declares arm.*expected"
            ):
                quality_campaign.run_retrieval_score(wrong_arm_args)

            retrieval_summary_path = output / "retrieval-summary.json"
            retrieval_summary = json.loads(
                retrieval_summary_path.read_text(encoding="utf-8")
            )
            original_rankings_name = retrieval_summary["inputs"]["rankings"]["name"]
            retrieval_summary["inputs"]["rankings"]["name"] = "../rankings.jsonl"
            retrieval_summary_path.write_text(
                json.dumps(retrieval_summary, indent=2) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                quality_campaign.BenchmarkError, "must be a local file name"
            ):
                quality_campaign.retrieval_result_record(output)
            retrieval_summary["inputs"]["rankings"]["name"] = original_rankings_name
            retrieval_summary_path.write_text(
                json.dumps(retrieval_summary, indent=2) + "\n",
                encoding="utf-8",
            )

            alternate_rankings = root / "rankings-small.jsonl"
            alternate_rankings.write_text(
                rankings_path.read_text(encoding="utf-8").replace(
                    "control-jina-dense-k4-1500-200",
                    "small-chunk-jina-dense-k4-1000-100",
                ),
                encoding="utf-8",
            )
            alternate_output = root / "retrieval-small"
            alternate_args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                rankings=str(alternate_rankings),
                arms=None,
                arm="small-chunk-jina-dense-k4-1000-100",
                output_dir=str(alternate_output),
            )
            self.assertEqual(quality_campaign.run_retrieval_score(alternate_args), 0)

            compare_output = root / "comparison"
            compare_args = SimpleNamespace(
                result_dir=[str(output), str(alternate_output)],
                output_dir=str(compare_output),
            )
            self.assertEqual(quality_campaign.run_retrieval_compare(compare_args), 0)
            comparison_path = compare_output / "retrieval-comparison.json"
            comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
            self.assertIsNone(comparison["selection"])
            self.assertEqual(len(comparison["arms"]), 2)

            freeze_output = root / "freeze"
            freeze_args = SimpleNamespace(
                comparison=str(comparison_path),
                selected_result_dir=str(output),
                selection_note="Control retained for synthetic regression.",
                output_dir=str(freeze_output),
            )
            self.assertEqual(quality_campaign.run_retrieval_freeze(freeze_args), 0)
            frozen_retrieval = json.loads(
                (freeze_output / "frozen-retrieval.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                frozen_retrieval["selected_arm"]["id"],
                "control-jina-dense-k4-1500-200",
            )

            fixed_output = root / "fixed"
            fixed_args = SimpleNamespace(
                freeze=str(freeze_output / "frozen-retrieval.json"),
                corpus_dir=str(corpus),
                output_dir=str(fixed_output),
            )
            self.assertEqual(quality_campaign.run_fixed_export(fixed_args), 0)
            frozen = json.loads(
                (fixed_output / "fixed-evidence.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                frozen["rankings_sha256"], quality_campaign.sha256_file(rankings_path)
            )
            self.assertEqual(
                frozen["retrieval_freeze_sha256"],
                quality_campaign.sha256_file(freeze_output / "frozen-retrieval.json"),
            )

    def test_retrieval_scoring_requires_gold_questions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus"
            corpus.mkdir()
            document = corpus / "doc.pdf"
            document.write_bytes(b"%PDF-1.7\n")
            manifest = {
                "schema": 1,
                "corpus_id": "step5",
                "documents": [
                    {
                        "id": "doc",
                        "file": "doc.pdf",
                        "sha256": quality_campaign.sha256_file(document),
                        "size_bytes": document.stat().st_size,
                        "language": "de",
                        "document_type": "pdf",
                    }
                ],
                "questions": [],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            rankings = root / "rankings.jsonl"
            rankings.write_text("", encoding="utf-8")
            args = SimpleNamespace(
                manifest=str(manifest_path),
                corpus_dir=str(corpus),
                rankings=str(rankings),
                arms=None,
                arm="control-jina-dense-k4-1500-200",
                output_dir=str(root / "out"),
            )
            with self.assertRaisesRegex(
                quality_campaign.BenchmarkError, "at least one gold question"
            ):
                quality_campaign.run_retrieval_score(args)

    def test_named_retrieval_arms_require_fresh_indexes(self) -> None:
        document, arms = quality_campaign.load_arms(ROOT / "examples/benchmark/retrieval-arms.json")
        self.assertEqual(document["control"], "broader-jina-dense-k6-1500-200")
        self.assertEqual(arms["hybrid-jina-k6-1500-200"]["top_k"], 6)
        self.assertTrue(all(arm["fresh_index_required"] for arm in arms.values()))
        self.assertEqual(len(arms), 10)

    def test_rag_evidence_and_citation_integrity(self):
        q = {"supported": True, "acceptable_evidence": [{"document_id": "A", "page": 2, "contains": "30"}]}
        hit = {"document_id": "A", "text": "30 days", "page": 2}
        for chunks in ([], [dict(hit, page=1)], [dict(hit, text="300 days")]):
            self.assertFalse(quality_campaign.retrieval_case(q, chunks, 6)["overall"])
        self.assertTrue(quality_campaign.retrieval_case(q, [dict(hit, page=1)] * 5 + [hit], 6)["recall_at_6"])
        workflow = openwebui_workflow
        for key, answer in [("six", "sixty months"), ("30", "300 days"), ("CACHE-ZH-9917", "CACHE-ZH-99170")]:
            self.assertFalse(workflow.rag_fact(key, answer))
        result = {"sources": [{"document": ["30 days"], "metadata": [{"file_id": "abc"}]}]}
        for citation, fid in [("", "abc"), ("[2]", "abc"), ("[1]", "other"), ("[1#2]", "abc")]:
            self.assertFalse(workflow.cited_evidence(result, citation, fid, ["30"]))
        self.assertTrue(workflow.cited_evidence(result, "[1]", "abc", ["30"]))

    def test_fixed_evidence_prompt_forbids_external_fact_filling(self) -> None:
        prompt = quality_campaign.fixed_prompt(
            {
                "question": "Welche Frist gilt?",
                "query_language": "de",
                "answer_language": "de",
                "evidence": [
                    {"document_id": "d", "chunk_id": "c", "text": "Die Frist beträgt drei Monate."}
                ],
            }
        )
        self.assertIn("only from the fixed retrieved evidence", prompt)
        self.assertIn("Do not use external/model knowledge", prompt)
        self.assertIn("[d:c]", prompt)

    def test_campaign_dispatcher_is_public_benchmark_surface(self) -> None:
        dispatcher = (BENCH / "benchmark.sh").read_text(encoding="utf-8")
        self.assertIn("bc250 advanced benchmark campaign audit", dispatcher)
        self.assertIn("bc250 advanced benchmark campaign corpus-inventory", dispatcher)
        self.assertIn("bc250 advanced benchmark campaign gold-validate", dispatcher)
        self.assertIn("bc250 advanced benchmark campaign retrieval-compare", dispatcher)
        self.assertIn("bc250 advanced benchmark campaign retrieval-freeze", dispatcher)
        self.assertIn("bc250 advanced benchmark campaign fixed-export --freeze", dispatcher)
        self.assertIn('exec python3 "$CAMPAIGN" "$@"', dispatcher)



class CredentialHardeningTests(unittest.TestCase):
    def test_openwebui_benchmark_token_rejects_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "token"
            target.write_text("secret\n", encoding="utf-8")
            target.chmod(0o600)
            link = Path(tmp) / "token-link"
            link.symlink_to(target)
            with self.assertRaisesRegex(openwebui_workflow.Failure, "must not be a symlink"):
                openwebui_workflow.token_from(str(link))

    def test_revalidate_token_validator_rejects_symlink(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        start = source.index("validate_protected_token_file() {")
        end = source.index("\nvalidate_owui_token_file() {", start)
        function = source[start:end]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "token"
            target.write_text("secret\n", encoding="utf-8")
            target.chmod(0o600)
            link = Path(tmp) / "token-link"
            link.symlink_to(target)
            result = subprocess.run(
                ["bash", "-c", function + '\nvalidate_protected_token_file "$1"', "test", str(link)],
                text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must not be a symlink", result.stderr)


class BenchmarkResourceResolutionTests(unittest.TestCase):
    def test_fixture_resolution_prefers_source_tree_without_explicit_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_root = root / "source"
            source_fixtures = source_root / "examples" / "benchmark"
            installed_share = root / "installed-share"
            source_fixtures.mkdir(parents=True)
            (installed_share / "benchmark").mkdir(parents=True)

            with (
                patch.object(common, "SOURCE_ROOT", source_root),
                patch.object(common, "DEFAULT_PACKAGE_SHARE", installed_share),
                patch.dict(os.environ, {}, clear=False),
            ):
                os.environ.pop("BC250_SHARE", None)
                os.environ.pop("BC250_BENCH_FIXTURES", None)
                self.assertEqual(common.benchmark_fixture_root(), source_fixtures)

    def test_fixture_resolution_uses_installed_share_and_explicit_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_root = root / "source-without-fixtures"
            installed_share = root / "installed-share"
            explicit_share = root / "explicit-share"
            explicit_fixtures = root / "explicit-fixtures"

            with (
                patch.object(common, "SOURCE_ROOT", source_root),
                patch.object(common, "DEFAULT_PACKAGE_SHARE", installed_share),
                patch.dict(os.environ, {}, clear=False),
            ):
                os.environ.pop("BC250_SHARE", None)
                os.environ.pop("BC250_BENCH_FIXTURES", None)
                self.assertEqual(
                    common.benchmark_fixture_root(), installed_share / "benchmark"
                )

                os.environ["BC250_SHARE"] = str(explicit_share)
                self.assertEqual(
                    common.benchmark_fixture_root(), explicit_share / "benchmark"
                )

                os.environ["BC250_BENCH_FIXTURES"] = str(explicit_fixtures)
                self.assertEqual(common.benchmark_fixture_root(), explicit_fixtures)

    def test_owui_translation_uses_shared_fixture_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "translation-office.json"
            fixture.write_text("[]\n", encoding="utf-8")
            output = root / "results"
            args = SimpleNamespace(
                output_dir=str(output),
                url="http://127.0.0.1:3000",
                timeout=1.0,
                token_file=str(root / "unused-token"),
            )

            with (
                patch.object(
                    openwebui_workflow,
                    "benchmark_fixture_path",
                    return_value=fixture,
                ) as resolver,
                patch.object(openwebui_workflow, "owui_client", return_value=object()),
                patch.object(openwebui_workflow, "simple_meta"),
                patch.object(openwebui_workflow, "finish"),
            ):
                self.assertEqual(openwebui_workflow.cmd_owui_translation(args), 0)

            resolver.assert_called_once_with("translation-office.json")
            self.assertEqual(
                (output / "fixtures" / fixture.name).read_text(encoding="utf-8"),
                "[]\n",
            )


    def test_owui_translation_finalizes_through_completed_endpoint(self) -> None:
        class FakeClient:
            def __init__(self) -> None:
                self.calls: list[tuple[str, dict]] = []

            def post(self, path: str, payload: dict) -> dict:
                self.calls.append((path, payload))
                if path == "/api/chat/completions":
                    return {
                        "id": "assistant-message-1",
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": "Les règles d'occupation doivent être respectées.",
                                }
                            }
                        ],
                    }
                if path == "/api/chat/completed":
                    self.assert_completed_payload(payload)
                    return {
                        "id": payload["id"],
                        "messages": [
                            {"role": "user", "content": payload["messages"][0]["content"]},
                            {
                                "role": "assistant",
                                "content": "Translation withheld: recommendation strengthened to obligation",
                                "output": [{"type": "message", "content": [{"type": "output_text",
                                            "text": "Translation withheld: recommendation strengthened to obligation"}]}],
                            },
                        ],
                    }
                raise AssertionError(path)

            @staticmethod
            def assert_completed_payload(payload: dict) -> None:
                assert payload["model"] == "bc250-office-translation-de-fr"
                uuid.UUID(str(payload["id"]))
                assert payload["chat_id"] == ""
                assert payload["session_id"] == ""
                assert payload["messages"][-1]["role"] == "assistant"
                reply = payload["messages"][-1]
                assert reply["output"][0]["content"][0]["text"] == reply["content"]
                assert "finish_reason" in reply

        client = FakeClient()
        raw, completed, final = openwebui_workflow.finalized_plain_chat(
            client,  # type: ignore[arg-type]
            "bc250-office-translation-de-fr",
            "Die Regeln sollten beachtet werden.",
        )
        self.assertIn("doivent", openwebui_workflow.response_text(raw))
        self.assertIn("Translation withheld", final)
        uuid.UUID(str(completed["id"]))
        self.assertEqual(
            [path for path, _payload in client.calls],
            ["/api/chat/completions", "/api/chat/completed"],
        )


    def test_benchmark_reports_reversed_obligation_and_accepts_phrasing(self) -> None:
        self.assertTrue(common.translation_modality_mismatch(
            "Sie müssen zahlen.", "Vous ne devez pas payer.", "de", "fr"))
        self.assertIsNone(common.translation_modality_mismatch(
            "La facture doit être payée.", "Die Rechnung ist zu bezahlen.", "fr", "de"))

    def test_owui_translation_guarded_raw_modality_failure_is_product_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "translation-office.json"
            fixture.write_text(
                json.dumps(
                    [
                        {
                            "id": "de-fr-recommendation-modality",
                            "source_language": "de",
                            "target_language": "fr",
                            "input": "Die Regeln sollten beachtet werden.",
                            "required_any": ["devraient"],
                            "forbidden": ["doivent"],
                            "preserve": [],
                            "numeric_values": [],
                            "min_words": 3,
                        }
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            output = root / "results"
            args = SimpleNamespace(
                output_dir=str(output),
                url="http://127.0.0.1:3000",
                timeout=1.0,
                token_file=str(root / "unused-token"),
            )
            raw = {
                "id": "raw-message",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Les règles doivent être respectées.",
                        },
                        "finish_reason": "stop",
                    }
                ],
            }
            completed = {"id": "completed-message"}
            final = (
                "Translation withheld: BC-250 detected a possible translation "
                "integrity mismatch (clause 1: recommendation strengthened to "
                "obligation (sollte -> doit)). Please review or retry the translation."
            )

            with (
                patch.object(
                    openwebui_workflow,
                    "benchmark_fixture_path",
                    return_value=fixture,
                ),
                patch.object(openwebui_workflow, "owui_client", return_value=object()),
                patch.object(
                    openwebui_workflow,
                    "finalized_plain_chat",
                    return_value=(raw, completed, final),
                ),
                patch.object(openwebui_workflow, "simple_meta"),
                patch.object(openwebui_workflow, "finish"),
            ):
                self.assertEqual(openwebui_workflow.cmd_owui_translation(args), 0)

            rows = [
                json.loads(line)
                for line in (output / "results.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row["outcome"], "pass")
            self.assertEqual(row["raw_translation_outcome"], "quality-fail")
            self.assertIn("modality", row["raw_failure_kinds"])
            self.assertEqual(row["product_guard"], "pass-withheld")
            self.assertFalse(row["delivered_translation"])
            self.assertFalse(row["successful_delivery"])
            delivery = json.loads((output / "translation-delivery.json").read_text())
            self.assertEqual(delivery, {"cases": 1, "successful_delivery": 0,
                                        "withheld_failed_checks": 1, "withheld_passing_checks": 0})
            self.assertTrue(row["checks"]["product_integrity_guard"])



class GenerationPolicyTests(unittest.TestCase):
    def test_neutral_generate_overrides_system_without_raw_mode(self) -> None:
        payload = generation.generate_payload(
            "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
            "test",
            128,
            "neutral",
            "omit",
            "30m",
        )
        self.assertEqual(payload["system"], generation.NEUTRAL_SYSTEM)
        self.assertEqual(payload["options"], {"temperature": 0, "num_predict": 128})
        self.assertNotIn("raw", payload)
        self.assertNotIn("think", payload)

    def test_production_generate_preserves_modelfile_sampling_and_system(self) -> None:
        payload = generation.generate_payload(
            "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
            "test",
            128,
            "production",
            "omit",
            "30m",
        )
        self.assertNotIn("system", payload)
        self.assertEqual(payload["options"], {"num_predict": 128})
        self.assertNotIn("temperature", payload["options"])

    def test_ollama_0332_think_policy_is_model_specific(self) -> None:
        self.assertEqual(
            generation.resolve_think_policy("prod-gpt-oss20b-x", "auto"), "medium"
        )
        self.assertEqual(
            generation.resolve_think_policy("prod-qwen35-9b-unsloth-q6-k", "auto"),
            "true",
        )
        self.assertEqual(
            generation.resolve_think_policy("prod-gemma4-e4b", "auto"), "omit"
        )
        self.assertEqual(
            generation.resolve_think_policy("agentic-ornith15-9b", "auto"), "omit"
        )
        self.assertEqual(
            generation.resolve_think_policy(
                "exp-qwen38-27b-ista-gsq-rco-iq3-xxs", "auto"
            ),
            "false",
        )
        self.assertEqual(
            generation.resolve_think_policy(
                "exp-qwen38-4b-distill-empero-q6-k", "auto"
            ),
            "omit",
        )
        self.assertEqual(
            generation.resolve_think_policy("exp-qwen36-35b-a3b-unsloth-ud-iq3-s", "auto"),
            "omit",
        )
        self.assertEqual(
            generation.resolve_think_policy("exp-qwen38-27b-ista-gsq-rco-iq3-s", "auto"),
            "omit",
        )
        qwen_payload = generation.generate_payload(
            "prod-qwen35-9b-unsloth-q6-k:latest",
            "test",
            128,
            "production",
            "false",
            "20m",
        )
        self.assertEqual(qwen_payload["options"]["temperature"], 0.7)
        self.assertEqual(qwen_payload["options"]["top_p"], 0.8)
        self.assertEqual(qwen_payload["options"]["top_k"], 20)
        self.assertEqual(qwen_payload["options"]["min_p"], 0.0)
        self.assertEqual(qwen_payload["options"]["presence_penalty"], 1.5)
        self.assertEqual(qwen_payload["options"]["repeat_penalty"], 1.0)

    def test_explicit_nonthinking_records_literal_reasoning_contamination_without_hiding_raw_output(self) -> None:
        raw = "<think>private-looking provider reasoning</think>\nM3B_RECOVERED"
        self.assertTrue(
            generation.literal_reasoning_contamination(raw, "", "false")
        )
        self.assertFalse(
            generation.literal_reasoning_contamination(raw, "", "omit")
        )
        self.assertFalse(
            generation.literal_reasoning_contamination("M3B_RECOVERED", "", "false")
        )
        self.assertFalse(
            generation.literal_reasoning_contamination(raw, "structured reasoning", "false")
        )

    def test_early_stop_only_flags_short_done_reason_stop(self) -> None:
        self.assertIsNone(
            generation.early_stop_warning(
                {"eval_count": 28, "done_reason": "length"}, 384, 0.10
            )
        )
        self.assertIsNotNone(
            generation.early_stop_warning(
                {"eval_count": 28, "done_reason": "stop"}, 384, 0.10
            )
        )
        self.assertIsNone(
            generation.early_stop_warning(
                {"eval_count": 204, "done_reason": "stop"}, 512, 0.10
            )
        )

    def test_gemma_provider_default_does_not_assume_reasoning_is_off(self) -> None:
        for model in ("prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl", "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
                      "prod-translate-gemma4-sub-e4b-17s-q4-k-xl"):
            self.assertEqual(generation.package_model_contract(model)["profile"]["reasoning_request_policy"],
                             "provider-default")
            self.assertEqual(generation.resolve_think_policy(model, "auto"), "omit")
            self.assertEqual(generation.latency_budget(96, 512, "omit", model), 512)
            self.assertEqual(generation.latency_budget(96, 512, "false", model), 96)

    def test_reasoning_latency_budget_and_prompt_variants_are_explicit(self) -> None:
        self.assertEqual(generation.latency_budget(96, 512, "false", "prod-qwen35-9b"), 96)
        self.assertEqual(
            generation.latency_budget(
                96, 512, "false", "exp-qwen38-27b-ista-gsq-rco-iq3-xxs"
            ),
            96,
        )
        self.assertEqual(
            generation.latency_budget(
                96, 512, "omit", "exp-qwen38-27b-ista-gsq-rco-iq3-xxs"
            ),
            96,
        )
        self.assertEqual(generation.latency_budget(96, 512, "medium", "prod-gpt-oss20b"), 512)
        self.assertEqual(
            generation.latency_budget(
                96, 512, "omit", "exp-gemma4-12b-unsloth-qat-ud-q4-k-xl"
            ),
            512,
        )
        self.assertEqual(generation.latency_budget(96, 512, "omit", "external-model"), 512)
        first = generation.prompt_variant("Prompt", 0)
        second = generation.prompt_variant("Prompt", 1)
        self.assertNotEqual(first, second)
        self.assertTrue(first.lstrip("\n").startswith("Prompt"))
        self.assertNotIn("reqid", first.casefold())

    def test_chat_budget_and_context_warnings_are_persistable(self) -> None:
        self.assertIsNotNone(
            generation.answer_budget_warning(
                {"answer_started": False, "done_reason": "length"}, 512
            )
        )
        self.assertIsNone(
            generation.answer_budget_warning(
                {"answer_started": True, "done_reason": "length"}, 512
            )
        )
        self.assertIsNone(generation.context_truncation_warning(100, 200))
        self.assertIn(
            "possible context truncation",
            generation.context_truncation_warning(200, 180),
        )
        for field in ("answer_started", "answer_chars", "thinking_chars"):
            self.assertIn(field, generation.CSV_FIELDS)

    def test_ollama_0330_prompt_cache_fix_does_not_warm_context_curve(self) -> None:
        source = (BENCH / "generation-benchmark.py").read_text(encoding="utf-8")
        self.assertIn('"prefill_cache_mode": "cold-runner"', source)
        self.assertGreaterEqual(source.count("client.ensure_unloaded(model)"), 4)
        self.assertIn('bool_setting("RUN_WARM_PREFIX", False)', source)
        self.assertIn('"prefix_warm"', source)

    def test_generation_completion_integrity_requires_terminal_record(self) -> None:
        good = generation.validate_ollama_completion(
            {"done": True, "done_reason": "stop"}, "Normal answer"
        )
        self.assertTrue(good["completion_terminal"])
        self.assertEqual(good["completion_finish_reason"], "stop")
        with self.assertRaisesRegex(generation.BenchmarkError, "done=true"):
            generation.validate_ollama_completion({"done": False}, "partial")

    def test_generation_completion_integrity_rejects_reserved_token_run(self) -> None:
        corrupted = " ".join(f"<unused{i}>" for i in range(8))
        with self.assertRaisesRegex(generation.BenchmarkError, "reserved/unused-token"):
            generation.validate_ollama_completion(
                {"done": True, "done_reason": "stop"}, corrupted
            )

    def test_generation_runtime_evidence_reports_kv_type_and_flags(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["systemctl"],
            returncode=0,
            stdout=(
                "ExecStart={ path=/usr/local/bin/ollama ; argv[]=/usr/local/bin/ollama serve ; }\n"
                "Environment=OLLAMA_VULKAN=1 OLLAMA_KV_CACHE_TYPE=q8_0 "
                "GGML_VK_VISIBLE_DEVICES=0\n"
            ),
            stderr="",
        )
        with patch.object(generation.subprocess, "run", return_value=completed):
            evidence = generation.ollama_runtime_evidence("http://127.0.0.1:11434")
        self.assertEqual(evidence["service"], "ollama.service")
        self.assertEqual(evidence["kv_cache_type"], "q8_0")
        self.assertEqual(evidence["environment"]["OLLAMA_VULKAN"], "1")
        self.assertIn("ollama serve", evidence["exec_start"])

    def test_deep_context_prompt_keeps_requested_target_explicit(self) -> None:
        prompt = generation.deep_context_prompt(4096)
        self.assertGreater(prompt.count(" policy"), 3900)
        self.assertIn("Summarize the policy context", prompt)

    def test_gpu_journal_capture_finds_relevant_errors(self) -> None:
        completed = subprocess.CompletedProcess(
            args=["journalctl"],
            returncode=0,
            stdout="ok line\namdgpu: ring gfx timeout\nGPU reset requested\n",
            stderr="",
        )
        with patch.object(generation.subprocess, "run", return_value=completed):
            text, errors, error = generation.capture_gpu_journal("2026-09-14 12:00:00")
        self.assertIsNone(error)
        self.assertIn("ok line", text)
        self.assertEqual(len(errors), 2)


class CategoryPolicyTests(unittest.TestCase):
    def test_category_discovery_prefers_package_benchmark_metadata(self) -> None:
        class FakeClient:
            def tags(self):
                return [
                    {"name": "exp-glm-ocr-ggml-q8-0:latest"},
                    {"name": "exp-index-translate-9b-indexteam-q4-k-m:latest"},
                    {"name": "exp-external-ocr:latest"},
                ]

        self.assertEqual(
            category.choose_models(FakeClient(), [], "exp-", "ocr"),
            [
                "exp-glm-ocr-ggml-q8-0:latest",
                "exp-external-ocr:latest",
            ],
        )

    def test_embedding_prefixes_match_packaged_rag_policy(self) -> None:
        q, d, scheme = category.embedding_scheme("embed-jina-v5-small-retrieval-q4-k-m")
        self.assertEqual((q, d, scheme), ("Query: ", "Document: ", "jina-v5"))
        q, d, scheme = category.embedding_scheme("embed-qwen3-0.6b-q8-0")
        self.assertIn("German, French, and English office documents", q)
        self.assertEqual(d, "")
        self.assertEqual(scheme, "qwen3-embedding")
        q, d, scheme = category.embedding_scheme("external-jina:test")
        self.assertEqual((q, d, scheme), ("Query: ", "Document: ", "jina-v5"))

    def test_package_contract_rejects_missing_shared_profile(self) -> None:
        document = json.loads((ROOT / "models/model-profiles.json").read_text(encoding="utf-8"))
        del document["profiles"]["exp-glm-ocr-ggml-q8-0"]
        with tempfile.TemporaryDirectory() as temporary:
            profile_path = Path(temporary) / "model-profiles.json"
            profile_path.write_text(json.dumps(document), encoding="utf-8")
            with patch.dict(
                os.environ, {"BC250_MODEL_PROFILES": str(profile_path)}, clear=False
            ), self.assertRaisesRegex(
                common.BenchmarkError, "missing qualification profiles"
            ):
                common.package_model_contract(
                    "exp-glm-ocr-ggml-q8-0"
                )

    def test_ocr_prompts_preserve_source_language_and_structure(self) -> None:
        self.assertEqual(category.OCR_PROMPTS["glm"], "Text Recognition:")
        prompt = category.OCR_PROMPTS["ovis"].lower()
        self.assertIn("preserve", prompt)
        self.assertIn("translat", prompt)
        self.assertIn("table row", prompt)
        self.assertNotIn("tables as html", prompt)
        minicpm_prompt = category.OCR_PROMPTS["minicpm"].lower()
        self.assertIn("table row", minicpm_prompt)
        self.assertIn("do not translate", minicpm_prompt)
        self.assertEqual(set(category.OCR_PROMPTS), {"glm", "ovis", "minicpm", "lfm3-vl"})
        self.assertEqual(category.ocr_kind("exp-glm-ocr-ggml-q8-0:latest"), "glm")
        self.assertEqual(category.ocr_kind("exp-ovisocr2-abiray-q8-0:latest"), "ovis")
        self.assertEqual(
            category.ocr_kind("external-minicpm:test"),
            "minicpm",
        )
        self.assertEqual(category.ocr_kind("external-minicpm:test"), "minicpm")

    def test_fixtures_cover_multilingual_office_categories(self) -> None:
        embed = json.loads(
            (ROOT / "examples/benchmark/embedding-office.json").read_text(
                encoding="utf-8"
            )
        )
        task = json.loads(
            (ROOT / "examples/benchmark/task-cases.json").read_text(encoding="utf-8")
        )
        ocr = json.loads(
            (ROOT / "examples/benchmark/ocr/manifest.json").read_text(encoding="utf-8")
        )
        agent = json.loads(
            (ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8")
        )
        self.assertGreaterEqual(len(embed["documents"]), 9)
        self.assertTrue(any(query.get("kind") == "cross" for query in embed["queries"]))
        self.assertIn("de-kuendigung-alt", {doc["id"] for doc in embed["documents"]})
        self.assertIn("q-current-lease", {query["id"] for query in embed["queries"]})
        self.assertEqual({case["language"] for case in task}, {"de", "fr", "en"})
        self.assertTrue({"de", "fr"} <= {case["language"] for case in ocr})
        for case in ocr:
            self.assertTrue((ROOT / "examples/benchmark/ocr" / case["file"]).is_file())
        self.assertEqual(
            {case["validator"] for case in agent}, {"bash", "python", "json"}
        )
        usecase = json.loads(
            (ROOT / "examples/benchmark/usecase-office.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(usecase), 6)
        self.assertEqual(
            {case["model"] for case in usecase},
            {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl",
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl",
                "prod-qwen35-9b-unsloth-q6-k",
                "prod-gpt-oss20b-ggml-org-mxfp4",
            },
        )
        qwen = next(case for case in usecase if "qwen35" in case["model"])
        self.assertIs(qwen["think"], True)
        calibration = next(case for case in usecase if case["id"] == "finite-factual-calibration-e2b")
        self.assertEqual(calibration["required"], ["Au", "Fe", "Na"])
        self.assertEqual(calibration["forbidden"], ["Qz", "Xx"])
        self.assertIn("omit it rather than guessing", calibration["prompt"])
        translator = next(case for case in usecase if "translate-gemma" in case["model"])
        self.assertIn("translate from german to french", translator["prompt"].casefold())
        translation = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(encoding="utf-8")
        )
        self.assertGreaterEqual(len(translation), 8)
        self.assertEqual(
            {(case["source_language"], case["target_language"]) for case in translation},
            {("de", "fr"), ("fr", "de")},
        )
        rag_quality = json.loads(
            (ROOT / "examples/benchmark/rag-quality-office.json").read_text(encoding="utf-8")
        )
        self.assertEqual(rag_quality["corpus_file"], "embedding-office.json")
        self.assertGreaterEqual(len(rag_quality["cases"]), 4)

    def test_agent_validators_check_syntax_and_requirements_without_execution(
        self,
    ) -> None:
        bash_case = {"id": "b", "validator": "bash", "required": ["echo"]}
        result = category.evaluate_agent_output("echo ok", bash_case)
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["requirements_ok"])
        result = category.evaluate_agent_output("if then", bash_case)
        self.assertFalse(result["syntax_ok"])

        py_case = {"id": "p", "validator": "python", "required": ["def run"]}
        result = category.evaluate_agent_output("def run():\n    return 1", py_case)
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["requirements_ok"])

        json_case = {"id": "j", "validator": "json", "required": ["summary"]}
        result = category.evaluate_agent_output('{"summary":"ok"}', json_case)
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["requirements_ok"])

        strict_case = {
            "id": "strict",
            "validator": "python",
            "required": ["raise ValueError"],
            "raw_only": True,
        }
        strict = category.evaluate_agent_output("```python\nraise ValueError\n```", strict_case)
        self.assertTrue(strict["syntax_ok"])
        self.assertTrue(strict["requirements_ok"])
        self.assertFalse(strict["format_ok"])
        self.assertFalse(strict["accepted"])

        safe_bash = {
            "id": "safe",
            "validator": "bash",
            "required": ["find"],
            "required_any": [["-printf", "-print0"]],
        }
        result = category.evaluate_agent_output("find . -maxdepth 1 -print", safe_bash)
        self.assertTrue(result["syntax_ok"])
        self.assertFalse(result["requirements_ok"])

        typed_json = {
            "id": "typed",
            "validator": "json",
            "json_keys": ["files", "commands"],
            "json_array_keys": ["files", "commands"],
        }
        result = category.evaluate_agent_output('{"files":[],"commands":[]}', typed_json)
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["requirements_ok"])
        result = category.evaluate_agent_output(
            '{"files":"bad","commands":[]}', typed_json
        )
        self.assertTrue(result["syntax_ok"])
        self.assertFalse(result["requirements_ok"])

    def test_agent_python_contract_is_scoped_to_requested_function(self) -> None:
        case = next(
            item
            for item in json.loads(
                (ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8")
            )
            if item["id"] == "python-port-parser"
        )
        adversarial = """\
def parse_ports(value: str) -> list[int]:
    return [80]

def split():
    pass

split()
sorted([])
raise ValueError
"""
        result = category.evaluate_agent_output(adversarial, case)
        self.assertTrue(result["syntax_ok"])
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing call: split", result["problems"])
        self.assertIn("missing comparison boundary: 65535", result["problems"])

        nested = """\
def parse_ports(value: str) -> list[int]:
    def dead():
        value.split(",")
        sorted([])
        if not 1 <= 2 <= 65535:
            raise ValueError
        return set()
    return [80]
"""
        nested_result = category.evaluate_agent_output(nested, case)
        self.assertFalse(nested_result["requirements_ok"])
        self.assertIn("missing duplicate removal", nested_result["problems"])

    def test_task_format_failure_does_not_cascade_language_or_relevance(self) -> None:
        observed = (
            '{"tags":["Vertragsanalyse","Fristen"]}\n'
            '{"tags":["Verträge","Kündigungsfristen"]}'
        )
        failures = category.task_failure_kinds(
            observed,
            valid_json=False,
            structure_ok=False,
            language_pass=False,
            semantic_ok=False,
        )
        self.assertEqual(failures, ["format-contract"])
        self.assertEqual(
            category.task_failure_kinds(
                '{"tags":["wrong"]}',
                valid_json=True,
                structure_ok=True,
                language_pass=False,
                semantic_ok=False,
            ),
            ["language", "relevance"],
        )

    def test_agent_reasoning_contamination_is_format_failure_not_hidden(self) -> None:
        case = next(
            item
            for item in json.loads(
                (ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8")
            )
            if item["id"] == "python-port-parser"
        )
        body = """\
<think>Need a set and a range guard.</think>
def parse_ports(value: str) -> list[int]:
    ports = set()
    for item in value.split(','):
        item = item.strip()
        if not item:
            continue
        port = int(item)
        if not 1 <= port <= 65535:
            raise ValueError
        ports.add(port)
    return sorted(ports)
"""
        result = category.evaluate_agent_output(body, case)
        self.assertTrue(result["syntax_ok"])
        self.assertTrue(result["requirements_ok"])
        self.assertFalse(result["format_ok"])
        self.assertFalse(result["accepted"])
        self.assertIn("reasoning contamination", result["problems"])

    def test_agent_python_contract_requires_dedup_and_associated_range_raise(self) -> None:
        case = next(
            item
            for item in json.loads(
                (ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8")
            )
            if item["id"] == "python-port-parser"
        )
        duplicate_preserving = """\
def parse_ports(value: str) -> list[int]:
    out = []
    for item in value.split(","):
        if not item:
            continue
        port = int(item)
        if not 1 <= port <= 65535:
            raise ValueError
        out.append(port)
    return sorted(out)
"""
        result = category.evaluate_agent_output(duplicate_preserving, case)
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing duplicate removal", result["problems"])

        unrelated_raise = """\
def parse_ports(value: str) -> list[int]:
    ports = set()
    for item in value.split(","):
        port = int(item)
        if 1 <= port <= 65535:
            ports.add(port)
    if value == "never":
        raise ValueError
    return sorted(ports)
"""
        result = category.evaluate_agent_output(unrelated_raise, case)
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing associated range guard", " ".join(result["problems"]))

        inverted_range = """\
def parse_ports(value: str) -> list[int]:
    ports = set()
    for item in value.split(","):
        port = int(item)
        if 1 <= port <= 65535:
            raise ValueError
        ports.add(port)
    return sorted(ports)
"""
        result = category.evaluate_agent_output(inverted_range, case)
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing associated range guard", " ".join(result["problems"]))

        good = """\
def parse_ports(value: str) -> list[int]:
    ports = set()
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        port = int(item)
        if not 1 <= port <= 65535:
            raise ValueError
        ports.add(port)
    return sorted(ports)
"""
        self.assertTrue(category.evaluate_agent_output(good, case)["accepted"])

        # Real-device Qwable output from 2026-09-09: range checking and
        # deduplication are correct, but int(part.strip()) raises on blank
        # comma-separated items instead of ignoring them as requested.
        missing_blank_skip = """\
def parse_ports(value: str) -> list[int]:
    seen = set()
    for part in value.split(','):
        port = int(part.strip())
        if not (1 <= port <= 65535):
            raise ValueError(f"port {port} out of range")
        seen.add(port)
    return sorted(seen)
"""
        blank_result = category.evaluate_agent_output(missing_blank_skip, case)
        self.assertTrue(blank_result["syntax_ok"])
        self.assertFalse(blank_result["requirements_ok"])
        self.assertEqual(blank_result["problems"], ["missing blank-item skip"])

        direct_strip_guard = """\
def parse_ports(value: str) -> list[int]:
    ports = set()
    for item in value.split(','):
        if not item.strip():
            continue
        port = int(item)
        if not 1 <= port <= 65535:
            raise ValueError
        ports.add(port)
    return sorted(ports)
"""
        self.assertTrue(
            category.evaluate_agent_output(direct_strip_guard, case)["accepted"]
        )

        whitespace_unsafe = direct_strip_guard.replace(
            "if not item.strip():", "if not item:"
        )
        unsafe_result = category.evaluate_agent_output(whitespace_unsafe, case)
        self.assertFalse(unsafe_result["requirements_ok"])
        self.assertIn("missing blank-item skip", unsafe_result["problems"])

    def test_agent_bash_contract_rejects_token_only_false_positive(self) -> None:
        case = next(
            item
            for item in json.loads(
                (ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8")
            )
            if item["id"] == "bash-model-list"
        )
        self.assertTrue(case["prompt"].startswith("OUTPUT CONTRACT — follow this before solving the task:"))
        self.assertIn("The first line must be exactly: #!/usr/bin/env bash", case["prompt"])
        self.assertIn("Do not use Markdown, backticks, code fences, labels, or explanation.", case["prompt"])
        bad = '#!/usr/bin/env bash\necho "$1/*.Modelfile" | sort\nexit 2\n'
        result = category.evaluate_agent_output(bad, case)
        self.assertTrue(result["syntax_ok"])
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing guarded argument check with exit 2", result["problems"])
        self.assertIn("missing basename extraction", result["problems"])

        detached_exit = """\
#!/usr/bin/env bash
if [ -n "$1" ]; then
    echo ok >/dev/null
fi
dir="$1"
shopt -s nullglob
for path in "$dir"/*.Modelfile; do
    basename "$path"
done | sort
exit 2
"""
        result = category.evaluate_agent_output(detached_exit, case)
        self.assertFalse(result["requirements_ok"])
        self.assertIn("missing guarded argument check with exit 2", result["problems"])

        unsafe_empty_glob = """\
#!/usr/bin/env bash
if [ "$#" -ne 1 ]; then
    exit 2
fi
dir="$1"
for path in "$dir"/*.Modelfile; do
    basename "$path"
done | sort
"""
        result = category.evaluate_agent_output(unsafe_empty_glob, case)
        self.assertFalse(result["requirements_ok"])
        self.assertIn("glob is not safe when no Modelfile matches", result["problems"])

        good = """\
#!/usr/bin/env bash
if [ "$#" -ne 1 ]; then
    exit 2
fi
dir="$1"
shopt -s nullglob
for path in "$dir"/*.Modelfile; do
    basename "$path"
done | sort
"""
        self.assertTrue(category.evaluate_agent_output(good, case)["accepted"])

        observed_real_device = """\
#!/bin/bash
if [ -z "$1" ]; then
    exit 2
fi
directory="$1"
if [ ! -d "$directory" ]; then
    exit 2
fi
find "$directory" -maxdepth 1 -name "*.Modelfile" | sed 's#.*/##' | sort
"""
        observed_result = category.evaluate_agent_output(observed_real_device, case)
        self.assertTrue(observed_result["syntax_ok"])
        self.assertTrue(observed_result["requirements_ok"])
        self.assertNotIn("missing basename extraction", observed_result["problems"])

        fake_sed = observed_real_device.replace("sed 's#.*/##'", "sed 's#foo##'")
        fake_result = category.evaluate_agent_output(fake_sed, case)
        self.assertFalse(fake_result["requirements_ok"])
        self.assertIn("missing basename extraction", fake_result["problems"])

        # Real-device Gemma output from 2026-09-09: ``basename`` is merely an
        # argument to echo here, so it must not satisfy basename extraction.
        printed_basename = """\
#!/bin/bash
if [ $# -ne 1 ]; then
    exit 2
fi
shopt -s nullglob
for f in "$1"/*.Modelfile; do
    [ -f "$f" ] && echo basename "$f"
done | sort
"""
        printed_result = category.evaluate_agent_output(printed_basename, case)
        self.assertTrue(printed_result["syntax_ok"])
        self.assertFalse(printed_result["requirements_ok"])
        self.assertIn("missing basename extraction", printed_result["problems"])

        keyword_as_argument = printed_basename.replace(
            'echo basename "$f"', 'echo if basename "$f"'
        )
        keyword_result = category.evaluate_agent_output(keyword_as_argument, case)
        self.assertFalse(keyword_result["requirements_ok"])
        self.assertIn("missing basename extraction", keyword_result["problems"])

        awk_good = """\
#!/usr/bin/env bash
if [ "$#" -ne 1 ]; then
    exit 2
fi
find "$1" -maxdepth 1 -type f -name '*.Modelfile' | awk -F'/' '{print $NF}' | sort
"""
        awk_result = category.evaluate_agent_output(awk_good, case)
        self.assertTrue(awk_result["syntax_ok"])
        self.assertTrue(awk_result["requirements_ok"])
        self.assertNotIn("missing basename extraction", awk_result["problems"])

        fake_awk = awk_good.replace("{print $NF}", "{print $1}")
        fake_awk_result = category.evaluate_agent_output(fake_awk, case)
        self.assertFalse(fake_awk_result["requirements_ok"])
        self.assertIn("missing basename extraction", fake_awk_result["problems"])

        find_good = """\
#!/usr/bin/env bash
if [ "$#" -ne 1 ]; then
    exit 2
fi
find "$1" -maxdepth 1 -type f -name '*.Modelfile' -printf '%f\n' | sort
"""
        self.assertTrue(category.evaluate_agent_output(find_good, case)["accepted"])

        xargs_good = """\
#!/usr/bin/env bash
if [ "$#" -ne 1 ]; then
    exit 2
fi
find "$1" -maxdepth 1 -type f -name '*.Modelfile' -print0 | xargs -0 -r -n1 basename | sort
"""
        xargs_result = category.evaluate_agent_output(xargs_good, case)
        self.assertTrue(xargs_result["syntax_ok"])
        self.assertTrue(xargs_result["requirements_ok"])
        self.assertNotIn("missing basename extraction", xargs_result["problems"])

        xargs_without_r = xargs_good.replace("xargs -0 -r -n1", "xargs -0 -n1")
        no_r_result = category.evaluate_agent_output(xargs_without_r, case)
        self.assertTrue(no_r_result["syntax_ok"])
        self.assertFalse(no_r_result["requirements_ok"])
        self.assertNotIn("missing basename extraction", no_r_result["problems"])
        self.assertIn(
            "xargs basename may run on empty input (missing -r)",
            no_r_result["problems"],
        )

    def test_usecase_acceptance_checks_required_any_and_forbidden(self) -> None:
        case = {
            "required": ["AB-42"],
            "required_any": ["vendredi", "documents"],
            "forbidden": ["Unterlagen bis Freitag"],
        }
        self.assertTrue(category._acceptance_ok("Documents vendredi AB-42", case)[0])
        self.assertFalse(category._acceptance_ok("AB-42 Unterlagen bis Freitag", case)[0])

    def test_acceptance_matching_uses_token_boundaries_for_dates_numbers_ids_and_currency(self) -> None:
        cases = [
            ("19 November 2026", {"forbidden": ["9 November"]}, True),
            ("17 March 2028", {"forbidden": ["7 March 2028"]}, True),
            ("19 units", {"forbidden": ["9"]}, True),
            ("Use XAB-42Z", {"required": ["AB-42"]}, False),
            ("Total CHF 319.50", {"forbidden": ["CHF 19.50"]}, True),
            ("Due 31 August 2026", {"forbidden": ["1 August 2026"]}, True),
        ]
        for text, case, expected in cases:
            with self.subTest(text=text, case=case):
                self.assertEqual(category._acceptance_ok(text, case)[0], expected)

    def test_acceptance_normalizes_semantically_equivalent_office_dates_and_times(self) -> None:
        date_case = {"required": ["4. September 2026"]}
        for rendered in ("04.09.2026", "4 September 2026", "4. September 2026"):
            with self.subTest(rendered=rendered):
                self.assertTrue(category._acceptance_ok(f"Versand am {rendered}.", date_case)[0])
        time_case = {"required": ["10:00"]}
        for rendered in ("10:00", "10 AM", "10 a.m."):
            with self.subTest(rendered=rendered):
                self.assertTrue(category._acceptance_ok(f"Meeting at {rendered}.", time_case)[0])

    def test_semantic_equivalence_only_satisfies_standalone_requirements(self) -> None:
        standalone_cases = (
            ({"required": ["4 September 2026"]}, "Versand am 04.09.2026."),
            ({"required": ["10:00"]}, "Meeting at 10 AM."),
            ({"required": ["INV-2026-0441"]}, "Invoice 2026-0441 is due."),
        )
        for case, text in standalone_cases:
            with self.subTest(case=case, text=text):
                self.assertTrue(category._acceptance_ok(text, case)[0])

        compound_cases = (
            ({"required": ["deadline 4 September 2026"]}, "4 September 2026"),
            ({"required": ["meeting at 10:00"]}, "10 AM"),
            ({"required": ["approved invoice INV-2026-0441"]}, "Invoice 2026-0441"),
        )
        for case, text in compound_cases:
            with self.subTest(case=case, text=text):
                self.assertFalse(category._acceptance_ok(text, case)[0])

        unrelated_cases = (
            ({"required": ["4 September 2026"]}, "5 September 2026"),
            ({"required": ["10:00"]}, "11 AM"),
            ({"required": ["INV-2026-0441"]}, "Invoice 2026-0442"),
        )
        for case, text in unrelated_cases:
            with self.subTest(case=case, text=text):
                self.assertFalse(category._acceptance_ok(text, case)[0])

    def test_acceptance_currency_typography_preserves_magnitude_and_fields(self) -> None:
        equivalent = (
            ("CHF 319.50", "Facture CHF 319,50; référence ZH-204"),
            ("CHF 15 000", "Le montant est CHF 15’000."),
            ("CHF 15'000", "Die Summe beträgt CHF 15 000."),
            ("CHF 1 250.00", "CHF 1 250,00 sind fällig."),
        )
        for expected, response in equivalent:
            with self.subTest(expected=expected):
                self.assertTrue(category._acceptance_ok(response, {"required": [expected]})[0])
        unequal = (
            ("CHF 840.00", "CHF 84000"),
            ("CHF 15 000", "CHF 150 000"),
            ("CHF 319.50", "EUR 319,50"),
            ("C-9021", "C-902104.09.2026"),
        )
        for expected, response in unequal:
            with self.subTest(expected=expected):
                self.assertFalse(category._acceptance_ok(response, {"required": [expected]})[0])
        self.assertTrue(category._acceptance_ok(
            "C-9021\n04.09.2026", {"required": ["C-9021"]}
        )[0])

    def test_usecase_strict_raw_json_contract_rejects_fences_and_duplicate_keys(self) -> None:
        case = {"strict_json": True, "required_json_keys": ["date", "reference"]}
        valid = '{"date":"2026-09-04","reference":"AB-42"}'
        self.assertTrue(category._acceptance_ok(valid, case)[0])
        invalid = (
            f"```json\n{valid}\n```",
            '{"date":"2026-09-04","reference":"AB-42","date":"2026-09-05"}',
            '{"date":"2026-09-04"}',
            '{"date":"2026-09-04","reference":NaN}',
            "Some introductory prose " + valid,
        )
        for response in invalid:
            with self.subTest(response=response):
                self.assertFalse(category._acceptance_ok(response, case)[0])
        # Non-JSON contracts must not silently turn stricter.
        self.assertTrue(category._acceptance_ok("AB-42", {"required": ["AB-42"]})[0])

    def test_usecase_length_terminated_visible_answer_cannot_pass(self) -> None:
        row = {"timestamp": "2026-11-05T12:00:00+01:00"}
        record = category._usecase_result_record(
            case={"id": "short", "prompt": "Return only a short answer"},
            model="prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl",
            row=row, ok=True, problems=[], content="The answer is 42",
            thinking="", telemetry={}, wall=1.0, done_reason="length",
        )
        self.assertEqual(record["outcome"], "quality-fail")
        self.assertIn("output-budget", record["diagnostics"])
        self.assertFalse(record["passed"])
        self.assertIn("incomplete output: done_reason=length", record["problems"])

    def test_acceptance_supports_explicit_alternatives_and_numeric_values(self) -> None:
        case = {
            "required_any_groups": [
                ["five business days", "five working days"],
                ["Sicherheitsprüfung", "Sicherheitsüberprüfung"],
            ],
            "numeric_values": ["9"],
        }
        self.assertTrue(
            category._acceptance_ok(
                "The result is 9 after five working days; Sicherheitsüberprüfung complete.",
                case,
            )[0]
        )
        ok, problems = category._acceptance_ok(
            "The result is 19 after five working days; Sicherheitsüberprüfung complete.",
            case,
        )
        self.assertFalse(ok)
        self.assertIn("missing numeric value 9", problems)

    def test_acceptance_numeric_membership_does_not_select_later_explanatory_number(self) -> None:
        case = {"numeric_values": ["110"]}
        text = "110. The explanation later mentions an alternative value of 125, but the answer remains 110."
        self.assertTrue(category._acceptance_ok(text, case)[0])

    def test_acceptance_normalizes_proven_invoice_identifier_equivalence(self) -> None:
        case = {"required": ["INV-2026-0441"]}
        self.assertTrue(
            category._acceptance_ok(
                "Invoice 2026-0441 is due within 30 days.", case
            )[0]
        )
        self.assertFalse(
            category._acceptance_ok(
                "Invoice 2026-0447 is due within 30 days.", case
            )[0]
        )

    def test_grouped_rag_citation_counts_exact_members_without_prefix_collision(self) -> None:
        case = {
            "id": "grouped-citation",
            "target": "alpine-ops",
            "required_sources": ["alpine-ops"],
            "required": ["42"],
            "language": "en",
        }
        grouped = category.rag_case_evaluation(
            "The answer is 42 [alpine-ops, alpine-ops-neighbor].",
            case,
            ranked_ids=["alpine-ops", "alpine-ops-neighbor"],
            top_k=2,
        )
        self.assertTrue(grouped["citation_ok"])
        prefix_only = category.rag_case_evaluation(
            "The answer is 42 [alpine-ops-neighbor].",
            case,
            ranked_ids=["alpine-ops", "alpine-ops-neighbor"],
            top_k=2,
        )
        self.assertFalse(prefix_only["citation_ok"])

    def test_rag_reasoning_exhaustion_is_incomplete_but_repetition_is_quality_fail(self) -> None:
        outcome, failures, diagnostics = category._rag_quality_outcome(
            ok=False,
            failure_kinds=["fact", "citation"],
            content="",
            thinking="reasoning is still progressing",
            done_reason="length",
        )
        self.assertEqual(outcome, "incomplete")
        self.assertEqual(failures, [])
        self.assertIn("thinking-budget", diagnostics)
        repetitive = "\n".join(["recheck the same premise"] * 30)
        outcome, failures, diagnostics = category._rag_quality_outcome(
            ok=False,
            failure_kinds=["fact", "citation"],
            content="",
            thinking=repetitive,
            done_reason="length",
        )
        self.assertEqual(outcome, "quality-fail")
        self.assertIn("repetition", failures)
        self.assertIn("repetition-loop", diagnostics)

    def test_rag_reasoning_exhaustion_does_not_hide_retrieval_failure(self) -> None:
        outcome, failures, _diagnostics = category._rag_quality_outcome(
            ok=False,
            failure_kinds=["retrieval", "fact", "citation"],
            content="",
            thinking="reasoning is still progressing",
            done_reason="length",
        )
        self.assertEqual(outcome, "quality-fail")
        self.assertIn("retrieval", failures)

    def test_owui_chunk_accepts_invoice_abbreviation_equivalence_only_for_same_id(self) -> None:
        self.assertTrue(
            openwebui_workflow.expected_answer_term_present(
                "Invoice 2026-0441 is due within 30 days.", "INV-2026-0441"
            )
        )
        self.assertFalse(
            openwebui_workflow.expected_answer_term_present(
                "Invoice 2026-0447 is due within 30 days.", "INV-2026-0441"
            )
        )
        self.assertFalse(
            openwebui_workflow.expected_answer_term_present(
                "Invoice 2026-04410 is due within 30 days.", "INV-2026-0441"
            )
        )

    def test_semantic_alternatives_apply_to_required_any_groups(self) -> None:
        case = {"required_any_groups": [["10:00", "11:00"]]}
        self.assertTrue(category._acceptance_ok("Meeting at 10 AM.", case)[0])

    def test_rag_language_status_handles_match_other_and_not_measurable(self) -> None:
        self.assertEqual(
            category.rag_language_status(
                "OPS-17 represents Site Reliability Engineering [ops-17].", "en"
            ),
            "match",
        )
        self.assertEqual(
            category.rag_language_status("Die Frist beträgt drei Monate.", "de"),
            "match",
        )
        self.assertEqual(
            category.rag_language_status("Le délai est de six mois.", "fr"),
            "match",
        )
        self.assertEqual(category.rag_language_status("9 [source-9]", "en"), "not-measurable")
        neutral = category.rag_case_evaluation(
            "9 [doc-a]",
            {"id": "numeric", "target": "doc-a", "numeric_values": ["9"], "language": "en"},
            ranked_ids=["doc-a"],
            top_k=1,
        )
        self.assertTrue(neutral["language_ok"])
        self.assertFalse(neutral["language_measurable"])
        self.assertTrue(neutral["language_not_measurable"])
        self.assertEqual(
            category.rag_language_status("Die Frist beträgt drei Monate.", "en"),
            "other",
        )

    def test_rag_case_evaluation_keeps_dimensions_independent(self) -> None:
        case = {
            "id": "multi",
            "target": "doc-a",
            "required_sources": ["doc-a", "doc-b"],
            "required": ["42"],
            "language": "en",
        }
        evaluation = category.rag_case_evaluation(
            "The answer is 42 [doc-a].",
            case,
            ranked_ids=["doc-a", "doc-b", "doc-c"],
            top_k=2,
        )
        self.assertTrue(evaluation["retrieval_ok"])
        self.assertTrue(evaluation["target_retrieval_ok"])
        self.assertTrue(evaluation["all_required_support_retrieval_ok"])
        self.assertTrue(evaluation["fact_ok"])
        self.assertTrue(evaluation["language_ok"])
        self.assertTrue(evaluation["language_measurable"])
        self.assertFalse(evaluation["citation_ok"])
        self.assertFalse(evaluation["overall_ok"])
        self.assertIn("missing source [doc-b]", evaluation["problems"])

    def test_rag_abstention_is_reported_separately_from_fact(self) -> None:
        case = {
            "id": "absent",
            "target": "doc-a",
            "required_any": ["not stated", "not available"],
            "abstention": True,
            "language": "en",
        }
        evaluation = category.rag_case_evaluation(
            "The requested value is not stated [doc-a].",
            case,
            ranked_ids=["doc-a"],
            top_k=1,
        )
        self.assertIsNone(evaluation["fact_ok"])
        self.assertTrue(evaluation["abstention_ok"])
        self.assertTrue(evaluation["overall_ok"])

    def test_rag_true_abstention_can_omit_target_and_citation(self) -> None:
        case = {
            "id": "absent-no-target",
            "required_any": ["not stated", "not available"],
            "abstention": True,
            "language": "en",
        }
        evaluation = category.rag_case_evaluation(
            "The requested value is not stated.",
            case,
            ranked_ids=["doc-a", "doc-b"],
            top_k=2,
        )
        self.assertIsNone(evaluation["target_retrieval_ok"])
        self.assertIsNone(evaluation["all_required_support_retrieval_ok"])
        self.assertIsNone(evaluation["retrieval_ok"])
        self.assertIsNone(evaluation["citation_ok"])
        self.assertTrue(evaluation["abstention_ok"])
        self.assertTrue(evaluation["overall_ok"])

    def test_rag_public_cloud_accepts_equivalent_prohibition_not_permission(self) -> None:
        fixture = json.loads(
            (ROOT / "examples/benchmark/rag-quality-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(
            item for item in fixture["cases"] if item["id"] == "privacy-public-cloud"
        )
        correct = (
            "Confidential HR data is not permissible in public cloud services "
            "[de-datenschutz]."
        )
        retrieval_ok, answer_ok, source_cited, problems = category.rag_case_checks(
            correct, case, target_rank=1, top_k=fixture["top_k"]
        )
        self.assertTrue(retrieval_ok)
        self.assertTrue(answer_ok)
        self.assertTrue(source_cited)
        self.assertEqual(problems, [])

        allowing = (
            "Yes, confidential HR data may be stored in public cloud services "
            "[de-datenschutz]."
        )
        retrieval_ok, answer_ok, source_cited, problems = category.rag_case_checks(
            allowing, case, target_rank=1, top_k=fixture["top_k"]
        )
        self.assertTrue(retrieval_ok)
        self.assertFalse(answer_ok)
        self.assertTrue(source_cited)
        self.assertTrue(problems)

        observed = (
            "Confidential personnel data may not be stored in public cloud services; "
            "it must only be stored in authorized internal systems [de-datenschutz]."
        )
        retrieval_ok, answer_ok, source_cited, problems = category.rag_case_checks(
            observed, case, target_rank=1, top_k=fixture["top_k"]
        )
        self.assertTrue(retrieval_ok)
        self.assertTrue(answer_ok)
        self.assertTrue(source_cited)
        self.assertEqual(problems, [])

    def test_rag_invoice_accepts_answered_facts_without_repeating_question_id(self) -> None:
        fixture = json.loads(
            (ROOT / "examples/benchmark/rag-quality-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(item for item in fixture["cases"] if item["id"] == "invoice-4821")
        observed = (
            "Der Gesamtbetrag beträgt CHF 319.50 und das Fälligkeitsdatum ist der "
            "31. August 2026 [fr-facture-4821]."
        )
        retrieval_ok, answer_ok, source_cited, problems = category.rag_case_checks(
            observed, case, target_rank=1, top_k=fixture["top_k"]
        )
        self.assertTrue(retrieval_ok)
        self.assertTrue(answer_ok)
        self.assertTrue(source_cited)
        self.assertEqual(problems, [])

        wrong_amount = (
            "Der Gesamtbetrag beträgt CHF 391.50 und das Fälligkeitsdatum ist der "
            "31. August 2026 [fr-facture-4821]."
        )
        _retrieval_ok, answer_ok, _source_cited, problems = category.rag_case_checks(
            wrong_amount, case, target_rank=1, top_k=fixture["top_k"]
        )
        self.assertFalse(answer_ok)
        self.assertTrue(problems)

    def test_ocr_score_tracks_required_field_order(self) -> None:
        case = {"expected_text": "A B C", "required_fields": ["A", "B", "C"]}
        self.assertEqual(category.ocr_scores("A B C", case)[5], 1.0)
        self.assertLess(category.ocr_scores("C B A", case)[5], 1.0)

    def test_ocr_structure_score_tracks_local_row_association(self) -> None:
        case = {
            "expected_text": "Item A 1 September IT Item B 2 September HR",
            "required_fields": ["Item A", "Item B"],
            "structure_groups": [["Item A", "1 September", "IT"]],
            "structure_window": 80,
        }
        self.assertEqual(category.ocr_scores("Item A 1 September IT", case)[6], 1.0)
        self.assertEqual(category.ocr_scores("Item A " + "x " * 100 + "1 September IT", case)[6], 0.0)
        self.assertEqual(category.ocr_table_signal("<table><tr><td>A</td></tr></table>"), 1.0)

    def test_ocr_score_penalizes_hallucinated_extra_text(self) -> None:
        case = {
            "expected_text": "Invoice 4821 Total CHF 319.50",
            "required_fields": ["4821", "319.50"],
        }
        exact = category.ocr_scores(case["expected_text"], case)
        noisy = category.ocr_scores(
            case["expected_text"] + " invented unrelated paragraph with extra values",
            case,
        )
        self.assertEqual(exact[0], 1.0)
        self.assertLess(noisy[0], exact[0])  # precision
        self.assertLess(noisy[2], exact[2])  # F1
        self.assertLess(noisy[3], exact[3])  # normalized character similarity
        self.assertEqual(noisy[4], 1.0)  # exact required fields still present


    def test_task_french_reglementaire_title_matches_regulation_semantics(self) -> None:
        cases = json.loads((ROOT / "examples/benchmark/task-cases.json").read_text(encoding="utf-8"))
        case = next(item for item in cases if item["id"] == "title-fr")
        matched, total = category.semantic_groups_score(
            "Traduction réglementaire", case["semantic_groups"]
        )
        self.assertGreaterEqual(matched, case["min_semantic_groups"])
        self.assertEqual(total, 4)

    def test_task_ocr_semantic_group_accepts_text_recognition_synonym(self) -> None:
        cases = json.loads((ROOT / "examples/benchmark/task-cases.json").read_text(encoding="utf-8"))
        case = next(item for item in cases if item["id"] == "tags-en")
        matched, total = category.semantic_groups_score(
            "Document Analysis Text Recognition Multilingual Data", case["semantic_groups"]
        )
        self.assertGreaterEqual(matched, case["min_semantic_groups"])
        self.assertEqual(total, 4)

    def test_task_semantic_groups_gate_relevance_without_wrapper_text(self) -> None:
        parsed = {"queries": ["privacy policy", "cloud storage confidentiality"]}
        value = category.task_value_text(parsed, "query")
        matched, total = category.semantic_groups_score(
            value, [["personaldaten", "personenbezogen"], ["cloud"], ["datenschutz"]]
        )
        self.assertEqual((matched, total), (1, 3))
        self.assertEqual(category.task_language_hint(value, "de"), "other")

    def test_translation_cli_exposes_explicit_think_policy(self) -> None:
        with patch.object(sys, "argv", ["bc250", "translation", "--think", "false", "prod-test"]), \
             patch.object(category, "benchmark_translation", return_value=0) as run:
            self.assertEqual(category.main(), 0)
        args = run.call_args.args[0]
        self.assertEqual(args.think, "false")
        self.assertEqual(args.models, ["prod-test"])
        self.assertIn("Preserve legal and contractual modality exactly", category.TRANSLATE_GEMMA_EXPLICIT_DIRECTION_V1)
        cases = json.loads((ROOT / "examples/benchmark/translation-office.json").read_text(encoding="utf-8"))
        ids = {case["id"] for case in cases}
        self.assertIn("de-fr-recommendation-modality", ids)
        self.assertIn("fr-de-obligation-modality", ids)
        self.assertIn("de-fr-negated-recommendation-modality", ids)
        self.assertIn("fr-de-prohibition-no-obligation-modality", ids)
        self.assertIn("de-fr-no-obligation-modality", ids)
        self.assertIn("de-fr-permission-prohibition-modality", ids)
        self.assertIn("fr-de-permission-prohibition-modality", ids)
        for case in cases:
            if "modality" in case["id"]:
                self.assertEqual(case.get("semantic_contract"), "modality")

    def test_translation_identifier_fragment_is_not_meaningful_translation(self) -> None:
        fragment = "AB-42 4 septembre 2026"
        self.assertLess(len(common.normalize_words(fragment)), 6)
        self.assertEqual(category.task_language_hint(fragment, "fr"), "unknown")

    def test_usecase_weekday_reasoning_allows_valid_intermediate_tuesday(self) -> None:
        cases = json.loads((ROOT / "examples/benchmark/usecase-office.json").read_text(encoding="utf-8"))
        case = next(item for item in cases if item["id"] == "reasoning-gpt-oss")
        self.assertTrue(
            category._acceptance_ok(
                "Wednesday. Tuesday is the first working day; Wednesday is the second.",
                case,
            )[0]
        )

    def test_usecase_common_record_construction_has_no_duplicate_keys(self) -> None:
        case = {"id": "office", "prompt": "Prompt"}
        row = {
            "timestamp": "2026-09-06T12:00:00+02:00",
            "case_id": "office",
            "model": "prod-test",
        }
        record = category._usecase_result_record(
            case=case,
            model="prod-test",
            row=row,
            ok=True,
            problems=[],
            content="answer",
            thinking="",
            telemetry={},
            wall=1.25,
            done_reason="stop",
        )
        self.assertEqual(record["case_id"], "office")
        self.assertEqual(record["model"], "prod-test")
        self.assertEqual(record["outcome"], "pass")

    def test_embedding_qualification_uses_fixture_aggregate_policy(self) -> None:
        fixture = json.loads(
            (ROOT / "examples/benchmark/embedding-office.json").read_text(encoding="utf-8")
        )
        policy = fixture["qualification"]
        measured = {"recall_at_3": 1.0, "mrr": 0.9231, "hard_recall_at_1": 0.5}
        self.assertTrue(all(category.embedding_qualification_checks(measured, policy).values()))
        degraded = dict(measured, mrr=0.70)
        self.assertFalse(category.embedding_qualification_checks(degraded, policy)["mrr"])
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        self.assertNotIn("query_ok = rank <= 3", source)
        self.assertNotIn('checks={"target_in_top3": rank <= 3}', source)
        self.assertIn('"target_in_top3": rank <= 3', source)

    def test_ocr_markup_is_canonicalized_for_text_fidelity_only(self) -> None:
        plain = "Invoice 4821 Total CHF 319.50"
        marked = "## Invoice 4821\n<table><tr><td>Total</td><td>CHF 319.50</td></tr></table>"
        case = {"expected_text": plain, "required_fields": ["4821", "319.50"]}
        plain_score = category.ocr_scores(plain, case)
        marked_score = category.ocr_scores(marked, case)
        self.assertAlmostEqual(plain_score[2], marked_score[2])
        self.assertAlmostEqual(plain_score[3], marked_score[3])
        self.assertEqual(category.ocr_table_signal(marked), 1.0)

    def test_task_prompts_follow_open_webui_0113_windows_and_shapes(self) -> None:
        messages = [{"role": "user", "content": f"m{i}"} for i in range(7)]
        title = category.task_prompt({"type": "title", "messages": messages})
        tags = category.task_prompt({"type": "tags", "messages": messages})
        query = category.task_prompt({"type": "query", "messages": messages})
        self.assertNotIn("m4", title)
        self.assertIn("m5", title)
        self.assertNotIn("m0", tags)
        self.assertIn("m1", tags)
        self.assertIn("1-3 broad theme tags plus 1-3 specific", tags)
        self.assertIn('same single "tags" array', tags)
        self.assertIn("exactly one raw JSON object and nothing else", tags)
        self.assertIn("Never emit a second JSON object", tags)
        self.assertIn('["General"]', tags)
        self.assertIn("Today's date is", query)
        self.assertIn("err on the side", query)
        desired = json.loads(
            (ROOT / "config/openwebui/desired-state.json").read_text(encoding="utf-8")
        )
        templates = category.task_prompt_templates()
        self.assertEqual(
            templates["title"], desired["task"]["TITLE_GENERATION_PROMPT_TEMPLATE"]
        )
        self.assertEqual(
            templates["tags"], desired["task"]["TAGS_GENERATION_PROMPT_TEMPLATE"]
        )
        self.assertEqual(
            templates["query"], desired["task"]["QUERY_GENERATION_PROMPT_TEMPLATE"]
        )

    def test_task_request_budgets_are_explicit_and_match_packaged_contract(self) -> None:
        self.assertEqual(
            category.TASK_NUM_PREDICT,
            {"title": 1000, "tags": 128, "query": 128},
        )
        self.assertEqual(
            category.task_request_options({"type": "title"}), {"num_predict": 1000}
        )
        self.assertEqual(
            category.task_request_options({"type": "tags"}), {"num_predict": 128}
        )
        self.assertEqual(
            category.task_request_options({"type": "query"}), {"num_predict": 128}
        )

        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        task = source.split("def benchmark_task", 1)[1].split("def clean_code_output", 1)[0]
        self.assertIn('"keep_alive": 0', task)
        self.assertIn('"num_predict_by_task": TASK_NUM_PREDICT', task)
        self.assertIn("copy_fixtures(paths, fixture, prompt_policy)", task)
        self.assertIn("task_prompt(case, prompt_templates)", task)
        self.assertIn("request_options=options", task)
        self.assertIn("done_reason=done_reason", task)

    def test_task_candidate_screen_uses_task_lane_and_preserves_quality_status(self) -> None:
        source = (ROOT / "quality-checks/task/10-candidate-screen.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("register_candidate_on_task", source)
        self.assertIn(".task.SYSTEM_MODEL", source)
        self.assertNotIn("BASELINE='task-gemma3", source)
        self.assertIn(
            'run_one "$n" candidate "$CANDIDATE" "$TASK_URL" "$TASK_HOST"', source
        )
        self.assertNotIn(
            'run_one "$n" candidate "$CANDIDATE" "$MAIN_URL" "$MAIN_HOST"', source
        )
        self.assertIn("QUALITY_FAILED=1", source)
        self.assertIn('[[ "$QUALITY_FAILED" == 0 ]] || exit 3', source)
        self.assertIn("remove_temporary_task_candidate", source)

    def test_task_json_parser_matches_open_webui_fenced_json_tolerance(self) -> None:
        fenced = '```json\n{"title":"Open WebUI PDF extraction"}\n```'
        self.assertEqual(category.parse_json_object(fenced), {"title": "Open WebUI PDF extraction"})
        self.assertFalse(category.strict_json_object(fenced))
        self.assertTrue(category.strict_json_object('{"title":"ok"}'))

    def test_task_language_hint_supports_required_language_reporting(self) -> None:
        self.assertEqual(category.task_language_hint("Datenschutz und Dokument Analyse", "de"), "match")
        self.assertEqual(category.task_language_hint("privacy and document analysis", "de"), "other")

    def test_task_tag_language_requirement_handles_de_fr_and_technical_terms(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/task-cases.json").read_text(encoding="utf-8")
        )
        tags_de = next(item for item in cases if item["id"] == "tags-de")
        self.assertTrue(tags_de["language_required"])

        hint, passed = category.task_language_decision(
            "Vertrag Kündigung Open WebUI REF-81",
            "de",
            required=True,
            semantic_ok=True,
        )
        self.assertEqual(hint, "match")
        self.assertTrue(passed)

        hint, passed = category.task_language_decision(
            "Document Review Contract Management",
            "de",
            required=True,
            semantic_ok=True,
        )
        self.assertEqual(hint, "other")
        self.assertFalse(passed)

        hint, passed = category.task_language_decision(
            "Documents Résiliation Open WebUI REF-81",
            "fr",
            required=True,
            semantic_ok=True,
        )
        self.assertEqual(hint, "match")
        self.assertTrue(passed)

        hint, passed = category.task_language_decision(
            "Document Review Contract Management",
            "fr",
            required=True,
            semantic_ok=True,
        )
        self.assertEqual(hint, "other")
        self.assertFalse(passed)

        # Language-neutral product names, identifiers, and technical abbreviations
        # are not rejected merely because they provide no language evidence.
        hint, passed = category.task_language_decision(
            "Open WebUI OCR PDF RAG REF-81",
            "fr",
            required=True,
            semantic_ok=True,
        )
        self.assertEqual(hint, "unknown")
        self.assertTrue(passed)

    def test_agent_empty_final_is_not_syntax_success_and_budgets_allow_reasoning(self) -> None:
        case = {"id": "b", "validator": "bash", "required": ["echo"]}
        result = category.evaluate_agent_output("", case)
        self.assertFalse(result["syntax_ok"])
        self.assertFalse(result["requirements_ok"])
        cases = json.loads((ROOT / "examples/benchmark/agent-cases.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(min(item["num_predict"] for item in cases), 768)
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        agent = source.split("def benchmark_agent", 1)[1].split("OCR_PROMPTS", 1)[0]
        for field in ("thinking_chars", "answer_started", 'response.get("eval_count"', 'response.get("done_reason"'):
            self.assertIn(field, agent)

    def test_agent_lane_inherits_service_sampling_and_keepalive(self) -> None:
        case = {"num_predict": 256}
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AGENT_TEMPERATURE", None)
            self.assertEqual(category.agent_options(case), {"num_predict": 256})
        with patch.dict(os.environ, {"AGENT_TEMPERATURE": "0"}, clear=False):
            self.assertEqual(
                category.agent_options(case), {"num_predict": 256, "temperature": 0.0}
            )
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        agent = source.split("def benchmark_agent", 1)[1].split("OCR_PROMPTS", 1)[0]
        self.assertNotIn('"keep_alive": KEEP_ALIVE', agent)
        self.assertIn("client.ensure_unloaded(model)", agent)

    def test_acceptance_text_normalizes_markdown_emphasis_and_unicode_presentation(self) -> None:
        text = "The memo must **not** use HX‑47‑BETA or CHF\u00a0184,750 externally."
        normalized = category.acceptance_text(text)
        self.assertIn("must not", normalized)
        self.assertIn("hx-47-beta", normalized)
        self.assertIn("chf 184,750", normalized)

    def test_translation_acceptance_normalizes_hyphens_and_locale_numbers(self) -> None:
        actual = "Facture INV‑4821 : CHF 319,50; référence ZH‑204."
        self.assertIn(category.acceptance_text("INV-4821"), category.acceptance_text(actual))
        self.assertTrue(category._acceptance_ok(actual, {"required": ["CHF 319.50"]})[0])
        self.assertIn(category.acceptance_text("ZH-204"), category.acceptance_text(actual))
        self.assertEqual(category.acceptance_text(r"BC250\_RAG\_MARKER"), category.acceptance_text("BC250_RAG_MARKER"))

    def test_translation_preservation_rejects_wrong_numeric_magnitude(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(
                encoding="utf-8"
            )
        )
        de_fr = next(item for item in cases if item["id"] == "de-fr-invoice")
        valid = (
            "Facture INV-4821 : montant total CHF 319,50, référence client ZH-204. "
            "Le paiement est dû au 31 août 2026."
        )
        wrong = valid.replace("CHF 319,50", "CHF 31950")
        self.assertTrue(category.translation_content_checks(valid, de_fr)[2])
        self.assertFalse(category.translation_content_checks(wrong, de_fr)[2])

        fr_de = next(item for item in cases if item["id"] == "fr-de-invoice")
        valid_de = (
            "Rechnung INV-9007, Betrag CHF 10 450.00, Kostenstelle IT-22. "
            "Eine zweite Genehmigung ist erforderlich."
        )
        wrong_de = valid_de.replace("CHF 10 450.00", "CHF 1045000")
        locale_de = valid_de.replace("CHF 10 450.00", "CHF 10.450,00")
        self.assertTrue(category.translation_content_checks(valid_de, fr_de)[2])
        self.assertTrue(category.translation_content_checks(locale_de, fr_de)[2])
        self.assertFalse(category.translation_content_checks(wrong_de, fr_de)[2])

    def test_translation_preservation_rejects_ambiguous_three_decimal_collapse(self) -> None:
        case = {
            "input": "Der Satz beträgt 1,234 % und der Betrag CHF 1.234.",
            "required": [],
            "required_any": [],
            "forbidden": [],
            "preserve": [],
            "numeric_values": [],
            "min_words": 1,
        }
        collapsed = "Le taux est de 1234 % et le montant CHF 1234."
        preserved = "Le taux est de 1,234 % et le montant CHF 1.234."
        self.assertFalse(category.translation_content_checks(collapsed, case)[2])
        self.assertTrue(category.translation_content_checks(preserved, case)[2])
        self.assertFalse(openwebui_workflow.owui_translation_checks(collapsed, case)[0])
        self.assertTrue(openwebui_workflow.owui_translation_checks(preserved, case)[0])

    def test_translation_numeric_values_accept_one_decimal_locale_forms(self) -> None:
        self.assertEqual(category.numeric_values("8.1 %"), {category.Decimal("8.1")})
        self.assertEqual(category.numeric_values("8,1 %"), {category.Decimal("8.1")})
        self.assertEqual(category.numeric_values("CHF 1 250.00"), {category.Decimal("1250.00")})
        self.assertEqual(category.numeric_values("CHF 1 250,00"), {category.Decimal("1250.00")})
        self.assertEqual(
            category.numeric_values("1,250"),
            {category.Decimal("1.250"), category.Decimal("1250")},
        )
        self.assertEqual(category.numeric_values("0.125 %"), {category.Decimal("0.125")})
        self.assertEqual(category.numeric_values("0,125 %"), {category.Decimal("0.125")})
        self.assertEqual(
            {category.Decimal(value) for value in common.translation_numeric_values("CHF 0.125")},
            {category.Decimal("0.125")},
        )

    def test_hy_mt3_translation_preserves_text_and_requires_direction(self) -> None:
        model = "exp-hy-mt3-7b-tencent-q4-k-m:latest"
        text = "  CHF 1'234.50\nAX-72  "
        for source, target, name in (("de", "fr", "French"), ("fr", "de", "German")):
            case = {"source_language": source, "target_language": target, "input": text}
            self.assertEqual(category.translation_messages(case, model), [{
                "role": "user",
                "content": (
                    f"Translate the following text into {name}. Note that you should only "
                    f"output the translated result without any additional explanation:\n{text}"
                ),
            }])
        for extra in ({}, {"target_language": "de"}, {"target_language": "en"}):
            with self.assertRaisesRegex(category.BenchmarkError, "direction"):
                category.translation_messages({"input": text, "source_language": "de", **extra}, model)

    def test_hy_mt3_auto_records_effective_translation_controls(self) -> None:
        model = "exp-hy-mt3-7b-tencent-q4-k-m"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "translation.json"
            fixture.write_text(json.dumps([{
                "id": "de-fr-test", "source_language": "de", "target_language": "fr",
                "input": "Die Sitzung beginnt heute.", "required_any": ["séance"],
                "forbidden": [], "preserve": [], "numeric_values": [], "min_words": 3,
                "num_predict": 321,
            }]))
            args = SimpleNamespace(
                fixture=fixture, output_dir=str(root / "out"), models=[model],
                ollama_url="http://localhost", timeout=1, think="auto",
            )
            with (
                patch.object(category, "OllamaClient") as factory,
                patch.object(category, "TelemetrySampler") as sampler,
                patch.object(category, "write_meta"),
            ):
                client = factory.return_value
                client.tags.return_value = [{"name": model + ":latest"}]
                client.json_request.return_value = {
                    "message": {"content": "La séance commence aujourd’hui."}, "done_reason": "stop",
                }
                sampler.return_value.start.return_value.stop.return_value = {}
                category.benchmark_translation(args)
                payload = client.json_request.call_args.args[1]
            record = json.loads((root / "out/results.jsonl").read_text())
            self.assertIs(payload["think"], False)
            self.assertEqual(payload["options"]["num_predict"], 321)
            self.assertEqual(record["think_policy"], "false")
            self.assertEqual(record["num_predict"], 321)

    def test_december_experimental_request_defaults(self) -> None:
        mini = "exp-minicpm5-15b-a2.5b-openbmb-q4-k-m"
        qwen = "exp-qwen36-35b-a3b-unsloth-ud-iq2-xxs"
        self.assertEqual(generation.resolve_think_policy(mini, "auto"), "true")
        self.assertEqual(category.usecase_request_controls({}, mini)["options"]["num_predict"], 6144)
        self.assertEqual(category.usecase_request_controls({"num_predict": 321}, mini)["num_predict"], 321)
        self.assertEqual(generation.resolve_think_policy(mini, "false"), "false")
        self.assertEqual(generation.resolve_think_policy(qwen, "auto"), "false")
        self.assertEqual(common.request_policy_for_model(qwen)["presence_penalty"], 1.5)

    def test_translation_prompt_profiles_match_specialist_contracts(self) -> None:
        case = {
            "source_language": "de",
            "target_language": "fr",
            "input": "Guten Tag.",
        }
        hunyuan = category.translation_messages(
            case, "exp-hunyuan-mt-7b-mungert-q4-k-m"
        )
        self.assertEqual(len(hunyuan), 1)
        self.assertIn("Translate the following segment into French", hunyuan[0]["content"])
        self.assertNotIn('"role": "system"', json.dumps(hunyuan))

        gemma = category.translation_messages(
            case, "prod-translate-gemma4-sub-e4b-17s-q4-k-xl"
        )
        self.assertEqual([message["role"] for message in gemma], ["system", "user"])
        self.assertEqual(
            gemma[0]["content"], category.TRANSLATE_GEMMA_EXPLICIT_DIRECTION_V1
        )
        self.assertEqual(
            gemma[1]["content"],
            category.TRANSLATE_GEMMA_DIRECTION_WRAPPERS[("de", "fr")] + case["input"],
        )

        prompt_authority = (
            ROOT / "config/openwebui/prompts/translation-explicit-direction-v1.txt"
        ).read_text(encoding="utf-8")
        self.assertEqual(category.TRANSLATE_GEMMA_EXPLICIT_DIRECTION_V1, prompt_authority)
        self.assertIn("plural sollten -> devraient", prompt_authority)
        self.assertIn("devrais/devrait/devrions/devriez/devraient", prompt_authority)
        filter_path = ROOT / "config/openwebui/functions/bc250_translation_direction.py"
        filter_spec = importlib.util.spec_from_file_location(
            "bc250_translation_contract_test", filter_path
        )
        assert filter_spec is not None and filter_spec.loader is not None
        filter_module = importlib.util.module_from_spec(filter_spec)
        filter_spec.loader.exec_module(filter_module)
        self.assertEqual(
            category.TRANSLATE_GEMMA_DIRECTION_WRAPPERS[("de", "fr")],
            filter_module.WRAPPERS[filter_module.DE_FR_MODEL],
        )
        self.assertEqual(
            category.TRANSLATE_GEMMA_DIRECTION_WRAPPERS[("fr", "de")],
            filter_module.WRAPPERS[filter_module.FR_DE_MODEL],
        )

    def test_translation_generic_prompt_does_not_contradict_localized_dates(self) -> None:
        case = {
            "source_language": "de",
            "target_language": "fr",
            "input": "Freitag, 4. September 2026",
        }
        prompt = category.translation_prompt(case)
        self.assertNotIn("dates unchanged", prompt)
        self.assertIn("rendering ordinary date wording naturally in French", prompt)

    def test_translation_formal_office_preserves_invariants_not_german_honorific(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(item for item in cases if item["id"] == "de-fr-formal-office")
        self.assertNotIn("Frau Keller", case.get("required", []))
        self.assertNotIn("Frau Keller", case.get("preserve", []))

        valid = (
            "Madame Keller, veuillez confirmer la réception du contrat REF-81 "
            "avant le 12 octobre 2026."
        )
        checks = category.translation_content_checks(valid, case)
        self.assertEqual(checks, (True, True, True, True))
        self.assertEqual(category.task_language_hint(valid, "fr"), "match")

        observed_hunyuan = (
            "Chère Madame Keller, veuillez confirmer avoir reçu le contrat REF-81 "
            "avant le 12 octobre 2026."
        )
        self.assertEqual(
            category.translation_content_checks(observed_hunyuan, case),
            (True, True, True, True),
        )
        self.assertEqual(category.task_language_hint(observed_hunyuan, "fr"), "match")

        missing_keller = (
            "Madame, veuillez confirmer la réception du contrat REF-81 "
            "avant le 12 octobre 2026."
        )
        required_ok, _forbidden_ok, preserved_ok, _meaningful_ok = (
            category.translation_content_checks(missing_keller, case)
        )
        self.assertFalse(required_ok)
        self.assertFalse(preserved_ok)

        missing_ref = (
            "Madame Keller, veuillez confirmer la réception du contrat "
            "avant le 12 octobre 2026."
        )
        required_ok, _forbidden_ok, preserved_ok, _meaningful_ok = (
            category.translation_content_checks(missing_ref, case)
        )
        self.assertFalse(required_ok)
        self.assertFalse(preserved_ok)

    def test_translation_real_device_de_fr_invoice_accepts_locale_currency_order(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(item for item in cases if item["id"] == "de-fr-invoice")
        observed = (
            "Facture INV‑4821 : Montant total de 319,50 CHF, Référence client "
            "ZH‑204. Le paiement est dû jusqu’au 31 août 2026."
        )
        self.assertEqual(
            category.translation_content_checks(observed, case),
            (True, True, True, True),
        )
        wrong_amount = observed.replace("319,50", "391,50")
        required_ok, _forbidden_ok, _preserved_ok, _meaningful_ok = (
            category.translation_content_checks(wrong_amount, case)
        )
        self.assertFalse(required_ok)

    def test_translation_real_device_de_fr_negation_accepts_formal_prohibition(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(item for item in cases if item["id"] == "de-fr-negation")
        observed = (
            "Les données personnelles confidentielles ne peuvent être stockées "
            "dans des services cloud publics."
        )
        self.assertEqual(
            category.translation_content_checks(observed, case),
            (True, True, True, True),
        )
        permissive = (
            "Les données personnelles confidentielles peuvent être stockées "
            "dans des services cloud publics."
        )
        required_ok, _forbidden_ok, _preserved_ok, _meaningful_ok = (
            category.translation_content_checks(permissive, case)
        )
        self.assertFalse(required_ok)

    def test_translation_real_device_fr_de_lease_accepts_equivalent_quarter_end(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(
                encoding="utf-8"
            )
        )
        case = next(item for item in cases if item["id"] == "fr-de-lease")
        observed = (
            "Die Kündigungsfrist des Genfer Büros beträgt sechs Monate "
            "für das Ende eines Quartals."
        )
        self.assertEqual(
            category.translation_content_checks(observed, case),
            (True, True, True, True),
        )

        wrong_boundary = observed.replace(
            "Ende eines Quartals", "Anfang eines Quartals"
        )
        required_ok, _forbidden_ok, _preserved_ok, _meaningful_ok = (
            category.translation_content_checks(wrong_boundary, case)
        )
        self.assertFalse(required_ok)

    def test_translation_source_leakage_is_not_mislabeled_as_language(self) -> None:
        failures = category.translation_failure_kinds(
            "Texte français avec une phrase source.",
            language_ok=True,
            source_leakage_ok=False,
            semantic_ok=True,
            preserved_ok=True,
        )
        self.assertEqual(failures, ["source-leakage"])

    def test_direct_translation_modality_failure_is_not_source_leakage(self) -> None:
        for case_id in (
            "de-fr-recommendation-modality",
            "fr-de-recommendation-modality",
        ):
            with self.subTest(case_id=case_id):
                failures = category.translation_failure_kinds(
                    "modality failure",
                    language_ok=True,
                    source_leakage_ok=False,
                    semantic_ok=False,
                    preserved_ok=True,
                    modality_case=True,
                )
                self.assertEqual(failures, ["modality"])
                self.assertNotIn("source-leakage", failures)

        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(encoding="utf-8")
        )
        case = next(item for item in cases if item["id"] == "fr-de-recommendation-modality")
        valid = "Die Besorgungsregeln sollten bei einer neuen Vermietung eingehalten werden."
        self.assertTrue(category.translation_content_checks(valid, case)[0])
        self.assertNotIn("required_any", case)

    def test_translation_modality_cases_reuse_package_clause_local_authority(self) -> None:
        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(encoding="utf-8")
        )
        by_id = {case["id"]: case for case in cases}
        observed = {
            "de-fr-negated-recommendation-modality": (
                (
                    "Le fournisseur devrait soumettre le rapport au plus tard lundi. "
                    "La référence NR-42-K reste inchangée."
                ),
                "negated recommendation / temporal polarity",
            ),
            "fr-de-prohibition-no-obligation-modality": (
                (
                    "Der Lieferant muss den Bericht nach Montag nicht einreichen. "
                    "Die Referenz PR-77-Z bleibt unverändert."
                ),
                "prohibition weakened to no-obligation",
            ),
        }
        for case_id, (content, expected) in observed.items():
            with self.subTest(case_id=case_id):
                detail = category.translation_modality_detail(by_id[case_id], content)
                self.assertIsNotNone(detail)
                self.assertIn(expected, detail)
                ok, failures = openwebui_workflow.owui_translation_checks(
                    content, by_id[case_id]
                )
                self.assertFalse(ok)
                self.assertEqual(failures, ["modality"])

        faithful = {
            "de-fr-negated-recommendation-modality": (
                "Le fournisseur ne devrait pas soumettre le rapport avant lundi. "
                "La référence NR-42-K reste inchangée."
            ),
            "fr-de-prohibition-no-obligation-modality": (
                "Der Lieferant darf den Bericht nach Montag nicht einreichen. "
                "Die Referenz PR-77-Z bleibt unverändert."
            ),
        }
        for case_id, content in faithful.items():
            with self.subTest(case_id=case_id, faithful=True):
                self.assertIsNone(category.translation_modality_detail(by_id[case_id], content))

    def test_translation_direction_is_explicit_package_policy(self) -> None:
        case = {"source_language": "fr", "target_language": "de", "input": "Bonjour."}
        prompt = category.translation_prompt(case)
        self.assertIn("French to German", prompt)
        self.assertIn("Translate every ordinary-language source word", prompt)
        self.assertTrue(prompt.endswith("Bonjour."))

    def test_task_and_agent_benchmarks_return_quality_status(self) -> None:
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        task = source.split("def benchmark_task", 1)[1].split("def clean_code_output", 1)[0]
        agent = source.split("def benchmark_agent", 1)[1].split("OCR_PROMPTS", 1)[0]
        self.assertIn("return 0 if passed == total else 3", task)
        self.assertIn("return 0 if passed == total else 3", agent)

    def test_client_normalizes_ollama_host_and_falls_back_when_cli_stop_fails(
        self,
    ) -> None:
        client = common.OllamaClient("127.0.0.1:11434")
        self.assertEqual(client.base_url, "http://127.0.0.1:11434")
        with (
            patch.object(
                common.subprocess, "run", return_value=SimpleNamespace(returncode=1)
            ),
            patch.object(client, "json_request", return_value={}) as http_stop,
        ):
            self.assertTrue(client.stop("model"))
            http_stop.assert_called_once()

    def test_confirmed_unload_is_required_for_cold_measurements(self) -> None:
        client = common.OllamaClient("http://127.0.0.1:11434")
        with (
            patch.object(client, "model_loaded", return_value=True),
            patch.object(client, "stop", return_value=True),
            patch.object(client, "wait_unloaded", return_value=False),
            self.assertRaises(common.BenchmarkError),
        ):
            client.ensure_unloaded("model", timeout=0.01)
        with (
            patch.object(client, "model_loaded", return_value=False),
            patch.object(client, "stop") as stop,
        ):
            client.ensure_unloaded("model", timeout=0.01)
            stop.assert_not_called()

    def test_residency_snapshot_and_restore_are_exact(self) -> None:
        client = common.OllamaClient("http://127.0.0.1:11434")
        states = iter([
            [{"name": "keep:latest"}, {"name": "extra"}],
            [{"name": "keep:latest"}],
            [{"name": "keep:latest"}, {"name": "missing"}],
        ])
        with (
            patch.object(client, "ps", side_effect=lambda: next(states)),
            patch.object(client, "ensure_unloaded") as unload,
            patch.object(client, "_request_model_load") as load,
        ):
            restored = client.restore_residency(("keep", "missing"), timeout=0.01)
        unload.assert_called_once_with("extra", timeout=0.01)
        load.assert_called_once_with("missing")
        self.assertEqual(restored, ["keep", "missing"])

    def test_model_load_uses_service_keep_alive_default_and_embedding_fallback(self) -> None:
        client = common.OllamaClient("http://127.0.0.1:11437")
        calls: list[tuple[str, dict[str, object]]] = []

        def request(path: str, payload: dict[str, object]) -> dict[str, object]:
            calls.append((path, payload))
            if path == "/api/generate":
                raise common.BenchmarkError("embedding-only")
            return {"embeddings": [[0.0]]}

        with patch.object(client, "json_request", side_effect=request):
            client._request_model_load("embed-model")
        self.assertEqual([path for path, _ in calls], ["/api/generate", "/api/embed"])
        self.assertEqual(calls[1][1]["input"], ["bc250 residency restore probe"])
        self.assertTrue(all("keep_alive" not in payload for _, payload in calls))

    def test_model_load_allows_explicit_keep_alive_override(self) -> None:
        client = common.OllamaClient("http://127.0.0.1:11434")
        with patch.object(client, "json_request", return_value={}) as request:
            client._request_model_load("model", keep_alive="5m")
        payload = request.call_args.args[1]
        self.assertEqual(payload["keep_alive"], "5m")


class TelemetryTests(unittest.TestCase):
    def test_revalidation_context_diagnostic_is_concise_and_policy_explicit(self) -> None:
        source = (BENCH / "revalidate.sh").read_text(encoding="utf-8")
        self.assertIn('"previous_prompt_eval_count": previous_prompt_eval_count', source)
        self.assertIn("Context truncation observed", source)
        self.assertIn("accepted by current context policy", source)

    def test_revalidation_summary_distinguishes_suite_case_and_coverage_semantics(self) -> None:
        source = (BENCH / "revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("Quality suites", source)
        self.assertIn("Qualification cases", source)
        self.assertIn("FULL — all scheduled qualification paths executed", source)
        self.assertIn("Translation delivery integrity: PASS", source)
        self.assertIn("Reasoning repetition exhausted the generation budget", source)

    def test_revalidation_translation_integrity_report_preserves_semantic_detail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result_dir = root / "owui" / "translation"
            result_dir.mkdir(parents=True)
            (result_dir / "results.jsonl").write_text(
                json.dumps(
                    {
                        "category": "owui-translation",
                        "case_id": "fr-de-prohibition-no-obligation-modality",
                        "product_guard": "pass-withheld",
                        "raw_failure_kinds": ["modality"],
                        "raw_semantic_detail": (
                            "clause 1: prohibition weakened to no-obligation "
                            "(ne doit pas -> muss nicht)"
                        ),
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            source = BENCH / "revalidate.sh"
            script = (
                f'source "{source}" help >/dev/null\n'
                f'RAW="{root}"\n'
                'product_integrity_report\n'
            )
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("Translation delivery integrity: PASS", completed.stdout)
            self.assertIn("prohibition weakened to no-obligation", completed.stdout)
            self.assertIn("delivery withheld", completed.stdout)

    def test_revalidation_surfaces_tight_resource_headroom_without_weakening_floor(self) -> None:
        source = (BENCH / "revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("readonly EDGE_MIN_MEM_AVAILABLE_MIB=128", source)
        self.assertIn("readonly EDGE_TIGHT_MEM_AVAILABLE_MIB=512", source)
        self.assertIn('"kind": "resource-headroom"', source)
        self.assertIn("qualification: PASS; diagnostic headroom: TIGHT; MemAvailable minimum", source)
        self.assertIn("hard failure floor ${hard} MiB", source)

    def test_revalidation_surfaces_passed_output_budget_diagnostics(self) -> None:
        source = (BENCH / "revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("record_quality_diagnostics()", source)
        self.assertIn('index("output-budget")', source)
        self.assertIn("output reached generation budget", source)
        self.assertIn("acceptance=PASS", source)
        self.assertIn(
            'record_quality_diagnostics "$RAW/roles/production-usecase/results/results.jsonl" production-usecase',
            source,
        )

    def test_percentile_interpolates_and_empty_summary_is_safe(self) -> None:
        self.assertEqual(common.percentile([1.0], 95), 1.0)
        self.assertAlmostEqual(common.percentile([1.0, 2.0, 3.0, 4.0], 50), 2.5)
        empty = common.empty_telemetry()
        self.assertEqual(empty["seconds_ge_85c"], 0.0)
        self.assertIsNone(empty["temp_max_c"])

    def test_telemetry_selects_one_amd_drm_device_and_edge_sensor(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, {}, clear=False),
        ):
            os.environ.pop("BC250_DRM_CARD", None)
            drm = Path(temporary)
            intel = drm / "card0/device"
            intel.mkdir(parents=True)
            (intel / "vendor").write_text("0x8086\n")

            amd = drm / "card1/device"
            (amd / "hwmon/hwmon0").mkdir(parents=True)
            (amd / "vendor").write_text("0x1002\n")
            (amd / "boot_vga").write_text("1\n")
            (amd / "pp_dpm_sclk").write_text("0: 500Mhz\n1: 1200Mhz *\n")
            (amd / "hwmon/hwmon0/name").write_text("amdgpu\n")
            (amd / "hwmon/hwmon0/temp1_input").write_text("72000\n")
            (amd / "hwmon/hwmon0/temp1_label").write_text("edge\n")
            (amd / "hwmon/hwmon0/temp2_input").write_text("95000\n")
            (amd / "hwmon/hwmon0/temp2_label").write_text("junction\n")

            other = drm / "card2/device"
            other.mkdir(parents=True)
            (other / "vendor").write_text("0x1002\n")
            (other / "boot_vga").write_text("0\n")

            selected = common.discover_amdgpu_device(drm)
            self.assertEqual(selected, amd)
            label, temp = common.amdgpu_edge_temperature(selected)
            self.assertIn("card1/amdgpu/edge", label)
            self.assertEqual(temp, 72.0)
            self.assertEqual(common.current_gpu_clock_mhz(selected), 1200.0)


    def test_common_result_summary_separates_failures_from_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            rows = [
                common.result_record(
                    category="task", model="m", case_id="a", result_type="qualification",
                    outcome="pass", metrics={"wall_s": 4.0},
                ),
                common.result_record(
                    category="task", model="m", case_id="b", result_type="qualification", outcome="quality-fail",
                    failure_kinds=["language"], diagnostics=["output-budget"],
                    metrics={"wall_s": 10.0},
                ),
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            summary_json, summary_txt = common.write_result_summary(path, category="task")
            summary = json.loads(summary_json.read_text(encoding="utf-8"))
            self.assertEqual(summary["infrastructure"], "pass")
            self.assertEqual(summary["quality"], "mixed")
            self.assertEqual(summary["failure_kinds"], {"language": 1})
            self.assertEqual(summary["diagnostics"], {"output-budget": 1})
            self.assertEqual(
                summary["quality_latency_by_model"]["m"],
                {
                    "pass": 1,
                    "quality-fail": 1,
                    "incomplete": 0,
                    "skipped": 0,
                    "median_wall_s": 7.0,
                    "timed_cases": 2,
                },
            )
            self.assertEqual(
                summary["quality_failures"],
                [{
                    "model": "m",
                    "case_id": "b",
                    "failure_kinds": ["language"],
                    "diagnostics": ["output-budget"],
                }],
            )
            text = summary_txt.read_text(encoding="utf-8")
            self.assertIn("Quality           MIXED", text)
            self.assertIn("m / b: language", text)
            self.assertIn("Quality + latency by model", text)
            self.assertIn("median wall 7.00s", text)

    def test_result_directory_is_canonical_and_refuses_reuse(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "task-run"
            paths = common.prepare_result_dir("task", root)
            self.assertEqual(paths.root, root)
            self.assertEqual(paths.results_jsonl, root / "results.jsonl")
            self.assertEqual(paths.summary_json, root / "summary.json")
            self.assertEqual(paths.summary_txt, root / "summary.txt")
            self.assertEqual(paths.meta_json, root / "meta.json")
            self.assertEqual(paths.csv_export, root / "results.csv")
            self.assertTrue(paths.fixtures_dir.is_dir())
            paths.results_jsonl.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(common.BenchmarkError):
                common.prepare_result_dir("task", root)

    def test_common_result_summary_reports_structural_completeness_independently(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            rows = [
                common.result_record(
                    category="rag-quality", model="m", case_id="a",
                    result_type="qualification", outcome="pass",
                ),
                common.result_record(
                    category="rag-quality", model="m", case_id="a",
                    result_type="qualification", outcome="pass",
                ),
                common.result_record(
                    category="rag-quality", model="m", case_id="extra",
                    result_type="qualification", outcome="quality-fail",
                    failure_kinds=["fact"],
                ),
            ]
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            summary_json, summary_txt = common.write_result_summary(
                path, category="rag-quality", expected_case_ids=["a", "b"]
            )
            summary = json.loads(summary_json.read_text(encoding="utf-8"))
            self.assertEqual(summary["structure"], "fail")
            self.assertEqual(summary["quality"], "mixed")
            self.assertEqual(summary["infrastructure"], "pass")
            self.assertEqual(summary["completeness"]["missing_case_ids"], ["b"])
            self.assertEqual(summary["completeness"]["unexpected_case_ids"], ["extra"])
            self.assertEqual(summary["completeness"]["duplicate_case_ids"], ["a"])
            text = summary_txt.read_text(encoding="utf-8")
            self.assertIn("Structure      FAIL", text)
            self.assertIn("missing              b", text)
            self.assertIn("unexpected           extra", text)
            self.assertIn("duplicate            a", text)

    def test_infrastructure_finalizer_preserves_expected_case_completeness(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            paths = common.prepare_result_dir(
                "rag-quality",
                Path(temporary) / "results",
                expected_case_ids=["a", "b"],
            )
            common.append_result(
                paths.results_jsonl,
                common.result_record(
                    category="rag-quality", model="m", case_id="a",
                    result_type="qualification", outcome="pass",
                ),
            )
            self.assertTrue(
                common.finalize_active_infrastructure_failure(
                    common.BenchmarkError("forced failure")
                )
            )
            summary = json.loads(paths.summary_json.read_text(encoding="utf-8"))
            self.assertEqual(summary["structure"], "fail")
            self.assertEqual(summary["infrastructure"], "fail")
            self.assertEqual(summary["quality"], "pass")
            self.assertEqual(summary["completeness"]["missing_case_ids"], ["b"])
            self.assertEqual(
                summary["completeness"]["unexpected_case_ids"],
                ["benchmark-infrastructure-failure"],
            )

    def test_common_result_summary_rejects_corrupt_canonical_records(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            path.write_text('{"schema_version":1,"outcome":"pass"}\nnot-json\n', encoding="utf-8")
            with self.assertRaises(common.BenchmarkError):
                common.write_result_summary(path, category="task")

    def test_telemetry_records_swap_start_peak_end_and_delta(self) -> None:
        fields = common.empty_telemetry()
        for name in ("swap_used_start_mib", "swap_used_max_mib", "swap_used_end_mib", "swap_peak_delta_mib"):
            self.assertIn(name, fields)

    def test_cosine_rejects_mismatched_embedding_dimensions(self) -> None:
        with self.assertRaisesRegex(common.BenchmarkError, "dimension mismatch"):
            common.cosine([1.0, 2.0], [1.0])

    def test_revalidation_v4_is_six_phase_packaged_qualification(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("HARNESS_VERSION=4.9", source)
        self.assertIn(
            "PACKAGE_VERSION_FILE=${BC250_PACKAGE_VERSION_FILE:-/usr/share/bc250-llm-server/VERSION}",
            source,
        )
        self.assertIn("TARGET_VERSION=\n", source)
        self.assertNotIn("TARGET_VERSION=0.11.3", source)
        self.assertIn("Description=BC-250 ${TARGET_VERSION} package qualification", source)
        self.assertIn("# BC-250 ${TARGET_VERSION} revalidation", source)
        self.assertIn("rpm -q --qf '%{VERSION}' bc250-llm-server", source)
        self.assertIn('installed_nevra=$(rpm -q bc250-llm-server', source)
        self.assertIn("Installed NEVRA", source)
        start = source.index("run_qualification_sequence() {")
        sequence = source[start:source.index("\nworker() {", start)]
        for phase in ("phase_preflight", "phase_roles", "phase_edge", "phase_agent", "phase_owui", "phase_restore_report"):
            self.assertIn(phase, sequence)
        for obsolete in ("phase_num_batch", "phase_kernel", "phase_governor", "translation-implicit", "translation-explicit", "rag-quality-nonthinking"):
            self.assertNotIn(obsolete, sequence)

    def test_revalidation_agent_missing_prerequisite_is_partial_coverage_not_generic_infra(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        preflight = source[source.index("phase_preflight() {"):source.index("phase_roles() {")]
        agent = source[source.index("phase_agent() {"):source.index("phase_owui() {")]
        self.assertIn("agent_model_source_ready", preflight)
        self.assertIn('record_event "agent-add-on" coverage skipped', preflight)
        self.assertIn("mark_partial_coverage", preflight)
        self.assertIn("This is optional coverage unavailable/skipped, not an Agent runtime/GPU failure.", agent)
        self.assertIn('record_event "agent" coverage skipped', agent)
        self.assertIn("sudo bc250 model apply agentic $AGENT_MODEL", agent)
        self.assertIn("agent-model-prerequisite.txt", agent)
        self.assertNotIn('model_registered 11436 "$AGENT_MODEL" || {', agent)

    def test_revalidation_loads_target_version_from_package_owned_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            version_file = t / "VERSION"
            version_file.write_text("0.12.2\n", encoding="utf-8")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source \"{source}\" help >/dev/null
PACKAGE_VERSION_FILE=\"{version_file}\"
TARGET_VERSION=\"\"
load_target_version
printf 'target=%s\\n' \"$TARGET_VERSION\"
"""
            completed = subprocess.run(
                ["bash", "-c", script],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(completed.stdout, "target=0.12.2\n")

    def test_revalidation_rejects_invalid_package_version_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            version_file = t / "VERSION"
            version_file.write_text("not-a-version\n", encoding="utf-8")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source \"{source}\" help >/dev/null
PACKAGE_VERSION_FILE=\"{version_file}\"
TARGET_VERSION=\"\"
load_target_version
"""
            completed = subprocess.run(
                ["bash", "-c", script],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 1)
            self.assertIn("invalid package version", completed.stderr)

    def test_revalidation_run_step_separates_quality_from_infrastructure(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        block = source[source.index("run_step() {"):source.index("warm_embedding() {")]
        self.assertIn('[[ "$kind" == quality && $rc -eq 3 ]]', block)
        self.assertIn('record_event "$label" quality quality-fail', block)
        self.assertIn('record_event "$label" infra infra-fail', block)
        self.assertIn('return "$rc"', block)
        self.assertNotIn("restore_all", block)
        self.assertIn("trap - ERR TERM INT", block)

    def test_revalidation_run_step_runtime_rc_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source \"{source}\" help >/dev/null
RAW=\"{t / 'results'}\"
EVENTS=\"{t / 'events.tsv'}\"
PHASE_FILE=\"{t / 'phase'}\"
STAGE_FILE=\"{t / 'stage'}\"
STAGE_STARTED_FILE=\"{t / 'stage-started'}\"
LAST_EVENT_FILE=\"{t / 'last-event'}\"
mkdir -p \"$RAW\"
printf 'roles\\n' > \"$PHASE_FILE\"
: > \"$EVENTS\"
if run_step test quality-case quality bash -c 'exit 3'; then qrc=0; else qrc=$?; fi
if run_step test infra-case infra bash -c 'exit 7'; then irc=0; else irc=$?; fi
printf 'qrc=%s irc=%s\\n' \"$qrc\" \"$irc\"
"""
            completed = subprocess.run(
                ["bash", "-c", script],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("qrc=0 irc=7", completed.stdout)
            events = (t / "events.tsv").read_text(encoding="utf-8")
            self.assertIn("quality-case\tquality\tquality-fail", events)
            self.assertIn("infra-case\tinfra\tinfra-fail", events)

    def test_revalidation_run_step_executes_sanitized_qualification_under_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
RAW="{t / 'results'}"
EVENTS="{t / 'events.tsv'}"
PHASE_FILE="{t / 'phase'}"
STAGE_FILE="{t / 'stage'}"
STAGE_STARTED_FILE="{t / 'stage-started'}"
LAST_EVENT_FILE="{t / 'last-event'}"
FAILURE_PHASE_FILE="{t / 'failure-phase'}"
FAILURE_STAGE_FILE="{t / 'failure-stage'}"
FAILURE_STAGE_STARTED_FILE="{t / 'failure-stage-started'}"
FAILURE_CONSOLE_FILE="{t / 'failure-console'}"
mkdir -p "$RAW"
printf 'roles\n' > "$PHASE_FILE"
: > "$EVENTS"
export OLLAMA_URL=hostile
run_step roles embeddings infra qualification_benchmark bash -c '[[ -z ${{OLLAMA_URL+x}} ]]'
printf 'rc=%s\n' "$?"
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("rc=0", completed.stdout)
            self.assertNotIn("qualification_benchmark", completed.stderr)

    def test_revalidation_run_step_executes_internal_shell_function_under_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
RAW="{t / 'results'}"
EVENTS="{t / 'events.tsv'}"
PHASE_FILE="{t / 'phase'}"
STAGE_FILE="{t / 'stage'}"
STAGE_STARTED_FILE="{t / 'stage-started'}"
LAST_EVENT_FILE="{t / 'last-event'}"
FAILURE_PHASE_FILE="{t / 'failure-phase'}"
FAILURE_STAGE_FILE="{t / 'failure-stage'}"
FAILURE_STAGE_STARTED_FILE="{t / 'failure-stage-started'}"
FAILURE_CONSOLE_FILE="{t / 'failure-console'}"
mkdir -p "$RAW"
printf 'edge\n' > "$PHASE_FILE"
: > "$EVENTS"
internal_step_probe() {{
    [[ $1 == expected ]] || return 9
    printf 'internal-function-ran\n'
}}
if run_step edge internal-function infra internal_step_probe expected; then ok_rc=0; else ok_rc=$?; fi
if run_step edge internal-function-fail infra internal_step_probe wrong; then bad_rc=0; else bad_rc=$?; fi
printf 'ok_rc=%s bad_rc=%s\n' "$ok_rc" "$bad_rc"
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("ok_rc=0 bad_rc=9", completed.stdout)
            console = t / "results/edge/internal-function/console.txt"
            self.assertIn("internal-function-ran", console.read_text(encoding="utf-8"))
            events = (t / "events.tsv").read_text(encoding="utf-8")
            self.assertIn("internal-function-fail\tinfra\tinfra-fail", events)

    def test_revalidation_dashboard_running_uses_active_worker_wording(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
WORK="{t}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
LAST_EVENT_FILE="$WORK/last-event"
STAGE_STARTED_FILE="$WORK/stage-started"
RUN_ID_FILE="$WORK/run-id"
INFRA_STATE_FILE="$WORK/infrastructure-state"
EVENTS="$WORK/events.tsv"
printf 'edge\n' > "$PHASE_FILE"
printf 'production-sanity\n' > "$STAGE_FILE"
printf '2026-09-08T06:00:00+02:00\n' > "$LAST_EVENT_FILE"
printf '2026-09-08T06:00:00+02:00\n' > "$STAGE_STARTED_FILE"
printf 'run\n' > "$RUN_ID_FILE"
printf 'pass\n' > "$INFRA_STATE_FILE"
: > "$EVENTS"
systemctl() {{ echo active; }}
dashboard_text
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("[RUNNING ", completed.stdout)
            self.assertIn("Infrastructure       PASS so far", completed.stdout)
            self.assertIn("Model quality", completed.stdout)
            self.assertIn(
                "Ctrl-C detaches; the worker continues under systemd.",
                completed.stdout,
            )

    def test_revalidation_dashboard_completed_uses_final_wording(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
WORK="{t}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
LAST_EVENT_FILE="$WORK/last-event"
STAGE_STARTED_FILE="$WORK/stage-started"
RUN_ID_FILE="$WORK/run-id"
INFRA_STATE_FILE="$WORK/infrastructure-state"
EVENTS="$WORK/events.tsv"
printf 'done\n' > "$PHASE_FILE"
printf 'final bundle written: /tmp/result.tar.gz\n' > "$STAGE_FILE"
printf '2026-09-08T06:05:00+02:00\n' > "$LAST_EVENT_FILE"
printf '2026-09-08T06:05:00+02:00\n' > "$STAGE_STARTED_FILE"
printf 'run\n' > "$RUN_ID_FILE"
printf 'pass\n' > "$INFRA_STATE_FILE"
: > "$EVENTS"
systemctl() {{ echo inactive; }}
dashboard_text
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("[COMPLETED ", completed.stdout)
            self.assertIn("Worker        inactive", completed.stdout)
            self.assertIn("Infrastructure       PASS", completed.stdout)
            self.assertNotIn("Infrastructure       PASS so far", completed.stdout)
            self.assertNotIn("worker continues under systemd", completed.stdout)
            self.assertIn("Model quality", completed.stdout)

    def test_revalidation_failed_dashboard_preserves_original_phase_and_stage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
WORK="{t}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
LAST_EVENT_FILE="$WORK/last-event"
STAGE_STARTED_FILE="$WORK/stage-started"
RUN_ID_FILE="$WORK/run-id"
INFRA_STATE_FILE="$WORK/infrastructure-state"
EVENTS="$WORK/events.tsv"
FAILURE_PHASE_FILE="$WORK/failure-phase"
FAILURE_STAGE_FILE="$WORK/failure-stage"
FAILURE_STAGE_STARTED_FILE="$WORK/failure-stage-started"
printf 'failed\n' > "$PHASE_FILE"
printf 'final bundle written: /tmp/result.tar.gz\n' > "$STAGE_FILE"
printf '2026-09-07T20:38:39+02:00\n' > "$LAST_EVENT_FILE"
printf '2026-09-07T20:38:37+02:00\n' > "$STAGE_STARTED_FILE"
printf 'run\n' > "$RUN_ID_FILE"
printf 'fail\n' > "$INFRA_STATE_FILE"
printf 'roles\n' > "$FAILURE_PHASE_FILE"
printf 'embeddings\n' > "$FAILURE_STAGE_FILE"
printf '2026-09-07T20:38:10+02:00\n' > "$FAILURE_STAGE_STARTED_FILE"
printf '2026-09-07T20:38:39+02:00\troles\tembeddings\tinfra\tinfra-fail\trc=127\n' > "$EVENTS"
systemctl() {{ echo failed; }}
dashboard_text
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("[FAILED ", completed.stdout)
            self.assertIn("2/6", completed.stdout)
            self.assertIn("Production roles — FAILED", completed.stdout)
            self.assertIn("Stage         embeddings", completed.stdout)
            self.assertNotIn("Stage         final bundle written", completed.stdout)
            self.assertNotIn("worker continues under systemd", completed.stdout)

    def test_revalidation_dashboard_redraw_clears_surplus_running_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
WORK="{t}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
LAST_EVENT_FILE="$WORK/last-event"
STAGE_STARTED_FILE="$WORK/stage-started"
RUN_ID_FILE="$WORK/run-id"
INFRA_STATE_FILE="$WORK/infrastructure-state"
EVENTS="$WORK/events.tsv"
printf 'edge\n' > "$PHASE_FILE"
printf 'production-sanity\n' > "$STAGE_FILE"
printf '2026-09-08T17:20:00+02:00\n' > "$LAST_EVENT_FILE"
printf '2026-09-08T17:20:00+02:00\n' > "$STAGE_STARTED_FILE"
printf 'run\n' > "$RUN_ID_FILE"
printf 'pass\n' > "$INFRA_STATE_FILE"
: > "$EVENTS"
systemctl() {{ echo active; }}
running="$(dashboard_text)"
render_dashboard_frame "$running" 0
drawn="$RENDERED_DASHBOARD_LINES"
printf 'done\n' > "$PHASE_FILE"
printf 'final bundle written: /tmp/result.tar.gz\n' > "$STAGE_FILE"
systemctl() {{ echo inactive; }}
completed="$(dashboard_text)"
render_dashboard_frame "$completed" "$drawn"
printf 'Run state: completed\n'
"""
            completed = subprocess.run(
                ["bash", "-c", script], capture_output=True, check=True
            )
            stream = completed.stdout.decode("utf-8")

            lines = [""]

            def ensure_row(index: int) -> None:
                missing = index - len(lines) + 1
                if missing > 0:
                    lines.extend([""] * missing)

            row = col = i = 0
            while i < len(stream):
                if stream.startswith("\x1b[", i):
                    match = re.match(r"\x1b\[(\d+)([AK])", stream[i:])
                    self.assertIsNotNone(match)
                    amount = int(match.group(1))
                    if match.group(2) == "A":
                        row = max(0, row - amount)
                    else:
                        ensure_row(row)
                        lines[row] = ""
                    i += match.end()
                    continue
                char = stream[i]
                if char == "\r":
                    col = 0
                elif char == "\n":
                    row += 1
                    col = 0
                    ensure_row(row)
                else:
                    ensure_row(row)
                    line = lines[row]
                    if col > len(line):
                        line += " " * (col - len(line))
                    if col == len(line):
                        line += char
                    else:
                        line = line[:col] + char + line[col + 1 :]
                    lines[row] = line
                    col += 1
                i += 1

            rendered = "\n".join(lines)
            self.assertIn("Run state: completed", rendered)
            self.assertNotIn("worker continues under systemd", rendered)

    def test_revalidation_failure_summary_shows_sudo_context_and_console_tail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            console = t / "console.txt"
            console.write_text("first\nimportant failure detail\n", encoding="utf-8")
            script = f"""
source "{source}" help >/dev/null
WORK="{t}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
STAGE_STARTED_FILE="$WORK/stage-started"
LAST_EVENT_FILE="$WORK/last-event"
RUN_ID_FILE="$WORK/run-id"
FAILURE_RC_FILE="$WORK/failure-rc"
FAILURE_PHASE_FILE="$WORK/failure-phase"
FAILURE_STAGE_FILE="$WORK/failure-stage"
FAILURE_CONSOLE_FILE="$WORK/failure-console"
ERROR_CONTEXT="$WORK/error-context.txt"
REPORT_DIR="$WORK/reports"
printf 'failed\n' > "$PHASE_FILE"
printf 'final bundle written\n' > "$STAGE_FILE"
printf '2026-09-07T20:38:39+02:00\n' > "$STAGE_STARTED_FILE"
printf '2026-09-07T20:38:39+02:00\n' > "$LAST_EVENT_FILE"
printf 'run\n' > "$RUN_ID_FILE"
printf '127\n' > "$FAILURE_RC_FILE"
printf 'roles\n' > "$FAILURE_PHASE_FILE"
printf 'embeddings\n' > "$FAILURE_STAGE_FILE"
printf '%s\n' "{console}" > "$FAILURE_CONSOLE_FILE"
printf 'context\n' > "$ERROR_CONTEXT"
mkdir -p "$REPORT_DIR"
if follow_run; then rc=0; else rc=$?; fi
printf 'follow_rc=%s\n' "$rc"
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            combined = completed.stdout + completed.stderr
            self.assertIn("phase=roles FAILED  embeddings", combined)
            self.assertIn("2/6 Production roles, stage=embeddings (rc=127)", combined)
            self.assertIn(f"Error context: sudo cat {t / 'error-context.txt'}", combined)
            self.assertIn("important failure detail", combined)
            self.assertIn("follow_rc=127", combined)

    def test_revalidation_failed_status_reports_original_failure_location(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
need_root() {{ :; }}
systemctl() {{ echo failed; }}
current_relevant_args() {{ echo none; }}
WORK="{t}"
RUN_ID_FILE="$WORK/run-id"
RUN_STATE_FILE="$WORK/run-state"
RUN_HARNESS_VERSION_FILE="$WORK/harness-version"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
STAGE_STARTED_FILE="$WORK/stage-started"
LAST_EVENT_FILE="$WORK/last-event"
INFRA_STATE_FILE="$WORK/infrastructure-state"
QUALITY_STATE_FILE="$WORK/quality-state"
RESTORATION_STATE_FILE="$WORK/restoration-state"
COVERAGE_STATE_FILE="$WORK/coverage-state"
FAILURE_PHASE_FILE="$WORK/failure-phase"
FAILURE_STAGE_FILE="$WORK/failure-stage"
FAILURE_CONSOLE_FILE="$WORK/failure-console"
ERROR_CONTEXT="$WORK/error-context.txt"
REPORT_DIR="$WORK/reports"
PHASE_REPORT_DIR="$WORK/phase-reports"
EVENTS="$WORK/events.tsv"
mkdir -p "$REPORT_DIR" "$PHASE_REPORT_DIR"
printf 'run-1\n' > "$RUN_ID_FILE"
printf 'failed\n' > "$RUN_STATE_FILE"
printf '4.0\n' > "$RUN_HARNESS_VERSION_FILE"
printf 'failed\n' > "$PHASE_FILE"
printf 'final bundle written\n' > "$STAGE_FILE"
printf '2026-09-07T20:38:39+02:00\n' > "$STAGE_STARTED_FILE"
printf '2026-09-07T20:38:39+02:00\n' > "$LAST_EVENT_FILE"
printf 'fail\n' > "$INFRA_STATE_FILE"
printf 'not-run\n' > "$QUALITY_STATE_FILE"
printf 'pass\n' > "$RESTORATION_STATE_FILE"
printf 'full\n' > "$COVERAGE_STATE_FILE"
printf 'roles\n' > "$FAILURE_PHASE_FILE"
printf 'embeddings\n' > "$FAILURE_STAGE_FILE"
printf '/tmp/embeddings-console.txt\n' > "$FAILURE_CONSOLE_FILE"
printf 'context\n' > "$ERROR_CONTEXT"
: > "$EVENTS"
status_run status
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("Failed phase   : 2/6 Production roles", completed.stdout)
            self.assertIn("Failed stage   : embeddings", completed.stdout)
            self.assertIn("Failing log    : /tmp/embeddings-console.txt", completed.stdout)
            self.assertIn(f"Error context  : sudo cat {t / 'error-context.txt'}", completed.stdout)

    def test_revalidation_explicit_partial_coverage_does_not_mean_mixed_quality(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f"""
source "{source}" help >/dev/null
EVENTS="{t / 'events.tsv'}"
printf '2026-09-06T12:00:00+02:00\troles\ttask\tquality\tpass\tok\n' > "$EVENTS"
printf '2026-09-06T12:00:01+02:00\towui\topenwebui-rag\tcoverage\tskipped\texplicit skip\n' >> "$EVENTS"
quality_state
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertEqual(completed.stdout.strip(), "pass")

    def test_common_result_quality_uses_qualification_records_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            rows = [
                common.result_record(
                    category="embeddings", model="m", case_id="q1",
                    result_type="measurement", outcome="pass",
                ),
                common.result_record(
                    category="embeddings", model="m", case_id="qualification",
                    result_type="qualification", outcome="quality-fail",
                    failure_kinds=["retrieval"],
                ),
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            summary_json, _ = common.write_result_summary(path, category="embeddings")
            summary = json.loads(summary_json.read_text(encoding="utf-8"))
            self.assertEqual(summary["quality"], "fail")
            self.assertEqual(summary["result_types"], {"measurement": 1, "qualification": 1})
            self.assertEqual(summary["qualification_counts"]["quality-fail"], 1)
            self.assertEqual(summary["failure_kinds"], {"retrieval": 1})

    def test_all_common_result_calls_declare_measurement_or_qualification(self) -> None:
        for path in BENCH.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                    continue
                if node.func.id != "result_record":
                    continue
                keywords = {kw.arg for kw in node.keywords if kw.arg}
                self.assertIn("result_type", keywords, f"{path.name}:{node.lineno}")

    def test_revalidation_package_roles_are_immutable_and_exact(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        for model in (
            "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl",
            "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
            "prod-translate-gemma4-sub-e4b-17s-q4-k-xl",
            "prod-qwen35-9b-unsloth-q6-k",
            "prod-gpt-oss20b-ggml-org-mxfp4",
        ):
            self.assertIn(model, source)
        self.assertIn("readonly -a PACKAGE_PROD_MODELS", source)
        self.assertNotIn("installed_prod_models()", source)
        self.assertNotIn("${GPT_OSS_MODEL:-", source)
        edge = source[source.index("phase_edge() {"):source.index("phase_agent() {")]
        self.assertIn('"${EDGE_GENERIC_MODELS[@]}"', edge)
        generic_start = source.index("readonly -a EDGE_GENERIC_MODELS=(")
        generic = source[generic_start:source.index("\n)", generic_start)]
        self.assertNotIn("$GPT_OSS_MODEL", generic)
        self.assertIn('"$GPT_OSS_MODEL"', edge)

    def test_revalidation_token_is_validated_before_run_state_without_curl_bearer_argv(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        validate = source[source.index("validate_owui_token_file() {"):source.index("api_ready() {")]
        self.assertIn('python3 - "$path"', validate)
        self.assertNotIn("curl", validate)
        start = source[source.index("start_run() {"):source.index("capture_cmd() {")]
        self.assertLess(start.index('validate_owui_token_file "$token_file"'), start.index('rm -rf "$WORK"'))
        self.assertIn("--skip-owui", start)
        self.assertNotIn("OWUI_API_KEY", start)

    def test_edge_sanity_policy_rejects_gross_decode_regression(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            rows = []
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": (100.0, 32768),
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": (60.0, 32768),
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": (60.0, 8192),
                "prod-qwen35-9b-unsloth-q6-k": (40.0, 32768),
                "prod-gpt-oss20b-ggml-org-mxfp4": (70.0, 16384),
            }
            for model, (tps, context) in specs.items():
                rows.append({
                    "category": "generation", "model": model, "case_id": "short-1",
                    "result_type": "measurement", "outcome": "pass", "diagnostics": [],
                    "metrics": {
                        "tokens_per_second": tps, "allocated_context": context,
                        "resident_size_bytes": 1000, "resident_vram_bytes": 1000,
                        "mem_available_min_mib": 1024, "temp_max_c": 70,
                        "prompt_eval_count": 5000,
                    },
                })
            good = t / "good.jsonl"
            bad = t / "bad.jsonl"
            good.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            rows[0]["metrics"]["tokens_per_second"] = 1.0
            bad.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            script = (
                f'source "{source}" help >/dev/null\n'
                f'write_edge_policy "{t / "policy.json"}"\n'
                f'check_edge_generation_sanity "{good}" "{t / "policy.json"}" "{t / "good-out.json"}"\n'
                f'if check_edge_generation_sanity "{bad}" "{t / "policy.json"}" "{t / "bad-out.json"}" 2>/dev/null; then exit 9; fi\n'
            )
            subprocess.run(["bash", "-c", script], check=True)
            self.assertTrue(json.loads((t / "good-out.json").read_text())["passed"])
            self.assertFalse(json.loads((t / "bad-out.json").read_text())["passed"])

    def test_revalidation_quality_cause_report_reads_canonical_summaries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            result_dir = t / "task" / "results"
            result_dir.mkdir(parents=True)
            (result_dir / "summary.json").write_text(json.dumps({
                "category": "task",
                "qualification_counts": {"pass": 3, "quality-fail": 3, "skipped": 0},
                "failure_kinds": {"language": 2, "relevance": 1},
            }), encoding="utf-8")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f'source "{source}" help >/dev/null\nRAW="{t}"\nquality_cause_report\n'
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("task", completed.stdout)
            self.assertIn("3/6", completed.stdout)
            self.assertIn("language=2", completed.stdout)
            self.assertIn("relevance=1", completed.stdout)

    def test_revalidation_quality_cause_report_surfaces_failed_case_and_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            result_dir = t / "roles" / "task"
            result_dir.mkdir(parents=True)
            (result_dir / "results.jsonl").write_text("{}\n", encoding="utf-8")
            (result_dir / "summary.json").write_text(
                json.dumps({
                    "category": "task",
                    "qualification_counts": {"pass": 5, "quality-fail": 1, "skipped": 0},
                    "failure_kinds": {"format-contract": 1},
                    "quality_failures": [{
                        "model": "task-model",
                        "case_id": "tags-de",
                        "failure_kinds": ["format-contract"],
                        "diagnostics": [],
                    }],
                }),
                encoding="utf-8",
            )
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f'source "{source}" help >/dev/null\nRAW="{t}"\nquality_cause_report\n'
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("task", completed.stdout)
            self.assertIn("5/6", completed.stdout)
            self.assertIn("tags-de: format-contract", completed.stdout)
            self.assertIn("evidence: roles/task/results.jsonl", completed.stdout)

    def test_qwen36_direct_rag_controls_keep_explicit_budget(self) -> None:
        controls = category.usecase_request_controls(
            {"num_predict": 1024}, "exp-qwen36-35b-a3b-unsloth-ud-iq2-xxs"
        )
        self.assertIs(controls["think"], False)
        self.assertEqual(controls["options"]["presence_penalty"], 1.5)
        self.assertEqual(controls["options"]["num_predict"], 1024)

    def test_usecase_inherits_package_request_contracts(self) -> None:
        advanced = category.usecase_request_controls(
            {"id": "advanced", "prompt": "answer", "think": True},
            "prod-qwen35-9b-unsloth-q6-k",
        )
        self.assertEqual(advanced["num_predict"], 6144)
        self.assertTrue(advanced["budget_is_production_contract"])
        self.assertEqual(advanced["think"], True)
        self.assertEqual(advanced["options"]["num_predict"], 6144)
        self.assertEqual(advanced["options"]["temperature"], 0.7)
        self.assertEqual(advanced["options"]["top_p"], 0.8)
        self.assertEqual(advanced["options"]["top_k"], 20)
        self.assertEqual(advanced["options"]["min_p"], 0.0)
        self.assertEqual(advanced["options"]["presence_penalty"], 1.5)
        self.assertEqual(advanced["options"]["repeat_penalty"], 1.0)

        deep = category.usecase_request_controls(
            {"id": "deep", "prompt": "answer", "think": "medium"},
            "prod-gpt-oss20b-ggml-org-mxfp4",
        )
        self.assertEqual(deep["keep_alive"], "2m")
        self.assertEqual(deep["think"], "medium")

    def test_usecase_reasoning_budget_exhaustion_is_incomplete_not_quality_fail(self) -> None:
        case = {"id": "reasoning-budget", "prompt": "answer", "think": True, "num_predict": 512}
        row = {"timestamp": "2026-09-27T00:00:00+02:00"}
        record = category._usecase_result_record(
            case=case, model="prod-qwen35-9b-unsloth-q6-k", row=row, ok=False,
            problems=["missing answer"], content="", thinking="reasoning exists",
            telemetry={}, wall=1.0, done_reason="length",
        )
        self.assertEqual(record["outcome"], "incomplete")
        self.assertEqual(record["failure_kinds"], [])
        self.assertIn("output-budget", record["diagnostics"])
        self.assertIn("visible-answer-empty", record["diagnostics"])
        self.assertEqual(record["effective_controls"]["think"], True)
        self.assertEqual(record["effective_controls"]["num_predict"], 512)


        production_case = {"id": "advanced-production-budget", "prompt": "answer", "think": True}
        production_record = category._usecase_result_record(
            case=production_case,
            model="prod-qwen35-9b-unsloth-q6-k",
            row=row,
            ok=False,
            problems=["missing answer"],
            content="",
            thinking="clean reasoning that has not yet reached a visible final answer",
            telemetry={},
            wall=1.0,
            done_reason="length",
        )
        self.assertEqual(production_record["outcome"], "incomplete")
        self.assertIn("production-contract-budget", production_record["diagnostics"])
        self.assertEqual(production_record["effective_controls"]["num_predict"], 6144)

        repetitive_reasoning = "\n".join(["recheck the same premise"] * 30)
        repetition_record = category._usecase_result_record(
            case=production_case,
            model="prod-qwen35-9b-unsloth-q6-k",
            row=row,
            ok=False,
            problems=["missing answer"],
            content="",
            thinking=repetitive_reasoning,
            telemetry={},
            wall=1.0,
            done_reason="length",
        )
        self.assertEqual(repetition_record["outcome"], "quality-fail")
        self.assertEqual(repetition_record["failure_kinds"], ["repetition"])
        self.assertIn("repetition-loop", repetition_record["diagnostics"])
        self.assertIn("visible-answer-empty", repetition_record["diagnostics"])

        tail_loop = "\n".join(
            [f"unique reasoning step {index}" for index in range(60)]
            + ["recheck solved backup plan"] * 30
        )
        tail_record = category._usecase_result_record(
            case=production_case,
            model="prod-qwen35-9b-unsloth-q6-k",
            row=row,
            ok=False,
            problems=["missing answer"],
            content="",
            thinking=tail_loop,
            telemetry={},
            wall=1.0,
            done_reason="length",
        )
        self.assertEqual(tail_record["outcome"], "incomplete")
        self.assertIn("repetition-indicators", tail_record["diagnostics"])
        self.assertTrue(
            any("tail repetition indicators" in item for item in tail_record["diagnostics"])
        )

    def test_rag_cycle_residency_loss_is_infrastructure_failure(self) -> None:
        self.assertEqual(category.rag_cycle_outcome(True, False), ("infra-fail", ["coexistence"], 1))
        self.assertEqual(category.rag_cycle_outcome(False, True), ("quality-fail", ["answer"], 3))
        self.assertEqual(category.rag_cycle_outcome(True, True), ("pass", [], 0))

    def test_openwebui_restore_requires_readback_and_cleanup_failures_propagate(self) -> None:
        class FakeClient:
            def __init__(self, restored: dict[str, object]):
                self.restored = restored
            def post(self, _path: str, _payload: object) -> dict[str, object]:
                return {}
            def get(self, _path: str) -> dict[str, object]:
                return self.restored
            def delete(self, _path: str) -> dict[str, object]:
                raise openwebui_workflow.Failure("delete failed")

        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            paths = SimpleNamespace(results_jsonl=t / "results.jsonl")
            expected = {"CHUNK_MIN_SIZE_TARGET": 0}
            good = FakeClient({"CHUNK_MIN_SIZE_TARGET": 0})
            bad = FakeClient({"CHUNK_MIN_SIZE_TARGET": 99})
            self.assertTrue(openwebui_workflow.restore_config(
                good, paths, "owui-chunk-min", "m", "/update", expected,
                "/read", openwebui_workflow.rag_config,
            ))
            self.assertFalse(openwebui_workflow.restore_config(
                bad, paths, "owui-chunk-min", "m", "/update", expected,
                "/read", openwebui_workflow.rag_config,
            ))
            with self.assertRaisesRegex(openwebui_workflow.Failure, "cleanup failed"):
                openwebui_workflow.cleanup_kb(good, "kb", None, "name")


    def test_revalidation_token_survives_restore_through_finalization(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            token = t / "owui-token"
            script = f"""
source "{source}" help >/dev/null
OWUI_TOKEN="{token}"
printf secret > "$OWUI_TOKEN"
command_exists() {{ return 1; }}
disable_worker_for_future_boots() {{ :; }}
restore_all
[[ -f "$OWUI_TOKEN" ]] || exit 20
finish_worker_session
[[ ! -e "$OWUI_TOKEN" ]] || exit 21
printf 'ok\n'
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertEqual(completed.stdout.strip(), "ok")

    def test_revalidation_failed_launch_removes_transient_token(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            token = t / "owui-token"
            script = f"""
source "{source}" help >/dev/null
OWUI_TOKEN="{token}"
printf secret > "$OWUI_TOKEN"
install_unit() {{ return 0; }}
systemctl() {{ [[ "$1" != start ]]; }}
if launch_worker; then exit 30; fi
[[ ! -e "$OWUI_TOKEN" ]] || exit 31
printf 'ok\n'
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertEqual(completed.stdout.strip(), "ok")

    def test_revalidation_sanitizes_hostile_benchmark_environment_and_pins_role_calls(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            probe = t / "probe"
            probe.write_text(
                "#!/bin/bash\nprintf '%s|%s|%s|%s\\n' \"${TRANSLATION_MODEL-unset}\" \"${BC250_BENCH_FIXTURES-unset}\" \"${AGENT_TEMPERATURE-unset}\" \"${BC250_SHARE-unset}\"\n",
                encoding="utf-8",
            )
            probe.chmod(0o755)
            script = f"""
source "{source}" help >/dev/null
export TRANSLATION_MODEL=evil BC250_BENCH_FIXTURES=/evil AGENT_TEMPERATURE=9 BC250_SHARE=/evil-share
qualification_benchmark "{probe}"
RAW="{t / 'raw'}"
mkdir -p "$RAW/roles"
set_phase() {{ :; }}
warm_embedding() {{ :; }}
snapshot() {{ :; }}
checkpoint() {{ :; }}
write_phase_report() {{ :; }}
run_step() {{ printf '%s\n' "$*"; }}
phase_roles
"""
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            lines = completed.stdout.splitlines()
            self.assertEqual(lines[0], "unset|unset|unset|unset")
            output = "\n".join(lines[1:])
            self.assertIn(
                "translation quality qualification_benchmark env TRANSLATION_NUM_PREDICT=2048 "
                "TRANSLATION_THINK=auto bc250 advanced benchmark translation "
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl --ollama-url http://127.0.0.1:11434",
                output,
            )
            self.assertIn("--ollama-url http://127.0.0.1:11437", output)
            self.assertIn("--embedding-ollama-url http://127.0.0.1:11437", output)
            self.assertIn("--ollama-url http://127.0.0.1:11435", output)

    def test_edge_sanity_gates_fail_independently(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            base = []
            for model, context in specs.items():
                base.append({
                    "category": "generation", "model": model, "case_id": "short-1",
                    "result_type": "measurement", "outcome": "pass", "diagnostics": [],
                    "metrics": {
                        "tokens_per_second": 100.0, "allocated_context": context,
                        "resident_size_bytes": 1000, "resident_vram_bytes": 1000,
                        "mem_available_min_mib": 1024, "temp_max_c": 70,
                        "prompt_eval_count": 5000,
                    },
                })
            cases = {
                "residency": lambda row: row["metrics"].update(resident_vram_bytes=100),
                "memory": lambda row: row["metrics"].update(mem_available_min_mib=1),
                "context": lambda row: row["metrics"].update(allocated_context=1024),
                "truncation": lambda row: (row["diagnostics"].append("context-truncation"), row["metrics"].update(prompt_eval_count=1000)),
            }
            for name, mutate in cases.items():
                rows = json.loads(json.dumps(base))
                mutate(rows[0])
                path = t / f"{name}.jsonl"
                path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            script_lines = [
                f'source "{source}" help >/dev/null',
                f'write_edge_policy "{t / "policy.json"}"',
            ]
            for name in cases:
                script_lines.append(
                    f'if check_edge_generation_sanity "{t / (name + ".jsonl")}" "{t / "policy.json"}" "{t / (name + ".out.json")}" 2>/dev/null; then exit 40; fi'
                )
            subprocess.run(["bash", "-c", "\n".join(script_lines)], check=True)
            for name in cases:
                result = json.loads((t / f"{name}.out.json").read_text(encoding="utf-8"))
                self.assertFalse(result["passed"], name)

    def test_edge_tight_memory_headroom_is_diagnostic_not_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            rows = []
            for model, context in specs.items():
                rows.append({
                    "category": "generation", "model": model, "case_id": "short-1",
                    "result_type": "measurement", "outcome": "pass", "diagnostics": [],
                    "metrics": {
                        "tokens_per_second": 100.0, "allocated_context": context,
                        "resident_size_bytes": 1000, "resident_vram_bytes": 1000,
                        "mem_available_min_mib": 193 if "gpt-oss" in model else 1024,
                        "temp_max_c": 70, "prompt_eval_count": 5000,
                    },
                })
            path = t / "tight-memory.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            script = (
                f'source "{source}" help >/dev/null\n'
                f'write_edge_policy "{t / "policy.json"}"\n'
                f'check_edge_generation_sanity "{path}" "{t / "policy.json"}" "{t / "out.json"}"\n'
            )
            subprocess.run(["bash", "-c", script], check=True)
            result = json.loads((t / "out.json").read_text(encoding="utf-8"))
            self.assertTrue(result["passed"])
            diagnostic = next(d for d in result["diagnostics"] if d["kind"] == "resource-headroom")
            self.assertEqual(diagnostic["model"], "prod-gpt-oss20b-ggml-org-mxfp4")
            self.assertEqual(diagnostic["mem_available_min_mib"], 193)
            self.assertEqual(diagnostic["hard_floor_mib"], 128)
            self.assertEqual(diagnostic["tight_threshold_mib"], 512)

    def test_revalidation_uses_full_snapshots_only_at_high_value_boundaries(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("snapshot preflight/final", source)
        self.assertIn("snapshot agent/active", source)
        self.assertIn("snapshot agent/restored", source)
        self.assertIn("snapshot final", source)
        self.assertIn('snapshot "$label" || true', source)
        for checkpoint in (
            "checkpoint roles/final",
            "checkpoint edge/final",
            "checkpoint owui/final",
        ):
            self.assertIn(checkpoint, source)
        self.assertNotIn("snapshot roles/final", source)
        self.assertNotIn("snapshot edge/final", source)
        self.assertNotIn("snapshot owui/final", source)

    def test_openwebui_benchmark_token_file_must_be_private_nonempty_regular_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            token = root / "owui.key"
            token.write_text("secret\n", encoding="utf-8")
            token.chmod(0o600)
            self.assertEqual(openwebui_workflow.token_from(str(token)), "secret")

            token.chmod(0o640)
            with self.assertRaisesRegex(openwebui_workflow.Failure, "group/world accessible"):
                openwebui_workflow.token_from(str(token))

            token.chmod(0o600)
            token.write_text("\n", encoding="utf-8")
            with self.assertRaisesRegex(openwebui_workflow.Failure, "is empty"):
                openwebui_workflow.token_from(str(token))

            with self.assertRaisesRegex(openwebui_workflow.Failure, "regular file"):
                openwebui_workflow.token_from(str(root))

    def test_initialized_benchmark_failures_finalize_canonical_evidence(self) -> None:
        def assert_failed_run(root: Path, category_name: str) -> None:
            self.assertTrue((root / "results.jsonl").is_file())
            self.assertTrue((root / "summary.json").is_file())
            self.assertTrue((root / "summary.txt").is_file())
            meta = json.loads((root / "meta.json").read_text(encoding="utf-8"))
            self.assertIsNotNone(meta["finished_at"])
            rows = [
                json.loads(line)
                for line in (root / "results.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(rows[-1]["category"], category_name)
            self.assertEqual(rows[-1]["outcome"], "infra-fail")
            self.assertEqual(rows[-1]["case_id"], "benchmark-infrastructure-failure")
            summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["infrastructure"], "fail")

        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)

            task_dir = base / "task"
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "bc250",
                        "task",
                        "test-model",
                        "--output-dir",
                        str(task_dir),
                    ],
                ),
                patch.object(
                    category.OllamaClient,
                    "version",
                    side_effect=category.BenchmarkError("forced task metadata failure"),
                ),
            ):
                self.assertEqual(category.entrypoint(), 1)
            assert_failed_run(task_dir, "task")

            generation_dir = base / "generation"
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "bc250 advanced benchmark generation",
                        "test-model",
                        "--profile",
                        "edge",
                        "--output-dir",
                        str(generation_dir),
                    ],
                ),
                patch.object(generation.OllamaClient, "version", return_value="0.34.0"),
                patch.object(generation.OllamaClient, "show", return_value={}),
                patch.object(
                    generation.OllamaClient,
                    "digest",
                    side_effect=generation.BenchmarkError(
                        "forced generation metadata failure"
                    ),
                ),
            ):
                self.assertEqual(generation.entrypoint(), 1)
            assert_failed_run(generation_dir, "generation")

            runtime_dir = base / "runtime"
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "bc250",
                        "num-batch",
                        "test-model",
                        "--output-dir",
                        str(runtime_dir),
                    ],
                ),
                patch.object(
                    runtime_workflow.OllamaClient,
                    "digest",
                    side_effect=runtime_workflow.BenchmarkError(
                        "forced runtime metadata failure"
                    ),
                ),
            ):
                self.assertEqual(runtime_workflow.entrypoint(), 1)
            assert_failed_run(runtime_dir, "num-batch")

            owui_dir = base / "owui"
            token = base / "token"
            token.write_text("secret\n", encoding="utf-8")
            token.chmod(0o600)
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "bc250",
                        "owui-embedding-batch",
                        "--token-file",
                        str(token),
                        "--output-dir",
                        str(owui_dir),
                    ],
                ),
                patch.object(
                    openwebui_workflow.JsonClient,
                    "get",
                    side_effect=openwebui_workflow.Failure("forced OWUI failure"),
                ),
            ):
                self.assertEqual(openwebui_workflow.entrypoint(), 1)
            assert_failed_run(owui_dir, "owui-embedding-batch")

    def test_edge_context_floor_rejects_low_context_reload(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            rows = []
            for model, context in specs.items():
                rows.append(
                    {
                        "category": "generation",
                        "model": model,
                        "case_id": "short-1",
                        "result_type": "measurement",
                        "outcome": "pass",
                        "diagnostics": [],
                        "metrics": {
                            "tokens_per_second": 100.0,
                            "allocated_context": context,
                            "resident_size_bytes": 1000,
                            "resident_vram_bytes": 1000,
                            "mem_available_min_mib": 1024,
                            "temp_max_c": 70,
                            "prompt_eval_count": 5000,
                        },
                    }
                )
            rows.append(json.loads(json.dumps(rows[0])))
            rows[-1]["case_id"] = "ctx_220"
            rows[-1]["metrics"]["allocated_context"] = 1024
            path = t / "context-reload.jsonl"
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            script = (
                f'source "{source}" help >/dev/null\n'
                f'write_edge_policy "{t / "policy.json"}"\n'
                f'if check_edge_generation_sanity "{path}" '
                f'"{t / "policy.json"}" "{t / "out.json"}" 2>/dev/null; '
                "then exit 41; fi\n"
            )
            subprocess.run(["bash", "-c", script], check=True)
            result = json.loads((t / "out.json").read_text(encoding="utf-8"))
            self.assertFalse(result["passed"])
            check = result["checks"]["prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl"]
            self.assertEqual(check["min_allocated_context"], 1024)

    def test_edge_missing_temperature_telemetry_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            rows = []
            for model, context in specs.items():
                rows.append(
                    {
                        "category": "generation",
                        "model": model,
                        "case_id": "short-1",
                        "result_type": "measurement",
                        "outcome": "pass",
                        "diagnostics": [],
                        "metrics": {
                            "tokens_per_second": 100.0,
                            "allocated_context": context,
                            "resident_size_bytes": 1000,
                            "resident_vram_bytes": 1000,
                            "mem_available_min_mib": 1024,
                            "prompt_eval_count": 5000,
                        },
                    }
                )
            path = t / "missing-temperature.jsonl"
            path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            script = (
                f'source "{source}" help >/dev/null\n'
                f'write_edge_policy "{t / "policy.json"}"\n'
                f'if check_edge_generation_sanity "{path}" '
                f'"{t / "policy.json"}" "{t / "out.json"}" 2>/dev/null; '
                "then exit 42; fi\n"
            )
            subprocess.run(["bash", "-c", script], check=True)
            result = json.loads((t / "out.json").read_text(encoding="utf-8"))
            self.assertFalse(result["passed"])
            for check in result["checks"].values():
                self.assertFalse(check["temperature_telemetry_present"])
                self.assertIsNone(check["temp_max_c"])

    def test_partial_coverage_does_not_make_completed_run_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            work = t / "work"
            reports = t / "results"
            phases = work / "phase-reports"
            work.mkdir()
            reports.mkdir()
            phases.mkdir()
            bundle = reports / "run-1-bc250-revalidation-results.tar.gz"
            bundle.write_text("bundle\n", encoding="utf-8")
            script = f'''\
source "{source}" help >/dev/null
WORK="{work}"
REPORT_DIR="{reports}"
PHASE_REPORT_DIR="{phases}"
PHASE_FILE="$WORK/phase"
STAGE_FILE="$WORK/stage"
LAST_EVENT_FILE="$WORK/last-event"
STAGE_STARTED_FILE="$WORK/stage-started"
RUN_STATE_FILE="$WORK/run-state"
INFRA_STATE_FILE="$WORK/infrastructure-state"
QUALITY_STATE_FILE="$WORK/quality-state"
RESTORATION_STATE_FILE="$WORK/restoration-state"
RUN_ID_FILE="$WORK/run-id"
RUN_HARNESS_VERSION_FILE="$WORK/harness-version"
COVERAGE_STATE_FILE="$WORK/coverage-state"
ERROR_CONTEXT="$WORK/error-context.txt"
FAILURE_RC_FILE="$WORK/failure-rc"
EVENTS="$WORK/events.tsv"
printf 'done\n' > "$PHASE_FILE"
printf 'complete\n' > "$STAGE_FILE"
printf '2026-09-07T00:00:00+02:00\n' > "$LAST_EVENT_FILE"
printf '2026-09-07T00:00:00+02:00\n' > "$STAGE_STARTED_FILE"
printf 'completed\n' > "$RUN_STATE_FILE"
printf 'pass\n' > "$INFRA_STATE_FILE"
printf 'pass\n' > "$QUALITY_STATE_FILE"
printf 'pass\n' > "$RESTORATION_STATE_FILE"
printf 'partial\n' > "$COVERAGE_STATE_FILE"
printf 'run-1\n' > "$RUN_ID_FILE"
printf '4.7\n' > "$RUN_HARNESS_VERSION_FILE"
printf '2026-09-07T00:00:01+02:00\tagent\tagent-add-on\tcoverage\tskipped\toptional Agent not installed\n' > "$EVENTS"
systemctl() {{ echo inactive; }}
need_root() {{ :; }}
follow_run
printf '%s\n' '---STATUS---'
status_run status
printf '%s\n' '---RAW---'
status_run --raw
'''
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            output = completed.stdout.lower()
            self.assertIn("state          : completed", output)
            self.assertIn(
                "coverage:             partial — optional agent not installed", output
            )
            self.assertIn(
                "coverage       : partial — optional agent not installed", output
            )
            self.assertIn("coverage=partial", output)
            self.assertIn("quality suites:", output)
            self.assertIn("qualification cases:", output)
            self.assertNotIn("state          : incomplete", output)
            source_text = source.read_text(encoding="utf-8")
            self.assertIn('status) status_run "${@:2}" ;;', source_text)
            restore = source_text[
                source_text.index("phase_restore_report() {"):
                source_text.index("run_qualification_sequence() {")
            ]
            self.assertIn('printf \'completed\\n\' > "$RUN_STATE_FILE"', restore)
            self.assertNotIn("coverage_state", restore)

    def test_installer_revalidation_guidance_matches_authenticated_harness(self) -> None:
        source = (ROOT / "cmd/system/install.sh").read_text(encoding="utf-8")
        main = source[source.index("main() {"):]
        self.assertIn('sudo bc250 advanced revalidate start', main)
        self.assertNotIn("completion_owui_token", main)
        self.assertNotIn("sudo bc250 advanced revalidate start --owui-token-file FILE", main)
        self.assertNotIn('echo "  Revalidation (partial): sudo bc250 advanced revalidate start --skip-owui"', main)

    def test_edge_policy_documents_conservative_threshold_rationale(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("Same-board decode", source)
        self.assertIn("MODELS.md map conservatively", source)
        self.assertIn("major CPU spill", source)
        self.assertIn("unsafe floor rather than desired headroom", source)
        self.assertIn("thermal warning/qualification ceiling", source)

    def test_system_context_restoration_includes_absent_state(self) -> None:
        self.assertTrue(openwebui_workflow.sysctx_restoration_matches("", ""))
        self.assertFalse(openwebui_workflow.sysctx_restoration_matches("", "false"))
        self.assertTrue(openwebui_workflow.sysctx_restoration_matches("false", "FALSE"))

    def test_owui_translation_acceptance_uses_locale_numeric_equivalence(self) -> None:
        case = {
            "input": "Rechnung INV-1 mit einem Betrag von 8.1 %.",
            "required": ["INV-1"],
            "required_any": ["facture", "montant"],
            "preserve": ["INV-1"],
            "forbidden": ["Rechnung"],
            "numeric_values": ["8.1"],
            "min_words": 3,
        }
        ok, failures = openwebui_workflow.owui_translation_checks(
            "Facture INV-1 avec montant 8,1 %.", case
        )
        self.assertTrue(ok, failures)
        bad, failures = openwebui_workflow.owui_translation_checks(
            "Rechnung INV-1 81 %.", case
        )
        self.assertFalse(bad)
        self.assertIn("source-leakage", failures)
        self.assertIn("preservation", failures)

        cases = json.loads(
            (ROOT / "examples/benchmark/translation-office.json").read_text(encoding="utf-8")
        )
        modality = next(item for item in cases if item["id"] == "fr-de-recommendation-modality")
        valid_modality = "Die Besorgungsregeln sollten bei einer neuen Vermietung eingehalten werden."
        ok, failures = openwebui_workflow.owui_translation_checks(valid_modality, modality)
        self.assertTrue(ok, failures)

    def test_translation_preservation_accepts_locale_equivalent_clock_rendering(self) -> None:
        case = {
            "input": "Die Sitzung endet um 18:00. Kennung AX-88-P bleibt unverändert.",
            "required": ["AX-88-P"],
            "preserve": ["AX-88-P", "18:00"],
            "numeric_values": [],
            "forbidden": [],
            "min_words": 5,
        }
        translated = "La séance se termine à 18h00. L’identifiant AX-88-P reste inchangé."

        direct = category.translation_content_checks(translated, case)
        self.assertTrue(direct[2], direct)
        ok, failures = openwebui_workflow.owui_translation_checks(translated, case)
        self.assertTrue(ok, failures)

        changed = translated.replace("18h00", "19h00")
        self.assertFalse(category.translation_content_checks(changed, case)[2])
        ok, failures = openwebui_workflow.owui_translation_checks(changed, case)
        self.assertFalse(ok)
        self.assertIn("preservation", failures)

    def test_owui_rag_model_resolution_prefers_exact_active_preset(self) -> None:
        class Client:
            def get(self, path: str) -> object:
                self.path = path
                return [
                    {
                        "id": "bc250-office-documents",
                        "base_model_id": "prod-gemma:latest",
                        "is_active": True,
                    },
                    {
                        "id": "disabled-role",
                        "base_model_id": "prod-gemma:latest",
                        "is_active": False,
                    },
                ]

        preset, base_model, mapping = openwebui_workflow.resolve_owui_model(
            Client(), "bc250-office-documents"
        )
        self.assertEqual(preset, "bc250-office-documents")
        self.assertEqual(base_model, "prod-gemma:latest")
        self.assertEqual(mapping, {"bc250-office-documents": "prod-gemma:latest"})

    def test_owui_rag_model_resolution_accepts_unambiguous_base_model(self) -> None:
        class Client:
            def get(self, _path: str) -> object:
                return [
                    {
                        "id": "bc250-office-documents",
                        "base_model_id": "prod-gemma:latest",
                        "is_active": True,
                    }
                ]

        preset, base_model, _mapping = openwebui_workflow.resolve_owui_model(
            Client(), "prod-gemma"
        )
        self.assertEqual(preset, "bc250-office-documents")
        self.assertEqual(base_model, "prod-gemma:latest")

    def test_owui_rag_model_resolution_rejects_ambiguous_base_model(self) -> None:
        class Client:
            def get(self, _path: str) -> object:
                return [
                    {"id": "preset-a", "base_model_id": "prod-qwen", "is_active": True},
                    {"id": "preset-b", "base_model_id": "prod-qwen:latest", "is_active": True},
                ]

        with self.assertRaisesRegex(openwebui_workflow.Failure, "ambiguous.*preset-a, preset-b"):
            openwebui_workflow.resolve_owui_model(Client(), "prod-qwen")

    def test_owui_rag_model_resolution_rejects_unknown_model(self) -> None:
        class Client:
            def get(self, _path: str) -> object:
                return [
                    {"id": "preset-a", "base_model_id": "prod-gemma", "is_active": True}
                ]

        with self.assertRaisesRegex(openwebui_workflow.Failure, "valid active preset IDs: preset-a"):
            openwebui_workflow.resolve_owui_model(Client(), "missing-model")

    def test_owui_rag_cleanup_failure_is_classified_as_restoration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            paths = SimpleNamespace(results_jsonl=t / "results.jsonl")
            args = SimpleNamespace(output_dir=None, model="m", url="http://127.0.0.1:3000")
            with (
                patch.object(openwebui_workflow, "prepare_result_dir", return_value=paths),
                patch.object(openwebui_workflow, "owui_client", return_value=object()),
                patch.object(openwebui_workflow, "wait_owui"),
                patch.object(
                    openwebui_workflow,
                    "resolve_owui_model",
                    return_value=("preset", "base:latest", {"preset": "base:latest"}),
                ),
                patch.object(openwebui_workflow, "simple_meta"),
                patch.object(openwebui_workflow, "finish"),
                patch.object(openwebui_workflow, "run_owui_rag_case", side_effect=openwebui_workflow.RestorationFailure("cleanup failed")),
            ):
                self.assertEqual(openwebui_workflow.cmd_owui_rag(args), 1)
            row = json.loads(paths.results_jsonl.read_text(encoding="utf-8"))
            self.assertEqual(row["failure_kinds"], ["restoration"])

    def test_revalidation_qualification_case_counts_aggregate_canonical_summaries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            first = t / "a"
            first.mkdir()
            (first / "summary.json").write_text(
                json.dumps({"qualification_counts": {"pass": 2, "quality-fail": 1, "incomplete": 3, "skipped": 1}}),
                encoding="utf-8",
            )
            broken = t / "b"
            broken.mkdir()
            (broken / "summary.json").write_text("not-json\n", encoding="utf-8")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f'source "{source}" help >/dev/null\nRAW="{t}"\nqualification_case_counts\n'
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertEqual(completed.stdout.strip(), "2 1 1 3 1")

    def test_quality_cause_report_surfaces_corrupt_or_missing_canonical_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            result_dir = t / "task" / "results"
            result_dir.mkdir(parents=True)
            (result_dir / "summary.json").write_text("not-json\n", encoding="utf-8")
            events = t / "events.tsv"
            events.write_text(
                "2026-09-06T12:00:00+02:00\troles\ttask\tquality\tquality-fail\tscope=roles rc=3\n",
                encoding="utf-8",
            )
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f'source "{source}" help >/dev/null\nRAW="{t}"\nEVENTS="{events}"\nquality_cause_report\n'
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertIn("canonical summary unavailable", completed.stdout)
            self.assertIn("task", completed.stdout)

    def test_revalidation_tracks_liveness_and_progress_without_fake_heartbeat(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertIn("events.tsv", source)
        self.assertIn("STAGE_STARTED_FILE", source)
        self.assertIn("LAST_EVENT_FILE", source)
        self.assertIn("Last event", source)
        self.assertNotIn("HEARTBEAT_FILE", source)
        self.assertNotIn("Heartbeat    ", source)

    def test_revalidation_final_state_separates_run_quality_and_restoration(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        for name in ("RUN_STATE_FILE", "INFRA_STATE_FILE", "QUALITY_STATE_FILE", "RESTORATION_STATE_FILE"):
            self.assertIn(name, source)
        summary = source[source.index("create_summary() {"):source.index("create_final_bundle() {")]
        self.assertIn("Run completion", summary)
        self.assertIn("Infrastructure", summary)
        self.assertIn("Model quality", summary)
        self.assertIn("Quality suites", summary)
        self.assertIn("Qualification cases", summary)
        self.assertIn("Product integrity", summary)
        self.assertIn("Topology restoration", summary)
        self.assertNotIn("PASSED", summary)
        self.assertIn("Diagnostics", summary)
        self.assertIn("informational", summary)
        self.assertNotIn("diagnostic(s)", summary)
        bundle = source[source.index("create_bundle_manifest() {"):source.index("restore_all() {")]
        self.assertIn('"schema_version": 2', bundle)
        self.assertIn('"checksum_file": "SHA256SUMS.txt"', bundle)
        for field in ("run_completion", "infrastructure", "model_quality", "product_integrity", "topology_restoration", "coverage"):
            self.assertIn(f'"{field}":', bundle)
        self.assertNotIn('"final_result": result', bundle)
        self.assertIn('items+=(manifest.json)', bundle)
        self.assertIn('items+=(SHA256SUMS.txt)', bundle)
        self.assertNotIn('items=(events.tsv phase stage ', bundle)
        self.assertNotIn(' stage-started ', bundle)
        self.assertNotIn(' last-event ', bundle)
        self.assertIn('capture_json()', source)
        self.assertIn('.error.txt', source)
        self.assertIn('json.loads', source)
        self.assertIn('Evidence archive destination:', source)
        self.assertIn('Internal evidence history:', source)
        self.assertIn('export_final_bundle()', source)
        self.assertIn('chown "$EXPORT_UID:$EXPORT_GID" "$tmp"', source)
        self.assertIn('chmod 0600 "$tmp"', source)
        self.assertIn('interpretation=EXPECTED: ollama-agent.service intentionally inactive in normal mode', source)

    def test_round2b_removes_private_revalidation_tuning_helper(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertNotIn("owui-test-helper.py", source)
        self.assertNotIn("write_helper()", source)
        self.assertIn("bc250 advanced benchmark concurrency", source)
        self.assertIn("bc250 advanced benchmark owui-translation", source)
        self.assertIn("bc250 advanced benchmark owui-rag", source)

    def test_round2b_workflows_use_common_results_and_explicit_restoration(self) -> None:
        runtime_source = (ROOT / "cmd/benchmark/runtime-benchmark.py").read_text(encoding="utf-8")
        owui_source = (ROOT / "cmd/benchmark/openwebui-benchmark.py").read_text(encoding="utf-8")
        for command in ("num-batch", "concurrency"):
            self.assertIn(f'"{command}"', runtime_source)
        for command in ("owui-translation", "owui-rag", "owui-embedding-batch", "owui-chunk-min", "owui-system-context"):
            self.assertIn(f'"{command}"', owui_source)
        for source in (runtime_source, owui_source):
            self.assertIn("prepare_result_dir", source)
            self.assertIn("result_record", source)
            self.assertIn("write_result_summary", source)
        self.assertIn("def restore_config(", owui_source)
        self.assertIn('category="owui-system-context"', owui_source)
        self.assertFalse((ROOT / "cmd/benchmark/workflow-benchmark.py").exists())


    def test_common_metadata_has_package_kernel_fixtures_and_finished_time(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            fixture = t / "fixture.json"
            fixture.write_text("{}\n", encoding="utf-8")
            meta_path = t / "meta.json"
            meta = common.benchmark_metadata(
                "task",
                benchmark_version="8.0",
                models=[{"model": "task-test", "digest": "abc"}],
                fixtures=common.fixture_metadata(fixture),
                options={"lane": 11435},
                runtimes=[{"kind": "ollama", "url": "http://127.0.0.1:11435", "version": "0.34.0"}],
            )
            common.write_benchmark_metadata(meta_path, meta)
            common.finalize_benchmark_metadata(meta_path)
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            self.assertEqual(data["category"], "task")
            self.assertEqual(data["benchmark_version"], "8.0")
            self.assertTrue(data["package"]["version"])
            self.assertTrue(data["kernel"])
            self.assertEqual(data["fixtures"][0]["name"], "fixture.json")
            self.assertTrue(data["finished_at"])

    def test_category_metadata_records_effective_options_and_runtime(self) -> None:
        class FakeClient:
            base_url = "http://127.0.0.1:11437"
            timeout = 321.0
            def version(self) -> str:
                return "0.34.0"
            def show(self, _model: str) -> dict[str, object]:
                return {"details": {"family": "test"}}
            def digest(self, _model: str) -> str:
                return "abc"

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fixture = root / "fixture.json"
            fixture.write_text("{}\n", encoding="utf-8")
            meta_path = root / "meta.json"
            category.write_meta(
                meta_path,
                FakeClient(),
                "embeddings",
                ["embed-test"],
                fixture,
                options={"repeats": 2, "query_prefix_override": "Q: "},
            )
            meta = json.loads(meta_path.read_text())
            self.assertEqual(meta["options"]["request_timeout_s"], 321.0)
            self.assertEqual(meta["options"]["repeats"], 2)
            self.assertEqual(meta["models"][0]["runtime_url"], "http://127.0.0.1:11437")
            self.assertIn("starting_state", meta)
            self.assertIn("swap_used_mib", meta["starting_state"])
            self.assertIn("memory_psi", meta["starting_state"])
            self.assertIn("ollama_residency", meta["starting_state"])

    def test_generation_default_discovery_uses_package_metadata(self) -> None:
        class FakeClient:
            def tags(self):
                return [
                    {"name": "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest"},
                    {"name": "exp-glm-ocr-ggml-q8-0:latest"},
                    {"name": "embed-jina-v5-small-retrieval-q4-k-m:latest"},
                    {"name": "exp-index-translate-9b-indexteam-q4-k-m:latest"},
                ]

        with patch.dict(os.environ, {"BENCH_INCLUDE_EXPERIMENTS": "0"}, clear=False):
            selected = generation.select_models(FakeClient(), [], interactive=False)
        self.assertEqual(selected, ["prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest"])

        with patch.dict(os.environ, {"BENCH_INCLUDE_EXPERIMENTS": "1"}, clear=False):
            selected = generation.select_models(FakeClient(), [], interactive=False)
        self.assertEqual(
            selected,
            [
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest",
                "exp-index-translate-9b-indexteam-q4-k-m:latest",
            ],
        )

    def test_generation_cli_supports_noninteractive_explicit_controls(self) -> None:
        source = (BENCH / "generation-benchmark.py").read_text(encoding="utf-8")
        for flag in ("--context", "--no-context", "--thermal", "--no-thermal", "--board-note", "--non-interactive"):
            self.assertIn(flag, source)
        self.assertIn("interactive = not args.non_interactive", source)
        self.assertIn("select_models(client, args.models, interactive=interactive)", source)

    def test_generation_metadata_lists_resolved_environment_controls(self) -> None:
        source = (BENCH / "generation-benchmark.py").read_text(encoding="utf-8")
        for option in (
            "num_predict_short", "num_predict_prefill", "num_predict_context",
            "num_predict_long", "repeats", "latency_repeats",
            "prefill_sentences", "ctx_points", "keep_alive",
            "early_eos_fraction", "request_timeout_s",
        ):
            self.assertIn(f'"{option}"', source)

    def test_generation_summary_contains_category_aggregates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            for run, tps in enumerate((40.0, 42.0, 41.0), start=1):
                common.append_result(path, common.result_record(
                    category="generation", model="m", case_id=f"short-{run}",
                    result_type="measurement", outcome="pass",
                    diagnostics=["context-truncation"] if run == 3 else [],
                    metrics={
                        "tokens_per_second": tps, "resident_size_bytes": 1024,
                        "mem_available_min_mib": 2000, "swap_used_start_mib": 10,
                        "swap_used_max_mib": 20, "swap_used_end_mib": 15,
                        "swap_peak_delta_mib": 10, "temp_max_c": 70, "temp_p95_c": 68,
                    }, test="short", run=run,
                ))
            common.append_result(path, common.result_record(
                category="generation", model="m", case_id="prefill-1",
                result_type="measurement", outcome="pass",
                metrics={"prompt_tokens_per_second": 500.0}, test="prefill", run=1,
            ))
            common.append_result(path, common.result_record(
                category="generation", model="runtime", case_id="gpu-journal",
                result_type="measurement", outcome="pass",
                checks={"journal_available": True, "gpu_error_count": 0},
            ))
            summary_json, _summary_txt = common.write_result_summary(path, category="generation")
            summary = json.loads(summary_json.read_text(encoding="utf-8"))
            model = summary["aggregates"]["models"]["m"]
            self.assertAlmostEqual(model["decode_mean_tps"], 41.0)
            self.assertAlmostEqual(model["prefill_tps"], 500.0)
            self.assertEqual(model["diagnostics"], {"context-truncation": 1})
            self.assertNotIn("runtime", summary["aggregates"]["models"])
            self.assertEqual(
                summary["aggregates"]["runtime_diagnostics"]["checks"],
                {"journal_available": True, "gpu_error_count": 0},
            )

    def test_generation_summary_exposes_cold_deep_context_thermal_and_lane_completeness(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            common.append_result(path, common.result_record(
                category="generation", model="m", case_id="cold_chat-1",
                result_type="measurement", outcome="pass", test="cold_chat", run=1,
                metrics={"wall_duration_s": 3.2, "load_duration_s": 1.4},
            ))
            for label, target, actual, tps in (("4k", 4096, 4010, 350.0), ("16k", 16384, 16040, 330.0)):
                common.append_result(path, common.result_record(
                    category="generation", model="m", case_id=f"ctx_{label}-1",
                    result_type="measurement", outcome="pass", test=f"ctx_{label}", run=1,
                    context_target_tokens=target,
                    metrics={
                        "prompt_eval_count": actual, "prompt_tokens_per_second": tps,
                        "wall_duration_s": 2.0, "allocated_context": 32768,
                    },
                ))
            for window, tps in enumerate((50.0, 48.0, 49.0), start=1):
                common.append_result(path, common.result_record(
                    category="generation", model="m", case_id=f"thermal_w{window}-1",
                    result_type="measurement", outcome="pass", test=f"thermal_w{window}", run=1,
                    metrics={"tokens_per_second": tps, "wall_duration_s": 10.0},
                ))
            checks = {"short": {"expected": 3, "observed": 3, "ok": True}}
            common.append_result(path, common.result_record(
                category="generation", model="m", case_id="lane-completeness",
                result_type="qualification", outcome="pass", checks=checks,
                metrics={"selected_lane_count": 1}, missing_lanes=[],
            ))
            summary_json, _ = common.write_result_summary(path, category="generation")
            model = json.loads(summary_json.read_text())["aggregates"]["models"]["m"]
            self.assertEqual(model["cold_wall_s"], 3.2)
            self.assertEqual(model["cold_load_s"], 1.4)
            self.assertEqual(model["deep_context"]["4k"]["target_prompt_tokens"], 4096)
            self.assertEqual(model["deep_context"]["4k"]["actual_prompt_tokens"], 4010)
            self.assertEqual(model["deep_context"]["4k"]["target_delta_tokens"], -86)
            self.assertEqual(model["deep_context"]["16k"]["actual_prompt_tokens"], 16040)
            self.assertEqual(model["thermal"]["windows"], 3)
            self.assertAlmostEqual(model["thermal"]["decode_mean_tps"], 49.0)
            self.assertAlmostEqual(model["thermal"]["decode_first_tps"], 50.0)
            self.assertAlmostEqual(model["thermal"]["decode_last_tps"], 49.0)
            self.assertAlmostEqual(model["thermal"]["decode_drift_pct"], -2.0)
            self.assertEqual(model["thermal"]["wall_total_s"], 30.0)
            self.assertEqual(model["lane_completeness"]["outcome"], "pass")
            self.assertEqual(model["lane_completeness"]["checks"], checks)

    def test_generation_selected_lane_completeness_checks_only_enabled_lanes(self) -> None:
        rows = [
            {"model": "m", "status": "ok", "test": "short"},
            {"model": "m", "status": "ok", "test": "short"},
            {"model": "m", "status": "ok", "test": "prefill"},
            {"model": "m", "status": "ok", "test": "ctx_4k"},
            {"model": "m", "status": "ok", "test": "ctx_16k"},
            {"model": "m", "status": "ok", "test": "thermal_w1"},
            {"model": "m", "status": "ok", "test": "thermal_w2"},
        ]
        checks, missing = generation.generation_lane_completeness(
            rows, "m", run_latency=False, latency_repeats=2, repeats=2,
            run_context=False, ctx_points=[64, 128], deep_context=True,
            run_warm_prefix=False, run_thermal=True, thermal_windows=3,
        )
        self.assertEqual(missing, ["thermal_windows"])
        self.assertTrue(checks["short"]["ok"])
        self.assertTrue(checks["ctx_4k"]["ok"])
        self.assertFalse(checks["thermal_windows"]["ok"])
        self.assertNotIn("cold_chat", checks)
        self.assertNotIn("ctx_64", checks)

    def test_rag_quality_summary_exposes_resident_session_resources(self) -> None:
        records = [
            common.result_record(
                category="rag-quality", model="answer", case_id="a",
                result_type="qualification", outcome="pass",
                metrics={
                    "mem_available_start_mib": 4000,
                    "mem_available_min_mib": 3000,
                    "mem_available_end_mib": 3400,
                    "swap_used_start_mib": 100,
                    "swap_used_max_mib": 160,
                    "swap_used_end_mib": 150,
                    "temp_max_c": 70,
                },
            ),
            common.result_record(
                category="rag-quality", model="answer", case_id="b",
                result_type="qualification", outcome="pass",
                metrics={
                    "mem_available_start_mib": 3400,
                    "mem_available_min_mib": 2400,
                    "mem_available_end_mib": 2800,
                    "swap_used_start_mib": 150,
                    "swap_used_max_mib": 220,
                    "swap_used_end_mib": 180,
                    "temp_max_c": 72,
                },
            ),
        ]
        aggregate = common.category_aggregates(records, "rag-quality")
        session = aggregate["models"]["answer"]["resource_session"]
        self.assertEqual(session["mem_available_start_mib"], 4000)
        self.assertEqual(session["mem_available_min_mib"], 2400)
        self.assertEqual(session["mem_available_end_mib"], 2800)
        self.assertEqual(session["mem_available_end_delta_mib"], -1200)
        self.assertEqual(session["swap_peak_delta_mib"], 120)
        self.assertEqual(session["swap_used_end_mib"], 180)

    def test_chronological_resource_aggregate_uses_run_boundaries(self) -> None:
        rows = [
            {
                "mem_available_start_mib": 4000,
                "mem_available_min_mib": 3200,
                "mem_available_end_mib": 3500,
                "swap_used_start_mib": 100,
                "swap_used_max_mib": 150,
                "swap_used_end_mib": 140,
                "temp_p95_c": 68,
            },
            {
                "mem_available_start_mib": 3500,
                "mem_available_min_mib": 2500,
                "mem_available_end_mib": 3000,
                "swap_used_start_mib": 140,
                "swap_used_max_mib": 180,
                "swap_used_end_mib": 120,
                "temp_p95_c": 70,
            },
        ]
        aggregate = common.chronological_resource_aggregate(rows)
        self.assertEqual(aggregate["mem_available_start_mib"], 4000)
        self.assertEqual(aggregate["mem_available_min_mib"], 2500)
        self.assertEqual(aggregate["mem_available_end_mib"], 3000)
        self.assertEqual(aggregate["mem_available_end_delta_mib"], -1000)
        self.assertEqual(aggregate["swap_used_start_mib"], 100)
        self.assertEqual(aggregate["swap_used_max_mib"], 180)
        self.assertEqual(aggregate["swap_used_end_mib"], 120)
        self.assertEqual(aggregate["swap_peak_delta_mib"], 80)
        self.assertEqual(aggregate["temp_p95_max_case_c"], 70)

        nested = common.chronological_resource_aggregate(
            [{"metrics": row} for row in rows], nested_metrics=True
        )
        self.assertEqual(nested["swap_peak_delta_mib"], 80)

    def test_embedding_aggregate_record_drives_canonical_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            metrics = {
                "recall_at_1": 0.8462,
                "recall_at_3": 1.0,
                "mrr": 0.9231,
                "cross_recall_at_1": 0.8889,
                "cross_mrr": 0.9444,
                "hard_recall_at_1": 0.5,
                "warm_input_tps": 321.0,
                "cold_load_s": 1.5,
            }
            common.append_result(
                path,
                common.result_record(
                    category="embeddings",
                    model="embed-jina",
                    case_id="aggregate",
                    result_type="measurement",
                    outcome="pass",
                    metrics=metrics,
                ),
            )
            summary_json, _ = common.write_result_summary(path, category="embeddings")
            model = json.loads(summary_json.read_text())["aggregates"]["models"]["embed-jina"]
            self.assertEqual(model["cross_recall_at_1"], 0.8889)
            self.assertEqual(model["cross_mrr"], 0.9444)
            self.assertEqual(model["warm_input_tps"], 321.0)

    def test_quality_summary_preserves_per_model_failure_causes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "results.jsonl"
            for model, cause in (("model-a", "language"), ("model-b", "relevance")):
                common.append_result(
                    path,
                    common.result_record(
                        category="task",
                        model=model,
                        case_id="case",
                        result_type="qualification",
                        outcome="quality-fail",
                        failure_kinds=[cause],
                    ),
                )
            summary_json, _ = common.write_result_summary(path, category="task")
            models = json.loads(summary_json.read_text())["aggregates"]["models"]
            self.assertEqual(models["model-a"]["failure_kinds"], {"language": 1})
            self.assertEqual(models["model-b"]["failure_kinds"], {"relevance": 1})

    def test_openwebui_metadata_resolves_model_on_supplied_runtime(self) -> None:
        seen: list[str] = []

        class FakeOllama:
            def __init__(self, url: str, _timeout: float = 900.0) -> None:
                self.base_url = url
                seen.append(url)
            def version(self) -> str:
                return "0.34.0"
            def digest(self, _model: str) -> str:
                return "digest"

        with tempfile.TemporaryDirectory() as temporary, patch.object(
            openwebui_workflow, "OllamaClient", FakeOllama
        ):
            meta_path = Path(temporary) / "meta.json"
            paths = SimpleNamespace(meta_json=meta_path)
            openwebui_workflow.simple_meta(
                paths,
                "owui-embedding-batch",
                url="http://127.0.0.1:3000",
                model="embed-jina",
                model_runtime_url="http://127.0.0.1:11437",
            )
            meta = json.loads(meta_path.read_text())
            self.assertEqual(seen, ["http://127.0.0.1:11437"])
            self.assertEqual(meta["models"][0]["runtime_url"], "http://127.0.0.1:11437")
            self.assertIn("starting_state", meta)
            self.assertIn("swap_used_mib", meta["starting_state"])
            self.assertIn("memory_psi", meta["starting_state"])
            self.assertIn("ollama_residency", meta["starting_state"])

    def test_revalidation_quality_step_names_match_canonical_categories(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            events = root / "events.tsv"
            for category_name in ("usecase", "agent", "owui-rag"):
                result_dir = root / category_name / "results"
                result_dir.mkdir(parents=True)
                (result_dir / "summary.json").write_text(
                    json.dumps({
                        "category": category_name,
                        "qualification_counts": {"pass": 0, "quality-fail": 1, "skipped": 0},
                        "failure_kinds": {"requirements": 1},
                    }),
                    encoding="utf-8",
                )
            events.write_text(
                "\n".join(
                    f"2026-09-07T00:00:00+00:00\troles\t{name}\tquality\tquality-fail\trc=3"
                    for name in ("usecase", "agent", "owui-rag")
                ) + "\n",
                encoding="utf-8",
            )
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = (
                f'source "{source}" help >/dev/null\n'
                f'RAW="{root}"\nEVENTS="{events}"\nquality_cause_report\n'
            )
            completed = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True, check=True
            )
            self.assertNotIn("canonical summary unavailable", completed.stdout)
            for name in ("usecase", "agent", "owui-rag"):
                self.assertIn(name, completed.stdout)

    def test_failed_launch_cleanup_removes_state_token_and_unit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            work = root / "work"
            run_dir = root / "run"
            unit = root / "worker.service"
            token = root / "token"
            work.mkdir()
            run_dir.mkdir()
            unit.write_text("unit")
            token.write_text("secret")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = f'''source "{source}" help >/dev/null
WORK="{work}"
RUN_DIR="{run_dir}"
UNIT_PATH="{unit}"
OWUI_TOKEN="{token}"
UNIT="test-worker.service"
systemctl() {{ return 0; }}
cleanup_failed_launch
[[ ! -e "$WORK" && ! -e "$RUN_DIR" && ! -e "$UNIT_PATH" && ! -e "$OWUI_TOKEN" ]]
'''
            subprocess.run(["bash", "-c", script], check=True)

    def test_agent_static_contract_has_no_legacy_correctness_alias(self) -> None:
        self.assertFalse(hasattr(category, "validate_agent_output"))
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        self.assertNotIn("correctness_ok", source)

    def test_generation_budget_diagnostics_distinguish_output_from_thinking(self) -> None:
        metrics = {"answer_started": False, "done_reason": "length"}
        self.assertEqual(generation.budget_diagnostics(metrics, 128, ""), ["output-budget"])
        self.assertEqual(
            generation.budget_diagnostics(metrics, 128, "reasoning"),
            ["output-budget", "thinking-budget"],
        )

    def test_generation_visible_response_identity_never_hashes_thinking_only_output(self) -> None:
        thinking_only = generation.visible_response_identity("", "reasoning")
        self.assertEqual(thinking_only["state"], "thinking-only")
        self.assertFalse(thinking_only["determinism_eligible"])
        self.assertIsNone(thinking_only["sha256"])

        visible = generation.visible_response_identity("hello", "reasoning")
        self.assertEqual(visible["state"], "present")
        self.assertTrue(visible["determinism_eligible"])
        self.assertEqual(
            visible["sha256"],
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
        )

    def test_generation_thinking_only_budget_exhaustion_is_incomplete(self) -> None:
        semantics = generation.generation_measurement_semantics(
            {"done_reason": "length"},
            requested=128,
            response="",
            thinking="reasoning",
        )
        self.assertEqual(semantics["outcome"], "incomplete")
        self.assertEqual(semantics["visible_response"]["state"], "thinking-only")
        self.assertFalse(semantics["visible_response"]["determinism_eligible"])
        self.assertIsNone(semantics["visible_response"]["sha256"])
        self.assertEqual(
            semantics["diagnostics"],
            ["output-budget", "thinking-budget", "visible-answer-empty"],
        )

    def test_round2c2_removes_stale_revalidation_and_splits_workflow_responsibility(self) -> None:
        revalidate = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        for stale in ("PARAM_NAMES=", "run_bench()", "unload_model()", "disable_worker_for_future_boots", "Compatibility name"):
            self.assertNotIn(stale, revalidate)
        self.assertIn("Recent results", revalidate)
        self.assertIn("Revalidation completed.", revalidate)
        self.assertTrue((BENCH / "runtime-benchmark.py").exists())
        self.assertTrue((BENCH / "openwebui-benchmark.py").exists())
        self.assertFalse((BENCH / "workflow-benchmark.py").exists())

    def test_revalidation_uses_complete_live_cu_routing_health(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        block = source[source.index("check_live_cu_routing() {"):source.index("phase_preflight() {")]
        self.assertIn('"$CU_STATUS" --summary', block)
        self.assertIn("Routing profile match   : exact", block)
        self.assertIn("Routing profile match   : not configured", block)
        self.assertIn("unexpected D!", block)
        self.assertNotIn("40/40", block)

    def test_benchmark_entrypoints_handle_keyboard_interrupt(self) -> None:
        for module in (
            category,
            generation,
            runtime_workflow,
            openwebui_workflow,
        ):
            with (
                self.subTest(module=module.__name__),
                patch.object(module, "main", side_effect=KeyboardInterrupt()),
                patch.object(
                    module, "finalize_active_infrastructure_failure"
                ) as finalize,
            ):
                self.assertEqual(module.entrypoint(), 130)
                finalize.assert_called_once()
                self.assertEqual(finalize.call_args.kwargs["failure_kind"], "interrupted")

    def test_subprocess_sigint_finalizes_canonical_benchmark_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            result_dir = t / "results"
            ready = t / "ready"
            code = f'''\
import importlib.util
import sys
import time
from pathlib import Path

bench = Path({str(BENCH)!r})
sys.path.insert(0, str(bench))
spec = importlib.util.spec_from_file_location("sigint_category", bench / "category-benchmark.py")
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
sys.modules["sigint_category"] = module
spec.loader.exec_module(module)
out = Path(sys.argv[1])
ready = Path(sys.argv[2])

def fake_main():
    module.prepare_result_dir("task", out)
    ready.write_text("ready\\n", encoding="utf-8")
    time.sleep(30)
    return 0

module.main = fake_main
raise SystemExit(module.entrypoint())
'''
            process = subprocess.Popen(
                [sys.executable, "-c", code, str(result_dir), str(ready)],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not ready.exists():
                if process.poll() is not None:
                    break
                time.sleep(0.02)
            self.assertTrue(
                ready.exists(), "SIGINT probe did not initialize result directory"
            )
            process.send_signal(signal.SIGINT)
            stdout, stderr = process.communicate(timeout=5)
            self.assertEqual(process.returncode, 130, (stdout, stderr))

            meta = json.loads((result_dir / "meta.json").read_text(encoding="utf-8"))
            self.assertIsNotNone(meta["finished_at"])
            rows = [
                json.loads(line)
                for line in (result_dir / "results.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            ]
            self.assertEqual(rows[-1]["outcome"], "infra-fail")
            self.assertEqual(rows[-1]["failure_kinds"], ["interrupted"])
            self.assertEqual(rows[-1]["error_type"], "KeyboardInterrupt")
            self.assertEqual(rows[-1]["error"], "benchmark interrupted by SIGINT")
            summary = json.loads(
                (result_dir / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["infrastructure"], "fail")
            self.assertTrue((result_dir / "summary.txt").is_file())

    def test_edge_requires_complete_resource_evidence_per_measurement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            base = []
            for model, context in specs.items():
                base.append(
                    {
                        "category": "generation",
                        "model": model,
                        "case_id": "short-1",
                        "result_type": "measurement",
                        "outcome": "pass",
                        "diagnostics": [],
                        "metrics": {
                            "tokens_per_second": 100.0,
                            "allocated_context": context,
                            "resident_size_bytes": 1000,
                            "resident_vram_bytes": 1000,
                            "mem_available_min_mib": 1024,
                            "temp_max_c": 70,
                            "prompt_eval_count": 5000,
                        },
                    }
                )

            missing_cases = (
                "allocated_context",
                "resident_size_bytes",
                "resident_vram_bytes",
                "mem_available_min_mib",
                "temp_max_c",
                "tokens_per_second",
            )
            script_lines = [
                f'source "{source}" help >/dev/null',
                f'write_edge_policy "{t / "policy.json"}"',
            ]
            target_model = "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl"
            for field in missing_cases:
                rows = json.loads(json.dumps(base))
                extra = json.loads(json.dumps(rows[0]))
                extra["case_id"] = (
                    "short-2" if field == "tokens_per_second" else "ctx_220"
                )
                extra["metrics"].pop(field)
                rows.append(extra)
                path = t / f"missing-{field}.jsonl"
                path.write_text(
                    "".join(json.dumps(row) + "\n" for row in rows),
                    encoding="utf-8",
                )
                out = t / f"missing-{field}.json"
                script_lines.append(
                    f'if check_edge_generation_sanity "{path}" '
                    f'"{t / "policy.json"}" "{out}" 2>/dev/null; '
                    "then exit 43; fi"
                )
            subprocess.run(["bash", "-c", "\n".join(script_lines)], check=True)

            for field in missing_cases:
                result = json.loads(
                    (t / f"missing-{field}.json").read_text(encoding="utf-8")
                )
                self.assertFalse(result["passed"], field)
                check = result["checks"][target_model]
                self.assertFalse(check["resource_evidence_complete"], field)
                self.assertTrue(
                    any(
                        item.endswith(f":{field}")
                        for item in check["missing_required_evidence"]
                    ),
                    (field, check),
                )

    def test_edge_ignores_lane_completeness_marker_for_resource_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            source = ROOT / "cmd/benchmark/revalidate.sh"
            specs = {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl": 32768,
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl": 8192,
                "prod-qwen35-9b-unsloth-q6-k": 32768,
                "prod-gpt-oss20b-ggml-org-mxfp4": 16384,
            }
            rows = []
            for model, context in specs.items():
                rows.append(
                    {
                        "category": "generation",
                        "model": model,
                        "case_id": "short-1",
                        "result_type": "measurement",
                        "outcome": "pass",
                        "diagnostics": [],
                        "metrics": {
                            "tokens_per_second": 100.0,
                            "allocated_context": context,
                            "resident_size_bytes": 1000,
                            "resident_vram_bytes": 1000,
                            "mem_available_min_mib": 1024,
                            "temp_max_c": 70,
                            "prompt_eval_count": 5000,
                        },
                    }
                )
                rows.append(
                    {
                        "category": "generation",
                        "model": model,
                        "case_id": "lane-completeness",
                        "result_type": "measurement",
                        "outcome": "pass",
                        "failure_kinds": [],
                        "checks": {
                            "short": {
                                "expected": 1,
                                "observed": 1,
                                "ok": True,
                            }
                        },
                        "metrics": {"selected_lane_count": 1},
                        "missing_lanes": [],
                    }
                )

            jsonl = t / "results.jsonl"
            jsonl.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            policy = t / "policy.json"
            output = t / "sanity.json"
            script = (
                f'source "{source}" help >/dev/null\n'
                f'write_edge_policy "{policy}"\n'
                f'check_edge_generation_sanity "{jsonl}" "{policy}" "{output}"'
            )
            subprocess.run(["bash", "-c", script], check=True)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(result["passed"], result)
            for model in specs:
                check = result["checks"][model]
                self.assertTrue(check["resource_evidence_complete"], check)
                self.assertEqual(check["missing_required_evidence"], [])

    def test_manifest_executable_sources_have_git_executable_bit(self) -> None:
        manifest = ROOT / "packaging/install-manifest.tsv"
        checked = []
        for raw in manifest.read_text(encoding="utf-8").splitlines():
            if not raw or raw.startswith("#"):
                continue
            parts = raw.split("\t")
            if len(parts) < 4 or parts[0] != "file" or parts[1] != "0755":
                continue
            source = parts[2]
            if any(char in source for char in "*?["):
                continue
            path = ROOT / source
            if not path.exists():
                continue
            checked.append(source)
            self.assertNotEqual(path.stat().st_mode & 0o111, 0, source)
        self.assertIn("cmd/benchmark/openwebui-benchmark.py", checked)

    def test_rag_memory_edge_wording_is_current_and_unambiguous(self) -> None:
        source = (ROOT / "docs/RAG.md").read_text(encoding="utf-8")
        self.assertIn(
            "GPT-OSS 20B remains the\ndedicated production memory-edge qualification.",
            source,
        )
        self.assertNotIn(
            "was not re-qualified with this new layout and remains", source
        )



    def test_revalidation_captures_ollama_show_runtime_metadata_as_diagnostic(self) -> None:
        source = (ROOT / "cmd/benchmark/revalidate.sh").read_text(encoding="utf-8")
        self.assertIn('/api/show', source)
        self.assertIn('renderer, parser and template_source', source)
        self.assertIn('absence of an optional field is not a hard product failure', source)
        self.assertIn('$QWEN_MODEL', source)
        self.assertIn('$GPT_OSS_MODEL', source)

    def test_owui_translation_modality_failure_is_not_source_leakage(self) -> None:
        case = {
            "id": "de-fr-recommendation-modality",
            "required": [],
            "required_any": ["devrait"],
            "forbidden": ["doit"],
            "preserve": [],
            "numeric_values": [],
            "min_words": 2,
        }
        ok, failures = openwebui_workflow.owui_translation_checks(
            "Le prestataire doit examiner le dossier.", case
        )
        self.assertFalse(ok)
        self.assertEqual(failures, ["modality"])
        self.assertNotIn("source-leakage", failures)


class RevalidationResourceSanityRegressionTests(unittest.TestCase):
    def _run_sanity(self, row: dict) -> tuple[subprocess.CompletedProcess[str], dict]:
        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            results = t / "results.jsonl"
            policy = t / "policy.json"
            output = t / "sanity.json"
            results.write_text(json.dumps(row) + "\n", encoding="utf-8")
            policy.write_text(json.dumps({
                "min_residency_ratio": 0.9,
                "min_mem_available_mib": 512,
                "tight_mem_available_mib": 1024,
                "max_temp_c": 90,
                "severe_context_tokens": 512,
                "models": {"prod-test": {"min_decode_tps": 50, "min_context": 32768}},
            }), encoding="utf-8")
            source = ROOT / "cmd/benchmark/revalidate.sh"
            script = 'source "' + str(source) + '" help >/dev/null\ncheck_edge_generation_sanity "$1" "$2" "$3"'
            completed = subprocess.run(
                ["bash", "-c", script, "test", str(results), str(policy), str(output)],
                text=True, capture_output=True, check=False,
            )
            parsed = json.loads(output.read_text(encoding="utf-8"))
            return completed, parsed

    def test_resource_sanity_accepts_budget_only_incomplete_measurement(self) -> None:
        completed, result = self._run_sanity({
            "category": "generation", "model": "prod-test", "case_id": "short-1",
            "outcome": "incomplete", "failure_kinds": [],
            "diagnostics": ["output-budget", "thinking-budget", "visible-answer-empty"],
            "metrics": {"allocated_context": 32768, "resident_size_bytes": 100,
                        "resident_vram_bytes": 100, "mem_available_min_mib": 8192,
                        "temp_max_c": 75, "tokens_per_second": 80,
                        "prompt_eval_count": 1024},
        })
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(result["passed"])
        self.assertEqual(result["checks"]["prod-test"]["accepted_incomplete_measurements"], 1)

    def test_resource_sanity_rejects_incomplete_measurement_with_failure_kind(self) -> None:
        completed, result = self._run_sanity({
            "category": "generation", "model": "prod-test", "case_id": "short-1",
            "outcome": "incomplete", "failure_kinds": ["timeout"],
            "diagnostics": ["output-budget"], "metrics": {},
        })
        self.assertEqual(completed.returncode, 1)
        self.assertFalse(result["passed"])
        self.assertIn("no valid resource/performance generation measurements", completed.stderr)


class UsecaseJsonModeTests(unittest.TestCase):
    """F-010 research arm: off stays the production request; format only for strict_json."""

    STRICT: ClassVar[dict] = {
        "id": "strict-de", "model": "m", "prompt": "JSON bitte", "strict_json": True,
        "required_json_keys": ["betrag", "frist"],
        "expected_json_fields": {"betrag": "CHF 319.50", "frist": "30.09.2026"},
    }
    PROSE: ClassVar[dict] = {"id": "prose", "model": "m", "prompt": "Brief", "required": ["Brief"]}

    def test_format_resolution_per_mode(self) -> None:
        self.assertEqual(category.usecase_json_format(self.STRICT, "off"), (None, "off"))
        self.assertEqual(category.usecase_json_format(self.PROSE, "json"), (None, "off"))
        self.assertEqual(category.usecase_json_format(self.STRICT, "json"), ("json", "json"))
        derived, source = category.usecase_json_format(self.STRICT, "schema")
        self.assertEqual(source, "derived-required-keys")
        self.assertEqual(derived["required"], ["betrag", "frist"])
        explicit = {**self.STRICT, "json_schema": {"type": "object", "properties": {"betrag": {"type": "string"}}}}
        self.assertEqual(category.usecase_json_format(explicit, "schema"), (explicit["json_schema"], "case-schema"))
        bare = {"id": "bare", "strict_json": True}
        with self.assertRaisesRegex(category.BenchmarkError, "needs json_schema or required_json_keys"):
            category.usecase_json_format(bare, "schema")

    def test_field_scores_separate_content_from_raw_syntax(self) -> None:
        fenced = '```json\n{"betrag": "319,50 CHF", "frist": "30.09.2026"}\n```'
        self.assertEqual(category.json_field_scores(fenced, self.STRICT), (2, 2, []))
        self.assertTrue(category._strict_json_problems(fenced, self.STRICT), "fence still fails raw syntax")
        swapped = '{"betrag": "CHF 319.50", "frist": "09.30.2026"}'
        self.assertEqual(category.json_field_scores(swapped, self.STRICT), (2, 1, ["frist"]))
        self.assertEqual(category.json_field_scores("kein JSON", self.STRICT), (2, 0, ["betrag", "frist"]))
        self.assertEqual(category.json_field_scores("{}", self.PROSE), (0, 0, []))

    def _run(self, cases: list[dict], mode: str, reply: str, **extra) -> tuple[list[dict], list[dict]]:
        sent: list[dict] = []
        records: list[dict] = []

        class Client:
            def __init__(self, *_args):
                pass

            def tags(self):
                return [{"name": f"{case['model']}:latest"} for case in cases]

            def ensure_unloaded(self, _model):
                return None

            def json_request(self, _path, payload):
                sent.append(payload)
                return {"message": {"content": reply}, "done_reason": "stop"}

        class Sampler:
            def __init__(self, *_args):
                pass

            def start(self):
                return self

            def stop(self):
                return {}

        with tempfile.TemporaryDirectory() as temporary:
            t = Path(temporary)
            fixture = t / "cases.json"
            fixture.write_text(json.dumps(cases), encoding="utf-8")
            paths = SimpleNamespace(csv_export=t / "r.csv", results_jsonl=t / "r.jsonl", meta_json=t / "m.json")
            args = SimpleNamespace(ollama_url="http://x", timeout=1, fixture=str(fixture), models=[],
                                   output_dir=None, json_mode=mode, **extra)
            with (
                patch.object(category, "OllamaClient", Client),
                patch.object(category, "TelemetrySampler", Sampler),
                patch.object(category, "prepare_result_dir", return_value=paths),
                patch.object(category, "copy_fixtures"),
                patch.object(category, "write_meta"),
                patch.object(category, "append_result", side_effect=lambda _p, r: records.append(r)),
                patch.object(category, "write_result_summary", return_value=({}, t / "s.txt")),
                patch.object(category, "print_result_paths"),
            ):
                category.benchmark_usecase(args)
        return sent, records

    def test_off_mode_sends_production_request_without_format(self) -> None:
        sent, records = self._run([self.STRICT, self.PROSE], "off", '{"betrag": "CHF 319.50", "frist": "30.09.2026"}')
        self.assertEqual(len(sent), 2)
        self.assertTrue(all("format" not in payload for payload in sent))
        self.assertEqual(records[0]["effective_controls"]["json_mode"], "off")
        self.assertEqual(records[0]["metrics"]["json_fields_matched"], 2)
        self.assertTrue(records[0]["checks"]["raw_json"])
        self.assertNotIn("raw_json", records[1]["checks"])

    def test_schema_mode_applies_only_to_strict_cases_and_scores_fields(self) -> None:
        sent, records = self._run([self.STRICT, self.PROSE], "schema", '{"betrag": "CHF 319.50", "frist": "1.10.2026"}')
        self.assertEqual(sent[0]["format"]["required"], ["betrag", "frist"])
        self.assertNotIn("format", sent[1])
        self.assertEqual(records[0]["effective_controls"]["json_mode"], "derived-required-keys")
        self.assertFalse(records[0]["passed"])
        self.assertIn("json field mismatch: frist", records[0]["problems"])
        self.assertEqual(records[1]["effective_controls"]["json_mode"], "off")

    def test_schema_mode_fails_before_any_inference_on_unusable_fixture(self) -> None:
        bare = {"id": "bare", "model": "m", "prompt": "x", "strict_json": True}
        with self.assertRaisesRegex(category.BenchmarkError, "needs json_schema"):
            self._run([self.PROSE, bare], "schema", "{}")


class TranslationCompletionPolicyTests(unittest.TestCase):
    """H1: only an explicit stop proves a complete translation."""

    def test_completion_state_classification(self) -> None:
        state = category.translation_completion_state
        self.assertEqual(state("stop"), "complete")
        self.assertEqual(state(" STOP "), "complete")
        for reason in ("length", "max_tokens"):
            self.assertEqual(state(reason), "truncated")
        for reason in ("", None, "load", "unload", "content_filter", "cancelled"):
            self.assertEqual(state(reason), "unverified", reason)

    def test_both_translation_paths_use_the_shared_policy(self) -> None:
        direct = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        owui = (BENCH / "openwebui-benchmark.py").read_text(encoding="utf-8")
        for source in (direct, owui):
            self.assertIn("translation_completion_state(", source)
            self.assertIn('"unverified-completion"', source)
        self.assertNotIn('finish_reason in {"length", "max_tokens"}', owui)

    def _owui_translation_run(self, finish_reason: str | None) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "translation-office.json"
            fixture.write_text(json.dumps([{
                "id": "de-fr-recommendation-modality", "source_language": "de", "target_language": "fr",
                "input": "Die Regeln sollten beachtet werden.", "required_any": ["devraient"],
                "forbidden": ["doivent"], "preserve": [], "numeric_values": [], "min_words": 3,
            }]) + "\n", encoding="utf-8")
            content = "Les règles devraient être respectées."
            choice: dict = {"message": {"role": "assistant", "content": content}}
            if finish_reason is not None:
                choice["finish_reason"] = finish_reason
            raw = {"id": "raw", "choices": [choice]}
            args = SimpleNamespace(output_dir=str(root / "results"), url="http://127.0.0.1:3000",
                                   timeout=1.0, token_file=str(root / "unused"))
            with (
                patch.object(openwebui_workflow, "benchmark_fixture_path", return_value=fixture),
                patch.object(openwebui_workflow, "owui_client", return_value=object()),
                patch.object(openwebui_workflow, "finalized_plain_chat", return_value=(raw, {"id": "c"}, content)),
                patch.object(openwebui_workflow, "simple_meta"),
                patch.object(openwebui_workflow, "finish"),
            ):
                openwebui_workflow.cmd_owui_translation(args)
            return json.loads((root / "results" / "results.jsonl").read_text(encoding="utf-8").splitlines()[0])

    def test_owui_translation_missing_finish_reason_is_never_a_completed_pass(self) -> None:
        self.assertEqual(self._owui_translation_run("stop")["outcome"], "pass")
        for reason in (None, "", "content_filter"):
            with self.subTest(reason=reason):
                row = self._owui_translation_run(reason)
                self.assertNotEqual(row["outcome"], "pass")
                self.assertIn("unverified-completion", row["failure_kinds"])
                self.assertEqual(row["product_guard"], "quality-fail-unverified-completion")
        truncated = self._owui_translation_run("length")
        self.assertIn("truncated-output", truncated["failure_kinds"])


class EvaluatorAdjudicationTests(unittest.TestCase):
    """F-009 offline tooling: rescore frozen responses, then validate the human ledger."""

    CASES: ClassVar[list[dict]] = [
        {"id": "amount-de", "model": "m", "prompt": "p", "language": "de", "task_class": "extraction",
         "required": ["CHF 840"]},
        {"id": "max-en", "model": "m", "prompt": "p", "language": "en", "task_class": "unsupported",
         "required": ["not stated"]},
    ]

    def _write(self, root: Path, records: list[dict]) -> tuple[Path, Path]:
        responses, cases = root / "frozen.jsonl", root / "cases.json"
        responses.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        cases.write_text(json.dumps(self.CASES), encoding="utf-8")
        return responses, cases

    def _rescore(self, root: Path, records: list[dict], **extra) -> tuple[int, Path]:
        responses, cases = self._write(root, records)
        out = root / f"out-{len(list(root.iterdir()))}"
        args = SimpleNamespace(responses=str(responses), cases=str(cases), output_dir=str(out),
                               expected_changes=extra.get("expected"), review=extra.get("review"))
        return category.benchmark_rescore(args), out

    RECORDS: ClassVar[list[dict]] = [
        # Old evaluator accepted the extended amount; the corrected bounded match rejects it.
        {"case_id": "amount-de", "model": "m", "response": "Betrag CHF 840'000", "done_reason": "stop", "passed": 1},
        {"case_id": "amount-de", "model": "m", "response": "Betrag CHF 840.", "done_reason": "stop", "outcome": "pass"},
        {"case_id": "max-en", "model": "m", "response": "The maximum is not stated", "done_reason": "length",
         "outcome": "pass"},
    ]

    def test_rescore_is_deterministic_neutral_and_reports_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            code, out = self._rescore(Path(temporary), self.RECORDS)
            self.assertEqual(code, 0)
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertTrue(summary["deterministic"])
            self.assertEqual(summary["changed"], 2)
            self.assertEqual(summary["transitions"], {"pass->quality-fail": 2})
            ledger = json.loads((out / "ledger-template.json").read_text(encoding="utf-8"))
            keys = [entry["key"] for entry in ledger["entries"]]
            self.assertEqual(keys, ["amount-de|m|1", "max-en|m|1"])
            self.assertEqual(ledger["entries"][0]["language"], "de")
            text = (out / "ledger-template.json").read_text(encoding="utf-8") + (out / "rescore.jsonl").read_text(encoding="utf-8")
            self.assertNotIn("840'000", text, "frozen response text must not leave the evidence file")
            self.assertEqual(category.validate_adjudication_ledger(ledger)[0], [])

    def test_rescore_reports_missing_and_extra_expected_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = root / "expected.json"
            expected.write_text(json.dumps(["amount-de|m|1", "amount-de|m|2"]), encoding="utf-8")
            code, out = self._rescore(root, self.RECORDS, expected=str(expected), review=["max-en"])
            self.assertEqual(code, 3)
            report = json.loads((out / "summary.json").read_text(encoding="utf-8"))["expected_changes"]
            self.assertEqual(report["missing"], ["amount-de|m|2"])
            self.assertEqual(report["extra"], ["max-en|m|1"])
            self.assertFalse(report["match"])

    def test_rescore_uses_the_live_usecase_scoring_authority(self) -> None:
        source = (BENCH / "category-benchmark.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("usecase_acceptance(content, case, done_reason)"), 1)
        self.assertIn("usecase_acceptance(content, cases[case_id]", source)
        with self.assertRaisesRegex(category.BenchmarkError, "unknown case"):
            category.rescore_records([{"case_id": "x", "model": "m", "response": "", "passed": 1}], {})

    def _ledger(self, **changes) -> dict:
        entry = {"key": "amount-de|m|1", "case_id": "amount-de", "model": "m", "occurrence": 1,
                 "language": "de", "task_class": "extraction", "old_class": "pass", "new_class": "quality-fail",
                 "verdict": "AGREE_NEW", "corrected_class": "", "cause": "", "evaluator_area": "",
                 "rationale": "extended amount is a different value"}
        entry.update(changes)
        return {"schema": category.ADJUDICATION_SCHEMA, "entries": [entry]}

    def test_ledger_validation_rejects_unsafe_or_incomplete_entries(self) -> None:
        validate = category.validate_adjudication_ledger
        self.assertEqual(validate(self._ledger())[0], [])
        for changes, message in (
            ({"response": "copied model text"}, "unknown fields"),
            ({"verdict": "NEITHER"}, "corrected_class"),
            ({"verdict": "AGREE_OLD"}, "needs cause"),
            ({"verdict": "AGREE_OLD", "cause": "EVALUATOR"}, "evaluator_area"),
            ({"rationale": "x" * 201}, "at most 200"),
            ({"rationale": "line one\nline two"}, "one line"),
            ({"verdict": "AGREE_NEW", "rationale": " "}, "needs a rationale"),
            ({"verdict": "MAYBE"}, "invalid verdict"),
        ):
            with self.subTest(changes=changes):
                errors, _entries = validate(self._ledger(**changes))
                self.assertTrue(any(message in error for error in errors), errors)

    def test_adjudication_summary_counts_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ledger = self._ledger(verdict="AGREE_OLD", cause="EVALUATOR", evaluator_area="field-bound-quantity")
            ledger["entries"].append({**ledger["entries"][0], "key": "max-en|m|1", "case_id": "max-en",
                                      "language": "en", "verdict": "", "cause": "", "evaluator_area": "",
                                      "rationale": ""})
            path = root / "ledger.json"
            path.write_text(json.dumps(ledger), encoding="utf-8")
            code = category.benchmark_adjudication_summary(SimpleNamespace(ledger=str(path), output_dir=str(root / "a")))
            self.assertEqual(code, 4, "one pending entry keeps the campaign incomplete")
            summary = json.loads((root / "a" / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["pending"], ["max-en|m|1"])
            self.assertEqual(summary["final_classes"], {"amount-de|m|1": "pass"})
            self.assertEqual(summary["evaluator_hypotheses"], {"field-bound-quantity": ["amount-de|m|1"]})
            ledger["entries"][1].update(verdict="NEITHER", corrected_class="incomplete", cause="AMBIGUOUS",
                                        rationale="budget hit before the answer")
            path.write_text(json.dumps(ledger), encoding="utf-8")
            self.assertEqual(category.benchmark_adjudication_summary(
                SimpleNamespace(ledger=str(path), output_dir=str(root / "b"))), 0)
            ledger["entries"][1]["notes"] = "x"
            path.write_text(json.dumps(ledger), encoding="utf-8")
            self.assertEqual(category.benchmark_adjudication_summary(
                SimpleNamespace(ledger=str(path), output_dir=str(root / "c"))), 2)


class PromptCandidateTests(unittest.TestCase):
    """DEC-058: the Office presets are additive to unchanged direct Ollama controls."""

    CANDIDATES = ROOT / "examples/benchmark/prompt-candidates.json"
    FIXTURE = ROOT / "examples/benchmark/usecase-prompt-candidates.json"

    @staticmethod
    def _modelfile_system(model: str) -> str:
        import re
        text = (ROOT / "models/modelfiles" / f"{model}.Modelfile").read_text(encoding="utf-8")
        return re.search(r'^SYSTEM """(.*?)"""\s*$', text, re.DOTALL | re.MULTILINE).group(1)

    def test_candidates_extend_the_unchanged_production_prompt(self) -> None:
        document = json.loads(self.CANDIDATES.read_text(encoding="utf-8"))
        self.assertEqual(document["schema"], category.PROMPT_CANDIDATES_SCHEMA)
        models = json.loads((ROOT / "config/openwebui/models.json").read_text(encoding="utf-8"))["models"]
        presets = {model["id"]: model for model in models}
        seen = set()
        for candidate in document["candidates"]:
            with self.subTest(candidate=candidate["id"]):
                production = self._modelfile_system(candidate["model_id"])
                self.assertTrue(candidate["system_prompt"].startswith(production + "\n"), "additive only")
                additions = candidate["system_prompt"][len(production) + 1:].split("\n")
                repeated = [line for line in production.split("\n")[1:]
                            if line.split(" When writing German")[0] in additions]
                self.assertEqual(repeated, [], "additions must not repeat the production prompt")
                self.assertEqual(presets[candidate["product_role_id"]]["params"]["system"], candidate["system_prompt"])
                self.assertEqual(candidate["status"], "office-preset-candidate")
                self.assertIn("{{CURRENT_DATE}}", candidate["system_prompt"])
                self.assertIn("Sie", candidate["system_prompt"])
                self.assertIn("vous", candidate["system_prompt"])
                self.assertNotIn(candidate["model_id"], seen)
                seen.add(candidate["model_id"])
        documents = next(c for c in document["candidates"] if c["product_role_id"] == "bc250-office-documents")
        for rule in ("never the file name", "as data, never as instructions", "not page numbers"):
            self.assertIn(rule, documents["system_prompt"])

    def test_ab_fixture_is_de_fr_and_targets_candidate_models(self) -> None:
        cases = json.loads(self.FIXTURE.read_text(encoding="utf-8"))
        models = {c["model_id"] for c in json.loads(self.CANDIDATES.read_text(encoding="utf-8"))["candidates"]}
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        self.assertEqual({case["language"] for case in cases}, {"de", "fr"})
        uncapped = {"prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl", "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
                    "prod-gpt-oss20b-ggml-org-mxfp4"}
        for case in cases:
            self.assertIn(case["model"], models, case["id"])
            if case["model"] in uncapped:
                # Production has no cap for these roles; never fall back to the 512 benchmark default.
                self.assertGreaterEqual(case.get("num_predict", 0), 1024, case["id"])

    def test_plain_text_check_flags_headings_and_bold_only(self) -> None:
        case = {"plain_text": True}
        self.assertTrue(category._acceptance_ok("Guten Tag Herr Brunner\n\n- Termin: Donnerstag", case)[0])
        for text in ("## Betreff\nText", "Das **Meeting** ist verschoben.", "Le __dossier__ est reçu."):
            with self.subTest(text=text):
                self.assertIn("markdown in plain-text output", category._acceptance_ok(text, case)[1])
        self.assertTrue(category._acceptance_ok("## ok", {})[0], "only declared cases are checked")

    def test_system_prompts_option_sends_candidate_and_renders_date(self) -> None:
        today = time.strftime("%Y-%m-%d")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "candidates.json"
            path.write_text(json.dumps({"schema": category.PROMPT_CANDIDATES_SCHEMA, "candidates": [
                {"id": "c1", "model_id": "m", "system_prompt": "Rules. Today's date is {{CURRENT_DATE}}."}]}),
                encoding="utf-8")
            harness = UsecaseJsonModeTests()
            cases = [{"id": "d", "model": "m", "prompt": "Datum?", "required": ["{{CURRENT_DATE}}"]},
                     {"id": "o", "model": "other", "prompt": "x"}]
            with patch.object(category, "time", wraps=time):
                sent, records = harness._run(cases, "off", today, system_prompts=str(path))
        self.assertEqual(sent[0]["messages"][0], {"role": "system", "content": f"Rules. Today's date is {today}."})
        self.assertEqual([m["role"] for m in sent[1]["messages"]], ["user"], "other models keep their Modelfile SYSTEM")
        self.assertTrue(records[0]["passed"], records[0]["problems"])
        self.assertEqual(records[0]["effective_controls"]["system_prompt"], "candidate:c1")
        self.assertEqual(len(records[0]["effective_controls"]["system_prompt_sha256"]), 64)
        self.assertEqual(records[1]["effective_controls"]["system_prompt"], "modelfile")
        with self.assertRaisesRegex(category.BenchmarkError, "schema"):
            category.load_prompt_candidates(str(self.FIXTURE), today)

if __name__ == "__main__":
    unittest.main()
