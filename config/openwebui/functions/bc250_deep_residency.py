"""BC-250 Deep admission guard: evict competing lanes before GPT-OSS starts."""

import asyncio
import json
import time
from urllib import error, request

DEEP_MODELS = {
    "bc250-office-deep-reasoning",
    "prod-gpt-oss20b-ggml-org-mxfp4:latest",
}
TASK_URL = "http://host.containers.internal:11435"
EMBED_URL = "http://host.containers.internal:11437"
TIMEOUT = 20
# Ollama acknowledges an unload at once but finishes a running title, tag or
# search request first. Give it time before refusing the message.
CLEAR_WAIT = 20
RETRY = " Bitte in einigen Sekunden erneut senden. / Veuillez renvoyer le message dans quelques secondes."
# A character ceiling is a heuristic. Token density and chat history vary.
MAX_ATTACHED_CHARS = 30_000
MAX_FILES = 3
FILE_LIMIT = (
    "Deep: höchstens 3 lesbare Dateien mit zusammen 30 000 Zeichen. "
    "Für mehr Text Office - Documents / RAG verwenden. / "
    "Deep : 3 fichiers lisibles au maximum, 30 000 caractères au total. "
    "Pour davantage de texte, utilisez Office - Documents / RAG."
)


def _json_call(base: str, path: str, payload: dict | None = None, *, timeout: float = TIMEOUT) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = request.Request(
        base + path,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except (OSError, error.URLError) as exc:
        raise RuntimeError(f"BC-250 Deep residency check failed for {base}{path}: {exc}") from exc
    if not body:
        return {}
    parsed = json.loads(body)
    if not isinstance(parsed, dict):
        raise TypeError(f"BC-250 Deep residency check returned invalid JSON from {base}{path}")
    return parsed


def _resident_models(base: str, *, timeout: float = TIMEOUT) -> list[str]:
    payload = _json_call(base, "/api/ps", timeout=timeout)
    models = payload.get("models")
    if not isinstance(models, list):
        raise TypeError(f"BC-250 Deep residency check could not parse {base}/api/ps")
    result: list[str] = []
    for item in models:
        if isinstance(item, dict):
            name = item.get("name") or item.get("model")
            if isinstance(name, str) and name:
                result.append(name)
                continue
        raise RuntimeError("BC-250 Deep startup deferred: invalid model residency record")
    return result


def _unload_task(model: str) -> None:
    _json_call(TASK_URL, "/api/generate", {"model": model, "prompt": "", "stream": False, "keep_alive": 0})


def _unload_embedding(model: str) -> None:
    _json_call(EMBED_URL, "/api/embed", {"model": model, "input": "", "keep_alive": 0})


def _still_resident(base: str) -> list[str]:
    deadline = time.monotonic() + CLEAR_WAIT
    remaining = CLEAR_WAIT
    while True:
        models = _resident_models(base, timeout=min(TIMEOUT, remaining))
        remaining = deadline - time.monotonic()
        if not models or remaining <= 0:
            return models
        time.sleep(min(0.25, remaining))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return models


def ensure_competing_lanes_clear() -> None:
    for model in _resident_models(EMBED_URL):
        _unload_embedding(model)
    remaining_embed = _still_resident(EMBED_URL)
    if remaining_embed:
        raise RuntimeError(
            "BC-250 Deep startup deferred: embedding residency could not be cleared: "
            + ", ".join(remaining_embed) + "." + RETRY
        )

    for model in _resident_models(TASK_URL):
        _unload_task(model)
    remaining_task = _still_resident(TASK_URL)
    if remaining_task:
        raise RuntimeError(
            "BC-250 Deep startup deferred: task residency could not be cleared: "
            + ", ".join(remaining_task) + "." + RETRY
        )

    # Unloading a task can take time. Recheck the embedding lane at admission.
    if _resident_models(EMBED_URL):
        raise RuntimeError("BC-250 Deep startup deferred: document retrieval resumed." + RETRY)


def _inline_text(item: dict) -> str | None:
    file = item.get("file")
    data = file.get("data") if isinstance(file, dict) else None
    content = data.get("content") if isinstance(data, dict) else None
    if not file and not item.get("collection_name"):
        # Temporary chats store no upload and send the text in the item itself.
        content = item.get("content")
    return content if isinstance(content, str) and content.strip() else None


async def _attached_text(item: dict, user: dict | None = None) -> str | None:
    """Check the same file and read permission that OWUI uses in full mode."""
    if item.get("type") == "text":
        return _inline_text(item)
    file_id = item.get("id")
    if not isinstance(file_id, str) or not file_id or not user or not user.get("id"):
        return None

    from open_webui.models.files import Files

    stored = await Files.get_file_by_id(file_id)
    if not stored:
        return None
    if stored.user_id != user["id"] and user.get("role") != "admin":
        from open_webui.models.users import Users
        from open_webui.utils.access_control.files import has_access_to_file

        reader = await Users.get_user_by_id(user["id"])
        if not reader or not await has_access_to_file(file_id, "read", reader):
            return None
    data = stored.data
    content = data.get("content") if isinstance(data, dict) else None
    return content if isinstance(content, str) and content.strip() else None


async def _prepare_files(body: dict, metadata: dict, user: dict | None) -> None:
    # The same reference may occur in multiple envelopes. Count each stored
    # ID once, without allowing an inline copy to overwrite a stored file.
    uploads = {}
    groups = []
    for data in (body, metadata, body.get("metadata"), *(body.get("messages") or [])):
        if not isinstance(data, dict) or not data.get("files"):
            continue
        if not isinstance(data["files"], list):
            raise TypeError(FILE_LIMIT)
        group = {}
        for item in data["files"]:
            if not isinstance(item, dict) or item.get("type", "file") not in ("file", "text"):
                raise ValueError(
                    "Für die Dateisuche bitte Office - Documents / RAG verwenden. Kurze Auszüge direkt einfügen. / "
                    "Utilisez Office - Documents / RAG pour la recherche. Collez directement les courts extraits."
                )
            kind = item.get("type", "file")
            file_id = item.get("id")
            if file_id is not None and not isinstance(file_id, str):
                raise ValueError(FILE_LIMIT)
            key = (kind, file_id or id(item))
            previous = uploads.setdefault(key, item)
            if len(uploads) > MAX_FILES or (kind == "text" and _inline_text(previous) != _inline_text(item)):
                raise ValueError(FILE_LIMIT)
            group.setdefault(key, item)
        groups.append((data, list(group.values())))

    total = 0
    for item in uploads.values():
        content = await _attached_text(item, user)
        if not content:
            raise ValueError(FILE_LIMIT)
        total += len(content)
        if total > MAX_ATTACHED_CHARS:
            raise ValueError(FILE_LIMIT)

    for data, files in groups:
        for item in files:
            if item.setdefault("type", "file") == "file":
                # In full mode OWUI prioritizes file.data.content over the ID.
                # Remove that browser copy so it rechecks access and reads the
                # stored upload. Never copy stored text into the client payload.
                item.pop("file", None)
            item["context"] = "full"
        data["files"] = files


class Filter:
    async def inlet(self, body: dict, __metadata__: dict | None = None, __user__: dict | None = None) -> dict:
        model_id = body.get("model")
        if model_id not in DEEP_MODELS:
            raise ValueError(f"BC-250 Deep residency filter attached to unexpected model: {model_id!r}")
        # A retrieval query after eviction would immediately reload the competing lanes.
        await _prepare_files(body, __metadata__ or {}, __user__)
        await asyncio.to_thread(ensure_competing_lanes_clear)
        return body
