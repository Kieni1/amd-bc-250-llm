#!/usr/bin/env python3
"""Category-specific BC-250 benchmarks for retrieval, OCR, tasks, agents, and acceptance."""

from __future__ import annotations

import argparse
import ast
import base64
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from benchmark_common import (
    STANDARD_OLLAMA_VERSION,
    BenchmarkError,
    OllamaClient,
    TelemetrySampler,
    append_result,
    benchmark_fixture_root,
    benchmark_metadata,
    citation_has_source,
    copy_fixtures,
    cosine,
    finalize_active_infrastructure_failure,
    finalize_benchmark_metadata,
    fixture_metadata,
    mean,
    normalize_words,
    package_benchmark_kinds,
    package_model_contract,
    prepare_result_dir,
    request_policy_for_model,
    resolve_package_resource,
    result_record,
    semantic_identifier_equivalent,
    semantic_time_values,
    translation_completion_state,
    translation_direction_wrappers,
    translation_modality_mismatch,
    translation_numeric_values,
    translation_preservation_ok,
    translation_system_prompt,
    write_benchmark_metadata,
    write_result_summary,
)

FIXTURE_ROOT = benchmark_fixture_root()
TELEMETRY_INTERVAL = float(os.environ.get("TELEMETRY_INTERVAL", "0.5"))
KEEP_ALIVE = os.environ.get("KEEP_ALIVE", "30m")
OWUI_DESIRED_STATE = resolve_package_resource(
    "config/openwebui/desired-state.json",
    "openwebui/desired-state.json",
)


def iso_now() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def ns_to_s(value: Any) -> float:
    return safe_float(value) / 1_000_000_000.0


def process_seconds(response: dict[str, Any]) -> float:
    return max(
        0.0,
        ns_to_s(response.get("total_duration"))
        - ns_to_s(response.get("load_duration")),
    )


def choose_models(
    client: OllamaClient, explicit: list[str], prefix: str, benchmark_kind: str
) -> list[str]:
    if explicit:
        return explicit
    names = [str(row.get("name") or row.get("model") or "") for row in client.tags()]
    selected: list[str] = []
    for name in names:
        canonical = name.removesuffix(":latest")
        contract = package_model_contract(canonical)
        if contract is not None:
            if benchmark_kind in package_benchmark_kinds(canonical):
                selected.append(name)
            continue
        # Unknown external models retain the historical prefix fallback.
        if canonical.startswith(prefix):
            selected.append(name)
    return selected


def model_meta(client: OllamaClient, model: str) -> dict[str, Any]:
    try:
        show = client.show(model)
    except BenchmarkError:
        show = {}
    details = show.get("details") if isinstance(show.get("details"), dict) else {}
    return {
        "model": model,
        "digest": client.digest(model),
        "family": details.get("family", ""),
        "parameter_size": details.get("parameter_size", ""),
        "quantization_level": details.get("quantization_level", ""),
        "runtime_url": client.base_url,
    }


def write_meta(
    path: Path,
    client: OllamaClient,
    category: str,
    models: list[str],
    fixture: Path,
    *,
    options: dict[str, Any] | None = None,
) -> None:
    version = client.version()
    effective_options: dict[str, Any] = {
        "telemetry_interval_s": TELEMETRY_INTERVAL,
        "request_timeout_s": client.timeout,
        "keep_alive": KEEP_ALIVE,
    }
    effective_options.update(options or {})
    data = benchmark_metadata(
        category,
        benchmark_version="8.1",
        models=[model_meta(client, model) for model in models],
        fixtures=fixture_metadata(fixture),
        options=effective_options,
        runtimes=[
            {
                "kind": "ollama",
                "url": client.base_url,
                "version": version,
                "package_standard_version": STANDARD_OLLAMA_VERSION,
            }
        ],
    )
    write_benchmark_metadata(path, data)
    if version != STANDARD_OLLAMA_VERSION:
        print(
            f"WARNING: Ollama {version} differs from package standard {STANDARD_OLLAMA_VERSION}",
            file=sys.stderr,
        )



def print_result_paths(paths: Any, summary_txt: Path) -> None:
    finalize_benchmark_metadata(paths.meta_json)
    print(
        f"Result directory: {paths.root}\nCanonical: {paths.results_jsonl}\n"
        f"Summary: {summary_txt}\nCSV export: {paths.csv_export}"
    )

def embedding_scheme(model: str) -> tuple[str, str, str]:
    forced_query = os.environ.get("EMBED_QUERY_PREFIX")
    forced_doc = os.environ.get("EMBED_CONTENT_PREFIX")
    if forced_query is not None or forced_doc is not None:
        return forced_query or "", forced_doc or "", "environment"

    contract = package_model_contract(model)
    profile = None
    if contract is not None:
        capabilities = contract["catalog"].get("capabilities", {})
        profile = capabilities.get("embedding_profile")
    else:
        # Compatibility fallback for unknown external models.
        lower = model.lower()
        if "jina" in lower:
            profile = "jina-v5"
        elif "qwen3" in lower and "embed" in lower:
            profile = "qwen3-embedding"

    if profile == "jina-v5":
        return "Query: ", "Document: ", "jina-v5"
    if profile == "qwen3-embedding":
        return (
            "Instruct: Retrieve relevant passages from German, French, and English office documents that answer the query.\nQuery: ",
            "",
            "qwen3-embedding",
        )
    return "", "", "none"


def embedding_qualification_checks(
    metrics: dict[str, Any], policy: dict[str, Any]
) -> dict[str, bool]:
    return {
        "recall_at_3": metrics["recall_at_3"] >= float(policy["min_recall_at_3"]),
        "mrr": metrics["mrr"] >= float(policy["min_mrr"]),
        "hard_recall_at_1": metrics["hard_recall_at_1"]
        >= float(policy["min_hard_recall_at_1"]),
    }


def embed(
    client: OllamaClient, model: str, inputs: list[str], keep_alive: Any = KEEP_ALIVE
) -> dict[str, Any]:
    return client.json_request(
        "/api/embed",
        {"model": model, "input": inputs, "truncate": False, "keep_alive": keep_alive},
    )


def benchmark_embeddings(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "embedding-office.json")
    corpus = json.loads(fixture.read_text(encoding="utf-8"))
    documents = corpus["documents"]
    queries = corpus["queries"]
    models = choose_models(client, args.models, "embed-", "embedding")
    if not models:
        raise BenchmarkError("no embedding models found")

    paths = prepare_result_dir("embeddings", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture)
    write_meta(
        meta_path, client, "embeddings", models, fixture,
        options={
            "repeats": args.repeats,
            "query_prefix_override": os.environ.get("EMBED_QUERY_PREFIX"),
            "content_prefix_override": os.environ.get("EMBED_CONTENT_PREFIX"),
        },
    )
    fields = [
        "timestamp", "model", "prefix_scheme", "recall_at_1", "recall_at_3",
        "mrr", "cross_recall_at_1", "cross_mrr", "hard_recall_at_1",
        "mean_target_margin", "min_target_margin", "documents", "queries",
        "dimensions", "cold_load_s", "quality_wall_s", "warm_input_tps",
        "warm_wall_s", "resident_size_bytes", "resident_vram_bytes",
        "allocated_context", "temp_max_c", "temp_p95_c", "seconds_ge_80c",
        "seconds_ge_83c", "seconds_ge_85c", "gpu_busy_max_pct",
        "gpu_clock_min_mhz", "gpu_clock_max_mhz", "vram_used_max_bytes",
        "gtt_used_max_bytes", "mem_available_min_mib", "swap_used_start_mib",
        "swap_used_max_mib", "swap_used_end_mib", "swap_peak_delta_mib",
    ]
    quality_failed = False
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model in models:
            print(f"\n=== embedding: {model} ===")
            client.ensure_unloaded(model)
            try:
                query_prefix, doc_prefix, scheme = embedding_scheme(model)
                doc_inputs = [doc_prefix + item["text"] for item in documents]
                query_inputs = [query_prefix + item["text"] for item in queries]
                sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                try:
                    quality_start = time.monotonic()
                    doc_response = embed(client, model, doc_inputs)
                    cold_load_s = ns_to_s(doc_response.get("load_duration"))
                    query_response = embed(client, model, query_inputs)
                    doc_vectors = doc_response.get("embeddings", [])
                    query_vectors = query_response.get("embeddings", [])
                    quality_wall_s = time.monotonic() - quality_start
                    if len(doc_vectors) != len(documents) or len(query_vectors) != len(queries):
                        raise BenchmarkError(f"{model}: embedding count does not match fixture")
                    ranks: list[int] = []
                    cross_ranks: list[int] = []
                    hard_ranks: list[int] = []
                    margins: list[float] = []
                    for query_item, vector in zip(queries, query_vectors):
                        scored = sorted(
                            (
                                (cosine(vector, doc_vector), doc["id"])
                                for doc, doc_vector in zip(documents, doc_vectors)
                            ),
                            reverse=True,
                        )
                        ranked_ids = [doc_id for _score, doc_id in scored]
                        rank = ranked_ids.index(query_item["target"]) + 1
                        ranks.append(rank)
                        if query_item.get("kind") == "cross":
                            cross_ranks.append(rank)
                        if query_item.get("hard"):
                            hard_ranks.append(rank)
                        target_score = next(score for score, doc_id in scored if doc_id == query_item["target"])
                        competitor = max(score for score, doc_id in scored if doc_id != query_item["target"])
                        margin = target_score - competitor
                        margins.append(margin)
                        append_result(jsonl_path, result_record(
                            category="embeddings", model=model, case_id=query_item["id"],
                            outcome="pass", result_type="measurement",
                            metrics={
                                "rank": rank,
                                "target_margin": margin,
                                "target_in_top3": rank <= 3,
                            },
                            timestamp=iso_now(), target=query_item["target"], rank=rank,
                            top3=scored[:3], prefix_scheme=scheme, hard=bool(query_item.get("hard")),
                        ))
                    warm_tps: list[float] = []
                    warm_walls: list[float] = []
                    for repeat in range(args.repeats):
                        start_time = time.monotonic()
                        response = embed(client, model, doc_inputs)
                        wall = time.monotonic() - start_time
                        seconds = process_seconds(response)
                        count = int(response.get("prompt_eval_count") or 0)
                        warm_tps.append(count / seconds if seconds > 0 else 0.0)
                        warm_walls.append(wall)
                        print(f"  warm {repeat + 1}/{args.repeats}: {warm_tps[-1]:.1f} input tok/s, {wall:.3f}s")
                finally:
                    telemetry = sampler.stop()
                state = client.runtime_state(model)
                row = {
                    "timestamp": iso_now(), "model": model, "prefix_scheme": scheme,
                    "recall_at_1": mean(1.0 if rank <= 1 else 0.0 for rank in ranks),
                    "recall_at_3": mean(1.0 if rank <= 3 else 0.0 for rank in ranks),
                    "mrr": mean(1.0 / rank for rank in ranks),
                    "cross_recall_at_1": mean(1.0 if rank <= 1 else 0.0 for rank in cross_ranks),
                    "cross_mrr": mean(1.0 / rank for rank in cross_ranks),
                    "hard_recall_at_1": mean(1.0 if rank <= 1 else 0.0 for rank in hard_ranks),
                    "mean_target_margin": mean(margins),
                    "min_target_margin": min(margins) if margins else 0.0,
                    "documents": len(documents), "queries": len(queries),
                    "dimensions": len(doc_vectors[0]) if doc_vectors else 0,
                    "cold_load_s": cold_load_s, "quality_wall_s": quality_wall_s,
                    "warm_input_tps": mean(warm_tps), "warm_wall_s": mean(warm_walls),
                    **state, **{key: telemetry.get(key) for key in fields if key in telemetry},
                }
                aggregate_metric_keys = (
                    "recall_at_1", "recall_at_3", "mrr",
                    "cross_recall_at_1", "cross_mrr", "hard_recall_at_1",
                    "mean_target_margin", "min_target_margin", "documents",
                    "queries", "dimensions", "cold_load_s", "quality_wall_s",
                    "warm_input_tps", "warm_wall_s", "resident_size_bytes",
                    "resident_vram_bytes", "allocated_context", "temp_max_c",
                    "temp_p95_c", "mem_available_min_mib", "swap_used_start_mib",
                    "swap_used_max_mib", "swap_used_end_mib",
                    "swap_peak_delta_mib",
                )
                append_result(
                    jsonl_path,
                    result_record(
                        category="embeddings",
                        model=model,
                        case_id="aggregate",
                        outcome="pass",
                        result_type="measurement",
                        metrics={key: row.get(key) for key in aggregate_metric_keys},
                        prefix_scheme=scheme,
                        timestamp=row["timestamp"],
                    ),
                )
                qualification = corpus.get("qualification")
                if isinstance(qualification, dict):
                    policy_model = str(qualification.get("model") or "").removesuffix(":latest")
                    if model.removesuffix(":latest") == policy_model:
                        checks = embedding_qualification_checks(row, qualification)
                        qualified = all(checks.values())
                        quality_failed = quality_failed or not qualified
                        append_result(
                            jsonl_path,
                            result_record(
                                category="embeddings",
                                model=model,
                                case_id="qualification",
                                outcome="pass" if qualified else "quality-fail",
                                result_type="qualification",
                                failure_kinds=[] if qualified else ["retrieval"],
                                checks=checks,
                                metrics={
                                    "recall_at_1": row["recall_at_1"],
                                    "recall_at_3": row["recall_at_3"],
                                    "mrr": row["mrr"],
                                    "hard_recall_at_1": row["hard_recall_at_1"],
                                },
                                qualification_policy=qualification,
                                timestamp=iso_now(),
                            ),
                        )
                writer.writerow(row)
                handle.flush()
                print(
                    f"  quality: R@1={row['recall_at_1']:.3f} "
                    f"R@3={row['recall_at_3']:.3f} MRR={row['mrr']:.3f} "
                    f"hard-R@1={row['hard_recall_at_1']:.3f}"
                )
                print(
                    f"  separation: mean-margin={row['mean_target_margin']:.3f} "
                    f"min-margin={row['min_target_margin']:.3f}"
                )
                print(
                    f"  resources: Tmax={fmt(telemetry.get('temp_max_c'), 'C')} "
                    f"MemAvailable-min={fmt(telemetry.get('mem_available_min_mib'), 'MiB')}"
                )
            finally:
                try:
                    client.ensure_unloaded(model)
                except BenchmarkError as exc:
                    print(f"WARNING: {exc}", file=sys.stderr)
    _sj, summary_txt = write_result_summary(jsonl_path, category="embeddings")
    print_result_paths(paths, summary_txt)
    return 3 if quality_failed else 0


# Task generation is package policy, not an upstream-default approximation.
# The exact prompt templates live in the package-owned Open WebUI desired state and
# are consumed by both Open WebUI and this direct benchmark. This prevents a model
# from qualifying against one prompt contract and then regressing on the live route.
TASK_NUM_PREDICT = {
    # The package-pinned Open WebUI falls back to max_tokens=1000 for title generation
    # when SYSTEM_MODEL_PARAMS is empty. The other packaged task paths inherit
    # the model's 128-token generation limit.
    "title": 1000,
    "tags": 128,
    "query": 128,
}

TASK_PROMPT_KEYS = {
    "title": ("TITLE_GENERATION_PROMPT_TEMPLATE", 2),
    "tags": ("TAGS_GENERATION_PROMPT_TEMPLATE", 6),
    "query": ("QUERY_GENERATION_PROMPT_TEMPLATE", 6),
}


def task_prompt_state_path() -> Path:
    override = os.environ.get("BC250_OWUI_DESIRED_STATE")
    if override:
        path = Path(override)
        if path.is_symlink() or not path.is_file():
            raise BenchmarkError(f"desired-state override must be a regular non-symlink file: {path}")
        info = path.stat()
        if info.st_mode & 0o022 or (os.geteuid() == 0 and info.st_uid != 0):
            raise BenchmarkError(f"desired-state override ownership/permissions are unsafe: {path}")
        return path
    return OWUI_DESIRED_STATE


def task_prompt_templates() -> dict[str, str]:
    path = task_prompt_state_path()
    try:
        desired = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchmarkError(f"cannot read task prompt policy {path}: {exc}") from exc
    task = desired.get("task") if isinstance(desired, dict) else None
    if not isinstance(task, dict):
        raise BenchmarkError(f"invalid task prompt policy in {path}")
    templates: dict[str, str] = {}
    for task_type, (key, _limit) in TASK_PROMPT_KEYS.items():
        value = task.get(key)
        if not isinstance(value, str) or not value.strip():
            raise BenchmarkError(f"task prompt policy {path} is missing {key}")
        templates[task_type] = value
    return templates


def task_prompt(
    case: dict[str, Any], templates: dict[str, str] | None = None
) -> str:
    messages = case.get("messages") or [
        {"role": "user", "content": case.get("input", "")}
    ]
    task_type = str(case.get("type") or "")
    if task_type not in TASK_PROMPT_KEYS:
        raise BenchmarkError(f"unsupported task type: {task_type!r}")
    _key, limit = TASK_PROMPT_KEYS[task_type]
    history = "\n".join(
        f"{str(message.get('role', 'user')).upper()}: {message.get('content', '')!s}"
        for message in messages[-limit:]
    )
    prompt_templates = templates if templates is not None else task_prompt_templates()
    template = prompt_templates[task_type]
    rendered = template.replace(f"{{{{MESSAGES:END:{limit}}}}}", history)
    rendered = rendered.replace(
        "{{CURRENT_DATE}}", datetime.now().astimezone().date().isoformat()
    )
    if "{{MESSAGES:" in rendered or "{{CURRENT_DATE}}" in rendered:
        raise BenchmarkError(
            f"unexpanded placeholder in package task prompt for {task_type}"
        )
    return rendered


