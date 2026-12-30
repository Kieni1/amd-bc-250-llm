#!/usr/bin/env python3
"""Explicit Open WebUI RAG/tuning benchmarks with verified restoration."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

from benchmark_common import (
    STANDARD_OLLAMA_VERSION,
    BenchmarkError,
    OllamaClient,
    append_result,
    benchmark_fixture_path,
    benchmark_metadata,
    finalize_active_infrastructure_failure,
    finalize_benchmark_metadata,
    fixture_metadata,
    normalize_words,
    prepare_result_dir,
    result_record,
    semantic_identifier_equivalent,
    semantic_invoice_identifiers,
    translation_completion_state,
    translation_modality_mismatch,
    translation_preservation_ok,
    write_benchmark_metadata,
    write_result_summary,
)

DEFAULT_TIMEOUT = 900.0
DEFAULT_OWUI_URL = "http://127.0.0.1:3000"
DEFAULT_MAIN_URL = "http://127.0.0.1:11434"
DEFAULT_EMBED_URL = "http://127.0.0.1:11437"
SYSCTX_DROPIN = Path(
    "/etc/containers/systemd/open-webui.container.d/95-bc250-owui-benchmark.conf"
)


def simple_meta(paths: Any, category: str, **fields: Any) -> None:
    model = str(fields.get("model") or "")
    model_runtime_url = str(fields.get("model_runtime_url") or DEFAULT_MAIN_URL)
    options = {key: value for key, value in fields.items() if key != "model_runtime_url"}
    models: list[dict[str, Any]] = []
    runtimes: list[dict[str, Any]] = [
        {"kind": "open-webui", "url": str(fields.get("url") or DEFAULT_OWUI_URL)}
    ]
    if model:
        try:
            timeout = float(fields.get("request_timeout_s") or DEFAULT_TIMEOUT)
            ollama = OllamaClient(model_runtime_url, timeout)
            version = ollama.version()
            models.append(
                {
                    "model": model,
                    "digest": ollama.digest(model),
                    "runtime_url": ollama.base_url,
                }
            )
            runtimes.append(
                {
                    "kind": "ollama",
                    "url": ollama.base_url,
                    "version": version,
                    "package_standard_version": STANDARD_OLLAMA_VERSION,
                }
            )
        except BenchmarkError:
            models.append(
                {"model": model, "digest": "", "runtime_url": model_runtime_url}
            )
    fixtures = [
        Path(value)
        for key, value in fields.items()
        if key.endswith("_fixture") and value
    ]
    write_benchmark_metadata(
        paths.meta_json,
        benchmark_metadata(
            category,
            benchmark_version="8.0",
            models=models,
            fixtures=fixture_metadata(*fixtures),
            options=options,
            runtimes=runtimes,
        ),
    )


def finish(paths: Any, category: str) -> None:
    _summary_json, summary_txt = write_result_summary(paths.results_jsonl, category=category)
    finalize_benchmark_metadata(paths.meta_json)
    print(
        f"Result directory: {paths.root}\nCanonical: {paths.results_jsonl}\n"
        f"Summary: {summary_txt}"
    )

class Failure(RuntimeError):
    pass


class RestorationFailure(Failure):
    """Temporary application state could not be proven restored/removed."""


class JsonClient:
    def __init__(self, base: str, token: str | None = None, timeout: float = DEFAULT_TIMEOUT):
        self.base = base.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, method: str, path: str, payload: Any | None = None) -> Any:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise Failure(f"{method} {path}: HTTP {exc.code}: {detail}") from exc
        except OSError as exc:
            raise Failure(f"{method} {path}: {exc}") from exc
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise Failure(f"{method} {path}: non-JSON response") from exc

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, payload: Any) -> Any:
        return self.request("POST", path, payload)

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)


def token_from(path: str) -> str:
    token_path = Path(path).expanduser()
    if token_path.is_symlink():
        raise Failure(f"Open WebUI API key file must not be a symlink: {token_path}")
    try:
        info = token_path.stat()
    except OSError as exc:
        raise Failure(f"cannot stat Open WebUI API key file {token_path}: {exc}") from exc
    if not stat.S_ISREG(info.st_mode):
        raise Failure(f"Open WebUI API key file must be a regular file: {token_path}")
    if info.st_mode & 0o077:
        raise Failure(
            f"Open WebUI API key file must not be group/world accessible: {token_path} "
            f"(mode {stat.S_IMODE(info.st_mode):04o})"
        )
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise Failure(f"cannot read Open WebUI API key file {token_path}: {exc}") from exc
    if not token:
        raise Failure(f"Open WebUI API key file is empty: {token_path}")
    return token


def owui_client(args: argparse.Namespace) -> JsonClient:
    return JsonClient(args.url, token_from(args.token_file), timeout=args.timeout)


def require_object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise Failure(f"{context}: expected JSON object")
    return value


def require_list(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise Failure(f"{context}: expected JSON list")
    return value


def normalized_model_id(value: str) -> str:
    return value.strip().removesuffix(":latest")


def active_owui_model_map(client: JsonClient) -> dict[str, str]:
    """Return only the active preset -> base-model mapping needed by benchmarks."""
    exported = require_list(
        client.get("/api/v1/models/all"),
        "Open WebUI saved models",
    )
    mapping: dict[str, str] = {}
    for item in exported:
        if not isinstance(item, dict) or item.get("is_active") is not True:
            continue
        preset_id = str(item.get("id") or "").strip()
        base_model = str(item.get("base_model_id") or "").strip()
        if preset_id and base_model:
            mapping[preset_id] = base_model
    return mapping


def resolve_owui_model(client: JsonClient, requested: str) -> tuple[str, str, dict[str, str]]:
    """Resolve an active Open WebUI preset before creating benchmark state.

    Exact active preset IDs win. A raw Ollama base model may resolve to one active
    preset, but ambiguous or absent mappings fail before any upload/KB mutation.
    """
    mapping = active_owui_model_map(client)
    requested_normalized = normalized_model_id(requested)

    for preset_id, base_model in mapping.items():
        if preset_id == requested:
            return preset_id, base_model, mapping

    matches = sorted(
        preset_id
        for preset_id, base_model in mapping.items()
        if normalized_model_id(base_model) == requested_normalized
    )
    if len(matches) == 1:
        preset_id = matches[0]
        return preset_id, mapping[preset_id], mapping
    if len(matches) > 1:
        raise Failure(
            "Open WebUI model selection is ambiguous for "
            f"{requested!r}; matching active presets: {', '.join(matches)}"
        )

    valid = ", ".join(sorted(mapping)) or "(none)"
    raise Failure(
        f"Open WebUI exposes no active preset for {requested!r}; "
        f"valid active preset IDs: {valid}"
    )


def embedding_config(data: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "RAG_EMBEDDING_ENGINE",
        "RAG_EMBEDDING_MODEL",
        "RAG_EMBEDDING_BATCH_SIZE",
        "ENABLE_ASYNC_EMBEDDING",
        "RAG_EMBEDDING_CONCURRENT_REQUESTS",
        "RAG_EMBEDDING_QUERY_PREFIX",
        "RAG_EMBEDDING_CONTENT_PREFIX",
        "ollama_config",
    )
    return {key: data.get(key) for key in keys}


def rag_config(data: dict[str, Any]) -> dict[str, Any]:
    return {"CHUNK_MIN_SIZE_TARGET": data.get("CHUNK_MIN_SIZE_TARGET")}


def multipart_upload(client: JsonClient, path: Path, knowledge_id: str) -> dict[str, Any]:
    content = path.read_bytes()
    metadata = json.dumps(
        {"knowledge_id": knowledge_id, "file_hash": hashlib.sha256(content).hexdigest()}
    )
    boundary = "----bc250-bench-" + uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "text/markdown"
    body = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"'
            f"\r\n\r\n{metadata}\r\n"
        ).encode()
        + (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
            f'filename="{path.name}"\r\nContent-Type: {mime}\r\n\r\n'
        ).encode()
        + content
        + f"\r\n--{boundary}--\r\n".encode()
    )
    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "application/json",
        "Authorization": f"Bearer {client.token}",
    }
    req = urllib.request.Request(
        client.base + "/api/v1/files/?process=true&process_in_background=false",
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=client.timeout) as response:
            result = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise Failure(f"upload: HTTP {exc.code}: {detail}") from exc
    result = require_object(result, "Open WebUI upload")
    file_id = result.get("id")
    if not file_id:
        raise Failure("upload returned no file id")
    status = require_object(
        client.get(f"/api/v1/files/{file_id}/process/status"),
        "Open WebUI file processing status",
    )
    if status.get("status") != "completed":
        raise Failure(f"file processing status={status!r}")
    return result


def create_kb(client: JsonClient, name: str) -> dict[str, Any]:
    kb = require_object(
        client.post(
            "/api/v1/knowledge/create",
            {
                "name": name,
                "description": (
                    "Temporary BC-250 benchmark knowledge base; safe to delete."
                ),
            },
        ),
        "Open WebUI knowledge create",
    )
    if not kb.get("id"):
        raise Failure("knowledge create returned no id")
    return kb


def _is_not_found(exc: Failure) -> bool:
    return "HTTP 404" in str(exc)


def knowledge_present(client: JsonClient, name: str, kb_id: str) -> bool:
    result = require_object(
        client.get(f"/api/v1/knowledge/search?query={quote(name)}&page=1"),
        "Open WebUI knowledge search",
    )
    items = result.get("items", [])
    if not isinstance(items, list):
        raise Failure("Open WebUI knowledge search: invalid items")
    return any(
        isinstance(item, dict) and str(item.get("id") or "") == kb_id
        for item in items
    )


def file_present(client: JsonClient, file_id: str) -> bool:
    try:
        client.get(f"/api/v1/files/{file_id}/process/status")
    except Failure as exc:
        if _is_not_found(exc):
            return False
        raise
    return True


def cleanup_kb(
    client: JsonClient,
    kb_id: str | None,
    file_id: str | None,
    kb_name: str | None = None,
) -> None:
    """Delete temporary OWUI state and prove it disappeared."""
    failures: list[str] = []
    if kb_id:
        try:
            client.delete(f"/api/v1/knowledge/{kb_id}/delete")
            if kb_name:
                for _ in range(5):
                    if not knowledge_present(client, kb_name, kb_id):
                        break
                    time.sleep(0.2)
                else:
                    failures.append(f"knowledge {kb_id} still present after delete")
        except Failure as exc:
            failures.append(str(exc))
    if file_id:
        try:
            client.delete(f"/api/v1/files/{file_id}")
            for _ in range(5):
                if not file_present(client, file_id):
                    break
                time.sleep(0.2)
            else:
                failures.append(f"file {file_id} still present after delete")
        except Failure as exc:
            failures.append(str(exc))
    if failures:
        raise RestorationFailure(
            "temporary Open WebUI cleanup failed: " + "; ".join(failures)
        )


def restore_config(
    client: JsonClient,
    paths: Any,
    category: str,
    model: str,
    endpoint: str,
    payload: dict[str, Any],
    read_endpoint: str,
    extractor: Callable[[dict[str, Any]], dict[str, Any]],
) -> bool:
    """Restore one OWUI config object and verify it by readback."""
    try:
        client.post(endpoint, payload)
        restored = extractor(
            require_object(client.get(read_endpoint), f"{category} restoration readback")
        )
        if restored != payload:
            raise Failure(
                f"{category} restoration mismatch: expected={payload!r} actual={restored!r}"
            )
    except Failure as exc:
        append_result(
            paths.results_jsonl,
            result_record(
                category=category,
                model=model,
                case_id="restoration",
                result_type="measurement",
                outcome="infra-fail",
                failure_kinds=["restoration"],
                error=str(exc),
            ),
        )
        return False
    return True


def chat(
    client: JsonClient,
    model: str,
    kb_id: str,
    messages: list[dict[str, str]],
) -> dict[str, Any]:
    return client.post(
        "/api/chat/completions",
        {
            "model": model,
            "messages": messages,
            "files": [{"type": "collection", "id": kb_id, "status": "processed"}],
            "stream": False,
            "background_tasks": {
                "title_generation": False,
                "tags_generation": False,
                "follow_up_generation": False,
            },
        },
    )


def response_finish_reason(result: dict[str, Any]) -> str:
    """Read the model's generation stop reason from the raw completions API."""
    choices = result.get("choices") if isinstance(result, dict) else None
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return ""
    return str(choices[0].get("finish_reason") or "").lower()


def response_text(result: dict[str, Any]) -> str:
    choices = result.get("choices") if isinstance(result, dict) else None
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0] if isinstance(choices[0], dict) else {}
    message = first.get("message") if isinstance(first.get("message"), dict) else {}
    return str(message.get("content") or "")


def plain_chat(client: JsonClient, model: str, text: str) -> dict[str, Any]:
    """Send one normal chat request through the selected Open WebUI role."""
    return client.post(
        "/api/chat/completions",
        {
            "model": model,
            "messages": [{"role": "user", "content": text}],
            "stream": False,
            "background_tasks": {
                "title_generation": False,
                "tags_generation": False,
                "follow_up_generation": False,
            },
        },
    )


def completed_response_text(result: dict[str, Any]) -> str:
    """Return the final assistant text from Open WebUI's completed-chat payload."""
    messages = result.get("messages") if isinstance(result, dict) else None
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "assistant":
            content = str(message.get("content") or "")
            rendered = "".join(
                part.get("text") or "" for item in message.get("output") or []
                if isinstance(item, dict) and item.get("type") == "message"
                for part in item.get("content") or []
                if isinstance(part, dict) and part.get("type") == "output_text"
            )
            if not rendered or rendered != content:
                raise Failure("Open WebUI finalized content and displayed output differ or are missing")
            return rendered
    return ""