def parse_json_object(text: str) -> dict[str, Any] | None:
    """Parse the JSON object the way Open WebUI does for task responses."""
    stripped = text.strip()
    start, end = stripped.find("{"), stripped.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(stripped[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def strict_json_object(text: str) -> bool:
    """Use the same RFC-compliant duplicate/NaN policy as raw use-case JSON."""
    return not _strict_json_problems(text, {"strict_json": True})


LANGUAGE_MARKERS = {
    "de": {"und", "der", "die", "das", "für", "mit", "suche", "dokument", "vertrag", "datenschutz", "kündigung", "zahlung", "analyse", "bitte", "rechnung", "monate", "frist", "nicht", "zulässig", "unterlagen", "referenz"},
    "fr": {"le", "la", "les", "de", "des", "du", "et", "pour", "avec", "traduction", "règlement", "frais", "voyage", "justificatifs", "veuillez", "facture", "mois", "résiliation", "référence", "documents", "ne", "pas"},
    "en": {"the", "and", "of", "for", "with", "translation", "task", "document", "privacy", "analysis", "review", "management", "extraction"},
}


def task_language_hint(text: str, expected: str) -> str:
    words = set(normalize_words(text))
    scores = {
        language: len(words & markers) for language, markers in LANGUAGE_MARKERS.items()
    }
    best = max(scores.values(), default=0)
    if best == 0:
        return "unknown"
    winners = {language for language, score in scores.items() if score == best}
    if winners == {expected}:
        return "match"
    if expected not in winners:
        return "other"
    return "unknown"


def task_language_decision(
    text: str, expected: str, *, required: bool, semantic_ok: bool
) -> tuple[str, bool]:
    """Return language evidence without penalizing language-neutral technical tags."""
    hint = task_language_hint(text, expected)
    passed = (
        (not required)
        or hint == "match"
        or (hint == "unknown" and semantic_ok)
    )
    return hint, passed


def keyword_score(text: str, keywords: list[str]) -> float:
    words = set(normalize_words(text))
    hits = 0
    for keyword in keywords:
        key = keyword.casefold()
        if key in text.casefold() or any(
            word.startswith(key[: max(4, len(key) - 2)]) for word in words
        ):
            hits += 1
    return hits / len(keywords) if keywords else 1.0


def task_value_text(parsed: dict[str, Any] | None, task_type: str) -> str:
    if parsed is None:
        return ""
    if task_type == "title":
        value = parsed.get("title")
        return value if isinstance(value, str) else ""
    key = "tags" if task_type == "tags" else "queries"
    value = parsed.get(key)
    if not isinstance(value, list):
        return ""
    return " ".join(item for item in value if isinstance(item, str))


def semantic_groups_score(text: str, groups: list[list[str]]) -> tuple[int, int]:
    folded = acceptance_text(text)
    matched = sum(
        1
        for group in groups
        if any(acceptance_text(term) in folded for term in group)
    )
    return matched, len(groups)


def task_request_options(case: dict[str, Any]) -> dict[str, Any]:
    """Return the explicit Open WebUI-compatible task request budget."""
    return {"num_predict": TASK_NUM_PREDICT.get(str(case.get("type")), 128)}


TASK_THINK_FALSE_POLICIES = frozenset(
    {"request-think-false", "nonthinking-first-pass", "request-think-false-bounded-4096"}
)


def task_think_request(model: str) -> bool | None:
    """Return the package task-request ``think`` control, or ``None`` to omit it.

    The production task profile (``task-generation``) keeps the provider default,
    matching today's Open WebUI task calls. A reasoning-capable task challenger
    whose profile requires ``think=false`` is measured with that control, because
    promoting it requires a task-model record that sends the same control.
    """
    contract = package_model_contract(model.removesuffix(":latest"))
    profile = contract.get("profile") if isinstance(contract, dict) else None
    if isinstance(profile, dict) and profile.get("reasoning_request_policy") in TASK_THINK_FALSE_POLICIES:
        return False
    return None


def task_failure_kinds(
    content: str,
    *,
    valid_json: bool,
    structure_ok: bool,
    language_pass: bool,
    semantic_ok: bool,
) -> list[str]:
    """Classify independent task-quality failures without cascading parse errors."""
    if not content.strip():
        return ["empty-output"]
    if not valid_json or not structure_ok:
        return ["format-contract"]
    failures: list[str] = []
    if not language_pass:
        failures.append("language")
    if not semantic_ok:
        failures.append("relevance")
    return failures


def benchmark_task(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "task-cases.json")
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    models = choose_models(client, args.models, "task-", "task")
    if not models:
        raise BenchmarkError("no task models found")
    paths = prepare_result_dir("task", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    prompt_policy = task_prompt_state_path()
    prompt_templates = task_prompt_templates()
    copy_fixtures(paths, fixture, prompt_policy)
    write_meta(
        meta_path,
        client,
        "task",
        models,
        fixture,
        options={
            # Task requests explicitly unload after every response. Record the
            # actual request contract instead of the benchmark-wide 30m default.
            "keep_alive": 0,
            "num_predict_by_task": TASK_NUM_PREDICT,
            "prompt_policy": str(prompt_policy),
            "prompt_templates_sha256": hashlib.sha256(
                json.dumps(
                    prompt_templates,
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest(),
        },
    )

    fields = [
        "timestamp", "model", "case_id", "task", "language", "passed",
        "valid_json", "strict_json", "structure_ok", "language_hint",
        "language_required", "language_pass", "semantic_groups",
        "semantic_required", "semantic_ok", "keyword_score", "wall_s",
        "load_s", "eval_count", "done_reason", "temp_max_c",
        "mem_available_min_mib", "swap_used_max_mib",
    ]
    total = passed = 0
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model in models:
            print(f"\n=== task: {model} ===")
            scores: list[float] = []
            for case in cases:
                prompt = task_prompt(case, prompt_templates)
                options = task_request_options(case)
                payload = {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "keep_alive": 0,
                    "options": options,
                }
                think_request = task_think_request(model)
                if think_request is not None:
                    payload["think"] = think_request
                sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                start_time = time.monotonic()
                try:
                    response = client.json_request("/api/chat", payload)
                except BenchmarkError:
                    client.stop(model)
                    client.wait_unloaded(model)
                    raise
                finally:
                    wall = time.monotonic() - start_time
                    telemetry = sampler.stop()
                message = response.get("message") if isinstance(response.get("message"), dict) else {}
                content = str(message.get("content") or "")
                thinking = str(message.get("thinking") or response.get("thinking") or "")
                parsed = parse_json_object(content)
                valid_json = parsed is not None
                strict_json = strict_json_object(content)
                value_text = task_value_text(parsed, case["type"])
                structure_ok = False
                if parsed is not None:
                    if case["type"] == "title":
                        title = parsed.get("title")
                        structure_ok = isinstance(title, str) and 1 <= len(title.split()) <= 8
                    elif case["type"] == "tags":
                        tags = parsed.get("tags")
                        structure_ok = (
                            isinstance(tags, list)
                            and 1 <= len(tags) <= 6
                            and all(isinstance(x, str) for x in tags)
                        )
                    else:
                        queries = parsed.get("queries")
                        structure_ok = (
                            isinstance(queries, list)
                            and 1 <= len(queries) <= 3
                            and all(isinstance(x, str) for x in queries)
                        )
                groups = case.get("semantic_groups", [])
                semantic_groups, _ = semantic_groups_score(value_text, groups)
                semantic_required = int(case.get("min_semantic_groups", 0))
                semantic_ok = semantic_groups >= semantic_required
                language_required = bool(
                    case.get("language_required", case["type"] in {"title", "query"})
                )
                # Language-neutral product names, identifiers, and unavoidable technical
                # terms may be indeterminate; relevant indeterminate output is accepted,
                # but clear other-language output is not.
                language_hint, language_pass = task_language_decision(
                    value_text,
                    case["language"],
                    required=language_required,
                    semantic_ok=semantic_ok,
                )
                score = keyword_score(value_text, case.get("keywords", []))
                ok = structure_ok and language_pass and semantic_ok
                total += 1
                passed += int(ok)
                scores.append(score if structure_ok else 0.0)
                done_reason = str(response.get("done_reason") or "")
                failures = task_failure_kinds(
                    content,
                    valid_json=valid_json,
                    structure_ok=structure_ok,
                    language_pass=language_pass,
                    semantic_ok=semantic_ok,
                )
                diagnostics: list[str] = []
                if done_reason == "length":
                    diagnostics.append("output-budget")
                    if not content.strip() and thinking.strip():
                        diagnostics.append("thinking-budget")
                if think_request is False and thinking.strip():
                    diagnostics.append("thinking-present-despite-false")
                row = {
                    "timestamp": iso_now(), "model": model, "case_id": case["id"],
                    "task": case["type"], "language": case["language"],
                    "passed": int(ok), "valid_json": int(valid_json),
                    "strict_json": int(strict_json), "structure_ok": int(structure_ok),
                    "language_hint": language_hint, "language_required": int(language_required),
                    "language_pass": int(language_pass), "semantic_groups": semantic_groups,
                    "semantic_required": semantic_required, "semantic_ok": int(semantic_ok),
                    "keyword_score": f"{score:.3f}", "wall_s": f"{wall:.3f}",
                    "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                    "eval_count": response.get("eval_count", 0), "done_reason": done_reason,
                    "temp_max_c": telemetry.get("temp_max_c"),
                    "mem_available_min_mib": telemetry.get("mem_available_min_mib"),
                    "swap_used_max_mib": telemetry.get("swap_used_max_mib"),
                }
                writer.writerow(row)
                append_result(jsonl_path, result_record(
                    category="task", model=model, case_id=case["id"],
                    result_type="qualification", outcome="pass" if ok else "quality-fail", failure_kinds=failures,
                    diagnostics=diagnostics,
                    checks={
                        "structure": structure_ok,
                        "language": language_pass if structure_ok else None,
                        "relevance": semantic_ok if structure_ok else None,
                    },
                    metrics={"keyword_score": score, "semantic_groups": semantic_groups, "wall_s": wall, "load_s": ns_to_s(response.get("load_duration")), "eval_count": response.get("eval_count", 0)},
                    timestamp=iso_now(), case=case, response=content, thinking=thinking,
                    valid_json=valid_json, strict_json=strict_json, language_hint=language_hint,
                    telemetry=telemetry, request_options=options, keep_alive=0,
                    done_reason=done_reason, request_think=think_request,
                ))
                print(
                    f"  {case['id']}: structure={structure_ok} "
                    f"lang={language_hint}/{language_pass} "
                    f"semantic={semantic_groups}/{semantic_required} "
                    f"pass={ok} wall={wall:.2f}s"
                )
            print(f"  mean keyword diagnostic: {mean(scores):.3f}")
    _summary_json, summary_txt = write_result_summary(jsonl_path, category="task")
    print(f"\nTask acceptance: {passed}/{total} passed")
    print_result_paths(paths, summary_txt)
    return 0 if passed == total else 3

def clean_code_output(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    match = re.fullmatch(r"```[^\n]*\n(.*?)\n```", text, flags=re.DOTALL)
    return (match.group(1) if match else text).strip()


def _executable_ast_nodes(scope: ast.AST) -> list[ast.AST]:
    """Walk one executable scope without treating nested definitions as evidence."""
    nodes: list[ast.AST] = []

    class Visitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            if node is scope:
                for statement in node.body:
                    self.visit(statement)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            if node is scope:
                for statement in node.body:
                    self.visit(statement)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            return

        def visit_Lambda(self, node: ast.Lambda) -> None:
            return

        def generic_visit(self, node: ast.AST) -> None:
            nodes.append(node)
            super().generic_visit(node)

    visitor = Visitor()
    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        visitor.visit(scope)
    else:
        for statement in getattr(scope, "body", []):
            visitor.visit(statement)
    return nodes


def _raise_name(node: ast.Raise) -> str | None:
    if node.exc is None:
        return None
    exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
    return exc.id if isinstance(exc, ast.Name) else None


def _body_raises(statements: list[ast.stmt], exception: str) -> bool:
    module = ast.Module(body=statements, type_ignores=[])
    return any(
        isinstance(node, ast.Raise) and _raise_name(node) == exception
        for node in _executable_ast_nodes(module)
    )


def _out_of_range_bounds(test: ast.AST, bounds: list[int]) -> set[int]:
    """Return configured bounds used by a simple out-of-range condition."""
    if not bounds:
        return set()
    lower, upper = min(bounds), max(bounds)
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        constants = {
            part.value
            for part in ast.walk(test.operand)
            if isinstance(part, ast.Constant)
            and isinstance(part.value, int)
            and not isinstance(part.value, bool)
        }
        if lower in constants and upper in constants:
            return {lower, upper}

    guarded: set[int] = set()
    for comparison in ast.walk(test):
        if not isinstance(comparison, ast.Compare) or len(comparison.ops) != 1:
            continue
        left, right = comparison.left, comparison.comparators[0]
        operator = comparison.ops[0]
        if isinstance(right, ast.Constant) and right.value == lower and isinstance(operator, ast.Lt):
            guarded.add(lower)
        if isinstance(left, ast.Constant) and left.value == lower and isinstance(operator, ast.Gt):
            guarded.add(lower)
        if isinstance(right, ast.Constant) and right.value == upper and isinstance(operator, ast.Gt):
            guarded.add(upper)
        if isinstance(left, ast.Constant) and left.value == upper and isinstance(operator, ast.Lt):
            guarded.add(upper)
    return guarded


def _python_has_range_raise(
    nodes: list[ast.AST], *, bounds: list[int], exception: str
) -> bool:
    """Require each configured out-of-range boundary to lead to the exception."""
    guarded: set[int] = set()
    for node in nodes:
        if isinstance(node, ast.If) and _body_raises(node.body, exception):
            guarded.update(_out_of_range_bounds(node.test, bounds))
    return all(value in guarded for value in bounds)


def _python_has_dedup(nodes: list[ast.AST]) -> bool:
    """Recognize common duplicate-removal idioms without executing code."""
    for node in nodes:
        if isinstance(node, (ast.SetComp, ast.DictComp)):
            return True
        if isinstance(node, ast.Compare) and any(
            isinstance(operator, ast.NotIn) for operator in node.ops
        ):
            return True
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "set":
                return True
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "fromkeys"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "dict"
            ):
                return True
    return False


def _stripped_name(node: ast.AST) -> str | None:
    """Return the source name for ``name`` or ``name.strip()`` expressions."""
    if isinstance(node, ast.Name):
        return node.id
    if (
        isinstance(node, ast.Call)
        and not node.args
        and not node.keywords
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "strip"
        and isinstance(node.func.value, ast.Name)
    ):
        return node.func.value.id
    return None


def _blank_test_names(test: ast.AST) -> set[str]:
    """Return names explicitly tested as blank by a simple condition."""
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        name = _stripped_name(test.operand)
        return {name} if name else set()
    if isinstance(test, ast.Compare) and len(test.ops) == len(test.comparators) == 1:
        if not isinstance(test.ops[0], ast.Eq):
            return set()
        left, right = test.left, test.comparators[0]
        if isinstance(right, ast.Constant) and right.value == "":
            name = _stripped_name(left)
            return {name} if name else set()
        if isinstance(left, ast.Constant) and left.value == "":
            name = _stripped_name(right)
            return {name} if name else set()
    return set()


def _python_has_blank_skip(function: ast.AST) -> bool:
    """Recognize split-loop guards that skip empty or whitespace-only items."""
    for loop in ast.walk(function):
        if not isinstance(loop, (ast.For, ast.AsyncFor)) or not isinstance(loop.target, ast.Name):
            continue
        if not (
            isinstance(loop.iter, ast.Call)
            and isinstance(loop.iter.func, ast.Attribute)
            and loop.iter.func.attr == "split"
        ):
            continue
        source_names = {loop.target.id}
        stripped_aliases: set[str] = set()
        for statement in loop.body:
            if (
                isinstance(statement, (ast.Assign, ast.AnnAssign))
                and isinstance(statement.value, ast.Call)
                and isinstance(statement.value.func, ast.Attribute)
                and statement.value.func.attr == "strip"
                and isinstance(statement.value.func.value, ast.Name)
                and statement.value.func.value.id in source_names
            ):
                targets = (
                    statement.targets
                    if isinstance(statement, ast.Assign)
                    else [statement.target]
                )
                stripped_aliases.update(
                    target.id for target in targets if isinstance(target, ast.Name)
                )
            if not isinstance(statement, ast.If):
                continue
            blank_names = _blank_test_names(statement.test)
            accepted_names = source_names | stripped_aliases
            if blank_names & accepted_names and any(
                isinstance(node, ast.Continue) for node in statement.body
            ):
                # A bare source-name check (``if not item``) does not ignore
                # whitespace-only fields. Require strip() either in the test or
                # through an alias assigned from the split item.
                test_uses_strip = any(
                    isinstance(node, ast.Attribute) and node.attr == "strip"
                    for node in ast.walk(statement.test)
                )
                if test_uses_strip or bool(blank_names & stripped_aliases):
                    return True
    return False


def _python_contract(body: str, case: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    try:
        tree = ast.parse(body)
    except SyntaxError:
        return problems
    required_function = case.get("python_function")
    function = next(
        (
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == required_function
        ),
        None,
    )
    if required_function and function is None:
        return [f"missing function: {required_function}"]

    scope: ast.AST = function if function is not None else tree
    nodes = _executable_ast_nodes(scope)
    calls: set[str] = set()
    raises: set[str] = set()
    comparison_constants: set[int] = set()
    for node in nodes:
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                calls.add(func.id)
            elif isinstance(func, ast.Attribute):
                calls.add(func.attr)
        if isinstance(node, ast.Raise):
            name = _raise_name(node)
            if name:
                raises.add(name)
        if isinstance(node, ast.Compare):
            for part in (node.left, *node.comparators):
                if (
                    isinstance(part, ast.Constant)
                    and isinstance(part.value, int)
                    and not isinstance(part.value, bool)
                ):
                    comparison_constants.add(part.value)
    for name in case.get("python_calls", []):
        if name not in calls:
            problems.append(f"missing call: {name}")
    for name in case.get("python_raises", []):
        if name not in raises:
            problems.append(f"missing raise: {name}")
    for value in case.get("python_compare_constants", []):
        if int(value) not in comparison_constants:
            problems.append(f"missing comparison boundary: {value}")
    range_guard = case.get("python_range_guard")
    if isinstance(range_guard, dict):
        bounds = [int(value) for value in range_guard.get("bounds", [])]
        exception = str(range_guard.get("exception") or "ValueError")
        if bounds and not _python_has_range_raise(nodes, bounds=bounds, exception=exception):
            problems.append(
                "missing associated range guard: "
                + ", ".join(str(value) for value in bounds)
                + f" -> {exception}"
            )
    if case.get("python_require_dedup") and not _python_has_dedup(nodes):
        problems.append("missing duplicate removal")
    if case.get("python_require_blank_skip") and not _python_has_blank_skip(scope):
        problems.append("missing blank-item skip")
    return problems


def _bash_missing_arg_guard(body: str) -> bool:
    """Recognize branch-local missing-argument guards used by this fixture."""
    for match in re.finditer(
        r"\bif\s+(?P<condition>[\s\S]*?)\bthen\b(?P<branch>[\s\S]*?)\bfi\b",
        body,
    ):
        condition = match.group("condition")
        branch = match.group("branch")
        missing = bool(
            re.search(r"\$#.{0,50}-(?:ne\s+1|eq\s+0|lt\s+1)\b", condition)
            or re.search(r'-z\s+[\'"]?(?:\$1|\$\{1(?::-[^}]*)?\})', condition)
        )
        if missing and re.search(r"\bexit\s+2\b", branch):
            return True
    for match in re.finditer(
        r"\bcase\s+[^\n]*\$#[^\n]*\bin\b(?P<body>[\s\S]*?)\besac\b",
        body,
    ):
        if re.search(
            r"(?:^|[;\n]\s*)0\s*\)[\s\S]*?\bexit\s+2\b",
            match.group("body"),
        ):
            return True
    return False


def _bash_glob_no_match_safe(body: str) -> bool:
    if re.search(r"\bshopt\s+-s\s+[^\n]*\bnullglob\b", body):
        return True
    return bool(
        re.search(
            r"""(?:\[\[?|test)\s+-(?:e|f)\s+['"]?\$[A-Za-z_][A-Za-z0-9_]*['"]?"""
            r"[^\n]*(?:\|\|\s*continue|&&\s*(?:basename|printf|echo))",
            body,
        )
    )


def _bash_contract(body: str, case: dict[str, Any]) -> list[str]:
    if case.get("bash_contract") != "modelfile-list":
        return []
    problems: list[str] = []
    if not _bash_missing_arg_guard(body):
        problems.append("missing guarded argument check with exit 2")

    quoted_glob = re.search(
        r'"\$(?:\{[^}]+\}|[A-Za-z_][A-Za-z0-9_]*|1)"/\*\.Modelfile',
        body,
    )
    find_direct = (
        re.search(r'\bfind\s+"[^"\n]*\$[^"\n]*"', body)
        and re.search(r"(?:^|\s)-maxdepth\s+1\b", body)
        and re.search(r"""(?:^|\s)-name\s+['"]\*\.Modelfile['"]""", body)
    )
    if not (quoted_glob or find_direct):
        problems.append("missing space-safe direct-directory Modelfile selection")
    elif quoted_glob and not _bash_glob_no_match_safe(body):
        problems.append("glob is not safe when no Modelfile matches")

    # Accept only explicit basename-producing forms. A bare ``basename`` token
    # is insufficient: it must occur in command position so constructs such as
    # ``echo basename "$f"`` cannot satisfy the contract. The sed/awk forms are
    # deliberately narrow and must actually strip/select the final path field.
    basename_command = re.search(
        r"(?:^|[;{}\n]|&&|\|\||\||\(|\))\s*"
        r"(?:(?:then|do|else|elif|if|while|until)\s+)?"
        r"(?:command\s+)?basename(?=\s|$)",
        body,
        re.MULTILINE,
    )
    sed_basename = re.search(
        r"\bsed(?:\s+-[A-Za-z]+)*\s+['\"]s(?P<delim>[^A-Za-z0-9\s\\])\.\*/(?P=delim)(?P=delim)['\"]",
        body,
    )
    awk_basename = re.search(
        r"\bawk\s+-F\s*['\"]?/['\"]?\s+['\"]\{[^{}\n]*\bprint\s+\$NF\b[^{}\n]*\}['\"]",
        body,
    )
    xargs_match = re.search(r"\bxargs\b(?P<args>[^\n|;&]*)\bbasename\b", body)
    xargs_basename = False
    xargs_no_run_if_empty = False
    if xargs_match:
        xargs_args = xargs_match.group("args")
        xargs_null = bool(
            re.search(r"(?:^|\s)(?:-0|--null)(?:\s|$)", xargs_args)
        )
        xargs_single = bool(
            re.search(r"(?:^|\s)-n\s*1(?:\s|$)", xargs_args)
            or re.search(
                r"(?:^|\s)--max-args(?:=|\s+)1(?:\s|$)", xargs_args
            )
        )
        xargs_basename = xargs_null and xargs_single
        xargs_no_run_if_empty = bool(
            re.search(
                r"(?:^|\s)(?:-r|--no-run-if-empty)(?:\s|$)", xargs_args
            )
        )
    if not (
        basename_command
        or re.search(r"%f", body)
        or re.search(r"\$\{[^}]+##\*/\}", body)
        or sed_basename
        or awk_basename
        or xargs_basename
    ):
        problems.append("missing basename extraction")
    if xargs_basename and not xargs_no_run_if_empty:
        problems.append("xargs basename may run on empty input (missing -r)")
    if not re.search(r"\bsort\b", body):
        problems.append("missing sort")
    if "*.Modelfile" not in body:
        problems.append("missing *.Modelfile filter")
    return problems

def evaluate_agent_output(text: str, case: dict[str, Any]) -> dict[str, Any]:
    stripped = text.strip()
    body = clean_code_output(text)
    fenced = stripped.startswith("```")
    reasoning_contaminated = bool(
        re.search(r"</?think\b|<\|/?think\|>", text, flags=re.IGNORECASE)
    )
    format_ok = (
        bool(body)
        and not (case.get("raw_only") and fenced)
        and not reasoning_contaminated
    )
    problems: list[str] = []
    if not body:
        problems.append("empty final answer")
    validator = case["validator"]
    parsed_json: dict[str, Any] | None = None
    syntax_ok = False
    if body:
        try:
            if validator == "python":
                ast.parse(body)
            elif validator == "bash":
                result = subprocess.run(
                    ["bash", "-n"], input=body, text=True, capture_output=True,
                    check=False, timeout=5
                )
                if result.returncode:
                    raise ValueError(result.stderr.strip() or "bash -n failed")
            elif validator == "json":
                value = json.loads(body)
                if not isinstance(value, dict):
                    raise ValueError("top-level JSON is not an object")
                parsed_json = value
            else:
                raise ValueError(f"unknown validator: {validator}")
            syntax_ok = True
        except (SyntaxError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
            problems.append(f"syntax: {exc}")
    folded = acceptance_text(body)
    missing = [term for term in case.get("required", []) if acceptance_text(term) not in folded]
    if missing:
        problems.append("missing required: " + ", ".join(missing))
    for group in case.get("required_any", []):
        if not any(acceptance_text(term) in folded for term in group):
            problems.append("missing one-of: " + " | ".join(group))
    forbidden = [term for term in case.get("forbidden", []) if acceptance_text(term) in folded]
    if forbidden:
        problems.append("forbidden present: " + ", ".join(forbidden))
    if validator == "python" and syntax_ok:
        problems.extend(_python_contract(body, case))
    if validator == "bash" and syntax_ok:
        problems.extend(_bash_contract(body, case))
    if case.get("raw_only") and fenced:
        problems.append("raw-only response was wrapped in a Markdown fence")
    if reasoning_contaminated:
        problems.append("reasoning contamination")
    if parsed_json is not None:
        missing_keys = [key for key in case.get("json_keys", []) if key not in parsed_json]
        if missing_keys:
            problems.append("missing JSON keys: " + ", ".join(missing_keys))
        bad_arrays = [key for key in case.get("json_array_keys", []) if not isinstance(parsed_json.get(key), list)]
        if bad_arrays:
            problems.append("JSON keys are not arrays: " + ", ".join(bad_arrays))
    requirement_problems = [
        problem
        for problem in problems
        if not problem.startswith("syntax:")
        and "Markdown fence" not in problem
        and problem != "reasoning contamination"
        and problem != "empty final answer"
    ]
    requirements_ok = not requirement_problems
    accepted = format_ok and syntax_ok and requirements_ok
    return {
        "body": body,
        "format_ok": format_ok,
        "syntax_ok": syntax_ok,
        "requirements_ok": requirements_ok,
        "accepted": accepted,
        "problems": problems,
    }


def agent_options(case: dict[str, Any]) -> dict[str, Any]:
    options: dict[str, Any] = {"num_predict": int(case.get("num_predict", 384))}
    raw = os.environ.get("AGENT_TEMPERATURE", "").strip()
    if raw:
        options["temperature"] = float(raw)
    return options


def benchmark_agent(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "agent-cases.json")
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    models = choose_models(client, args.models, "agentic-", "agent")
    if not models:
        raise BenchmarkError("no agentic models found")
    paths = prepare_result_dir("agent", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture)
    write_meta(
        meta_path, client, "agent", models, fixture,
        options={
            "temperature_override": (
                float(os.environ["AGENT_TEMPERATURE"])
                if os.environ.get("AGENT_TEMPERATURE", "").strip() else None
            )
        },
    )
    fields = [
        "timestamp", "model", "case_id", "validator", "format_ok", "syntax_ok",
        "requirements_ok", "accepted", "validation_error",
        "answer_started", "answer_chars", "thinking_chars", "wall_s", "load_s",
        "eval_count", "done_reason", "temp_max_c", "mem_available_min_mib",
        "swap_used_max_mib",
    ]
    total = passed = 0
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model in models:
            print(f"\n=== agent: {model} ===")
            client.ensure_unloaded(model)
            try:
                for case in cases:
                    payload = {
                        "model": model,
                        "messages": [{"role": "user", "content": case["prompt"]}],
                        "stream": False,
                        "options": agent_options(case),
                    }
                    sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                    start_time = time.monotonic()
                    try:
                        response = client.json_request("/api/chat", payload)
                    finally:
                        wall = time.monotonic() - start_time
                        telemetry = sampler.stop()
                    message = response.get("message") if isinstance(response.get("message"), dict) else {}
                    content = str(message.get("content") or "")
                    thinking = str(message.get("thinking") or response.get("thinking") or "")
                    result = evaluate_agent_output(content, case)
                    done_reason = str(response.get("done_reason") or "")
                    # Length-truncated output is never an accepted qualification result,
                    # even when the visible prefix happens to satisfy the validator.
                    accepted = bool(result["accepted"]) and done_reason != "length"
                    total += 1
                    passed += int(accepted)
                    failures: list[str] = []
                    if not content.strip():
                        failures.append("empty-output")
                    if not result["format_ok"] and content.strip():
                        failures.append("format-contract")
                    if not result["syntax_ok"] and content.strip():
                        failures.append("syntax")
                    if not result["requirements_ok"] and content.strip():
                        failures.append("requirements")
                    diagnostics: list[str] = []
                    if done_reason == "length":
                        diagnostics.append("output-budget")
                        failures.append("truncated-output")
                        if not content.strip() and thinking.strip():
                            diagnostics.append("thinking-budget")
                    error = "; ".join(result["problems"])
                    row = {
                        "timestamp": iso_now(), "model": model, "case_id": case["id"], "validator": case["validator"],
                        "format_ok": int(bool(result["format_ok"])), "syntax_ok": int(bool(result["syntax_ok"])),
                        "requirements_ok": int(bool(result["requirements_ok"])), "accepted": int(accepted),
                        "validation_error": error,
                        "answer_started": int(bool(content.strip())), "answer_chars": len(content), "thinking_chars": len(thinking),
                        "wall_s": f"{wall:.3f}", "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                        "eval_count": response.get("eval_count", 0), "done_reason": done_reason,
                        "temp_max_c": telemetry.get("temp_max_c"), "mem_available_min_mib": telemetry.get("mem_available_min_mib"),
                        "swap_used_max_mib": telemetry.get("swap_used_max_mib"),
                    }
                    writer.writerow(row)
                    append_result(
                        jsonl_path,
                        result_record(
                            category="agent",
                            model=model,
                            case_id=case["id"],
                            result_type="qualification",
                            outcome="pass" if accepted else "quality-fail",
                            failure_kinds=failures,
                            diagnostics=diagnostics,
                            checks={
                                "format": bool(result["format_ok"]),
                                "syntax": bool(result["syntax_ok"]),
                                "requirements": bool(result["requirements_ok"]),
                            },
                            metrics={
                                "wall_s": wall,
                                "eval_count": response.get("eval_count", 0),
                                "answer_chars": len(content),
                                "thinking_chars": len(thinking),
                            },
                            timestamp=iso_now(),
                            case=case,
                            response=content,
                            thinking=thinking,
                            validation_error=error,
                            telemetry=telemetry,
                        ),
                    )
                    print(
                        f"  {case['id']}: format={result['format_ok']} "
                        f"syntax={result['syntax_ok']} "
                        f"requirements={result['requirements_ok']} "
                        f"accepted={accepted} wall={wall:.2f}s"
                    )
            finally:
                try:
                    client.ensure_unloaded(model)
                except BenchmarkError as exc:
                    print(f"WARNING: {exc}", file=sys.stderr)
    _summary_json, summary_txt = write_result_summary(jsonl_path, category="agent")
    print(f"\nAgent acceptance: {passed}/{total} passed")
    print_result_paths(paths, summary_txt)
    return 0 if passed == total else 3


OCR_PROMPTS = {
    # Prompt choice is package metadata for packaged models. Name heuristics remain
    # only as a fallback for unknown external models supplied by the operator.
    "glm": "Text Recognition:",
    "ovis": (
        "Extract all readable text in natural human reading order. Preserve the "
        "source exactly without translation or paraphrasing. Preserve table row "
        "and column associations when possible."
    ),
    "minicpm": (
        "Extract all readable text from the image in natural human reading order. "
        "Preserve wording, identifiers, numbers, line grouping, and table row/column "
        "associations. Do not translate, summarize, or add commentary."
    ),
    "lfm3-vl": (
        "Extract all readable text from the image in natural human reading order. "
        "Preserve wording, identifiers, numbers, line grouping, and table row/column "
        "associations. Do not translate, summarize, or add commentary."
    ),
}
OCR_DIRECT_EXTRACTION = frozenset({"ovis", "minicpm", "lfm3-vl"})


def ocr_kind(model: str) -> str:
    contract = package_model_contract(model)
    if contract is not None:
        capabilities = contract["catalog"].get("capabilities", {})
        kinds = capabilities.get("benchmark_kinds", [])
        if "ocr" not in kinds or capabilities.get("ocr") is not True:
            return "generic"
        profile = capabilities.get("ocr_profile")
        if not isinstance(profile, str) or profile not in OCR_PROMPTS:
            raise BenchmarkError(
                f"packaged OCR model {contract['id']} has no supported ocr_profile"
            )
        return profile

    lower = model.lower()
    if "glm-ocr" in lower:
        return "glm"
    if "ovisocr" in lower:
        return "ovis"
    if "minicpm" in lower:
        return "minicpm"
    return "generic"


class _OCRTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data)


def canonical_ocr_text(text: str) -> str:
    """Canonical plain text for fidelity scoring; structure uses raw output."""
    parser = _OCRTextExtractor()
    try:
        parser.feed(text)
        plain = " ".join(parser.parts) if parser.parts else text
    except (AssertionError, UnicodeError, ValueError):
        plain = text
    plain = re.sub(r"```[^\n]*|```", " ", plain)
    plain = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", plain)
    plain = plain.replace("|", " ").replace("`", "")
    return " ".join(plain.split())


def normalize_for_match(text: str) -> str:
    return " ".join(text.casefold().split())


def levenshtein_distance(left: str, right: str) -> int:
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for index, left_char in enumerate(left, 1):
        current = [index]
        for column, right_char in enumerate(right, 1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def ocr_structure_score(output: str, case: dict[str, Any]) -> float:
    """Score whether important row/field associations remain locally recoverable."""
    groups = case.get("structure_groups", [])
    if not groups:
        return 1.0
    folded = normalize_for_match(output)
    window = int(case.get("structure_window", 240))
    matched = 0
    for group in groups:
        cursor = 0
        first = last = -1
        ok = True
        for term in group:
            needle = normalize_for_match(str(term))
            pos = folded.find(needle, cursor)
            if pos < 0:
                ok = False
                break
            if first < 0:
                first = pos
            last = pos + len(needle)
            cursor = last
        if ok and first >= 0 and last - first <= window:
            matched += 1
    return matched / len(groups)


def ocr_table_signal(output: str) -> float:
    folded = output.casefold()
    if "<table" in folded and "<tr" in folded:
        return 1.0
    lines = [line for line in output.splitlines() if line.count("|") >= 2]
    return 1.0 if len(lines) >= 2 else 0.0


def ocr_scores(
    output: str, case: dict[str, Any]
) -> tuple[float, float, float, float, float, float, float, float]:
    canonical_output = canonical_ocr_text(output)
    output_words = normalize_words(canonical_output)
    expected_words = normalize_words(case["expected_text"])
    overlap = sum((Counter(output_words) & Counter(expected_words)).values())
    word_precision = (
        overlap / len(output_words)
        if output_words
        else (1.0 if not expected_words else 0.0)
    )
    word_recall = overlap / len(expected_words) if expected_words else 1.0
    word_f1 = (
        (2 * word_precision * word_recall / (word_precision + word_recall))
        if word_precision + word_recall
        else 0.0
    )
    normalized_output = normalize_for_match(canonical_output)
    normalized_expected = normalize_for_match(case["expected_text"])
    edit_distance = levenshtein_distance(normalized_output, normalized_expected)
    char_similarity = 1.0 - edit_distance / max(
        len(normalized_output), len(normalized_expected), 1
    )
    char_similarity = max(0.0, char_similarity)
    folded = canonical_output.casefold()
    fields = case.get("required_fields", [])
    field_recall = (
        sum(1 for field in fields if field.casefold() in folded) / len(fields)
        if fields
        else 1.0
    )
    cursor = ordered_hits = 0
    for field in fields:
        needle = field.casefold()
        pos = folded.find(needle, cursor)
        if pos >= 0:
            ordered_hits += 1
            cursor = pos + len(needle)
    field_order_score = ordered_hits / len(fields) if fields else 1.0
    return (
        word_precision,
        word_recall,
        word_f1,
        char_similarity,
        field_recall,
        field_order_score,
        ocr_structure_score(output, case),
        ocr_table_signal(output),
    )


def benchmark_ocr(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    manifest = Path(args.fixture or FIXTURE_ROOT / "ocr" / "manifest.json")
    fixture_dir = manifest.parent
    cases = json.loads(manifest.read_text(encoding="utf-8"))
    models = choose_models(client, args.models, "exp-", "ocr")
    models = [model for model in models if ocr_kind(model) != "generic"]
    if not models:
        raise BenchmarkError("no packaged OCR models found")

    paths = prepare_result_dir("ocr", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture_dir)
    write_meta(meta_path, client, "ocr", models, manifest)

    fields = [
        "timestamp",
        "model",
        "case_id",
        "language",
        "word_precision",
        "word_recall",
        "word_f1",
        "char_similarity",
        "field_recall",
        "field_order_score",
        "structure_score",
        "table_signal",
        "wall_s",
        "load_s",
        "prompt_eval_count",
        "eval_count",
        "done_reason",
        "resident_size_bytes",
        "resident_vram_bytes",
        "allocated_context",
        "temp_max_c",
        "temp_p95_c",
        "seconds_ge_80c",
        "seconds_ge_83c",
        "seconds_ge_85c",
        "gpu_busy_max_pct",
        "gpu_clock_min_mhz",
        "gpu_clock_max_mhz",
        "vram_used_max_bytes",
        "gtt_used_max_bytes",
        "mem_available_min_mib",
        "swap_used_max_mib",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model in models:
            kind = ocr_kind(model)
            prompt = OCR_PROMPTS[kind]
            print(f"\n=== OCR: {model} ({kind}) ===")
            client.ensure_unloaded(model)
            try:
                for case in cases:
                    image_path = fixture_dir / case["file"]
                    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
                    message = {"role": "user", "content": prompt, "images": [encoded]}
                    payload: dict[str, Any] = {
                        "model": model,
                        "messages": [message],
                        "stream": False,
                        "keep_alive": KEEP_ALIVE,
                    }
                    # Direct OCR extractors should not spend their bounded output
                    # budget on a visible reasoning trace.
                    if kind in OCR_DIRECT_EXTRACTION:
                        payload["think"] = False
                    sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                    start = time.monotonic()
                    try:
                        response = client.json_request("/api/chat", payload)
                    finally:
                        wall = time.monotonic() - start
                        telemetry = sampler.stop()
                    content = str((response.get("message") or {}).get("content") or "")
                    (
                        word_precision,
                        word_recall,
                        word_f1,
                        char_similarity,
                        field_recall,
                        field_order_score,
                        structure_score,
                        table_signal,
                    ) = ocr_scores(content, case)
                    state = client.runtime_state(model)
                    row = {
                        "timestamp": iso_now(),
                        "model": model,
                        "case_id": case["id"],
                        "language": case["language"],
                        "word_precision": f"{word_precision:.3f}",
                        "word_recall": f"{word_recall:.3f}",
                        "word_f1": f"{word_f1:.3f}",
                        "char_similarity": f"{char_similarity:.3f}",
                        "field_recall": f"{field_recall:.3f}",
                        "field_order_score": f"{field_order_score:.3f}",
                        "structure_score": f"{structure_score:.3f}",
                        "table_signal": f"{table_signal:.3f}",
                        "wall_s": f"{wall:.3f}",
                        "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                        "prompt_eval_count": response.get("prompt_eval_count", 0),
                        "eval_count": response.get("eval_count", 0),
                        "done_reason": response.get("done_reason", ""),
                        **state,
                        **{
                            key: telemetry.get(key)
                            for key in fields
                            if key in telemetry
                        },
                    }
                    writer.writerow(row)
                    handle.flush()
                    append_result(
                        jsonl_path,
                        result_record(
                            category="ocr",
                            model=model,
                            case_id=case["id"],
                            result_type="measurement",
                            outcome="pass",
                            diagnostics=(
                                ["thermal"]
                                if safe_float(telemetry.get("seconds_ge_80c")) > 0
                                else []
                            ),
                            metrics={
                                "word_precision": word_precision,
                                "word_recall": word_recall,
                                "word_f1": word_f1,
                                "char_similarity": char_similarity,
                                "field_recall": field_recall,
                                "field_order_score": field_order_score,
                                "structure_score": structure_score,
                                "table_signal": table_signal,
                                "wall_s": wall,
                                "load_s": ns_to_s(response.get("load_duration")),
                                "prompt_eval_count": response.get("prompt_eval_count", 0),
                                "eval_count": response.get("eval_count", 0),
                                "done_reason": response.get("done_reason", ""),
                                "mem_available_min_mib": telemetry.get(
                                    "mem_available_min_mib"
                                ),
                                "swap_peak_delta_mib": telemetry.get(
                                    "swap_peak_delta_mib"
                                ),
                                "temp_max_c": telemetry.get("temp_max_c"),
                            },
                            timestamp=iso_now(),
                            language=case["language"],
                            prompt_kind=kind,
                            prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                            response=content,
                            telemetry=telemetry,
                        ),
                    )
                    print(
                        f"  {case['id']}: word-F1={word_f1:.3f} chars={char_similarity:.3f} "
                        f"fields={field_recall:.3f} order={field_order_score:.3f} "
                        f"structure={structure_score:.3f} table={table_signal:.0f} wall={wall:.2f}s "
                        f"Tmax={fmt(telemetry.get('temp_max_c'), 'C')}"
                    )
            finally:
                try:
                    client.ensure_unloaded(model)
                except BenchmarkError as exc:
                    print(f"WARNING: {exc}", file=sys.stderr)
    _summary_json, summary_txt = write_result_summary(jsonl_path, category="ocr")
    print_result_paths(paths, summary_txt)
    return 0



_MONTH_NUMBERS = {
    "january": 1, "janvier": 1, "januar": 1,
    "february": 2, "fevrier": 2, "février": 2, "februar": 2,
    "march": 3, "mars": 3, "maerz": 3, "märz": 3,
    "april": 4, "avril": 4,
    "may": 5, "mai": 5,
    "june": 6, "juin": 6, "juni": 6,
    "july": 7, "juillet": 7, "juli": 7,
    "august": 8, "aout": 8, "août": 8,
    "september": 9, "septembre": 9,
    "october": 10, "octobre": 10, "oktober": 10,
    "november": 11, "novembre": 11,
    "december": 12, "decembre": 12, "décembre": 12, "dezember": 12,
}


def _real_date(year: int, month: int, day: int) -> tuple[int, int, int] | None:
    try:
        date(year, month, day)
    except ValueError:
        return None
    return year, month, day


def _semantic_dates(text: str) -> set[tuple[int, int, int]]:
    """Extract real office dates from DE/EN/FR word, numeric and ISO forms."""
    values: set[tuple[int, int, int]] = set()
    folded = unicodedata.normalize("NFKC", text).casefold()
    for match in re.finditer(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)", folded):
        day, month, year = map(int, match.groups())
        if valid := _real_date(year, month, day):
            values.add(valid)
    for match in re.finditer(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])", folded):
        year, month, day = map(int, match.groups())
        if valid := _real_date(year, month, day):
            values.add(valid)
    month_words = "|".join(sorted((re.escape(name) for name in _MONTH_NUMBERS), key=len, reverse=True))
    for match in re.finditer(
        rf"(?<!\d)(\d{{1,2}})(?:\.|er)?\s+({month_words})\s+(\d{{4}})(?!\d)",
        folded,
    ):
        day = int(match.group(1))
        month = _MONTH_NUMBERS[match.group(2)]
        year = int(match.group(3))
        if valid := _real_date(year, month, day):
            values.add(valid)
    return values


def _is_standalone_semantic_date(term: str) -> bool:
    folded = unicodedata.normalize("NFKC", term).casefold().strip()
    if re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}|\d{4}-\d{2}-\d{2}", folded):
        return True
    month_words = "|".join(
        sorted((re.escape(name) for name in _MONTH_NUMBERS), key=len, reverse=True)
    )
    return re.fullmatch(
        rf"\d{{1,2}}(?:\.|er)?\s+(?:{month_words})\s+\d{{4}}",
        folded,
    ) is not None


def _is_standalone_semantic_time(term: str) -> bool:
    folded = unicodedata.normalize("NFKC", term).casefold().strip()
    if re.fullmatch(r"(?:[01]?\d|2[0-3])\s*(?::|h)\s*[0-5]\d", folded):
        return True
    return re.fullmatch(
        r"(?:1[0-2]|0?[1-9])(?:[:.]([0-5]\d))?\s*(?:a\.?m\.?|p\.?m\.?)",
        folded,
    ) is not None


def _is_standalone_semantic_invoice(term: str) -> bool:
    folded = unicodedata.normalize("NFKC", term).casefold().strip()
    return re.fullmatch(
        r"(?:inv(?:oice)?)\s*[-:#]?\s*\d{4}\s*[-/]\s*\d{4}",
        folded,
    ) is not None


_CURRENCY_NUMBER = r"(?:\d{1,3}(?:[ \u00a0.,'’]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"


def _standalone_currency(text: str) -> tuple[str, frozenset[Decimal]] | None:
    """Recognize a single labelled amount without swallowing nearby fields."""
    folded = unicodedata.normalize("NFKC", text).strip()
    from_decimal = re.fullmatch(
        rf"(CHF|EUR|USD)[ \t]+({_CURRENCY_NUMBER})", folded, re.IGNORECASE,
    )
    if from_decimal:
        code, amount = from_decimal.group(1), from_decimal.group(2)
    else:
        after_decimal = re.fullmatch(
            rf"({_CURRENCY_NUMBER})[ \t]+(CHF|EUR|USD)", folded, re.IGNORECASE,
        )
        if not after_decimal:
            return None
        amount, code = after_decimal.group(1), after_decimal.group(2)
    # Parse with the shared numeric authority, never by removing separators.
    # Ambiguous values (e.g. 1,250) may not automatically match either value.
    values = numeric_values(amount)
    if len(values) != 1:
        return None
    return code.upper(), frozenset(values)


def _semantic_currency_equivalent(text: str, term: str) -> bool:
    expected = _standalone_currency(term)
    if expected is None:
        return False
    folded = unicodedata.normalize("NFKC", text)
    patterns = (
        rf"(?<!\w)(?:CHF|EUR|USD)[ \t]+{_CURRENCY_NUMBER}(?!\w)",
        rf"(?<!\w){_CURRENCY_NUMBER}[ \t]+(?:CHF|EUR|USD)(?!\w)",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, folded, re.IGNORECASE):
            if _standalone_currency(match.group(0)) == expected:
                return True
    return False


def _semantic_acceptance_equivalent(text: str, term: str) -> bool:
    if _semantic_currency_equivalent(text, term):
        return True
    if _is_standalone_semantic_date(term):
        expected_dates = _semantic_dates(term)
        if expected_dates and expected_dates.issubset(_semantic_dates(text)):
            return True
    if _is_standalone_semantic_time(term):
        expected_times = semantic_time_values(term)
        if expected_times and expected_times.issubset(semantic_time_values(text)):
            return True
    return bool(
        _is_standalone_semantic_invoice(term)
        and semantic_identifier_equivalent(text, term)
    )


def _bounded_acceptance_match(text: str, term: str) -> bool:
    """Match a normalized acceptance term without colliding inside larger tokens.

    The RAG fixtures contain dates, identifiers and currency values where naïve
    substring matching can invert a correct answer (for example ``9 November``
    inside ``19 November``).  Normalization still accepts locale punctuation,
    while Unicode word boundaries protect the semantic token edges.
    """
    folded = acceptance_text(text)
    needle = acceptance_text(term)
    if not needle:
        return False
    # A decimal/grouping continuation or identifier suffix is not a token boundary.
    return re.search(
        rf"(?<!\w){re.escape(needle)}(?!\w|[.,'’]\d|-[a-z0-9])", folded
    ) is not None


def _strict_json_problems(text: str, case: dict[str, Any]) -> list[str]:
    """Validate raw JSON-only output when the case explicitly requires it."""
    if not case.get("strict_json"):
        return []

    def unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"duplicate JSON key: {key}")
            obj[key] = value
        return obj

    def reject_constant(token: str) -> None:
        raise ValueError(f"non-finite JSON value: {token}")

    try:
        value = json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except ValueError as exc:
        return [f"invalid raw JSON-only output: {exc}"]
    if not isinstance(value, dict):
        return ["JSON-only output must be an object"]
    missing = [
        str(key) for key in case.get("required_json_keys", [])
        if key not in value
    ]
    return [f"missing JSON key: {key}" for key in missing]


# Markdown that does not belong in paste-ready correspondence: headings and bold/strong.
PLAIN_TEXT_MARKDOWN = re.compile(r"(?m)^\s{0,3}#{1,6}\s|\*\*[^*\n]+\*\*|__[^_\n]+__")


def _acceptance_ok(text: str, case: dict[str, Any]) -> tuple[bool, list[str]]:
    missing = [
        str(term)
        for term in case.get("required", [])
        if not _bounded_acceptance_match(text, str(term))
        and not _semantic_acceptance_equivalent(text, str(term))
    ]

    choices = [str(term) for term in case.get("required_any", [])]
    if choices and not any(
        _bounded_acceptance_match(text, term)
        or _semantic_acceptance_equivalent(text, term)
        for term in choices
    ):
        missing.append("one of: " + " | ".join(choices))

    for raw_group in case.get("required_any_groups", []):
        if not isinstance(raw_group, list) or not raw_group:
            missing.append("invalid required_any_groups entry")
            continue
        group = [str(term) for term in raw_group]
        if not any(
            _bounded_acceptance_match(text, term)
            or _semantic_acceptance_equivalent(text, term)
            for term in group
        ):
            missing.append("one of: " + " | ".join(group))

    observed_numbers = numeric_values(text)
    for raw_value in case.get("numeric_values", []):
        expected = numeric_values(str(raw_value))
        if not expected or not expected.issubset(observed_numbers):
            missing.append(f"numeric value {raw_value}")

    present_forbidden = [
        str(term)
        for term in case.get("forbidden", [])
        if _bounded_acceptance_match(text, str(term))
        or _semantic_acceptance_equivalent(text, str(term))
    ]
    problems = [f"missing {term}" for term in missing]
    problems.extend(f"forbidden {term}" for term in present_forbidden)
    problems.extend(_strict_json_problems(text, case))
    if case.get("plain_text") and PLAIN_TEXT_MARKDOWN.search(text):
        problems.append("markdown in plain-text output")
    return not problems, problems


RAG_LANGUAGE_MARKERS = {
    "de": {
        "ab", "beträgt", "darf", "daten", "der", "die", "drei", "fällig",
        "fälligkeitsdatum", "frist", "gilt", "ist", "kündigungsfrist", "monate",
        "nicht", "rechnung", "sechs", "sicherheitsprüfung",
        "sicherheitsüberprüfung", "zulässig",
    },
    "fr": {
        "bureau", "délai", "est", "facture", "français", "le", "les", "mois",
        "ne", "pas", "résiliation", "six", "s'applique", "trois",
    },
    "en": {
        "allowed", "cloud", "confidential", "data", "engineering", "is", "may",
        "must", "not", "permissible", "public", "reliability", "represents",
        "services", "site", "stored",
    },
}


def rag_language_status(text: str, expected: str) -> str:
    """Return match/other/not-measurable for deterministic RAG language evidence."""
    if expected not in RAG_LANGUAGE_MARKERS:
        raise BenchmarkError(f"unsupported RAG language: {expected}")
    words = set(normalize_words(text))
    scores = {
        language: len(words & markers)
        for language, markers in RAG_LANGUAGE_MARKERS.items()
    }
    best = max(scores.values(), default=0)
    if best == 0:
        return "not-measurable"
    winners = {language for language, score in scores.items() if score == best}
    if winners == {expected}:
        return "match"
    if expected not in winners:
        return "other"
    return "not-measurable"


def rag_case_evaluation(
    content: str,
    case: dict[str, Any],
    *,
    ranked_ids: list[str],
    top_k: int,
) -> dict[str, Any]:
    """Evaluate RAG retrieval, answer, language and citation independently."""
    acceptance_ok, problems = _acceptance_ok(content, case)
    abstention_required = bool(case.get("abstention", False))
    target_value = case.get("target")
    target = str(target_value) if target_value else None
    if target is None and not abstention_required:
        raise BenchmarkError(
            f"RAG case {case.get('id', '<unknown>')} requires target unless abstention=true"
        )

    selected_ids = ranked_ids[:top_k]
    target_retrieval_ok: bool | None = (
        target in selected_ids if target is not None else None
    )
    default_sources = [target] if target is not None else []
    required_sources = [
        str(value) for value in case.get("required_sources", default_sources)
    ]
    all_required_support_retrieval_ok: bool | None = (
        all(source in selected_ids for source in required_sources)
        if required_sources
        else None
    )
    retrieval_gate = (
        target_retrieval_ok is not False
        and all_required_support_retrieval_ok is not False
    )
    retrieval_ok: bool | None = (
        retrieval_gate
        if target_retrieval_ok is not None
        or all_required_support_retrieval_ok is not None
        else None
    )

    citation_required = bool(
        case.get("citation_required", bool(required_sources))
    )
    missing_citations = [
        source
        for source in required_sources
        if not citation_has_source(content, source)
    ] if citation_required else []
    citation_ok: bool | None = (not missing_citations) if citation_required else None
    problems.extend(f"missing source [{source}]" for source in missing_citations)

    fact_ok: bool | None = None if abstention_required else acceptance_ok
    abstention_ok: bool | None = acceptance_ok if abstention_required else None

    expected_language = case.get("language")
    language_required = bool(case.get("language_required", expected_language is not None))
    if expected_language is None:
        language_status = "not-required"
        language_ok = True
    else:
        language_status = rag_language_status(content, str(expected_language))
        language_ok = (
            not language_required
            or language_status in {"match", "not-measurable"}
        )
        if not language_ok:
            problems.append(
                f"language {language_status}; expected {expected_language}"
            )

    semantic_ok = abstention_ok if abstention_required else fact_ok
    citation_gate = citation_ok is not False
    overall_ok = bool(retrieval_gate and semantic_ok and language_ok and citation_gate)
    return {
        "retrieval_ok": retrieval_ok,
        "target_retrieval_ok": target_retrieval_ok,
        "all_required_support_retrieval_ok": all_required_support_retrieval_ok,
        "fact_ok": fact_ok,
        "language_status": language_status,
        "language_ok": language_ok,
        "language_measurable": language_status
        not in {"not-measurable", "not-required"},
        "language_not_measurable": language_status == "not-measurable",
        "citation_ok": citation_ok,
        "abstention_ok": abstention_ok,
        "overall_ok": overall_ok,
        "problems": problems,
    }


def rag_case_checks(
    content: str, case: dict[str, Any], *, target_rank: int, top_k: int
) -> tuple[bool, bool, bool, list[str]]:
    """Compatibility wrapper for the original single-target RAG case contract."""
    target = str(case["target"])
    filler = [f"__rank_{index}__" for index in range(1, max(top_k, target_rank) + 1)]
    filler[target_rank - 1] = target
    evaluation = rag_case_evaluation(content, case, ranked_ids=filler, top_k=top_k)
    answer_ok = evaluation["abstention_ok"] if case.get("abstention") else evaluation["fact_ok"]
    return (
        bool(evaluation["retrieval_ok"]),
        bool(answer_ok),
        bool(evaluation["citation_ok"]),
        list(evaluation["problems"]),
    )

def acceptance_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(
        str.maketrans({"‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-"})
    )
    # Open WebUI/model responses may Markdown-escape punctuation in deterministic
    # synthetic identifiers (for example FOO\_BAR).  That is presentation, not a
    # semantic retrieval failure, so normalize the simple escapes before matching.
    text = re.sub(r"\\([_*\[\]()#.+!\-])", r"\1", text)
    # Paired Markdown emphasis around semantic words is presentation only. Keep
    # underscores inside identifiers untouched by requiring non-word boundaries.
    text = re.sub(r"(?<!\w)([*_]{1,3})(?=\w)(.+?)(?<=\w)\1(?!\w)", r"\2", text)
    # Do not strip digit separators: the former global substitution silently
    # changed CHF 840.00 into CHF 84000 and joined identifiers across lines.
    # Compare numeric presentation only in a field-specific semantic matcher.
    return " ".join(text.casefold().split())


def numeric_values(text: str) -> set[Decimal]:
    """Use the package runtime translation numeric authority."""
    return {Decimal(value) for value in translation_numeric_values(text)}


TRANSLATE_GEMMA_EXPLICIT_DIRECTION_V1 = translation_system_prompt()
TRANSLATE_GEMMA_DIRECTION_WRAPPERS = translation_direction_wrappers()


def translation_prompt_profile(model: str) -> str:
    contract = package_model_contract(model)
    if contract is not None:
        capabilities = contract["catalog"].get("capabilities", {})
        profile = capabilities.get("translation_profile")
        return str(profile) if isinstance(profile, str) and profile else "generic-explicit"

    # Compatibility fallback for unknown external models.
    lower = model.casefold()
    if "hunyuan-mt" in lower:
        return "hunyuan-mt-upstream"
    if "translate-gemma" in lower:
        return "translate-gemma-explicit-direction-v1"
    return "generic-explicit"


def translation_prompt(case: dict[str, Any]) -> str:
    names = {"de": "German", "fr": "French", "en": "English"}
    source = names.get(case["source_language"], case["source_language"])
    target = names.get(case["target_language"], case["target_language"])
    return (
        f"Translate from {source} to {target}. Translate every ordinary-language "
        "source word. Preserve names, identifiers, reference numbers, and numeric "
        "amounts. Preserve the calendar value of dates while rendering ordinary date "
        f"wording naturally in {target}. Return only the translation.\n\n{case['input']}"
    )


def translation_messages(case: dict[str, Any], model: str) -> list[dict[str, str]]:
    names = {"de": "German", "fr": "French", "en": "English"}
    profile = translation_prompt_profile(model)
    if profile == "hy-mt3-explicit-direction-v1":
        direction = (case.get("source_language"), case.get("target_language"))
        if direction not in (("de", "fr"), ("fr", "de")):
            raise BenchmarkError("Hy-MT3 requires an explicit DE↔FR translation direction")
        target = names[case["target_language"]]
        return [{
            "role": "user",
            "content": (
                f"Translate the following text into {target}. Note that you should only "
                f"output the translated result without any additional explanation:\n{case['input']}"
            ),
        }]
    target = names.get(case["target_language"], case["target_language"])
    if profile == "hunyuan-mt-upstream":
        return [{
            "role": "user",
            "content": (
                f"Translate the following segment into {target}, without additional "
                f"explanation.\n\n{case['input']}"
            ),
        }]
    if profile == "index-translate-explicit-direction-v1":
        return [{
            "role": "user",
            "content": (
                f"请将以下文本翻译为{target}，直接输出翻译结果，不要进行任何解释。\n\n"
                f"{case['input']}"
            ),
        }]
    if profile == "translate-gemma-explicit-direction-v1":
        direction = (case["source_language"], case["target_language"])
        try:
            wrapper = TRANSLATE_GEMMA_DIRECTION_WRAPPERS[direction]
        except KeyError as exc:
            raise BenchmarkError(
                "Translate-Gemma explicit-direction v1 currently supports only DE↔FR"
            ) from exc
        return [
            {"role": "system", "content": TRANSLATE_GEMMA_EXPLICIT_DIRECTION_V1},
            {"role": "user", "content": wrapper + case["input"]},
        ]
    if profile != "generic-explicit":
        raise BenchmarkError(f"Unsupported translation profile: {profile}")
    return [{"role": "user", "content": translation_prompt(case)}]


def translation_failure_kinds(
    content: str,
    *,
    language_ok: bool,
    source_leakage_ok: bool,
    semantic_ok: bool,
    preserved_ok: bool,
    modality_case: bool = False,
) -> list[str]:
    failures: list[str] = []
    if not content.strip():
        failures.append("empty-output")
    if not language_ok:
        failures.append("language")
    if not source_leakage_ok:
        failures.append("modality" if modality_case else "source-leakage")
    if not semantic_ok:
        failures.append("modality" if modality_case else "semantic")
    if not preserved_ok:
        failures.append("preservation")
    return list(dict.fromkeys(failures))


def translation_modality_detail(case: dict[str, Any], content: str) -> str | None:
    """Return the package-owned clause-local semantic mismatch for modality cases."""
    semantic_contract = str(case.get("semantic_contract") or "").casefold()
    if semantic_contract != "modality" and "modality" not in str(case.get("id") or "").casefold():
        return None
    source = case.get("input")
    source_language = case.get("source_language")
    target_language = case.get("target_language")
    if not all(isinstance(value, str) and value for value in (source, source_language, target_language)):
        return None
    return translation_modality_mismatch(
        source,
        content,
        source_language,
        target_language,
    )


def translation_content_checks(
    content: str, case: dict[str, Any]
) -> tuple[bool, bool, bool, bool]:
    folded = acceptance_text(content)
    def required_match(term: str) -> bool:
        # Preserve the existing translation lexeme semantics (e.g. Genf in
        # 'Genfer') but use strict field-safe handling for currency and dates.
        if _standalone_currency(term) or _is_standalone_semantic_date(term) or _is_standalone_semantic_time(term):
            return _bounded_acceptance_match(content, term) or _semantic_acceptance_equivalent(content, term)
        return acceptance_text(term) in folded

    required_ok = all(required_match(str(term)) for term in case.get("required", []))
    choices = case.get("required_any", [])
    if choices:
        required_ok = required_ok and any(required_match(str(term)) for term in choices)
    for raw_group in case.get("required_any_groups", []):
        if not isinstance(raw_group, list) or not raw_group:
            required_ok = False
            continue
        required_ok = required_ok and any(required_match(str(term)) for term in raw_group)
    forbidden_ok = not any(
        acceptance_text(term) in folded for term in case.get("forbidden", [])
    )
    preserve = [str(term) for term in case.get("preserve", [])]
    currency_preserve = [term for term in preserve if _standalone_currency(term)]
    preserved_ok = translation_preservation_ok(
        str(case.get("input") or ""),
        content,
        preserve=[term for term in preserve if term not in currency_preserve],
        numeric_values=case.get("numeric_values", []),
        normalize=acceptance_text,
    ) and all(_semantic_currency_equivalent(content, term) for term in currency_preserve)
    meaningful_ok = len(normalize_words(content)) >= int(case.get("min_words", 6))
    return required_ok, forbidden_ok, preserved_ok, meaningful_ok


def benchmark_translation(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "translation-office.json")
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    models = args.models or [
        os.environ.get("TRANSLATION_MODEL", "prod-translate-gemma4-sub-e4b-17s-q4-k-xl")
    ]
    available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in client.tags()
    }
    missing = [
        model for model in models if model.removesuffix(":latest") not in available
    ]
    if missing:
        raise BenchmarkError(
            "translation models are not registered: " + ", ".join(missing)
        )

    paths = prepare_result_dir("translation", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture)
    translation_num_predict = int(os.environ.get("TRANSLATION_NUM_PREDICT", "2048"))
    if translation_num_predict <= 0:
        raise BenchmarkError("TRANSLATION_NUM_PREDICT must be a positive integer")
    think_policy = args.think
    write_meta(
        meta_path, client, "translation", models, fixture,
        options={
            "explicit_direction": True,
            "num_predict_default": translation_num_predict,
            "think_policy": think_policy,
            "prompt_profiles": {model: translation_prompt_profile(model) for model in models},
        },
    )
    fields = [
        "timestamp",
        "model",
        "case_id",
        "source_language",
        "target_language",
        "passed",
        "meaningful_ok",
        "required_ok",
        "forbidden_ok",
        "preserved_ok",
        "semantic_detail",
        "language_hint",
        "language_ok",
        "num_predict",
        "think_policy",
        "answer_chars",
        "thinking_chars",
        "wall_s",
        "load_s",
        "prompt_eval_count",
        "prompt_eval_s",
        "eval_count",
        "eval_s",
        "done_reason",
        "temp_max_c",
        "mem_available_min_mib",
        "swap_used_max_mib",
    ]
    total = passed = 0
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model in models:
            print(f"\n=== translation: {model} ===")
            client.ensure_unloaded(model)
            try:
                for case in cases:
                    total += 1
                    payload = {
                        "model": model,
                        "messages": translation_messages(case, model),
                        "stream": False,
                        "keep_alive": KEEP_ALIVE,
                        "options": {
                            "num_predict": int(case.get("num_predict", translation_num_predict))
                        },
                    }
                    effective_think_policy = think_policy
                    if think_policy == "auto" and translation_prompt_profile(model) in {
                        "index-translate-explicit-direction-v1", "hy-mt3-explicit-direction-v1",
                    }:
                        effective_think_policy = "false"
                    if effective_think_policy != "auto":
                        payload["think"] = effective_think_policy == "true"
                    sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                    start_time = time.monotonic()
                    try:
                        response = client.json_request("/api/chat", payload)
                    finally:
                        wall = time.monotonic() - start_time
                        telemetry = sampler.stop()

                    message = (
                        response.get("message")
                        if isinstance(response.get("message"), dict)
                        else {}
                    )
                    content = str(message.get("content") or "")
                    thinking = str(message.get("thinking") or "")
                    (
                        required_ok,
                        forbidden_ok,
                        preserved_ok,
                        meaningful_ok,
                    ) = translation_content_checks(content, case)
                    language_hint = task_language_hint(
                        content, case["target_language"]
                    )
                    language_ok = language_hint == "match"
                    semantic_detail = translation_modality_detail(case, content)
                    semantic_ok = required_ok and meaningful_ok and semantic_detail is None
                    ok = (
                        bool(content.strip())
                        and language_ok
                        and semantic_ok
                        and forbidden_ok
                        and preserved_ok
                    )
                    done_reason = str(response.get("done_reason") or "")
                    completion = translation_completion_state(done_reason)
                    if completion != "complete":
                        ok = False
                    passed += int(ok)

                    modality_case = "modality" in str(
                        case.get("id") or ""
                    ).casefold()
                    failures = translation_failure_kinds(
                        content,
                        language_ok=language_ok,
                        source_leakage_ok=forbidden_ok,
                        semantic_ok=semantic_ok,
                        preserved_ok=preserved_ok,
                        modality_case=modality_case,
                    )
                    diagnostics: list[str] = []
                    if semantic_detail is not None:
                        diagnostics.append(semantic_detail)
                    if completion == "truncated":
                        diagnostics.append("output-budget")
                        failures.append("truncated-output")
                        if not content.strip() and thinking.strip():
                            diagnostics.append("thinking-budget")
                    elif completion == "unverified":
                        diagnostics.append(f"completion-unverified:{done_reason or 'missing'}")
                        failures.append("unverified-completion")
                    if effective_think_policy == "false" and thinking.strip():
                        diagnostics.append("thinking-present-despite-false")
                    outcome = "pass" if ok else "quality-fail"

                    row = {
                        "timestamp": iso_now(),
                        "model": model,
                        "case_id": case["id"],
                        "source_language": case["source_language"],
                        "target_language": case["target_language"],
                        "passed": int(ok),
                        "meaningful_ok": int(meaningful_ok),
                        "required_ok": int(required_ok),
                        "forbidden_ok": int(forbidden_ok),
                        "preserved_ok": int(preserved_ok),
                        "semantic_detail": semantic_detail or "",
                        "language_hint": language_hint,
                        "language_ok": int(language_ok),
                        "num_predict": payload["options"]["num_predict"],
                        "think_policy": effective_think_policy,
                        "answer_chars": len(content),
                        "thinking_chars": len(thinking),
                        "wall_s": f"{wall:.3f}",
                        "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                        "prompt_eval_count": response.get("prompt_eval_count", 0),
                        "prompt_eval_s": f"{ns_to_s(response.get('prompt_eval_duration')):.3f}",
                        "eval_count": response.get("eval_count", 0),
                        "eval_s": f"{ns_to_s(response.get('eval_duration')):.3f}",
                        "done_reason": done_reason,
                        "temp_max_c": telemetry.get("temp_max_c"),
                        "mem_available_min_mib": telemetry.get(
                            "mem_available_min_mib"
                        ),
                        "swap_used_max_mib": telemetry.get("swap_used_max_mib"),
                    }
                    writer.writerow(row)
                    handle.flush()
                    append_result(
                        jsonl_path,
                        result_record(
                            category="translation",
                            model=model,
                            case_id=case["id"],
                            result_type="qualification",
                            outcome=outcome,
                            failure_kinds=failures,
                            diagnostics=diagnostics,
                            checks={
                                "language": language_ok,
                                "semantic": semantic_ok,
                                "preservation": preserved_ok,
                                "modality": "modality" not in failures,
                                "source_leakage": "source-leakage" not in failures,
                            },
                            metrics={
                                "wall_s": wall,
                                "load_s": ns_to_s(response.get("load_duration")),
                                "prompt_eval_count": response.get("prompt_eval_count", 0),
                                "prompt_eval_s": ns_to_s(response.get("prompt_eval_duration")),
                                "eval_count": response.get("eval_count", 0),
                                "eval_s": ns_to_s(response.get("eval_duration")),
                                "answer_chars": len(content),
                                "thinking_chars": len(thinking),
                            },
                            timestamp=iso_now(),
                            think_policy=effective_think_policy,
                            num_predict=payload["options"]["num_predict"],
                            done_reason=done_reason,
                            source_language=case["source_language"],
                            target_language=case["target_language"],
                            semantic_detail=semantic_detail,
                            response=content,
                            thinking=thinking,
                            telemetry=telemetry,
                        ),
                    )
                    print(
                        f"  {case['id']}: pass={ok} lang={language_hint} "
                        f"semantic={semantic_ok} preserve={preserved_ok} "
                        f"think={effective_think_policy} wall={wall:.2f}s"
                    )
            finally:
                try:
                    client.ensure_unloaded(model)
                except BenchmarkError as exc:
                    print(f"WARNING: {exc}", file=sys.stderr)

    _summary_json, summary_txt = write_result_summary(
        jsonl_path, category="translation"
    )
    print(f"\nTranslation acceptance: {passed}/{total} passed")
    print_result_paths(paths, summary_txt)
    return 0 if passed == total else 3



USECASE_SAMPLER_KEYS = (
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "presence_penalty",
    "repeat_penalty",
)


def _reasoning_repetition(text: str) -> str | None:
    """Return a compact repetition diagnostic for exhausted hidden reasoning."""
    lines = [
        re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip().casefold()
        for line in text.splitlines()
    ]
    lines = [line for line in lines if line]
    if len(lines) >= 10 and len(set(lines)) / len(lines) < 0.5:
        return f"{len(set(lines))}/{len(lines)} distinct reasoning lines"
    words = re.findall(r"\w+", text.casefold())
    if len(words) >= 200:
        word, count = Counter(words).most_common(1)[0]
        if count / len(words) > 0.30:
            return f"reasoning token {word!r} repeated {count}/{len(words)} words"
    return None


def _reasoning_repetition_indicator(text: str) -> str | None:
    """Return a diagnostic-only tail repetition signal for exhausted reasoning.

    This is intentionally looser than the quality-fail repetition oracle above. It
    is used only when a reasoning-enabled request has already exhausted its output
    budget without a visible answer, so it adds operator context without turning
    every long reasoning trace into a repetition failure.
    """
    lines = [
        re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip().casefold()
        for line in text.splitlines()
    ]
    lines = [line for line in lines if line]
    if len(lines) >= 20:
        tail = lines[-min(80, len(lines)) :]
        distinct = len(set(tail))
        if distinct / len(tail) < 0.75:
            return f"tail repetition indicators: {distinct}/{len(tail)} distinct reasoning lines"

    words = re.findall(r"\w+", text.casefold())
    if len(words) >= 160:
        tail_words = words[-min(320, len(words)) :]
        shingles = [tuple(tail_words[index : index + 5]) for index in range(len(tail_words) - 4)]
        if shingles:
            shingle, count = Counter(shingles).most_common(1)[0]
            if count >= 4:
                return f"tail phrase repeated {count} times: {' '.join(shingle)!r}"
    return None


def _reasoning_exhaustion(
    content: str, thinking: str, done_reason: str
) -> tuple[str | None, str | None]:
    if done_reason != "length" or content.strip() or not thinking.strip():
        return None, None
    repetition = _reasoning_repetition(thinking)
    if repetition:
        return "repetition", repetition
    return "incomplete", None


def usecase_request_controls(case: dict[str, Any], model: str) -> dict[str, Any]:
    """Resolve a use-case request against the package-owned model policy."""
    policy = request_policy_for_model(model)
    package_cap = policy.get("max_tokens")
    if "num_predict" in case:
        num_predict = int(case["num_predict"])
        production_budget = bool(case.get("budget_is_production_contract", False))
    elif package_cap is not None:
        num_predict = int(package_cap)
        production_budget = True
    else:
        num_predict = 512
        production_budget = bool(case.get("budget_is_production_contract", False))

    options: dict[str, Any] = {"num_predict": num_predict}
    for key in USECASE_SAMPLER_KEYS:
        if key in policy:
            options[key] = policy[key]

    return {
        "think": case.get("think", policy.get("think", "auto")),
        "num_predict": num_predict,
        "context": case.get("context", "model-default"),
        "keep_alive": case.get("keep_alive", policy.get("keep_alive", KEEP_ALIVE)),
        "options": options,
        "budget_is_production_contract": production_budget,
    }

USECASE_JSON_MODES = ("off", "json", "schema")
PROMPT_CANDIDATES_SCHEMA = "bc250.prompt-candidates.v1"


def render_prompt_variables(value: Any, today: str) -> Any:
    """Render Open WebUI's {{CURRENT_DATE}} (YYYY-MM-DD) in prompts and case expectations."""
    if isinstance(value, str):
        return value.replace("{{CURRENT_DATE}}", today)
    if isinstance(value, list):
        return [render_prompt_variables(item, today) for item in value]
    if isinstance(value, dict):
        return {key: render_prompt_variables(item, today) for key, item in value.items()}
    return value


def load_prompt_candidates(path: str | None, today: str) -> dict[str, tuple[str, str]]:
    """Map model id -> (candidate id, rendered system prompt). DEC-058 A/B only."""
    if not path:
        return {}
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("schema") != PROMPT_CANDIDATES_SCHEMA:
        raise BenchmarkError(f"{path}: schema must be {PROMPT_CANDIDATES_SCHEMA}")
    mapping: dict[str, tuple[str, str]] = {}
    for candidate in document.get("candidates", []):
        model = str(candidate.get("model_id") or "").removesuffix(":latest")
        prompt = candidate.get("system_prompt")
        if not model or not isinstance(prompt, str) or not prompt.strip():
            raise BenchmarkError(f"{path}: candidate {candidate.get('id')!r} needs model_id and system_prompt")
        if model in mapping:
            raise BenchmarkError(f"{path}: more than one candidate for {model}")
        mapping[model] = (str(candidate["id"]), render_prompt_variables(prompt, today))
    if not mapping:
        raise BenchmarkError(f"{path}: no candidates")
    return mapping


def usecase_json_format(case: dict[str, Any], mode: str) -> tuple[Any, str]:
    """Return the Ollama ``format`` value and its source for one use-case case.

    F-010 research arm only. ``off`` and non-strict cases never send ``format``,
    so the default request stays identical to the production contract.
    """
    if mode not in USECASE_JSON_MODES:
        raise BenchmarkError(f"unknown --json-mode: {mode}")
    if mode == "off" or not case.get("strict_json"):
        return None, "off"
    if mode == "json":
        return "json", "json"
    schema = case.get("json_schema")
    if isinstance(schema, dict) and schema:
        return schema, "case-schema"
    keys = [str(key) for key in case.get("required_json_keys", [])]
    if keys:
        return {"type": "object", "required": keys, "properties": {key: {} for key in keys}}, "derived-required-keys"
    raise BenchmarkError(
        f"{case.get('id', '?')}: --json-mode schema needs json_schema or required_json_keys"
    )


def _json_field_equal(observed: Any, expected: Any) -> bool:
    """Compare one JSON field by value, not by punctuation-stripped text."""
    if isinstance(expected, bool) or expected is None or isinstance(observed, (bool, type(None))):
        return observed == expected
    if isinstance(expected, (int, float)):
        wanted = numeric_values(str(expected))
        return len(wanted) == 1 and numeric_values(str(observed)) == wanted
    if isinstance(expected, str) and isinstance(observed, (int, float, str)):
        text = str(observed)
        if " ".join(text.split()).casefold() == " ".join(expected.split()).casefold():
            return True
        if not re.search(r"[^\W\d_]", expected):
            # Only a single bare number compares by value; dates and other
            # multi-number strings must match exactly (sets ignore order).
            wanted = numeric_values(expected)
            return len(wanted) == 1 and numeric_values(text) == wanted
        return _semantic_currency_equivalent(text, expected)
    return json.dumps(observed, sort_keys=True, ensure_ascii=False) == json.dumps(
        expected, sort_keys=True, ensure_ascii=False
    )


def json_field_scores(content: str, case: dict[str, Any]) -> tuple[int, int, list[str]]:
    """Score declared ``expected_json_fields`` against the response object.

    Parsing is lenient (fences/preamble tolerated) so content correctness is
    measured separately from raw-syntax compliance, which strict_json checks.
    """
    expected = case.get("expected_json_fields")
    if not isinstance(expected, dict) or not expected:
        return 0, 0, []
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = parse_json_object(content)
    if not isinstance(parsed, dict):
        parsed = {}
    mismatches = [
        str(key) for key, value in expected.items()
        if key not in parsed or not _json_field_equal(parsed[key], value)
    ]
    return len(expected), len(expected) - len(mismatches), mismatches


def usecase_acceptance(content: str, case: dict[str, Any], done_reason: str) -> tuple[bool, list[str], tuple[int, int]]:
    """Single use-case scoring authority shared by live runs and offline rescoring."""
    ok, problems = _acceptance_ok(content, case)
    fields_total, fields_matched, field_mismatches = json_field_scores(content, case)
    if field_mismatches:
        ok = False
        problems.extend(f"json field mismatch: {key}" for key in field_mismatches)
    if done_reason == "length":
        ok = False
        problems.append("incomplete output: done_reason=length")
    return ok, problems, (fields_total, fields_matched)


def usecase_outcome(content: str, thinking: str, done_reason: str, ok: bool) -> str:
    """Classify like ``_usecase_result_record``: pass, incomplete or quality-fail."""
    exhaustion, _detail = _reasoning_exhaustion(content, thinking, done_reason)
    reasoning_budget_exhausted = (
        done_reason == "length" and not content.strip() and bool(thinking.strip())
        and exhaustion != "repetition"
    )
    if reasoning_budget_exhausted:
        return "incomplete"
    return "pass" if ok else "quality-fail"


def _usecase_result_record(
    *,
    case: dict[str, Any],
    model: str,
    row: dict[str, Any],
    ok: bool,
    problems: list[str],
    content: str,
    thinking: str,
    telemetry: dict[str, Any],
    wall: float,
    done_reason: str,
    json_mode: str = "off",
    json_fields: tuple[int, int] = (0, 0),
    system_prompt: tuple[str, str] = ("modelfile", ""),
) -> dict[str, Any]:
    controls = usecase_request_controls(case, model)
    exhaustion, repetition_detail = _reasoning_exhaustion(content, thinking, done_reason)
    reasoning_repetition = exhaustion == "repetition"
    reasoning_budget_exhausted = (
        done_reason == "length" and not content.strip() and bool(thinking.strip())
        and not reasoning_repetition
    )
    if done_reason == "length":
        ok = False
        problems = list(problems)
        if "incomplete output: done_reason=length" not in problems:
            problems.append("incomplete output: done_reason=length")
    if ok:
        failures: list[str] = []
    elif reasoning_repetition:
        failures = ["repetition"]
    elif reasoning_budget_exhausted:
        failures = []
    else:
        failures = ["empty-output"] if not content.strip() else ["semantic"]
    diagnostics: list[str] = []
    if done_reason == "length":
        diagnostics.append("output-budget")
        if reasoning_budget_exhausted:
            diagnostics.extend(["thinking-budget", "visible-answer-empty"])
            repetition_indicator = _reasoning_repetition_indicator(thinking)
            if repetition_indicator:
                diagnostics.extend(["repetition-indicators", repetition_indicator])
            if controls["budget_is_production_contract"]:
                diagnostics.append("production-contract-budget")
        elif reasoning_repetition:
            diagnostics.append("repetition-loop")
            if not content.strip():
                diagnostics.append("visible-answer-empty")
            if repetition_detail:
                diagnostics.append(repetition_detail)
    outcome = "incomplete" if reasoning_budget_exhausted else ("pass" if ok else "quality-fail")
    return result_record(
        category="usecase",
        model=model,
        case_id=case["id"],
        result_type="qualification",
        outcome=outcome,
        failure_kinds=failures,
        diagnostics=diagnostics,
        checks={
            "acceptance": ok,
            **({"raw_json": not _strict_json_problems(content, case)} if case.get("strict_json") else {}),
        },
        metrics={
            "wall_s": wall,
            "answer_chars": len(content),
            "reasoning_chars": len(thinking),
            **(
                {"json_fenced": int(content.lstrip().startswith("```"))}
                if case.get("strict_json") else {}
            ),
            **(
                {"json_fields_total": json_fields[0], "json_fields_matched": json_fields[1]}
                if json_fields[0] else {}
            ),
        },
        effective_controls={
            "think": controls["think"],
            "num_predict": controls["num_predict"],
            "context": controls["context"],
            "keep_alive": controls["keep_alive"],
            "json_mode": json_mode,
            "system_prompt": system_prompt[0],
            **({"system_prompt_sha256": system_prompt[1]} if system_prompt[1] else {}),
        },
        timestamp=row["timestamp"],
        passed=bool(ok),
        problems=problems,
        prompt=case["prompt"],
        response=content,
        thinking=thinking,
        telemetry=telemetry,
        done_reason=done_reason,
    )

def benchmark_usecase(args: argparse.Namespace) -> int:
    client = OllamaClient(args.ollama_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "usecase-office.json")
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    requested = {model.removesuffix(":latest") for model in args.models}
    if requested:
        cases = [
            case
            for case in cases
            if case["model"].removesuffix(":latest") in requested
        ]
    if not cases:
        raise BenchmarkError("no production acceptance cases selected")

    available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in client.tags()
    }
    missing_models = sorted(
        {
            case["model"]
            for case in cases
            if case["model"].removesuffix(":latest") not in available
        }
    )
    if missing_models:
        raise BenchmarkError(
            "acceptance models are not registered: " + ", ".join(missing_models)
        )

    json_mode = getattr(args, "json_mode", "off") or "off"
    today = time.strftime("%Y-%m-%d")
    cases = [render_prompt_variables(case, today) for case in cases]
    system_prompts = load_prompt_candidates(getattr(args, "system_prompts", None), today)
    # Resolve every format before any inference so a bad fixture fails closed.
    json_formats = {case["id"]: usecase_json_format(case, json_mode) for case in cases}

    models = list(dict.fromkeys(case["model"] for case in cases))
    paths = prepare_result_dir("usecase", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture)
    write_meta(meta_path, client, "usecase", models, fixture)
    fields = [
        "timestamp",
        "case_id",
        "model",
        "passed",
        "answer_started",
        "answer_chars",
        "thinking_chars",
        "wall_s",
        "load_s",
        "done_reason",
        "problems",
    ]
    passed = 0
    incomplete = 0
    quality_failed = 0
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for case in cases:
            model = case["model"]
            print(f"\n=== usecase: {case['id']} ({model}) ===")
            client.ensure_unloaded(model)
            try:
                controls = usecase_request_controls(case, model)
                candidate = system_prompts.get(model.removesuffix(":latest"))
                payload: dict[str, Any] = {
                    "model": model,
                    "messages": (
                        [{"role": "system", "content": candidate[1]}] if candidate else []
                    ) + [{"role": "user", "content": case["prompt"]}],
                    "stream": False,
                    "keep_alive": controls["keep_alive"],
                    "options": controls["options"],
                }
                if controls["think"] != "auto":
                    payload["think"] = controls["think"]
                json_format, json_source = json_formats[case["id"]]
                if json_format is not None:
                    payload["format"] = json_format
                sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                start = time.monotonic()
                try:
                    response = client.json_request("/api/chat", payload)
                finally:
                    wall = time.monotonic() - start
                    telemetry = sampler.stop()

                message = (
                    response.get("message")
                    if isinstance(response.get("message"), dict)
                    else {}
                )
                content = str(message.get("content") or "")
                thinking = str(
                    message.get("thinking") or response.get("thinking") or ""
                )
                done_reason = str(response.get("done_reason") or "")
                ok, problems, (fields_total, fields_matched) = usecase_acceptance(content, case, done_reason)
                exhaustion, _repetition_detail = _reasoning_exhaustion(
                    content, thinking, done_reason
                )
                reasoning_budget_exhausted = (
                    done_reason == "length" and not content.strip() and bool(thinking.strip())
                    and exhaustion != "repetition"
                )
                passed += int(ok)
                incomplete += int(reasoning_budget_exhausted)
                quality_failed += int((not ok) and not reasoning_budget_exhausted)
                row = {
                    "timestamp": iso_now(),
                    "case_id": case["id"],
                    "model": model,
                    "passed": int(ok),
                    "answer_started": int(bool(content.strip())),
                    "answer_chars": len(content),
                    "thinking_chars": len(thinking),
                    "wall_s": f"{wall:.3f}",
                    "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                    "done_reason": response.get("done_reason", ""),
                    "problems": "; ".join(problems),
                }
                writer.writerow(row)
                handle.flush()
                append_result(
                    jsonl_path,
                    _usecase_result_record(
                        case=case,
                        model=model,
                        row=row,
                        ok=ok,
                        problems=problems,
                        content=content,
                        thinking=thinking,
                        telemetry=telemetry,
                        wall=wall,
                        done_reason=done_reason,
                        json_mode=json_source,
                        json_fields=(fields_total, fields_matched),
                        system_prompt=(
                            (f"candidate:{candidate[0]}", hashlib.sha256(candidate[1].encode("utf-8")).hexdigest())
                            if candidate else ("modelfile", "")
                        ),
                    ),
                )
                print(
                    f"  pass={ok} wall={wall:.2f}s json_mode={json_source} "
                    f"problems={row['problems'] or 'none'}"
                )
            finally:
                try:
                    client.ensure_unloaded(model)
                except BenchmarkError as exc:
                    print(f"WARNING: {exc}", file=sys.stderr)

    _sj, summary_txt = write_result_summary(jsonl_path, category="usecase")
    print(f"\nAcceptance: {passed}/{len(cases)} passed; {incomplete} incomplete")
    print_result_paths(paths, summary_txt)
    if quality_failed:
        return 3
    if incomplete:
        return 4
    return 0


def rag_cycle_outcome(answer_ok: bool, answer_model_still_loaded: bool) -> tuple[str, list[str], int]:
    """Classify RAG coexistence separately from answer quality."""
    if not answer_model_still_loaded:
        return "infra-fail", ["coexistence"], 1
    if not answer_ok:
        return "quality-fail", ["answer"], 3
    return "pass", [], 0


def benchmark_rag_cycle(args: argparse.Namespace) -> int:
    answer_client = OllamaClient(args.ollama_url, args.timeout)
    embed_url = args.embedding_ollama_url
    embed_client = OllamaClient(embed_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "rag-cycle.json")
    case = json.loads(fixture.read_text(encoding="utf-8"))
    if args.models and len(args.models) != 2:
        raise BenchmarkError(
            "rag requires zero models or exactly EMBED_MODEL ANSWER_MODEL"
        )
    embed_model = (
        args.models[0]
        if args.models
        else os.environ.get(
            "RAG_EMBED_MODEL", "embed-jina-v5-small-retrieval-q4-k-m"
        )
    )
    answer_model = (
        args.models[1]
        if args.models
        else os.environ.get(
            "RAG_ANSWER_MODEL", "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl"
        )
    )
    embed_available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in embed_client.tags()
    }
    answer_available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in answer_client.tags()
    }
    if embed_model.removesuffix(":latest") not in embed_available:
        raise BenchmarkError(f"RAG embedding model is not registered on {embed_url}: {embed_model}")
    if answer_model.removesuffix(":latest") not in answer_available:
        raise BenchmarkError(f"RAG answer model is not registered on {args.ollama_url}: {answer_model}")

    paths = prepare_result_dir("rag-cycle", args.output_dir)
    csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
    copy_fixtures(paths, fixture)
    write_meta(
        meta_path, answer_client, "rag-cycle", [answer_model], fixture,
        options={"embedding_ollama_url": embed_url},
    )
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    embed_version = embed_client.version()
    meta.setdefault("runtimes", []).append({
        "kind": "ollama",
        "url": embed_client.base_url,
        "version": embed_version,
        "package_standard_version": STANDARD_OLLAMA_VERSION,
    })
    meta.setdefault("models", []).append(model_meta(embed_client, embed_model))
    write_benchmark_metadata(meta_path, meta)

    embed_client.ensure_unloaded(embed_model)
    answer_client.ensure_unloaded(answer_model)
    sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
    try:
        warm_payload = {
            "model": answer_model,
            "messages": [{"role": "user", "content": "Reply only: ready"}],
            "stream": False,
            "keep_alive": KEEP_ALIVE,
            "options": {"num_predict": 16},
        }
        prime = answer_client.json_request("/api/chat", warm_payload)
        warm_start = time.monotonic()
        warm = answer_client.json_request("/api/chat", warm_payload)
        warm_wall = time.monotonic() - warm_start

        query_prefix, _doc_prefix, scheme = embedding_scheme(embed_model)
        cycle_start = time.monotonic()
        embed_start = time.monotonic()
        emb = embed(embed_client, embed_model, [query_prefix + case["query"]])
        embed_wall = time.monotonic() - embed_start
        answer_still_loaded = answer_client.model_loaded(answer_model)

        prompt = (
            "Use only this retrieved context:\n"
            f"{case['retrieved_context']}\n\nQuestion: {case['question']}"
        )
        answer_start = time.monotonic()
        answer = answer_client.json_request(
            "/api/chat",
            {
                "model": answer_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "keep_alive": KEEP_ALIVE,
                "options": {"num_predict": 256},
            },
        )
        answer_wall = time.monotonic() - answer_start
        cycle_wall = time.monotonic() - cycle_start
    finally:
        telemetry = sampler.stop()
        for client, model in ((embed_client, embed_model), (answer_client, answer_model)):
            try:
                client.ensure_unloaded(model)
            except BenchmarkError as exc:
                print(f"WARNING: {exc}", file=sys.stderr)

    content = str((answer.get("message") or {}).get("content") or "")
    ok = all(term.casefold() in content.casefold() for term in case.get("required", []))
    row = {
        "timestamp": iso_now(),
        "embed_model": embed_model,
        "answer_model": answer_model,
        "embedding_scheme": scheme,
        "initial_answer_load_s": round(ns_to_s(prime.get("load_duration")), 3),
        "warm_answer_wall_s": round(warm_wall, 3),
        "warm_answer_load_s": round(ns_to_s(warm.get("load_duration")), 3),
        "embed_wall_s": round(embed_wall, 3),
        "embed_load_s": round(ns_to_s(emb.get("load_duration")), 3),
        "answer_still_loaded_after_embed": answer_still_loaded,
        "post_embed_answer_wall_s": round(answer_wall, 3),
        "post_embed_answer_load_s": round(ns_to_s(answer.get("load_duration")), 3),
        "cycle_wall_s": round(cycle_wall, 3),
        "answer_ok": ok,
        "answer_chars": len(content),
        "temp_max_c": telemetry.get("temp_max_c"),
        "mem_available_min_mib": telemetry.get("mem_available_min_mib"),
    }
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    outcome, failure_kinds, exit_rc = rag_cycle_outcome(ok, answer_still_loaded)
    append_result(
        jsonl_path,
        result_record(
            category="rag-cycle",
            model=answer_model,
            case_id=str(case.get("id") or "coexistence"),
            result_type="qualification",
            outcome=outcome,
            failure_kinds=failure_kinds,
            checks={
                "answer": ok,
                "answer_model_still_loaded": answer_still_loaded,
            },
            metrics={
                key: value
                for key, value in row.items()
                if key not in {"timestamp", "embed_model", "answer_model"}
            },
            timestamp=row["timestamp"],
            embed_model=embed_model,
            embedding_scheme=scheme,
            query=case["query"],
            response=content,
            telemetry=telemetry,
        ),
    )
    print(
        f"RAG cycle: warm-answer={warm_wall:.2f}s embed={embed_wall:.2f}s "
        f"post-embed-answer={answer_wall:.2f}s total={cycle_wall:.2f}s "
        f"answer-still-loaded={answer_still_loaded} answer_ok={ok}"
    )
    _summary_json, summary_txt = write_result_summary(jsonl_path, category="rag-cycle")
    print_result_paths(paths, summary_txt)
    return exit_rc

def _rag_quality_outcome(
    *,
    ok: bool,
    failure_kinds: list[str],
    content: str,
    thinking: str,
    done_reason: str,
) -> tuple[str, list[str], list[str]]:
    """Classify reasoning exhaustion without converting it into semantic failure.

    Retrieval failure is independent of generation and therefore remains a real
    quality failure. Empty-visible exhaustion with otherwise-valid retrieval is
    incomplete/retry. Repetitive exhausted reasoning remains a quality defect.
    """
    exhaustion, repetition_detail = _reasoning_exhaustion(
        content, thinking, done_reason
    )
    diagnostics: list[str] = []
    if done_reason == "length":
        diagnostics.append("output-budget")
    if exhaustion == "repetition":
        diagnostics.extend(["thinking-budget", "visible-answer-empty", "repetition-loop"])
        if repetition_detail:
            diagnostics.append(repetition_detail)
        # Empty visible output makes fact/language/citation/abstention failures
        # derivative of the exhausted generation. Preserve only independent
        # retrieval defects alongside the genuine repetition signal.
        failures = [kind for kind in failure_kinds if kind == "retrieval"]
        failures.append("repetition")
        return "quality-fail", failures, diagnostics
    if exhaustion == "incomplete":
        diagnostics.extend(["thinking-budget", "visible-answer-empty"])
        if "retrieval" not in failure_kinds:
            return "incomplete", [], diagnostics
    return ("pass" if ok else "quality-fail"), failure_kinds, diagnostics


def benchmark_rag_quality(args: argparse.Namespace) -> int:
    answer_client = OllamaClient(args.ollama_url, args.timeout)
    embed_url = args.embedding_ollama_url
    embed_client = OllamaClient(embed_url, args.timeout)
    fixture = Path(args.fixture or FIXTURE_ROOT / "rag-quality-office.json")
    spec = json.loads(fixture.read_text(encoding="utf-8"))
    corpus_path = fixture.parent / spec.get("corpus_file", "embedding-office.json")
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    documents = corpus["documents"]
    cases = spec["cases"]
    case_ids = [str(case.get("id") or "") for case in cases]
    if not all(case_ids) or len(set(case_ids)) != len(case_ids):
        raise BenchmarkError("RAG-quality fixture case IDs must be non-empty and unique")
    if args.models and len(args.models) != 2:
        raise BenchmarkError(
            "rag-quality requires zero models or exactly EMBED_MODEL ANSWER_MODEL"
        )
    embed_model = args.models[0] if args.models else os.environ.get(
        "RAG_EMBED_MODEL", "embed-jina-v5-small-retrieval-q4-k-m"
    )
    answer_model = args.models[1] if args.models else os.environ.get(
        "RAG_ANSWER_MODEL", "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl"
    )
    embed_available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in embed_client.tags()
    }
    answer_available = {
        str(row.get("name") or row.get("model") or "").removesuffix(":latest")
        for row in answer_client.tags()
    }
    if embed_model.removesuffix(":latest") not in embed_available:
        raise BenchmarkError(f"RAG-quality embedding model is not registered on {embed_url}: {embed_model}")
    if answer_model.removesuffix(":latest") not in answer_available:
        raise BenchmarkError(f"RAG-quality answer model is not registered on {args.ollama_url}: {answer_model}")

    top_k = int(os.environ.get("RAG_QUALITY_TOP_K", str(spec.get("top_k", 6))))
    default_num_predict = int(os.environ.get("RAG_QUALITY_NUM_PREDICT", "1024"))
    think_policy = args.think
    if top_k < 1:
        raise BenchmarkError("RAG_QUALITY_TOP_K must be at least 1")
    if default_num_predict < 1:
        raise BenchmarkError("RAG_QUALITY_NUM_PREDICT must be at least 1")
    query_prefix, doc_prefix, scheme = embedding_scheme(embed_model)
    initial_answer_residency = answer_client.snapshot_residency()
    initial_embed_residency = embed_client.snapshot_residency()
    paths = None
    try:
        embed_client.ensure_unloaded(embed_model)
        answer_client.ensure_unloaded(answer_model)
        doc_vectors = embed(
            embed_client, embed_model, [doc_prefix + item["text"] for item in documents]
        ).get("embeddings", [])
        query_vectors = embed(
            embed_client, embed_model, [query_prefix + item["question"] for item in cases]
        ).get("embeddings", [])
        if len(doc_vectors) != len(documents) or len(query_vectors) != len(cases):
            raise BenchmarkError("RAG-quality embedding count does not match fixture")
        embed_client.ensure_unloaded(embed_model)

        paths = prepare_result_dir(
            "rag-quality", args.output_dir, expected_case_ids=case_ids
        )
        csv_path, jsonl_path, meta_path = paths.csv_export, paths.results_jsonl, paths.meta_json
        copy_fixtures(paths, fixture, corpus_path)
        write_meta(
            meta_path, answer_client, "rag-quality", [answer_model], fixture,
            options={
                "embedding_ollama_url": embed_url,
                "rag_quality_top_k": top_k,
                "rag_quality_num_predict_default": default_num_predict,
                "rag_quality_think_policy": think_policy,
            },
        )
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        embed_version = embed_client.version()
        meta.setdefault("runtimes", []).append({
            "kind": "ollama",
            "url": embed_client.base_url,
            "version": embed_version,
            "package_standard_version": STANDARD_OLLAMA_VERSION,
        })
        meta.setdefault("models", []).append(model_meta(embed_client, embed_model))
        meta["fixtures"] = fixture_metadata(fixture, corpus_path)
        write_benchmark_metadata(meta_path, meta)
        fields = [
            "timestamp", "case_id", "embed_model", "answer_model", "embedding_scheme",
            "target_rank", "retrieval_ok", "target_retrieval_ok",
            "all_required_support_retrieval_ok", "fact_ok", "answer_ok",
            "language_status", "language_ok", "language_measurable", "language_not_measurable",
            "citation_ok", "source_cited", "abstention_ok", "overall_ok", "passed",
            "failure_kinds", "num_predict", "think_policy", "answer_chars", "thinking_chars", "done_reason",
            "wall_s", "load_s", "temp_max_c",
            "mem_available_start_mib", "mem_available_min_mib", "mem_available_end_mib",
            "swap_used_start_mib", "swap_used_max_mib", "swap_used_end_mib",
            "swap_peak_delta_mib",
        ]
        passed = 0
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for case, query_vector in zip(cases, query_vectors):
                scored = sorted(
                    (
                        (cosine(query_vector, doc_vector), doc)
                        for doc, doc_vector in zip(documents, doc_vectors)
                    ),
                    key=lambda pair: pair[0],
                    reverse=True,
                )
                ranked_ids = [doc["id"] for _score, doc in scored]
                target = case.get("target")
                if target is None:
                    if not case.get("abstention"):
                        raise BenchmarkError(
                            f"RAG case {case['id']} has no target and is not an abstention case"
                        )
                    target_rank = None
                else:
                    try:
                        target_rank = ranked_ids.index(str(target)) + 1
                    except ValueError as exc:
                        raise BenchmarkError(
                            f"RAG case {case['id']} target is absent from corpus: {target}"
                        ) from exc
                selected = scored[:top_k]
                context = "\n\n".join(
                    f"[{doc['id']}] {doc['text']}" for _score, doc in selected
                )
                prompt = (
                    "Answer only from the retrieved office-document context below. "
                    "When versions conflict, follow the date/place/version requested by the question. "
                    "Do not substitute a similar invoice, office, or archived rule. "
                    "If the context supports the answer, cite the supporting source id in square brackets. "
                    "If the requested fact is absent, state that clearly and do not invent a citation.\n\n"
                    f"{context}\n\nQuestion: {case['question']}"
                )
                num_predict = int(case.get("num_predict", default_num_predict))
                controls = usecase_request_controls({**case, "num_predict": num_predict}, answer_model)
                thinking_setting = controls["think"] if think_policy == "auto" else think_policy == "true"
                effective_think = str(thinking_setting).lower()
                request = {
                    "model": answer_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "keep_alive": controls["keep_alive"],
                    "options": controls["options"],
                }
                if thinking_setting != "auto":
                    request["think"] = thinking_setting
                sampler = TelemetrySampler(TELEMETRY_INTERVAL).start()
                start = time.monotonic()
                try:
                    response = answer_client.json_request("/api/chat", request)
                finally:
                    wall = time.monotonic() - start
                    telemetry = sampler.stop()
                message = (
                    response.get("message")
                    if isinstance(response.get("message"), dict)
                    else {}
                )
                content = str(message.get("content") or "")
                thinking = str(message.get("thinking") or "")
                evaluation = rag_case_evaluation(
                    content, case, ranked_ids=ranked_ids, top_k=top_k
                )
                retrieval_ok = evaluation["retrieval_ok"]
                fact_ok = evaluation["fact_ok"]
                abstention_ok = evaluation["abstention_ok"]
                answer_ok = abstention_ok if case.get("abstention") else fact_ok
                language_ok = bool(evaluation["language_ok"])
                citation_ok = evaluation["citation_ok"]
                source_cited = citation_ok
                problems = list(evaluation["problems"])
                ok = bool(evaluation["overall_ok"])
                done_reason = str(response.get("done_reason") or "")
                failure_kinds: list[str] = []
                if retrieval_ok is False:
                    failure_kinds.append("retrieval")
                if case.get("abstention"):
                    if abstention_ok is False:
                        failure_kinds.append("abstention")
                elif fact_ok is False:
                    failure_kinds.append("fact")
                if not language_ok:
                    failure_kinds.append("language")
                if citation_ok is False:
                    failure_kinds.append("citation")
                outcome, failure_kinds, diagnostics = _rag_quality_outcome(
                    ok=ok,
                    failure_kinds=failure_kinds,
                    content=content,
                    thinking=thinking,
                    done_reason=done_reason,
                )
                passed += int(outcome == "pass")
                row = {
                    "timestamp": iso_now(),
                    "case_id": case["id"],
                    "embed_model": embed_model,
                    "answer_model": answer_model,
                    "embedding_scheme": scheme,
                    "target_rank": "" if target_rank is None else target_rank,
                    "retrieval_ok": "" if retrieval_ok is None else int(retrieval_ok),
                    "target_retrieval_ok": (
                        ""
                        if evaluation["target_retrieval_ok"] is None
                        else int(evaluation["target_retrieval_ok"])
                    ),
                    "all_required_support_retrieval_ok": (
                        ""
                        if evaluation["all_required_support_retrieval_ok"] is None
                        else int(evaluation["all_required_support_retrieval_ok"])
                    ),
                    "fact_ok": "" if fact_ok is None else int(fact_ok),
                    "answer_ok": int(bool(answer_ok)),
                    "language_status": evaluation["language_status"],
                    "language_ok": int(language_ok),
                    "language_measurable": int(evaluation["language_measurable"]),
                    "language_not_measurable": int(
                        evaluation["language_not_measurable"]
                    ),
                    "citation_ok": "" if evaluation["citation_ok"] is None else int(citation_ok),
                    "source_cited": "" if evaluation["citation_ok"] is None else int(source_cited),
                    "abstention_ok": "" if abstention_ok is None else int(abstention_ok),
                    "overall_ok": int(ok),
                    "passed": int(outcome == "pass"),
                    "failure_kinds": ";".join(failure_kinds),
                    "num_predict": num_predict,
                    "think_policy": effective_think,
                    "answer_chars": len(content),
                    "thinking_chars": len(thinking),
                    "done_reason": done_reason,
                    "wall_s": f"{wall:.3f}",
                    "load_s": f"{ns_to_s(response.get('load_duration')):.3f}",
                    "temp_max_c": telemetry.get("temp_max_c"),
                    "mem_available_start_mib": telemetry.get("mem_available_start_mib"),
                    "mem_available_min_mib": telemetry.get("mem_available_min_mib"),
                    "mem_available_end_mib": telemetry.get("mem_available_end_mib"),
                    "swap_used_start_mib": telemetry.get("swap_used_start_mib"),
                    "swap_used_max_mib": telemetry.get("swap_used_max_mib"),
                    "swap_used_end_mib": telemetry.get("swap_used_end_mib"),
                    "swap_peak_delta_mib": telemetry.get("swap_peak_delta_mib"),
                }
                writer.writerow(row)
                handle.flush()
                append_result(
                    jsonl_path,
                    result_record(
                        category="rag-quality",
                        model=answer_model,
                        case_id=case["id"],
                        result_type="qualification",
                        outcome=outcome,
                        failure_kinds=failure_kinds,
                        diagnostics=diagnostics,
                        checks={
                            "retrieval": retrieval_ok,
                            "target_retrieval": evaluation["target_retrieval_ok"],
                            "all_required_support_retrieval": evaluation[
                                "all_required_support_retrieval_ok"
                            ],
                            "fact": fact_ok,
                            "language": language_ok,
                            "language_measurable": evaluation["language_measurable"],
                            "language_not_measurable": evaluation[
                                "language_not_measurable"
                            ],
                            "citation": citation_ok,
                            "abstention": abstention_ok,
                            "overall": ok,
                        },
                        metrics={
                            "target_rank": target_rank,
                            "num_predict": num_predict,
                            "answer_chars": len(content),
                            "thinking_chars": len(thinking),
                            "wall_s": wall,
                            "load_s": ns_to_s(response.get("load_duration")),
                            "mem_available_start_mib": telemetry.get(
                                "mem_available_start_mib"
                            ),
                            "mem_available_min_mib": telemetry.get(
                                "mem_available_min_mib"
                            ),
                            "mem_available_end_mib": telemetry.get(
                                "mem_available_end_mib"
                            ),
                            "mem_available_end_delta_mib": telemetry.get(
                                "mem_available_end_delta_mib"
                            ),
                            "swap_used_start_mib": telemetry.get(
                                "swap_used_start_mib"
                            ),
                            "swap_used_max_mib": telemetry.get(
                                "swap_used_max_mib"
                            ),
                            "swap_used_end_mib": telemetry.get(
                                "swap_used_end_mib"
                            ),
                            "swap_peak_delta_mib": telemetry.get(
                                "swap_peak_delta_mib"
                            ),
                            "temp_max_c": telemetry.get("temp_max_c"),
                        },
                        timestamp=iso_now(),
                        embed_model=embed_model,
                        embedding_scheme=scheme,
                        think_policy=effective_think,
                        request_options=request["options"],
                        question=case["question"],
                        target=case.get("target"),
                        top=[(round(score, 6), doc["id"]) for score, doc in selected],
                        response=content,
                        thinking=thinking,
                        problems=problems,
                        done_reason=done_reason,
                        telemetry=telemetry,
                    ),
                )
                print(
                    f"  {case['id']}: rank={target_rank if target_rank is not None else 'n/a'} "
                    f"retrieval={retrieval_ok} "
                    f"fact={fact_ok} language={evaluation['language_status']}/{language_ok} "
                    f"citation={citation_ok} abstention={abstention_ok} outcome={outcome} "
                    f"failures={','.join(failure_kinds) or 'none'} think={effective_think}"
                )
        try:
            answer_client.ensure_unloaded(answer_model)
        except BenchmarkError as exc:
            print(f"WARNING: {exc}", file=sys.stderr)
        summary_json, summary_txt = write_result_summary(
            jsonl_path, category="rag-quality", expected_case_ids=case_ids
        )
        summary = json.loads(summary_json.read_text(encoding="utf-8"))
        incomplete_count = int(summary.get("qualification_counts", {}).get("incomplete", 0))
        quality_fail_count = int(summary.get("qualification_counts", {}).get("quality-fail", 0))
        print(
            f"\nRAG quality acceptance: {passed}/{len(cases)} passed; "
            f"{incomplete_count} incomplete"
        )
        print_result_paths(paths, summary_txt)
        if summary.get("structure") == "fail":
            return 2
        if quality_fail_count:
            return 3
        if incomplete_count:
            return 4
        return 0
    finally:
        restoration_errors: list[str] = []
        restored_answer: list[str] | None = None
        restored_embed: list[str] | None = None
        try:
            restored_answer = answer_client.restore_residency(initial_answer_residency)
        except BenchmarkError as exc:
            restoration_errors.append(f"main Ollama: {exc}")
        if embed_client.base_url == answer_client.base_url:
            restored_embed = restored_answer
        else:
            try:
                restored_embed = embed_client.restore_residency(initial_embed_residency)
            except BenchmarkError as exc:
                restoration_errors.append(f"embedding Ollama: {exc}")
        if paths is not None and paths.meta_json.exists():
            meta = json.loads(paths.meta_json.read_text(encoding="utf-8"))
            meta["residency"] = {
                "main_initial": list(initial_answer_residency),
                "main_restored": restored_answer,
                "embedding_initial": list(initial_embed_residency),
                "embedding_restored": restored_embed,
                "restore_ok": not restoration_errors,
                "restore_errors": restoration_errors,
            }
            write_benchmark_metadata(paths.meta_json, meta)
        if restoration_errors:
            raise BenchmarkError(
                "RAG-quality residency restoration failed: "
                + "; ".join(restoration_errors)
            )


ADJUDICATION_SCHEMA = "bc250.evaluator-adjudication.v1"
ADJUDICATION_CLASSES = ("pass", "quality-fail", "incomplete")
ADJUDICATION_VERDICTS = ("AGREE_NEW", "AGREE_OLD", "NEITHER")
ADJUDICATION_CAUSES = ("EVALUATOR", "GOLD", "AMBIGUOUS")
ADJUDICATION_AREAS = (
    "field-bound-quantity", "numeric-normalization", "currency", "negation-contradiction",
    "unsupported-claim", "scope", "completion", "strict-json", "extraction-oracle", "other",
)
ADJUDICATION_FIELDS = (
    "key", "case_id", "model", "occurrence", "language", "task_class", "old_class", "new_class",
    "verdict", "corrected_class", "cause", "evaluator_area", "rationale",
)
ADJUDICATION_RATIONALE_MAX = 200


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _empty_output_dir(value: str | None, default_name: str) -> Path:
    directory = Path(value or f"{default_name}-{time.strftime('%Y%m%dT%H%M%S')}")
    if directory.exists() and any(directory.iterdir()):
        raise BenchmarkError(f"output directory must be empty: {directory}")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _prior_class(record: dict[str, Any]) -> str:
    outcome = str(record.get("outcome") or "")
    if outcome in ADJUDICATION_CLASSES:
        return outcome
    if "passed" in record:
        return "pass" if record["passed"] in (True, 1, "1", "true") else "quality-fail"
    raise BenchmarkError(f"record {record.get('case_id')!r} has neither outcome nor passed")


def rescore_records(records: list[dict[str, Any]], cases: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Score frozen responses offline with the packaged use-case evaluator. No inference."""
    occurrences: dict[tuple[str, str], int] = {}
    rows: list[dict[str, Any]] = []
    for record in records:
        case_id, model = str(record.get("case_id") or ""), str(record.get("model") or "")
        if case_id not in cases:
            raise BenchmarkError(f"frozen response references unknown case: {case_id!r}")
        if not isinstance(record.get("response"), str):
            raise BenchmarkError(f"frozen response for {case_id!r} has no response text")
        occurrence = occurrences[(case_id, model)] = occurrences.get((case_id, model), 0) + 1
        content = record["response"]
        thinking = str(record.get("thinking") or "")
        done_reason = str(record.get("done_reason") or "")
        ok, problems, _fields = usecase_acceptance(content, cases[case_id], done_reason)
        new_class = usecase_outcome(content, thinking, done_reason, ok)
        old_class = _prior_class(record)
        rows.append({
            "key": f"{case_id}|{model}|{occurrence}",
            "case_id": case_id,
            "model": model,
            "occurrence": occurrence,
            "old_class": old_class,
            "new_class": new_class,
            "changed": old_class != new_class,
            "problems": problems,
        })
    return rows


def _load_change_keys(path: Path) -> set[str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    keys: set[str] = set()
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, str) and item.count("|") == 2:
            keys.add(item)
        elif isinstance(item, dict) and {"case_id", "model", "occurrence"} <= item.keys():
            keys.add(f"{item['case_id']}|{item['model']}|{int(item['occurrence'])}")
        else:
            raise BenchmarkError(f"invalid expected-change entry: {item!r}")
    if not keys:
        raise BenchmarkError("expected-changes file lists no case keys")
    return keys


def benchmark_rescore(args: argparse.Namespace) -> int:
    responses, cases_path = Path(args.responses), Path(args.cases)
    records = [json.loads(line) for line in responses.read_text(encoding="utf-8").splitlines() if line.strip()]
    case_list = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = {str(case["id"]): case for case in case_list}
    first = rescore_records(records, cases)
    second = rescore_records(records, cases)
    deterministic = first == second
    out = _empty_output_dir(args.output_dir, "rescore")
    with (out / "rescore.jsonl").open("w", encoding="utf-8") as handle:
        for row in first:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    changed = {row["key"] for row in first if row["changed"]}
    expected = _load_change_keys(Path(args.expected_changes)) if args.expected_changes else None
    review = set(args.review or [])
    unknown_review = review - set(cases)
    if unknown_review:
        raise BenchmarkError("--review names unknown case ids: " + ", ".join(sorted(unknown_review)))
    ledger_keys = changed | (expected or set())
    entries = []
    for row in first:
        if row["key"] in ledger_keys or row["case_id"] in review:
            case = cases[row["case_id"]]
            entries.append({
                "key": row["key"], "case_id": row["case_id"], "model": row["model"],
                "occurrence": row["occurrence"],
                "language": str(case.get("language") or case.get("lang") or ""),
                "task_class": str(case.get("task_class") or case.get("category") or ""),
                "old_class": row["old_class"], "new_class": row["new_class"],
                "verdict": "", "corrected_class": "", "cause": "", "evaluator_area": "", "rationale": "",
            })
    source = {"responses_sha256": _sha256_file(responses), "cases_sha256": _sha256_file(cases_path),
              "evaluator": "category-benchmark usecase_acceptance"}
    (out / "ledger-template.json").write_text(json.dumps(
        {"schema": ADJUDICATION_SCHEMA, "source": source, "entries": entries}, ensure_ascii=False, indent=2
    ) + "\n", encoding="utf-8")
    transitions: dict[str, int] = {}
    for row in first:
        if row["changed"]:
            name = f"{row['old_class']}->{row['new_class']}"
            transitions[name] = transitions.get(name, 0) + 1
    summary = {
        "schema": "bc250.evaluator-rescore.v1", "source": source, "records": len(first),
        "deterministic": deterministic, "changed": len(changed), "transitions": transitions,
        "expected_changes": None if expected is None else {
            "expected": len(expected),
            "missing": sorted(expected - changed),
            "extra": sorted(changed - expected),
            "match": expected == changed,
        },
        "ledger_entries": len(entries),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Rescored {len(first)} frozen responses; deterministic={deterministic}; changed={len(changed)}")
    if expected is not None:
        print(f"Expected changes: {len(expected)}; missing={len(expected - changed)}; extra={len(changed - expected)}")
    print(f"Ledger template: {out / 'ledger-template.json'} ({len(entries)} entries)")
    if not deterministic:
        print("ERROR: evaluator is not deterministic on identical input.", file=sys.stderr)
        return 5
    if expected is not None and expected != changed:
        return 3
    return 0


def validate_adjudication_ledger(ledger: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    """Return (errors, entries). Rejects unknown fields so no corpus text can ride along."""
    errors: list[str] = []
    if ledger.get("schema") != ADJUDICATION_SCHEMA:
        errors.append(f"schema must be {ADJUDICATION_SCHEMA}")
    entries = ledger.get("entries")
    if not isinstance(entries, list) or not entries:
        return errors + ["entries must be a non-empty list"], []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        where = f"entry {index}"
        if not isinstance(entry, dict):
            errors.append(f"{where}: not an object")
            continue
        where = f"entry {entry.get('key', index)}"
        extra = set(entry) - set(ADJUDICATION_FIELDS)
        missing = set(ADJUDICATION_FIELDS) - set(entry)
        if extra:
            errors.append(f"{where}: unknown fields {sorted(extra)}")
        if missing:
            errors.append(f"{where}: missing fields {sorted(missing)}")
            continue
        if entry["key"] in seen:
            errors.append(f"{where}: duplicate key")
        seen.add(entry["key"])
        verdict, cause, area = entry["verdict"], entry["cause"], entry["evaluator_area"]
        rationale = entry["rationale"]
        if verdict not in ("", *ADJUDICATION_VERDICTS):
            errors.append(f"{where}: invalid verdict {verdict!r}")
        if verdict == "NEITHER" and entry["corrected_class"] not in ADJUDICATION_CLASSES:
            errors.append(f"{where}: NEITHER needs corrected_class in {ADJUDICATION_CLASSES}")
        if verdict != "NEITHER" and entry["corrected_class"]:
            errors.append(f"{where}: corrected_class only allowed with NEITHER")
        if verdict in ("AGREE_OLD", "NEITHER") and cause not in ADJUDICATION_CAUSES:
            errors.append(f"{where}: disagreement needs cause in {ADJUDICATION_CAUSES}")
        if cause and cause not in ADJUDICATION_CAUSES:
            errors.append(f"{where}: invalid cause {cause!r}")
        if cause == "EVALUATOR" and area not in ADJUDICATION_AREAS:
            errors.append(f"{where}: EVALUATOR cause needs evaluator_area in {ADJUDICATION_AREAS}")
        if area and area not in ADJUDICATION_AREAS:
            errors.append(f"{where}: invalid evaluator_area {area!r}")
        if not isinstance(rationale, str) or "\n" in rationale or len(rationale) > ADJUDICATION_RATIONALE_MAX:
            errors.append(f"{where}: rationale must be one line of at most {ADJUDICATION_RATIONALE_MAX} characters")
        elif verdict and not rationale.strip():
            errors.append(f"{where}: adjudicated entry needs a rationale")
    return errors, entries


def benchmark_adjudication_summary(args: argparse.Namespace) -> int:
    ledger = json.loads(Path(args.ledger).read_text(encoding="utf-8"))
    errors, entries = validate_adjudication_ledger(ledger)
    if errors:
        for error in errors:
            print(f"INVALID: {error}", file=sys.stderr)
        return 2

    def count(field: str, subset: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
        table: dict[str, dict[str, int]] = {}
        for entry in subset:
            bucket = table.setdefault(str(entry[field]) or "unknown", {})
            bucket[entry["verdict"]] = bucket.get(entry["verdict"], 0) + 1
        return table

    done = [entry for entry in entries if entry["verdict"]]
    final_classes = {
        entry["key"]: {"AGREE_NEW": entry["new_class"], "AGREE_OLD": entry["old_class"]}.get(
            entry["verdict"], entry["corrected_class"]
        )
        for entry in done
    }
    hypotheses: dict[str, list[str]] = {}
    for entry in done:
        if entry["cause"] == "EVALUATOR":
            hypotheses.setdefault(entry["evaluator_area"], []).append(entry["key"])
    verdicts = {name: sum(entry["verdict"] == name for entry in done) for name in ADJUDICATION_VERDICTS}
    summary = {
        "schema": "bc250.evaluator-adjudication-summary.v1",
        "source": ledger.get("source", {}),
        "status": "complete" if len(done) == len(entries) else "incomplete",
        "entries": len(entries), "adjudicated": len(done), "pending": [e["key"] for e in entries if not e["verdict"]],
        "verdicts": verdicts,
        "by_language": count("language", done), "by_task_class": count("task_class", done),
        "by_cause": {cause: sum(e["cause"] == cause for e in done) for cause in ADJUDICATION_CAUSES},
        "evaluator_hypotheses": dict(sorted(hypotheses.items(), key=lambda item: (-len(item[1]), item[0]))),
        "final_classes": final_classes,
    }
    out = _empty_output_dir(args.output_dir, "adjudication")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        f"Adjudication: {summary['status']} ({len(done)}/{len(entries)})",
        "Verdicts: " + ", ".join(f"{name}={value}" for name, value in verdicts.items()),
        "Causes: " + ", ".join(f"{name}={value}" for name, value in summary["by_cause"].items()),
    ]
    lines += [f"Evaluator hypothesis {area}: {len(keys)} case(s)" for area, keys in summary["evaluator_hypotheses"].items()]
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if summary["status"] == "complete" else 4


def fmt(value: Any, suffix: str) -> str:
    if value is None or value == "":
        return "n/a"
    try:
        return f"{float(value):.1f}{suffix}"
    except (TypeError, ValueError):
        return f"{value}{suffix}"


def add_common(parser: argparse.ArgumentParser, default_url: str) -> None:
    parser.add_argument(
        "models",
        nargs="*",
        help="registered model names; default discovers the category",
    )
    parser.add_argument(
        "--ollama-url", default=os.environ.get("OLLAMA_URL", default_url)
    )
    parser.add_argument(
        "--timeout", type=float, default=float(os.environ.get("REQUEST_TIMEOUT", "900"))
    )
    parser.add_argument("--fixture", help="override packaged fixture/manifest")
    parser.add_argument("--output-dir", help="result directory; must be empty")


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="bc250 advanced benchmark",
        description="Category-specific BC-250 benchmark suites for the package-pinned Ollama runtime.",
    )
    sub = parser.add_subparsers(dest="category", required=True)
    emb = sub.add_parser(
        "embeddings", help="multilingual retrieval quality + throughput"
    )
    add_common(emb, "http://127.0.0.1:11437")
    emb.add_argument(
        "--repeats", type=int, default=int(os.environ.get("EMBED_REPEATS", "2"))
    )
    task = sub.add_parser(
        "task", help="package-pinned Open WebUI title/tag/query tasks"
    )
    add_common(task, "http://127.0.0.1:11435")
    agent = sub.add_parser(
        "agent", help="coding/agent static contract acceptance + runtime"
    )
    add_common(agent, "http://127.0.0.1:11436")
    ocr = sub.add_parser(
        "ocr", help="office OCR accuracy + runtime on packaged fixtures"
    )
    add_common(ocr, "http://127.0.0.1:11434")
    usecase = sub.add_parser(
        "usecase", help="one role-defining acceptance case per production model"
    )
    add_common(usecase, "http://127.0.0.1:11434")
    usecase.add_argument(
        "--system-prompts",
        help=(
            "DEC-058 A/B: candidate file (bc250.prompt-candidates.v1); send each matching model's candidate "
            "as the system message instead of its Modelfile SYSTEM. Never changes production roles."
        ),
    )
    rescore = sub.add_parser(
        "rescore", help="offline: rescore frozen use-case responses with the packaged evaluator (no inference)"
    )
    rescore.add_argument("--responses", required=True, help="frozen results JSONL (case_id, model, response, done_reason)")
    rescore.add_argument("--cases", required=True, help="case fixture the responses were generated from")
    rescore.add_argument("--expected-changes", help="JSON list of recorded change keys CASE|MODEL|N to reproduce")
    rescore.add_argument("--review", action="append", help="also add every occurrence of CASE_ID to the ledger")
    rescore.add_argument("--output-dir", help="result directory; must be empty")
    adjudication = sub.add_parser(
        "adjudication-summary", help="offline: validate a filled adjudication ledger and summarize it"
    )
    adjudication.add_argument("--ledger", required=True)
    adjudication.add_argument("--output-dir", help="result directory; must be empty")
    usecase.add_argument(
        "--json-mode",
        choices=USECASE_JSON_MODES,
        default="off",
        help=(
            "F-010 research arm for strict_json cases only: off (production request), "
            "json (Ollama format=json) or schema (case json_schema, else derived from "
            "required_json_keys). Never changes production roles."
        ),
    )
    translation = sub.add_parser(
        "translation", help="DE/FR office translation acceptance"
    )
    add_common(translation, "http://127.0.0.1:11434")
    translation.add_argument(
        "--think",
        choices=("auto", "true", "false"),
        default=os.environ.get("TRANSLATION_THINK", "auto"),
        help="translation reasoning policy: runtime default, force on, or force off",
    )
    rag = sub.add_parser(
        "rag-cycle",
        help="measure dedicated embedding activity while the main answer model stays resident",
    )
    add_common(rag, "http://127.0.0.1:11434")
    rag.add_argument(
        "--embedding-ollama-url",
        default=os.environ.get("EMBEDDING_OLLAMA_URL", "http://127.0.0.1:11437"),
    )
    rag_quality = sub.add_parser(
        "rag-quality", help="embedding retrieval plus grounded-answer acceptance"
    )
    add_common(rag_quality, "http://127.0.0.1:11434")
    rag_quality.add_argument(
        "--embedding-ollama-url",
        default=os.environ.get("EMBEDDING_OLLAMA_URL", "http://127.0.0.1:11437"),
    )
    rag_quality.add_argument(
        "--think", choices=("auto", "true", "false"), default="auto"
    )
    args = parser.parse_args()

    if args.category == "embeddings":
        return benchmark_embeddings(args)
    if args.category == "task":
        return benchmark_task(args)
    if args.category == "agent":
        return benchmark_agent(args)
    if args.category == "ocr":
        return benchmark_ocr(args)
    if args.category == "usecase":
        return benchmark_usecase(args)
    if args.category == "rescore":
        return benchmark_rescore(args)
    if args.category == "adjudication-summary":
        return benchmark_adjudication_summary(args)
    if args.category == "translation":
        return benchmark_translation(args)
    if args.category == "rag-cycle":
        return benchmark_rag_cycle(args)
    if args.category == "rag-quality":
        return benchmark_rag_quality(args)
    return 2


def entrypoint() -> int:
    try:
        return main()
    except KeyboardInterrupt as exc:
        finalize_active_infrastructure_failure(exc, failure_kind="interrupted")
        print("ERROR: benchmark interrupted.", file=sys.stderr)
        return 130
    except (BenchmarkError, OSError, json.JSONDecodeError) as exc:
        finalize_active_infrastructure_failure(exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entrypoint())