def finalized_plain_chat(
    client: JsonClient, model: str, text: str
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Run a role request and the stable Open WebUI outlet/finalization path.

    Tagged Open WebUI releases do not rewrite the direct /api/chat/completions
    HTTP response with outlet-filter changes. /api/chat/completed is therefore
    part of product-path qualification whenever the role owns a post-generation
    integrity filter.
    """
    raw = plain_chat(client, model, text)
    raw_content = response_text(raw)
    if not raw_content:
        raise Failure("Open WebUI chat completion returned no assistant content")
    message_id = str(uuid.uuid4())
    # Preserve a provider envelope if present. Otherwise exercise the same
    # output_text representation used by an OWUI saved chat.
    choice = raw["choices"][0]
    output = raw.get("output") or choice["message"].get("output") or [
        {"type": "message", "role": "assistant", "status": "completed",
         "content": [{"type": "output_text", "text": raw_content}]}
    ]
    completed = require_object(
        client.post(
            "/api/chat/completed",
            {
                "model": model,
                "messages": [
                    {"role": "user", "content": text},
                    {"role": "assistant", "id": message_id, "content": raw_content,
                     "output": output, "finish_reason": response_finish_reason(raw),
                     "usage": raw.get("usage") or choice["message"].get("usage") or {}},
                ],
                "id": message_id,
                "chat_id": "",
                "session_id": "",
            },
        ),
        "Open WebUI completed-chat response",
    )
    final_content = completed_response_text(completed)
    if not final_content:
        raise Failure("Open WebUI completed-chat response returned no assistant content")
    return raw, completed, final_content


def translation_acceptance_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).translate(
        str.maketrans({"‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-"})
    )
    normalized = re.sub(
        r"(?<!\w)([*_]{1,3})(?=\w)(.+?)(?<=\w)\1(?!\w)", r"\2", normalized
    )
    normalized = re.sub(r"(?<=\d)[\s.,'’](?=\d)", "", normalized)
    return " ".join(normalized.casefold().split())


def owui_translation_modality_detail(case: dict[str, Any], content: str) -> str | None:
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


def owui_translation_checks(content: str, case: dict[str, Any]) -> tuple[bool, list[str]]:
    folded = translation_acceptance_text(content)
    required_ok = all(
        translation_acceptance_text(term) in folded for term in case.get("required", [])
    )
    choices = case.get("required_any", [])
    if choices:
        required_ok = required_ok and any(
            translation_acceptance_text(term) in folded for term in choices
        )
    for raw_group in case.get("required_any_groups", []):
        if not isinstance(raw_group, list) or not raw_group:
            required_ok = False
            continue
        required_ok = required_ok and any(
            translation_acceptance_text(term) in folded for term in raw_group
        )
    forbidden_ok = not any(
        translation_acceptance_text(term) in folded for term in case.get("forbidden", [])
    )
    preserved_ok = translation_preservation_ok(
        str(case.get("input") or ""),
        content,
        preserve=case.get("preserve", []),
        numeric_values=case.get("numeric_values", []),
        normalize=translation_acceptance_text,
    )
    meaningful_ok = len(normalize_words(content)) >= int(case.get("min_words", 6))
    modality_case = (
        str(case.get("semantic_contract") or "").casefold() == "modality"
        or "modality" in str(case.get("id") or "").casefold()
    )
    semantic_detail = owui_translation_modality_detail(case, content)
    failures: list[str] = []
    if not content.strip():
        failures.append("empty-output")
    if not required_ok or semantic_detail is not None:
        failures.append("modality" if modality_case else "semantic")
    elif not meaningful_ok:
        failures.append("semantic")
    if not forbidden_ok:
        failures.append("modality" if modality_case else "source-leakage")
    if not preserved_ok:
        failures.append("preservation")
    failures = list(dict.fromkeys(failures))
    return not failures, failures


def translation_withheld(content: str) -> bool:
    """Return whether the product integrity outlet intentionally withheld output."""
    return content.strip().startswith(
        "Translation withheld: BC-250 detected a possible translation integrity mismatch"
    )


def usage_row(result: dict[str, Any]) -> dict[str, Any]:
    usage = result.get("usage") if isinstance(result, dict) else {}
    if not isinstance(usage, dict):
        usage = {}
    keys = (
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "prompt_token/s",
        "response_token/s",
        "total_duration",
        "load_duration",
        "prompt_eval_count",
        "prompt_eval_duration",
        "eval_count",
        "eval_duration",
    )
    return {key: usage.get(key) for key in keys}


def source_meta(result: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(result, dict):
        return {}
    keys = ("sources", "citations", "context_chunks_with_source", "context")
    return {key: result[key] for key in keys if result.get(key)}


def make_batch_doc(path: Path) -> None:
    parts = ["# BC-250 embedding batch fixture\n"]
    for index in range(1, 181):
        parts.append(
            f"## Record {index}\nContract BAT-{index:04d} belongs to Department "
            f"{index % 11}, has a payment deadline of {10 + index % 20} days, amount "
            f"CHF {1000 + index * 7}.00, and procedure code PROC-{index % 17:02d}. "
            "This paragraph exists to create realistic local embedding work without "
            "external downloads.\n"
        )
    path.write_text("\n".join(parts), encoding="utf-8")


def make_chunk_doc(path: Path) -> None:
    path.write_text(
        """# Office handbook

## Zurich lease
The current Zurich lease reference is ZH-CURRENT-7721. The notice period is six months.

## Archive note
The archived Zurich lease reference ZH-OLD-6610 is superseded and must not be used for current notices.

## Invoice 2026-0441
Invoice reference INV-2026-0441 is CHF 18,740.00 and is due within 30 days.

## Invoice 2026-0447
Invoice reference INV-2026-0447 is CHF 18,470.00 and is due within 14 days.

## Procurement
Purchase order PO-88217 requires two approvals above CHF 25,000.

## Privacy
Confidential personnel documents may not be copied to public collections.
""",
        encoding="utf-8",
    )


def make_sysctx_doc(path: Path) -> None:
    filler = " ".join(
        ["The operational appendix contains stable office wording for cache measurement."]
        * 350
    )
    path.write_text(
        "# Contract cache fixture\n\n"
        "The active contract reference is CACHE-ZH-9917. The notice period is six months. "
        "The payment deadline is 30 days. The responsible unit is Facility Operations. "
        "The archived reference CACHE-ZH-1204 must not be used.\n\n"
        f"## Stable appendix\n{filler}\n",
        encoding="utf-8",
    )


def rag_turns() -> list[tuple[str, list[str]]]:
    return [
        (
            (
                "According to the document, what are the active contract reference and notice "
                "period? Answer briefly with a citation."
            ),
            ["CACHE-ZH-9917", "six"],
        ),
        (
            (
                "And what is the payment deadline and responsible unit? Answer briefly with a "
                "citation."
            ),
            ["30", "Facility Operations"],
        ),
        (
            "Repeat only the active reference and payment deadline, with a citation.",
            ["CACHE-ZH-9917", "30"],
        ),
    ]


def rag_fact(value, text):
    pattern = {"six": r"(?:six|6)\s+months", "30": r"30\s+days"}.get(value, re.escape(value))
    return bool(re.search(r"(?<![\w-])(?<!\d[.,])" + pattern + r"(?![\w-])", text, re.IGNORECASE))


def cited_evidence(result, text, file_id, required):
    sources = result.get("sources") or result.get("citations")
    if not isinstance(sources, list) or not file_id:
        return False
    references = re.findall(r"\[(\d+)(?:#(\d+))?\]", text)
    evidence = []
    for number, paragraph in references:
        if not 1 <= int(number) <= len(sources):
            return False
        row = sources[int(number) - 1]
        if not isinstance(row, dict):
            return False
        passages, metadata = row.get("document"), row.get("metadata")
        if not isinstance(passages, list) or not isinstance(metadata, list) or len(passages) != len(metadata):
            return False
        indices = [int(paragraph) - 1] if paragraph else range(len(passages))
        for i in indices:
            if not 0 <= i < len(passages) or not isinstance(metadata[i], dict) or not isinstance(passages[i], str):
                return False
            source = row.get("source") or {}
            if not isinstance(source, dict) or (metadata[i].get("file_id") or source.get("id")) != file_id:
                return False
            evidence.append(passages[i])
    return all(any(rag_fact(value, passage) for passage in evidence) for value in required)


def run_owui_rag_case(
    client: JsonClient,
    paths: Any,
    model: str,
    label: str,
    category: str = "owui-rag",
    result_type: str = "qualification",
) -> int:
    document = paths.fixtures_dir / f"rag-{label}.md"
    make_sysctx_doc(document)
    kb_id = file_id = None
    kb_name = f"BC250 benchmark {label} {uuid.uuid4().hex[:8]}"
    failures = 0
    try:
        kb = create_kb(client, kb_name)
        kb_id = str(kb["id"])
        uploaded = multipart_upload(client, document, kb_id)
        file_id = str(uploaded["id"])
        messages: list[dict[str, str]] = []
        for index, (question, required) in enumerate(rag_turns(), start=1):
            messages.append({"role": "user", "content": question})
            started = time.monotonic()
            result = chat(client, model, kb_id, messages)
            wall = time.monotonic() - started
            text = response_text(result)
            fact_ok = all(rag_fact(value, text) for value in required)
            source_ok = cited_evidence(result, text, file_id, required)
            archive_leak = "cache-zh-1204" in text.casefold()
            completed = response_finish_reason(result) == "stop"
            ok = fact_ok and source_ok and not archive_leak and completed
            failures += int(not ok)
            failure_kinds: list[str] = []
            if not completed:
                failure_kinds.append("incomplete")
            if not fact_ok:
                failure_kinds.append("answer")
            if not source_ok:
                failure_kinds.append("citation")
            if archive_leak:
                failure_kinds.append("source-leakage")
            append_result(
                paths.results_jsonl,
                result_record(
                    category=category,
                    model=model,
                    case_id=f"{label}-turn-{index}",
                    result_type=result_type,
                    outcome="pass" if ok else "quality-fail",
                    failure_kinds=failure_kinds,
                    checks={
                        "answer": fact_ok,
                        "citation": source_ok,
                        "no_archive_leak": not archive_leak,
                        "complete": completed,
                    },
                    metrics={"wall_s": wall, **usage_row(result)},
                    setting=label,
                    required=required,
                    response=text,
                    source_meta=source_meta(result),
                ),
            )
            messages.append({"role": "assistant", "content": text})
    finally:
        cleanup_kb(client, kb_id, file_id, kb_name)
    return failures


def cmd_owui_translation(args: argparse.Namespace) -> int:
    """Qualify the packaged production translation roles through Open WebUI."""
    fixture = benchmark_fixture_path("translation-office.json")
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    paths = prepare_result_dir("owui-translation", args.output_dir)
    client = owui_client(args)
    base_model = "prod-translate-gemma4-sub-e4b-17s-q4-k-xl"
    roles = {
        ("de", "fr"): "bc250-office-translation-de-fr",
        ("fr", "de"): "bc250-office-translation-fr-de",
    }
    simple_meta(
        paths,
        "owui-translation",
        url=args.url,
        model=base_model,
        translation_fixture=str(fixture),
        production_roles={"de-fr": roles[("de", "fr")], "fr-de": roles[("fr", "de")]},
        max_tokens_contract=2048,
        think_policy="omitted",
        request_timeout_s=getattr(args, "timeout", DEFAULT_TIMEOUT),
    )
    shutil.copy2(fixture, paths.fixtures_dir / fixture.name)
    failures = 0
    delivered_ok = withheld_bad = withheld_good = 0
    try:
        for case in cases:
            direction = (str(case["source_language"]), str(case["target_language"]))
            role = roles.get(direction)
            if role is None:
                raise Failure(f"unsupported packaged translation direction: {direction!r}")
            started = time.monotonic()
            result, completed, content = finalized_plain_chat(
                client, role, str(case["input"])
            )
            wall = time.monotonic() - started
            raw_content = response_text(result)
            finish_reason = response_finish_reason(result)
            completion = translation_completion_state(finish_reason)
            usage = result.get("usage") or {}
            if any(isinstance(usage.get(key), (int, float)) and usage[key] >= 2048
                   for key in ("completion_tokens", "output_tokens", "eval_count")):
                completion = "truncated"
            completion_failure = {"truncated": "truncated-output", "unverified": "unverified-completion"}.get(completion)
            raw_ok, raw_failure_kinds = owui_translation_checks(raw_content, case)
            if completion_failure:
                raw_ok = False
                raw_failure_kinds = list(dict.fromkeys([*raw_failure_kinds, completion_failure]))
            final_ok, final_failure_kinds = owui_translation_checks(content, case)
            raw_semantic_detail = owui_translation_modality_detail(case, raw_content)
            withheld = translation_withheld(content)
            final_semantic_detail = (
                None if withheld else owui_translation_modality_detail(case, content)
            )

            if withheld and not raw_ok:
                # The raw model produced a protected integrity failure and the
                # product outlet blocked delivery. That is a product-path PASS,
                # while the raw-model defect remains explicit evidence.
                ok = True
                failure_kinds: list[str] = []
                guard_outcome = "pass-withheld"
                delivered_translation = False
            elif withheld:
                # Withholding a translation that already satisfies the benchmark
                # contract is an over-blocking product defect.
                ok = False
                failure_kinds = ["guard-false-positive"]
                guard_outcome = "quality-fail-overblocked"
                delivered_translation = False
            else:
                ok = final_ok
                failure_kinds = final_failure_kinds
                guard_outcome = "not-triggered"
                delivered_translation = True

            if completion_failure:
                ok = False
                failure_kinds = list(dict.fromkeys([*failure_kinds, completion_failure]))
                guard_outcome = (
                    "quality-fail-truncated" if completion == "truncated" else "quality-fail-unverified-completion"
                )
            delivered_ok += int(delivered_translation and ok)
            withheld_bad += int(withheld and not raw_ok)
            withheld_good += int(withheld and raw_ok)
            failures += int(not ok)
            append_result(
                paths.results_jsonl,
                result_record(
                    category="owui-translation",
                    model=role,
                    case_id=str(case["id"]),
                    result_type="qualification",
                    outcome="pass" if ok else "quality-fail",
                    failure_kinds=failure_kinds,
                    checks={
                        "semantic": "semantic" not in failure_kinds,
                        "modality": "modality" not in failure_kinds,
                        "preservation": "preservation" not in failure_kinds,
                        "source_leakage": "source-leakage" not in failure_kinds,
                        "product_integrity_guard": guard_outcome != "quality-fail-overblocked",
                    },
                    metrics={"wall_s": wall, **usage_row(result)},
                    source_language=case["source_language"],
                    target_language=case["target_language"],
                    response=content,
                    raw_response=raw_content,
                    raw_finish_reason=finish_reason,
                    raw_translation_outcome="pass" if raw_ok else "quality-fail",
                    raw_failure_kinds=raw_failure_kinds,
                    raw_semantic_detail=raw_semantic_detail,
                    final_semantic_detail=final_semantic_detail,
                    product_guard=guard_outcome,
                    delivered_translation=delivered_translation,
                    successful_delivery=delivered_translation and ok,
                    outlet_finalized=True,
                    completed_message_id=str(completed.get("id") or result.get("id") or ""),
                    role=role,
                ),
            )
            print(
                f"  {case['id']}: role={role} pass={ok} "
                f"raw={'pass' if raw_ok else 'quality-fail'} "
                f"guard={guard_outcome} wall={wall:.2f}s"
            )
    except Failure as exc:
        append_result(
            paths.results_jsonl,
            result_record(
                category="owui-translation",
                model=base_model,
                case_id="packaged-runtime",
                result_type="qualification",
                outcome="infra-fail",
                failure_kinds=["runtime-api"],
                error=str(exc),
            ),
        )
        finish(paths, "owui-translation")
        return 1
    delivery = {"cases": len(cases), "successful_delivery": delivered_ok,
                "withheld_failed_checks": withheld_bad, "withheld_passing_checks": withheld_good}
    (paths.root / "translation-delivery.json").write_text(json.dumps(delivery, indent=2) + "\n", encoding="utf-8")
    print(f"Translation delivery: {delivery}")
    finish(paths, "owui-translation")
    return 3 if failures else 0


def cmd_owui_rag(args: argparse.Namespace) -> int:
    paths = prepare_result_dir("owui-rag", args.output_dir)
    client = owui_client(args)
    wait_owui(args.url, timeout=300.0)
    resolved_model, base_model, preset_map = resolve_owui_model(client, args.model)
    simple_meta(
        paths,
        "owui-rag",
        url=args.url,
        model=normalized_model_id(base_model),
        requested_model=args.model,
        owui_preset=resolved_model,
        active_preset_map=preset_map,
        request_timeout_s=getattr(args, "timeout", DEFAULT_TIMEOUT),
    )
    try:
        failures = run_owui_rag_case(client, paths, resolved_model, "packaged")
    except Failure as exc:
        failure_kind = "restoration" if isinstance(exc, RestorationFailure) else "runtime-api"
        append_result(
            paths.results_jsonl,
            result_record(
                category="owui-rag",
                model=resolved_model,
                case_id="packaged-runtime",
                result_type="qualification",
                outcome="infra-fail",
                failure_kinds=[failure_kind],
                error=str(exc),
            ),
        )
        finish(paths, "owui-rag")
        return 1
    finish(paths, "owui-rag")
    return 3 if failures else 0


def cmd_owui_embedding_batch(args: argparse.Namespace) -> int:
    paths = prepare_result_dir("owui-embedding-batch", args.output_dir)
    client = owui_client(args)
    original = embedding_config(
        require_object(
            client.get("/api/v1/retrieval/embedding"),
            "Open WebUI embedding configuration",
        )
    )
    model = str(original.get("RAG_EMBEDDING_MODEL") or "open-webui")
    document = paths.fixtures_dir / "embedding-batch.md"
    make_batch_doc(document)
    simple_meta(
        paths,
        "owui-embedding-batch",
        url=args.url,
        model=model,
        model_runtime_url=DEFAULT_EMBED_URL,
        original_config=original,
        batches=args.batches,
        request_timeout_s=getattr(args, "timeout", DEFAULT_TIMEOUT),
    )
    failed = False
    try:
        for batch in args.batches:
            config = dict(original)
            config["RAG_EMBEDDING_BATCH_SIZE"] = batch
            client.post("/api/v1/retrieval/embedding/update", config)
            kb_id = file_id = None
            kb_name = f"BC250 embedding batch {batch} {uuid.uuid4().hex[:8]}"
            started = time.monotonic()
            try:
                kb = create_kb(client, kb_name)
                kb_id = str(kb["id"])
                uploaded = multipart_upload(client, document, kb_id)
                file_id = str(uploaded["id"])
                append_result(
                    paths.results_jsonl,
                    result_record(
                        category="owui-embedding-batch",
                        model=model,
                        case_id=f"batch-{batch}",
                        result_type="measurement",
                        outcome="pass",
                        metrics={"process_wall_s": time.monotonic() - started},
                        batch=batch,
                    ),
                )
            except Failure as exc:
                failed = True
                append_result(
                    paths.results_jsonl,
                    result_record(
                        category="owui-embedding-batch",
                        model=model,
                        case_id=f"batch-{batch}",
                        result_type="measurement",
                        outcome="infra-fail",
                        failure_kinds=["runtime-api"],
                        metrics={"process_wall_s": time.monotonic() - started},
                        batch=batch,
                        error=str(exc),
                    ),
                )
            finally:
                try:
                    cleanup_kb(client, kb_id, file_id, kb_name)
                except Failure as exc:
                    failed = True
                    append_result(
                        paths.results_jsonl,
                        result_record(
                            category="owui-embedding-batch",
                            model=model,
                            case_id=f"batch-{batch}-cleanup",
                            result_type="measurement",
                            outcome="infra-fail",
                            failure_kinds=["restoration"],
                            error=str(exc),
                        ),
                    )
    finally:
        restored = restore_config(
            client,
            paths,
            "owui-embedding-batch",
            model,
            "/api/v1/retrieval/embedding/update",
            original,
            "/api/v1/retrieval/embedding",
            embedding_config,
        )
        failed = failed or not restored
    finish(paths, "owui-embedding-batch")
    return 1 if failed else 0


def expected_answer_term_present(text: str, expected: str) -> bool:
    """Match benchmark answer terms with only proven semantic equivalences."""
    # Invoice identifiers need semantic identity, not substring matching: an
    # answer containing INV-2026-04410 must not satisfy INV-2026-0441.
    if semantic_invoice_identifiers(expected):
        return semantic_identifier_equivalent(text, expected)
    return expected.casefold() in text.casefold()


def chunk_cases() -> list[tuple[str, list[str]]]:
    return [
        (
            "What is the current Zurich lease reference and notice period?",
            ["ZH-CURRENT-7721", "six"],
        ),
        (
            "What amount and deadline belong to invoice INV-2026-0447?",
            ["18,470", "14"],
        ),
        (
            "Which invoice is CHF 18,740.00 and what is its deadline?",
            ["INV-2026-0441", "30"],
        ),
        ("What approval rule applies above CHF 25,000?", ["two", "25,000"]),
    ]


def cmd_owui_chunk_min(args: argparse.Namespace) -> int:
    paths = prepare_result_dir("owui-chunk-min", args.output_dir)
    client = owui_client(args)
    original = rag_config(
        require_object(
            client.get("/api/v1/retrieval/config"),
            "Open WebUI retrieval configuration",
        )
    )
    document = paths.fixtures_dir / "chunk-min.md"
    make_chunk_doc(document)
    simple_meta(
        paths,
        "owui-chunk-min",
        url=args.url,
        model=args.model,
        original_config=original,
        targets=args.targets,
        request_timeout_s=getattr(args, "timeout", DEFAULT_TIMEOUT),
    )
    infra_failed = False
    quality_failed = False
    try:
        for target in args.targets:
            client.post(
                "/api/v1/retrieval/config/update", {"CHUNK_MIN_SIZE_TARGET": target}
            )
            kb_id = file_id = None
            kb_name = f"BC250 chunk {target} {uuid.uuid4().hex[:8]}"
            try:
                kb = create_kb(client, kb_name)
                kb_id = str(kb["id"])
                uploaded = multipart_upload(client, document, kb_id)
                file_id = str(uploaded["id"])
                for index, (question, required) in enumerate(chunk_cases(), start=1):
                    started = time.monotonic()
                    result = chat(
                        client,
                        args.model,
                        kb_id,
                        [
                            {
                                "role": "user",
                                "content": question
                                + " Answer briefly and cite the supplied source.",
                            }
                        ],
                    )
                    wall = time.monotonic() - started
                    text = response_text(result)
                    answer_ok = all(
                        expected_answer_term_present(text, needle) for needle in required
                    )
                    citation_ok = bool(source_meta(result))
                    ok = answer_ok and citation_ok
                    quality_failed = quality_failed or not ok
                    failures = []
                    if not answer_ok:
                        failures.append("answer")
                    if not citation_ok:
                        failures.append("citation")
                    append_result(
                        paths.results_jsonl,
                        result_record(
                            category="owui-chunk-min",
                            model=args.model,
                            case_id=f"chunk-{target}-case-{index}",
                            result_type="measurement",
                            outcome="pass" if ok else "quality-fail",
                            failure_kinds=failures,
                            checks={"answer": answer_ok, "citation": citation_ok},
                            metrics={"wall_s": wall, **usage_row(result)},
                            chunk_min_size_target=target,
                            question=question,
                            required=required,
                            response=text,
                            source_meta=source_meta(result),
                        ),
                    )
            except Failure as exc:
                infra_failed = True
                append_result(
                    paths.results_jsonl,
                    result_record(
                        category="owui-chunk-min",
                        model=args.model,
                        case_id=f"chunk-{target}-runtime",
                        result_type="measurement",
                        outcome="infra-fail",
                        failure_kinds=["runtime-api"],
                        chunk_min_size_target=target,
                        error=str(exc),
                    ),
                )
            finally:
                try:
                    cleanup_kb(client, kb_id, file_id, kb_name)
                except Failure as exc:
                    infra_failed = True
                    append_result(
                        paths.results_jsonl,
                        result_record(
                            category="owui-chunk-min",
                            model=args.model,
                            case_id=f"chunk-{target}-cleanup",
                            result_type="measurement",
                            outcome="infra-fail",
                            failure_kinds=["restoration"],
                            error=str(exc),
                        ),
                    )
    finally:
        restored = restore_config(
            client,
            paths,
            "owui-chunk-min",
            args.model,
            "/api/v1/retrieval/config/update",
            original,
            "/api/v1/retrieval/config",
            rag_config,
        )
        infra_failed = infra_failed or not restored
    finish(paths, "owui-chunk-min")
    if infra_failed:
        return 1
    return 3 if quality_failed else 0


def command_ok(*args: str) -> str:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise Failure(f"{' '.join(args)} failed: {detail}")
    return result.stdout


def current_sysctx() -> str:
    output = command_ok(
        "podman",
        "inspect",
        "open-webui",
        "--format",
        "{{range .Config.Env}}{{println .}}{{end}}",
    )
    values = [
        line.split("=", 1)[1]
        for line in output.splitlines()
        if line.startswith("RETRIEVAL_SYSTEM_CONTEXT=")
    ]
    return values[-1] if values else ""


def wait_owui(url: str, timeout: float = 300.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url.rstrip("/") + "/", timeout=4):
                return
        except OSError:
            time.sleep(1)
    raise Failure("Open WebUI did not become ready after restart")


def sysctx_restoration_matches(original: str, restored: str) -> bool:
    """Compare the effective system-context state, including an absent value."""
    return restored.casefold() == original.casefold()


def set_sysctx(value: str, url: str) -> None:
    SYSCTX_DROPIN.parent.mkdir(parents=True, exist_ok=True)
    SYSCTX_DROPIN.write_text(
        f"[Container]\nEnvironment=RETRIEVAL_SYSTEM_CONTEXT={value}\n",
        encoding="utf-8",
    )
    os.chmod(SYSCTX_DROPIN, 0o644)
    command_ok("systemctl", "daemon-reload")
    command_ok("systemctl", "restart", "open-webui.service")
    wait_owui(url)
    actual = current_sysctx().casefold()
    if actual != value.casefold():
        raise Failure(f"RETRIEVAL_SYSTEM_CONTEXT expected={value} actual={actual or 'missing'}")


def cmd_owui_system_context(args: argparse.Namespace) -> int:
    if os.geteuid() != 0:
        raise Failure("owui-system-context requires root")
    paths = prepare_result_dir("owui-system-context", args.output_dir)
    client = owui_client(args)
    backup = paths.root / "original-sysctx-dropin.conf"
    dropin_existed = SYSCTX_DROPIN.exists()
    if dropin_existed:
        shutil.copy2(SYSCTX_DROPIN, backup)
    original_value = current_sysctx()
    simple_meta(
        paths,
        "owui-system-context",
        url=args.url,
        model=args.model,
        original_value=original_value,
        benchmark_dropin_preexisted=dropin_existed,
        request_timeout_s=getattr(args, "timeout", DEFAULT_TIMEOUT),
    )
    infra_failed = False
    quality_failed = False
    restore_error: Failure | None = None
    try:
        for value in ("false", "true"):
            try:
                set_sysctx(value, args.url)
                failures = run_owui_rag_case(
                    client,
                    paths,
                    args.model,
                    value,
                    category="owui-system-context",
                    result_type="measurement",
                )
                quality_failed = quality_failed or failures > 0
            except Failure as exc:
                infra_failed = True
                append_result(
                    paths.results_jsonl,
                    result_record(
                        category="owui-system-context",
                        model=args.model,
                        case_id=f"{value}-runtime",
                        result_type="measurement",
                        outcome="infra-fail",
                        failure_kinds=[
                            "restoration"
                            if isinstance(exc, RestorationFailure)
                            else "runtime-api"
                        ],
                        setting=value,
                        error=str(exc),
                    ),
                )
                break
    finally:
        try:
            if dropin_existed:
                shutil.copy2(backup, SYSCTX_DROPIN)
            else:
                SYSCTX_DROPIN.unlink(missing_ok=True)
            command_ok("systemctl", "daemon-reload")
            command_ok("systemctl", "restart", "open-webui.service")
            wait_owui(args.url)
            restored = current_sysctx()
            if not sysctx_restoration_matches(original_value, restored):
                raise RestorationFailure(
                    "Open WebUI system-context restoration mismatch: "
                    f"expected={original_value} actual={restored or 'missing'}"
                )
        except Failure as exc:
            restore_error = exc
    if restore_error is not None:
        append_result(
            paths.results_jsonl,
            result_record(
                category="owui-system-context",
                model=args.model,
                case_id="restoration",
                result_type="measurement",
                outcome="infra-fail",
                failure_kinds=["restoration"],
                error=str(restore_error),
            ),
        )
        infra_failed = True
    finish(paths, "owui-system-context")
    if infra_failed:
        return 1
    return 3 if quality_failed else 0


def add_output(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--output-dir", help="result directory; must be empty")


def add_owui(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--url", default=DEFAULT_OWUI_URL)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    add_output(parser)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="bc250 advanced benchmark",
        description="Explicit Open WebUI RAG/tuning benchmarks with restoration.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    owui_translation = sub.add_parser(
        "owui-translation",
        help="qualify the packaged DE↔FR production translation roles through Open WebUI",
    )
    add_owui(owui_translation)
    owui_translation.set_defaults(func=cmd_owui_translation)

    owui_rag = sub.add_parser("owui-rag", help="qualify the currently packaged OWUI RAG path")
    add_owui(owui_rag)
    owui_rag.add_argument("model")
    owui_rag.set_defaults(func=cmd_owui_rag)

    embedding_batch = sub.add_parser(
        "owui-embedding-batch", help="compare OWUI embedding batch sizes"
    )
    add_owui(embedding_batch)
    embedding_batch.add_argument("--batches", type=int, nargs="+", default=[1, 4, 8, 16])
    embedding_batch.set_defaults(func=cmd_owui_embedding_batch)

    chunk_min = sub.add_parser("owui-chunk-min", help="compare OWUI chunk minimum sizes")
    add_owui(chunk_min)
    chunk_min.add_argument("model")
    chunk_min.add_argument("--targets", type=int, nargs="+", default=[0, 500, 750, 1000])
    chunk_min.set_defaults(func=cmd_owui_chunk_min)

    system_context = sub.add_parser(
        "owui-system-context",
        help="root-only false/true RETRIEVAL_SYSTEM_CONTEXT A/B with restoration",
    )
    add_owui(system_context)
    system_context.add_argument("model")
    system_context.set_defaults(func=cmd_owui_system_context)

    args = parser.parse_args()
    return int(args.func(args))


def entrypoint() -> int:
    try:
        return main()
    except KeyboardInterrupt as exc:
        finalize_active_infrastructure_failure(exc, failure_kind="interrupted")
        print("ERROR: benchmark interrupted.", file=sys.stderr)
        return 130
    except (BenchmarkError, Failure, OSError, ValueError) as exc:
        finalize_active_infrastructure_failure(exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(entrypoint())
