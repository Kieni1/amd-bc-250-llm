from __future__ import annotations

import asyncio
import copy
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "cmd/openwebui/openwebui-setup.py"
SPEC = importlib.util.spec_from_file_location("openwebui_setup", HELPER)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"could not load {HELPER}")
OPENWEBUI = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = OPENWEBUI
SPEC.loader.exec_module(OPENWEBUI)

DEEP_HELPER = ROOT / "config/openwebui/functions/bc250_deep_residency.py"
DEEP_SPEC = importlib.util.spec_from_file_location("bc250_deep_residency", DEEP_HELPER)
if DEEP_SPEC is None or DEEP_SPEC.loader is None:
    raise RuntimeError(f"could not load {DEEP_HELPER}")
DEEP = importlib.util.module_from_spec(DEEP_SPEC)
DEEP_SPEC.loader.exec_module(DEEP)


REQUIRED_READ = {"principal_type": "user", "principal_id": "*", "permission": "read"}

PRODUCTION_MODEL_IDS = {
    "bc250-office-standard",
    "bc250-office-documents",
    "bc250-office-translation-de-fr",
    "bc250-office-translation-fr-de",
    "bc250-office-advanced",
    "bc250-office-advanced-structured",
    "bc250-office-deep-reasoning",
    "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest",
    "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl:latest",
    "prod-translate-gemma4-sub-e4b-17s-q4-k-xl:latest",
    "prod-qwen35-9b-unsloth-q6-k:latest",
    "prod-gpt-oss20b-ggml-org-mxfp4:latest",
    "task-lfm25-1.2b-instruct-liquidai-q6-k:latest",
}

HIDDEN_MODEL_IDS: set[str] = set()


def desired_models() -> list[dict[str, Any]]:
    return copy.deepcopy(OPENWEBUI.load_models()["models"])


def live_model_views(*, include_required_grants: bool = True) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    presets: list[dict[str, Any]] = []
    bases: list[dict[str, Any]] = []
    for desired in desired_models():
        live = copy.deepcopy(desired)
        required = live.pop("access_grants", [])
        live["access_grants"] = copy.deepcopy(required if include_required_grants else [])
        if live["base_model_id"] is None:
            bases.append(live)
        else:
            presets.append(live)
    return presets, bases


def status_responses(*, include_required_grants: bool = True) -> dict[str, Any]:
    presets, bases = live_model_views(include_required_grants=include_required_grants)
    return {
        "/api/v1/configs/export": OPENWEBUI.desired_application(),
        "/ollama/config": OPENWEBUI.desired_ollama(),
        "/api/v1/system_model/config": OPENWEBUI.desired_task(),
        "/api/v1/retrieval/embedding": OPENWEBUI.desired_embedding(),
        "/api/v1/retrieval/config": OPENWEBUI.desired_rag(),
        "/api/v1/functions/export": OPENWEBUI.load_functions(),
        "/api/v1/models/export": presets,
        "/api/v1/models/base": bases,
    }


class FakeClient:
    def __init__(self, overrides: dict[str, Any] | None = None):
        self.responses = status_responses()
        self.responses.update(copy.deepcopy(overrides or {}))
        self.posts: list[tuple[str, Any]] = []

    def probe(self, path: str = "/") -> None:
        del path

    def get(self, path: str) -> Any:
        if path == "/api/v1/models/all":
            presets = self.responses["/api/v1/models/export"]
            bases = self.responses["/api/v1/models/base"]
            if not isinstance(presets, list) or not isinstance(bases, list):
                return {}
            return copy.deepcopy(presets + bases)
        if path not in self.responses:
            raise AssertionError(f"unexpected GET {path}")
        return copy.deepcopy(self.responses[path])

    def post(self, path: str, payload: Any) -> Any:
        self.posts.append((path, copy.deepcopy(payload)))
        if path == "/api/v1/models/model/access/update":
            model_id = payload["id"]
            for view_path in ("/api/v1/models/export", "/api/v1/models/base"):
                for model in self.responses.get(view_path, []):
                    if model.get("id") == model_id:
                        model["access_grants"] = copy.deepcopy(payload["access_grants"])
                        return copy.deepcopy(model)
            raise AssertionError(f"access update target not found: {model_id}")
        return {}


class FakeFunctionApplyClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, path: str) -> Any:
        if path == "/api/v1/functions/list":
            return []
        raise AssertionError(f"unexpected GET {path}")

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        self.calls.append((path, payload))
        if path == "/api/v1/functions/create":
            return {
                "id": payload["id"],
                "name": payload["name"],
                "is_active": False,
                "is_global": False,
            }
        if path.endswith("/toggle"):
            return {
                "id": "bc250_translation_direction",
                "name": "BC-250 Translation Direction Wrapper",
                "is_active": True,
                "is_global": False,
            }
        raise AssertionError(f"unexpected POST {path}")


class FakeApplyClient:
    def __init__(self, *, include_required_grants: bool = False) -> None:
        self.calls: list[tuple[str, str, Any | None]] = []
        presets, bases = live_model_views(include_required_grants=include_required_grants)
        self.responses = {
            "/api/v1/system_model/config": {"unrelated": "preserved"},
            "/api/v1/functions/list": OPENWEBUI.load_functions(),
            "/api/v1/models/export": presets,
            "/api/v1/models/base": bases,
        }

    def get(self, path: str) -> Any:
        self.calls.append(("GET", path, None))
        if path == "/api/v1/models/all":
            presets = self.responses["/api/v1/models/export"]
            bases = self.responses["/api/v1/models/base"]
            if not isinstance(presets, list) or not isinstance(bases, list):
                return {}
            return copy.deepcopy(presets + bases)
        if path not in self.responses:
            raise AssertionError(f"unexpected GET {path}")
        return copy.deepcopy(self.responses[path])

    def post(self, path: str, payload: Any) -> Any:
        self.calls.append(("POST", path, copy.deepcopy(payload)))
        if path.startswith("/api/v1/functions/id/") and path.endswith("/update"):
            desired = OPENWEBUI.load_functions()[0]
            return {
                "id": desired["id"],
                "name": desired["name"],
                "is_active": desired["is_active"],
                "is_global": desired["is_global"],
            }
        if path == "/api/v1/models/model/access/update":
            model_id = payload["id"]
            for view_path in ("/api/v1/models/export", "/api/v1/models/base"):
                for model in self.responses[view_path]:
                    if model["id"] == model_id:
                        model["access_grants"] = copy.deepcopy(payload["access_grants"])
                        return copy.deepcopy(model)
            raise AssertionError(f"access update target not found: {model_id}")
        return {}


class OpenWebUIStatusTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(mock.patch.dict(os.environ, {"BC250_OWUI_MODEL_DISCOVERY": "0"}))

    def test_incomplete_or_ambiguous_inventory_stops_before_writes(self) -> None:
        for inputs in (
            [OSError("offline")],
            [io.BytesIO(b'{"models":[{"model":"good"},{"other":"bad"}]}')],
            [io.BytesIO(b'{"models":[{"name":"demo"}]}'),
             io.BytesIO(b'{"models":[{"name":"demo:latest"}]}')],
        ):
            client = FakeApplyClient()
            with mock.patch.dict(os.environ, {"BC250_OWUI_MODEL_DISCOVERY": "1"}), \
                 mock.patch.object(OPENWEBUI.urllib.request, "urlopen", side_effect=inputs), \
                 self.assertRaises(OPENWEBUI.ApiError):
                OPENWEBUI.apply(client)
            self.assertFalse(any(m == "POST" for m, _, _ in client.calls))

    def test_valid_empty_inventory_and_operator_override(self) -> None:
        with mock.patch.dict(os.environ, {"BC250_OWUI_MODEL_DISCOVERY": "1"}), \
             mock.patch.object(OPENWEBUI.urllib.request, "urlopen",
                               side_effect=[io.BytesIO(b'{"models":[]}') for _ in range(2)]):
            self.assertEqual(OPENWEBUI.discover_normal_provider_models(), {"main": [], "task": []})
        client = FakeApplyClient()
        client.responses["/api/v1/models/base"].append(
            {"id": "local:latest", "base_model_id": None, "meta": {"description": "mine"}})
        with mock.patch.object(OPENWEBUI, "discover_normal_provider_models",
                               return_value={"main": ["local:latest"], "task": []}), \
             mock.patch("sys.stderr", new_callable=io.StringIO) as warnings:
            OPENWEBUI.apply(client)
            status = FakeClient()
            status.responses["/api/v1/models/base"].append(
                {"id": "local:latest", "base_model_id": None, "meta": {"description": "mine"}})
            self.assertEqual(OPENWEBUI.status(status, True), 0)
            self.assertEqual(warnings.getvalue().count("skipping operator-managed model: local:latest"), 2)
        self.assertIn("skipping operator-managed model: local:latest", warnings.getvalue())
        payload = next(data for _, path, data in client.calls if path == "/api/v1/models/import")
        ids = {m["id"] for m in payload["models"]}
        self.assertIn("bc250-office-documents", ids)
        self.assertNotIn("local:latest", ids)
        self.assertFalse(any(data.get("id") == "local:latest" for method, _, data in client.calls
                             if method == "POST" and isinstance(data, dict)))

    def test_hint_never_rotates_existing_key(self) -> None:
        client = mock.Mock()
        client.get.side_effect = [{"ENABLE_API_KEYS": True}, {"api_key": "sk-...1234"}]
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "existing protected"):
            OPENWEBUI.maintenance_api_key(client, "signed-in")
        client.post.assert_not_called()

    def test_existing_key_checked_before_any_remote_creation(self) -> None:
        client = mock.Mock()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "key"
            path.write_text("sk-" + "c" * 32)
            with mock.patch.object(OPENWEBUI, "DEFAULT_TOKEN_FILE", path), \
                 mock.patch.object(OPENWEBUI, "read_token_file", return_value=path.read_text()), \
                 mock.patch.object(OPENWEBUI, "verify_token") as verify:
                OPENWEBUI.save_default_maintenance_api_key("url", client, "session")
                verify.assert_called_once_with("url", path.read_text())
                client.get.assert_not_called()
                client.post.assert_not_called()


    def test_apply_owns_persisted_application_policy_and_testing_visibility(self) -> None:
        client = FakeApplyClient()
        OPENWEBUI.apply(client)
        posts = [(path, payload) for method, path, payload in client.calls if method == "POST"]
        app_payload = next(payload for path, payload in posts if path == "/api/v1/configs/import")
        self.assertEqual(app_payload, {"config": OPENWEBUI.desired_application()})
        self.assertFalse(app_payload["config"]["tether.enable"])

        model_payload = next(payload for path, payload in posts if path == "/api/v1/models/import")
        base_overrides = {
            model["id"]: model
            for model in model_payload["models"]
            if model.get("base_model_id") is None
        }
        self.assertEqual(
            set(base_overrides),
            {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest",
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl:latest",
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl:latest",
                "prod-qwen35-9b-unsloth-q6-k:latest",
                "prod-gpt-oss20b-ggml-org-mxfp4:latest",
                "task-lfm25-1.2b-instruct-liquidai-q6-k:latest",
            },
        )
        self.assertTrue(all(model["is_active"] for model in base_overrides.values()))
        self.assertTrue(all((model.get("meta") or {}).get("hidden") is False for model in base_overrides.values()))

    def test_apply_preserves_unowned_task_fields_across_openwebui_012_schema(self) -> None:
        client = FakeApplyClient()
        client.responses["/api/v1/system_model/config"] = {
            "unrelated": "preserved",
            "openwebui_012_extra": {"nested": [1, 2, 3]},
        }
        OPENWEBUI.apply(client)
        task_payload = next(
            payload
            for method, path, payload in client.calls
            if method == "POST" and path == "/api/v1/system_model/config/update"
        )
        self.assertEqual(task_payload["unrelated"], "preserved")
        self.assertEqual(task_payload["openwebui_012_extra"], {"nested": [1, 2, 3]})
        for key, value in OPENWEBUI.desired_task().items():
            self.assertEqual(task_payload[key], value)

    def test_rag_k6_default_converges_repeatedly_without_hybrid_or_role_changes(self) -> None:
        expected = OPENWEBUI.desired_rag()
        self.assertEqual(expected["TOP_K"], 6)
        self.assertFalse(expected["ENABLE_RAG_HYBRID_SEARCH"])
        self.assertEqual(expected["CHUNK_SIZE"], 1500)
        self.assertEqual(expected["CHUNK_OVERLAP"], 200)
        self.assertEqual(expected["RELEVANCE_THRESHOLD"], 0)
        client = FakeApplyClient()
        for _ in range(2):
            OPENWEBUI.apply(client)
        payloads = [payload for method, path, payload in client.calls
                    if method == "POST" and path == "/api/v1/retrieval/config/update"]
        self.assertEqual(len(payloads), 2)
        self.assertEqual(payloads[0], payloads[1])
        self.assertEqual(payloads[0], expected)

    def test_rag_operator_desired_state_override_is_explicit(self) -> None:
        # BC250_OWUI_DESIRED_STATE is the supported package-wide override;
        # unrelated Open WebUI user-owned preferences stay outside this payload.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "desired-state.json"
            custom = copy.deepcopy(OPENWEBUI.load_desired_state())
            custom["rag"]["TOP_K"] = 5
            path.write_text(json.dumps(custom), encoding="utf-8")
            with mock.patch.dict(os.environ, {"BC250_OWUI_DESIRED_STATE": str(path)}):
                self.assertEqual(OPENWEBUI.load_desired_state()["rag"]["TOP_K"], 5)

    def test_apply_converges_persisted_embedding_prefixes(self) -> None:
        client = FakeApplyClient()
        OPENWEBUI.apply(client)
        payload = next(
            payload
            for method, path, payload in client.calls
            if method == "POST" and path == "/api/v1/retrieval/embedding/update"
        )
        self.assertEqual(payload["RAG_EMBEDDING_QUERY_PREFIX"], "Query: ")
        self.assertEqual(payload["RAG_EMBEDDING_CONTENT_PREFIX"], "Document: ")

    def test_persisted_application_policy_matches_local_offline_contract(self) -> None:
        self.assertEqual(
            OPENWEBUI.desired_application(),
            {
                "tether.enable": False,
                "openai.enable": False,
                "tasks.enable": False,
                "code_execution.enable": False,
                "code_interpreter.enable": False,
                "memories.enable": False,
                "ui.enable_community_sharing": False,
                "chat.programmatic_tool_calling.enable": False,
                "channels.enable": False,
                "channels.encryption.enable": False,
                "apps.enable": False,
                "subagents.enable": False,
                "automations.enable": False,
                "calendar.enable": False,
                "canvas.enable": False,
                "artifacts.enable": False,
                "chat.tool_search.enable": False,
                "audio.realtime.enabled": False,
                "web.search.enable": False,
                "google_drive.enable": False,
                "onedrive.enable": False,
                "system_model.voice.prompt.enable": False,
                "video_generation.enable": False,
                "image_generation.enable": False,
                "images.edit.enable": False,
                "chat.context_compaction.enable": False,
                "notes.enable": False,
                "users.enable_status": False,
                "ui.default_locale": "de-DE",
                "ui.default_models": "bc250-office-standard",
                "ui.prompt_suggestions": [],
            },
        )

    def test_rag_owns_persisted_upload_policy(self) -> None:
        rag = OPENWEBUI.desired_rag()
        self.assertEqual(rag["FILE_MAX_SIZE"], 128)
        self.assertEqual(rag["FILE_MAX_COUNT"], 5)
        # Nominal evidence budget only. History, wrappers and tokenizers vary.
        self.assertEqual(rag["TEXT_SPLITTER"], "token")
        self.assertEqual(rag["RAG_FULL_TEXT_THRESHOLD_TYPE"], "token")
        attached = rag["FILE_MAX_COUNT"] * rag["RAG_FULL_TEXT_THRESHOLD"]
        evidence = attached + rag["TOP_K"] * rag["CHUNK_SIZE"]
        profiles = json.loads((ROOT / "models/model-profiles.json").read_text())["profiles"]
        documents = next(row for row in OPENWEBUI.load_models()["models"] if row["id"] == "bc250-office-documents")
        context = profiles[documents["base_model_id"].split(":")[0]]["product_context_default"]
        self.assertGreaterEqual(context - evidence - documents["params"]["custom_params"]["num_keep"], 2048)
        self.assertIn("pdf", rag["ALLOWED_FILE_EXTENSIONS"])
        self.assertIn("docx", rag["ALLOWED_FILE_EXTENSIONS"])

    def test_status_detects_embedding_prefix_drift(self) -> None:
        current = OPENWEBUI.desired_embedding()
        current["RAG_EMBEDDING_QUERY_PREFIX"] = ""
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/retrieval/embedding": current}), True),
                2,
            )
        self.assertIn(
            "Embedding config differs: RAG_EMBEDDING_QUERY_PREFIX", output.getvalue()
        )

    def test_status_detects_tether_drift(self) -> None:
        current = OPENWEBUI.desired_application()
        current["tether.enable"] = True
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/configs/export": current}), True),
                2,
            )
        self.assertIn(
            "Application config differs: tether.enable", output.getvalue()
        )

    def test_status_detects_testing_visibility_drift(self) -> None:
        bases = status_responses()["/api/v1/models/base"]
        target = next(
            model
            for model in bases
            if model["id"] == "task-lfm25-1.2b-instruct-liquidai-q6-k:latest"
        )
        target["meta"]["hidden"] = True
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/models/base": bases}), True),
                2,
            )
        self.assertIn("Package direct/base-model override differs", output.getvalue())
        self.assertIn(".meta.hidden", output.getvalue())

        presets = status_responses()["/api/v1/models/export"]
        standard = next(model for model in presets if model["id"] == "bc250-office-standard")
        standard["meta"]["capabilities"]["builtin_tools"] = True
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/models/export": presets}), True),
                2,
            )
        self.assertIn(".meta.capabilities", output.getvalue())

    def test_allowed_extension_order_does_not_create_false_drift(self) -> None:
        rag = OPENWEBUI.desired_rag()
        rag["ALLOWED_FILE_EXTENSIONS"] = list(reversed(rag["ALLOWED_FILE_EXTENSIONS"]))
        self.assertEqual(
            OPENWEBUI.status(FakeClient({"/api/v1/retrieval/config": rag}), True),
            0,
        )

    def test_apply_functions_creates_and_activates_package_filter(self) -> None:
        client = FakeFunctionApplyClient()
        OPENWEBUI.apply_functions(client)
        paths = [path for path, _payload in client.calls]
        self.assertEqual(
            paths,
            [
                "/api/v1/functions/create",
                "/api/v1/functions/id/bc250_translation_direction/toggle",
                "/api/v1/functions/create",
                "/api/v1/functions/id/bc250_deep_residency/toggle",
                "/api/v1/functions/create",
                "/api/v1/functions/id/bc250_office_quality/toggle",
            ],
        )
        create_payload = client.calls[0][1]
        self.assertEqual(create_payload["id"], "bc250_translation_direction")
        self.assertIn("class Filter", create_payload["content"])

    def test_status_accepts_well_formed_api_responses(self) -> None:
        self.assertEqual(OPENWEBUI.status(FakeClient(), True), 0)

    def test_verbose_status_surfaces_verified_role_contracts(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(), True, verbose=True), 0)
        text = output.getvalue()
        self.assertIn("Package-owned Open WebUI roles", text)
        self.assertIn("bc250-office-translation-de-fr", text)
        self.assertIn("max_tokens=2048", text)
        self.assertEqual(text.count("think=omitted (provider default)"), 4)
        self.assertIn("num_keep=1024", text)
        self.assertIn("filters=bc250_translation_direction", text)
        self.assertIn("Task and document retrieval", text)
        self.assertIn("Package-owned functions", text)
        self.assertIn("Implementation/task models", text)
        self.assertIn("ordinary-user testing", text)
        self.assertIn("task-lfm25-1.2b-instruct-liquidai-q6-k:latest", text)

    def test_status_rejects_non_object_config_responses(self) -> None:
        endpoints = (
            "/ollama/config",
            "/api/v1/system_model/config",
            "/api/v1/retrieval/embedding",
            "/api/v1/retrieval/config",
        )
        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint), self.assertRaises(OPENWEBUI.ApiError):
                OPENWEBUI.status(FakeClient({endpoint: []}), True)

    def test_status_rejects_non_list_model_export(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/models/export": {}}), True),
                1,
            )
        self.assertIn("Open WebUI model inspection unavailable for this API shape", output.getvalue())

    def test_status_rejects_non_list_base_model_view(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/models/base": {}}), True),
                1,
            )
        self.assertIn("Open WebUI model inspection unavailable for this API shape", output.getvalue())

    def test_status_rejects_non_list_function_export(self) -> None:
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "function export response"):
            OPENWEBUI.status(FakeClient({"/api/v1/functions/export": {}}), True)

    def test_production_model_ids_and_minimum_acl_contract_are_exact(self) -> None:
        models = {model["id"]: model for model in desired_models()}
        active = {model_id for model_id, model in models.items() if model.get("is_active")}
        self.assertEqual(active, PRODUCTION_MODEL_IDS)
        for model_id in PRODUCTION_MODEL_IDS:
            self.assertEqual(OPENWEBUI.desired_access_grants(models[model_id]), [REQUIRED_READ])


    def test_testing_visibility_tool_policy_and_deep_reasoning_keep_alive(self) -> None:
        models = {model["id"]: model for model in desired_models()}
        hidden = {
            model_id
            for model_id, model in models.items()
            if (model.get("meta") or {}).get("hidden") is True
        }
        self.assertEqual(hidden, HIDDEN_MODEL_IDS)
        base_overrides = {
            model_id
            for model_id, model in models.items()
            if model.get("base_model_id") is None and model.get("is_active")
        }
        self.assertEqual(
            base_overrides,
            {
                "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl:latest",
                "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl:latest",
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl:latest",
                "prod-qwen35-9b-unsloth-q6-k:latest",
                "prod-gpt-oss20b-ggml-org-mxfp4:latest",
                "task-lfm25-1.2b-instruct-liquidai-q6-k:latest",
            },
        )
        for model_id in (
            "bc250-office-standard",
            "bc250-office-translation-de-fr",
            "bc250-office-translation-fr-de",
            "bc250-office-advanced",
            "bc250-office-advanced-structured",
            "bc250-office-deep-reasoning",
        ):
            self.assertFalse(models[model_id]["meta"]["capabilities"]["builtin_tools"])
        documents = models["bc250-office-documents"]
        self.assertTrue(documents["meta"]["capabilities"]["builtin_tools"])
        self.assertTrue(documents["meta"]["builtinTools"]["knowledge"])
        self.assertFalse(documents["meta"]["builtinTools"]["chats"])
        self.assertEqual(models["bc250-office-deep-reasoning"]["params"].get("keep_alive"), "2m")
        self.assertEqual(models["prod-gpt-oss20b-ggml-org-mxfp4:latest"]["params"].get("keep_alive"), "2m")
        self.assertEqual(models["bc250-office-deep-reasoning"]["meta"].get("filterIds"), ["bc250_deep_residency"])
        self.assertEqual(models["prod-gpt-oss20b-ggml-org-mxfp4:latest"]["meta"].get("filterIds"), ["bc250_deep_residency"])
        advanced_policy = models["bc250-office-advanced"]["params"]["custom_params"]
        structured_policy = models["bc250-office-advanced-structured"]["params"]["custom_params"]
        self.assertEqual(advanced_policy["think"], True)
        self.assertEqual(structured_policy["think"], False)
        for key in ("temperature", "top_p", "top_k", "min_p", "repeat_penalty"):
            self.assertEqual(structured_policy[key], advanced_policy[key])
        self.assertEqual(advanced_policy["presence_penalty"], 1.5)
        self.assertEqual(structured_policy["presence_penalty"], 0.0)
        self.assertEqual(models["bc250-office-advanced"]["params"]["max_tokens"], 6144)
        self.assertEqual(models["bc250-office-advanced-structured"]["params"]["max_tokens"], 6144)
        self.assertEqual(advanced_policy["temperature"], 0.7)
        self.assertEqual(advanced_policy["top_p"], 0.8)
        self.assertEqual(advanced_policy["top_k"], 20)
        self.assertEqual(advanced_policy["presence_penalty"], 1.5)
        self.assertEqual(advanced_policy["repeat_penalty"], 1.0)
        self.assertNotIn("keep_alive", models["bc250-office-standard"]["params"])
        self.assertNotIn("keep_alive", models["bc250-office-advanced"]["params"])
        # DEC-057: the preset starts with the exact Modelfile SYSTEM so Open WebUI always
        # sends the product prompt; user/folder prompts are added, never substituted.
        import re

        def modelfile_system(name: str) -> str:
            text = (ROOT / "models/modelfiles" / f"{name}.Modelfile").read_text(encoding="utf-8")
            match = re.search(r'^SYSTEM """(.*?)"""\s*$', text, re.DOTALL | re.MULTILINE)
            assert match, name
            return match.group(1)

        for model_id, modelfile in (
            ("bc250-office-standard", "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl"),
            ("bc250-office-documents", "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl"),
            ("bc250-office-advanced", "prod-qwen35-9b-unsloth-q6-k"),
            ("bc250-office-advanced-structured", "prod-qwen35-9b-unsloth-q6-k"),
            ("bc250-office-deep-reasoning", "prod-gpt-oss20b-ggml-org-mxfp4"),
        ):
            with self.subTest(model_id=model_id):
                system = models[model_id]["params"]["system"]
                self.assertTrue(system.startswith(modelfile_system(modelfile) + "\n"))
                self.assertEqual(system.count(modelfile_system(modelfile)), 1)
                self.assertIn("{{CURRENT_DATE}}", system)
                self.assertTrue(system.startswith("You are"), "prompt identity first")
                first_line = system.split("\n")[0]
                self.assertRegex(system, r"German[- ].*French")
                self.assertLess(system.find("German"), system.find("English"), "DE/FR before English")
                self.assertIn("English", system, first_line)
        for model_id, model in models.items():
            with self.subTest(text_only=model_id):
                self.assertIs(model["meta"]["capabilities"]["vision"], False)

    def test_retired_generalist_is_removed_by_exact_id_only(self) -> None:
        document = OPENWEBUI.load_models()
        retired = OPENWEBUI.retired_preset_ids(document)
        self.assertEqual(retired, ["bc250-office-generalist",
                                   "prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k:latest"])
        shipped = {model["id"] for model in document["models"]}
        self.assertTrue(shipped.isdisjoint(retired))

        class Recorder:
            def __init__(self):
                self.posts = []

            def post(self, path, payload):
                self.posts.append((path, payload))
                return {}

        client = Recorder()
        presets = {"bc250-office-generalist": {}, "bc250-office-standard": {}, "bc250-office-generalist-copy": {}}
        bases = {"prod-nemotron35-bolt-e4b-atomicchat-uncensored-q6-k:latest": {}}
        self.assertTrue(OPENWEBUI.remove_retired_presets(client, document, presets, bases))
        self.assertEqual(sorted(payload["id"] for _path, payload in client.posts), sorted(retired))
        self.assertFalse(OPENWEBUI.remove_retired_presets(Recorder(), document, {"bc250-office-standard": {}}, {}))
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "overlaps"):
            OPENWEBUI.retired_preset_ids({"models": [{"id": "x"}], "retired_model_ids": ["x"]})
        source = (ROOT / "cmd/openwebui/openwebui-setup.py").read_text(encoding="utf-8")
        self.assertIn('problems.append(f"Retired package model still present: {model_id}")', source)

    def test_text_only_appliance_pins_voice_and_image_features_off(self) -> None:
        import json

        application = json.loads((ROOT / "config/openwebui/desired-state.json").read_text(encoding="utf-8"))["application"]
        container = (ROOT / "config/containers/open-webui.container").read_text(encoding="utf-8")
        for key, env in (
            ("system_model.voice.prompt.enable", "ENABLE_VOICE_MODE_PROMPT"),
            ("image_generation.enable", "ENABLE_IMAGE_GENERATION"),
            ("images.edit.enable", "ENABLE_IMAGE_EDIT"),
        ):
            with self.subTest(key=key):
                self.assertIs(application[key], False)
                self.assertIn(f"Environment={env}=false\n", container)
        for env in (
            "ENABLE_CONTEXT_COMPACTION=false", "ENABLE_NOTES=false", "ENABLE_USER_STATUS=false",
            "ENABLE_PUBLIC_ACTIVE_USERS_COUNT=false", "ENABLE_EASTER_EGGS=true",
            "ENABLE_ADMIN_ANALYTICS=false", "DEFAULT_LOCALE=de-DE", "DEFAULT_MODELS=bc250-office-standard",
            "DEFAULT_PROMPT_SUGGESTIONS=[]", "USER_PERMISSIONS_CHAT_STT=false", "USER_PERMISSIONS_CHAT_TTS=false",
            "USER_PERMISSIONS_CHAT_CALL=false",
        ):
            self.assertIn(f"Environment={env}\n", container)
        self.assertEqual(application["ui.default_models"], "bc250-office-standard")
        self.assertEqual(application["ui.prompt_suggestions"], [])
        recipes = json.loads((ROOT / "examples/openwebui/de-fr-rag-testing-recipes.json").read_text(encoding="utf-8"))
        for recipe in recipes["recipes"]:
            self.assertIn("system_prompt", recipe)
            self.assertNotIn("source_prompt", recipe)
            self.assertNotIn("CURRENT_SOURCE", recipe["system_prompt"])
            if recipe["system_prompt"].startswith("Du bist"):
                self.assertIn("ss statt ß", recipe["system_prompt"], "Swiss spelling is a must for German output")

    def test_package_testing_policy_rejects_missing_shared_profile(self) -> None:
        import json

        document = json.loads((ROOT / "models/model-profiles.json").read_text(encoding="utf-8"))
        del document["profiles"]["exp-index-translate-9b-indexteam-q4-k-m"]
        with tempfile.TemporaryDirectory() as temporary:
            profile_path = Path(temporary) / "model-profiles.json"
            profile_path.write_text(json.dumps(document), encoding="utf-8")
            with mock.patch.dict(
                os.environ, {"BC250_MODEL_PROFILES": str(profile_path)}, clear=False
            ), self.assertRaisesRegex(
                OPENWEBUI.ApiError, "missing qualification profiles"
            ):
                OPENWEBUI.package_testing_model_policy(
                    "exp-index-translate-9b-indexteam-q4-k-m"
                )

    def test_testing_inventory_expands_normal_lanes_with_model_specific_policy(self) -> None:
        document = OPENWEBUI.load_models()
        effective = OPENWEBUI.effective_model_document(
            document,
            {
                "main": [
                    "prod-qwen35-9b-unsloth-q6-k:latest",
                    "exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest",
                    "exp-qwen35-9b-llmfan46-heretic-q6-k:latest",
                    "exp-glm-ocr-ggml-q8-0:latest",
                    "exp-index-translate-9b-indexteam-q4-k-m:latest",
                    "exp-minicpm5-15b-a2.5b-openbmb-q4-k-m:latest",
                ],
                "task": ["task-extra:latest"],
            },
        )
        models = {model["id"]: model for model in effective["models"]}
        mini = models["exp-minicpm5-15b-a2.5b-openbmb-q4-k-m:latest"]
        self.assertEqual(mini["params"]["max_tokens"], 6144)
        self.assertTrue(mini["params"]["custom_params"]["think"])
        self.assertNotIn("max_tokens", mini["params"]["custom_params"])
        xxs = models["exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest"]
        self.assertFalse(xxs["meta"]["hidden"])
        self.assertTrue(xxs["meta"]["bc250_ordinary_user_visible"])
        self.assertEqual(OPENWEBUI.desired_access_grants(xxs), [REQUIRED_READ])
        self.assertEqual(xxs["meta"]["bc250_qualification"]["profile_role"], "experimental-deployability")
        ocr = models["exp-glm-ocr-ggml-q8-0:latest"]
        self.assertTrue(ocr["meta"]["capabilities"]["vision"])
        self.assertTrue(ocr["meta"]["capabilities"]["ocr"])
        self.assertTrue(ocr["meta"]["capabilities"]["file_context"])
        self.assertFalse(ocr["meta"]["capabilities"]["builtin_tools"])
        self.assertEqual(
            ocr["meta"]["bc250_qualification"]["intended_role"],
            "ocr",
        )
        translation = models["exp-index-translate-9b-indexteam-q4-k-m:latest"]
        self.assertFalse(translation["meta"]["capabilities"]["vision"])
        self.assertNotIn("think", translation["params"].get("custom_params", {}))
        self.assertEqual(OPENWEBUI.desired_access_grants(models["exp-qwen35-9b-llmfan46-heretic-q6-k:latest"]), [REQUIRED_READ])
        task = models["task-extra:latest"]
        self.assertEqual(task["meta"]["bc250_lane"], "task")
        self.assertFalse(task["meta"]["capabilities"]["builtin_tools"])

        class DeleteClient:
            def __init__(self) -> None:
                self.deleted: list[str] = []

            def post(self, path: str, payload: Any) -> Any:
                self.assert_path = path
                self.deleted.append(payload["id"])
                return True

        delete_client = DeleteClient()
        stale = {
            "old-main:latest": OPENWEBUI.auto_visible_model_record("old-main:latest", "main"),
            "old-task:latest": OPENWEBUI.auto_visible_model_record("old-task:latest", "task"),
        }
        OPENWEBUI.remove_stale_auto_visible_models(
            delete_client, set(), stale, {"main"}
        )
        self.assertEqual(delete_client.deleted, ["old-main:latest"])

    def test_model_import_payload_does_not_replace_acl_state(self) -> None:
        payload = OPENWEBUI.model_import_payload(OPENWEBUI.load_models())
        self.assertTrue(all("access_grants" not in model for model in payload["models"]))
        deep = next(
            model for model in payload["models"] if model["id"] == "bc250-office-deep-reasoning"
        )
        self.assertEqual(deep["params"].get("keep_alive"), "2m")
        advanced = next(
            model for model in payload["models"] if model["id"] == "bc250-office-advanced"
        )
        raw_qwen = next(
            model
            for model in payload["models"]
            if model["id"] == "prod-qwen35-9b-unsloth-q6-k:latest"
        )
        for model in (advanced, raw_qwen):
            self.assertEqual(model["params"].get("max_tokens"), 6144)
            self.assertEqual(
                model["params"]["custom_params"],
                {
                    **({"num_keep": 512} if model is advanced else {}),
                    "think": True,
                    "temperature": 0.7,
                    "top_p": 0.8,
                    "top_k": 20,
                    "min_p": 0.0,
                    "presence_penalty": 1.5,
                    "repeat_penalty": 1.0,
                },
            )

    def test_prefix_retention_is_specific_to_the_office_presets(self) -> None:
        for row in OPENWEBUI.load_models()["models"]:
            custom = row["params"].get("custom_params", {})
            if row["base_model_id"]:
                expected = 1024 if row["id"] == "bc250-office-documents" else 512
                self.assertEqual(custom["num_keep"], expected)
                if "gemma4" in row["base_model_id"]:
                    self.assertNotIn("think", custom)
            else:
                self.assertNotIn("num_keep", custom)

    def test_model_request_policy_shape_rejects_misplaced_sampler_params(self) -> None:
        document = OPENWEBUI.load_models()
        misplaced_model = copy.deepcopy(document)
        advanced = next(
            model
            for model in misplaced_model["models"]
            if model["id"] == "bc250-office-advanced"
        )
        advanced["params"]["temperature"] = advanced["params"]["custom_params"].pop(
            "temperature"
        )
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "params.custom_params"):
            OPENWEBUI.validate_model_request_policy_shape(misplaced_model)

        unknown_direct_param = copy.deepcopy(document)
        advanced = next(
            model
            for model in unknown_direct_param["models"]
            if model["id"] == "bc250-office-advanced"
        )
        advanced["params"]["seed"] = 42
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "unsupported direct params"):
            OPENWEBUI.validate_model_request_policy_shape(unknown_direct_param)

        misplaced_policy = copy.deepcopy(document)
        q36 = misplaced_policy["testing_model_policies"][
            "exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest"
        ]
        q36["think"] = q36["custom_params"].pop("think")
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "under custom_params"):
            OPENWEBUI.validate_model_request_policy_shape(misplaced_policy)

        unknown_policy_param = copy.deepcopy(document)
        q36 = unknown_policy_param["testing_model_policies"][
            "exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest"
        ]
        q36["num_ctx"] = 16_384
        with self.assertRaisesRegex(OPENWEBUI.ApiError, "under custom_params"):
            OPENWEBUI.validate_model_request_policy_shape(unknown_policy_param)

        for invalid_visibility in ("false", None, 0, 1):
            malformed_visibility = copy.deepcopy(document)
            q36 = malformed_visibility["testing_model_policies"][
                "exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest"
            ]
            q36["ordinary_user_visible"] = invalid_visibility
            with (
                self.subTest(ordinary_user_visible=invalid_visibility),
                self.assertRaisesRegex(
                    OPENWEBUI.ApiError, "ordinary_user_visible must be a boolean"
                ),
            ):
                OPENWEBUI.validate_model_request_policy_shape(malformed_visibility)

    def test_openwebui_setup_does_not_define_a_second_runtime_version_pin(self) -> None:
        source = (ROOT / "cmd/openwebui/openwebui-setup.py").read_text(encoding="utf-8")
        runtime = (ROOT / "config/runtime.env").read_text(encoding="utf-8")
        self.assertNotIn("OPENWEBUI_MODEL_API_VERSION", source)
        self.assertIn("BC250_OPEN_WEBUI_VERSION=", runtime)

    def test_status_reports_two_view_model_summary(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(), True), 0)
        self.assertIn("curated presets       : 7/7 current", output.getvalue())
        self.assertIn("base-model overrides  : 6/6 current", output.getvalue())

    def test_status_detects_missing_base_override_with_correct_terminology(self) -> None:
        responses = status_responses()
        missing = "prod-gpt-oss20b-ggml-org-mxfp4:latest"
        responses["/api/v1/models/base"] = [
            model for model in responses["/api/v1/models/base"] if model["id"] != missing
        ]
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 2)
        self.assertIn(f"Package direct/base-model override missing: {missing}", output.getvalue())
        self.assertNotIn(f"Package workspace/derived model missing: {missing}", output.getvalue())

    def test_status_detects_missing_required_acl_but_allows_extra_grants(self) -> None:
        responses = status_responses()
        target = next(model for model in responses["/api/v1/models/export"] if model["id"] == "bc250-office-standard")
        target["access_grants"] = [
            {"principal_type": "group", "principal_id": "operators", "permission": "write"}
        ]
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 2)
        self.assertIn("missing user:*:read", output.getvalue())

        target["access_grants"].append(copy.deepcopy(REQUIRED_READ))
        self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 0)


    def test_status_detects_inactive_required_model(self) -> None:
        responses = status_responses()
        target = next(
            model for model in responses["/api/v1/models/base"]
            if model["id"] == "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl:latest"
        )
        target["is_active"] = False
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 2)
        self.assertIn(
            "Package direct/base-model override differs: prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl:latest.is_active",
            output.getvalue(),
        )

    def test_status_detects_deep_keep_alive_drift(self) -> None:
        responses = status_responses()
        deep = next(
            model for model in responses["/api/v1/models/export"]
            if model["id"] == "bc250-office-deep-reasoning"
        )
        deep["params"].pop("keep_alive", None)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 2)
        self.assertIn("Package workspace/derived model differs: bc250-office-deep-reasoning.params", output.getvalue())

    def test_status_bad_model_api_shape_is_inspection_error_not_mass_drift(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(
                OPENWEBUI.status(FakeClient({"/api/v1/models/base": {"items": []}}), True),
                1,
            )
        text = output.getvalue()
        self.assertIn("Open WebUI model inspection unavailable for this API shape", text)
        self.assertNotIn("Package base-model override missing", text)

    def test_status_ignores_unrelated_operator_model(self) -> None:
        responses = status_responses()
        responses["/api/v1/models/export"].append(
            {
                "id": "operator-owned-preset",
                "base_model_id": "operator-base:latest",
                "name": "Operator model",
                "params": {},
                "meta": {},
                "is_active": True,
                "access_grants": [],
            }
        )
        self.assertEqual(OPENWEBUI.status(FakeClient(responses), True), 0)

    def test_apply_acl_convergence_is_additive_and_idempotent(self) -> None:
        client = FakeApplyClient(include_required_grants=False)
        standard = next(
            model for model in client.responses["/api/v1/models/export"]
            if model["id"] == "bc250-office-standard"
        )
        unrelated = {"principal_type": "group", "principal_id": "operators", "permission": "write"}
        standard["access_grants"] = [copy.deepcopy(unrelated)]
        desired = desired_models()
        presets = OPENWEBUI.model_view_map(
            client.get("/api/v1/models/export"), "model export", base_model_id_is_none=False
        )
        bases = OPENWEBUI.model_view_map(
            client.get("/api/v1/models/base"), "base-model view", base_model_id_is_none=True
        )
        OPENWEBUI.apply_model_access(client, desired, presets, bases)

        updates = [
            payload
            for method, path, payload in client.calls
            if method == "POST" and path == "/api/v1/models/model/access/update"
        ]
        self.assertEqual(len(updates), 13)
        standard_update = next(payload for payload in updates if payload["id"] == "bc250-office-standard")
        self.assertIn(unrelated, standard_update["access_grants"])
        self.assertIn(REQUIRED_READ, standard_update["access_grants"])

        client.calls.clear()
        presets = OPENWEBUI.model_view_map(
            client.get("/api/v1/models/export"), "model export", base_model_id_is_none=False
        )
        bases = OPENWEBUI.model_view_map(
            client.get("/api/v1/models/base"), "base-model view", base_model_id_is_none=True
        )
        OPENWEBUI.apply_model_access(client, desired, presets, bases)
        self.assertFalse(
            any(
                method == "POST" and path == "/api/v1/models/model/access/update"
                for method, path, _payload in client.calls
            )
        )

    def test_package_managed_private_testing_model_removes_only_public_read(self) -> None:
        desired = OPENWEBUI.auto_visible_model_record(
            "exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest",
            "main",
            {"ordinary_user_visible": False},
        )
        unrelated = {"principal_type": "group", "principal_id": "operators", "permission": "write"}
        live = copy.deepcopy(desired)
        live["access_grants"] = [copy.deepcopy(REQUIRED_READ), copy.deepcopy(unrelated)]

        class AccessClient:
            def __init__(self) -> None:
                self.posts: list[tuple[str, Any]] = []

            def post(self, path: str, payload: Any) -> Any:
                self.posts.append((path, copy.deepcopy(payload)))
                result = copy.deepcopy(live)
                result["access_grants"] = copy.deepcopy(payload["access_grants"])
                return result

        client = AccessClient()
        OPENWEBUI.apply_model_access(client, [desired], {}, {desired["id"]: live})
        self.assertEqual(len(client.posts), 1)
        payload = client.posts[0][1]
        self.assertEqual(payload["access_grants"], [unrelated])

    def test_status_does_not_expose_api_token(self) -> None:
        secret = "owui-secret-token-do-not-print-0121"
        with tempfile.TemporaryDirectory() as temporary:
            token_path = Path(temporary) / "owui.key"
            token_path.write_text(secret + "\n", encoding="utf-8")
            token_path.chmod(0o600)
            fake = FakeClient()
            stdout = io.StringIO()
            stderr = io.StringIO()
            argv = ["bc250", "status", "--token-file", str(token_path)]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(OPENWEBUI, "Client", return_value=fake),
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                self.assertEqual(OPENWEBUI.main(), 0)
            self.assertNotIn(secret, stdout.getvalue())
            self.assertNotIn(secret, stderr.getvalue())

    def test_suggested_token_file_ignores_inaccessible_optional_paths(self) -> None:
        class InaccessiblePath:
            def is_file(self) -> bool:
                raise PermissionError("denied")

        for target in ("DEFAULT_TOKEN_FILE", "LEGACY_TOKEN_FILE"):
            with (
                self.subTest(target=target),
                mock.patch.object(OPENWEBUI, "DEFAULT_TOKEN_FILE", Path("/definitely/missing")),
                mock.patch.object(OPENWEBUI, "LEGACY_TOKEN_FILE", Path("/definitely/missing")),
                mock.patch.object(OPENWEBUI, target, InaccessiblePath()),
                mock.patch.dict(os.environ, {}, clear=True),
            ):
                self.assertEqual(OPENWEBUI.suggested_token_file(), "")

    def test_translation_roles_match_stage2e_contract_exactly(self) -> None:
        prompt_path = ROOT / "config/openwebui/prompts/translation-explicit-direction-v1.txt"
        prompt = prompt_path.read_text(encoding="utf-8")
        self.assertEqual(
            hashlib.sha256(prompt.encode()).hexdigest(),
            "1d5759e7110efeee7f076717039bdc0cc3bf8f70e965fab7f431c8227b14fdd3",
        )
        models = {item["id"]: item for item in OPENWEBUI.load_models()["models"]}
        for model_id in (
            "bc250-office-translation-de-fr",
            "bc250-office-translation-fr-de",
        ):
            model = models[model_id]
            self.assertEqual(model["params"]["system"], prompt)
            self.assertIn("Preserve legal and contractual modality exactly", model["params"]["system"])
            self.assertIn("plural sollten -> devraient", model["params"]["system"])
            self.assertIn("devrais/devrait/devrions/devriez/devraient", model["params"]["system"])
            self.assertEqual(model["params"]["max_tokens"], 2048)
            self.assertNotIn("think", model["params"])
            self.assertEqual(
                model["meta"]["filterIds"], ["bc250_translation_direction"]
            )
            self.assertEqual(
                model["base_model_id"],
                "prod-translate-gemma4-sub-e4b-17s-q4-k-xl:latest",
            )

        main_models = OPENWEBUI.desired_ollama()["OLLAMA_API_CONFIGS"]["0"]["model_ids"]
        task_models = OPENWEBUI.desired_ollama()["OLLAMA_API_CONFIGS"]["1"]["model_ids"]
        self.assertEqual(main_models, [])
        self.assertEqual(task_models, [])

    def test_translation_direction_filter_wraps_source_exactly(self) -> None:
        path = ROOT / "config/openwebui/functions/bc250_translation_direction.py"
        spec = importlib.util.spec_from_file_location("bc250_translation_direction", path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader if spec else None)
        module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        assert spec is not None and spec.loader is not None
        spec.loader.exec_module(module)
        cases = {
            "bc250-office-translation-de-fr": (
                "Translate from German to French. Translate every ordinary-language source word "
                + "and preserve the document structure. Preserve legal/contractual modality without "
                + "strengthening or weakening obligations, permissions, recommendations or prohibitions. "
                + "German sollte/sollten/solltest/solltet must stay recommendations (for example sollte -> devrait and plural sollten -> devraient), never obligation forms doit/doivent; true muss/müssen <-> doit/doivent obligations must remain obligations. "
                + "Return only the translation.\n\n"
                + "[CURRENT_SOURCE]\n",
                "Guten Tag.\nZweite Zeile.",
            ),
            "bc250-office-translation-fr-de": (
                "Translate from French to German. Translate every ordinary-language source word "
                + "and preserve the document structure. Preserve legal/contractual modality without "
                + "strengthening or weakening obligations, permissions, recommendations or prohibitions. "
                + "French devrais/devrait/devrions/devriez/devraient must stay recommendations (for example devrait -> sollte and plural devraient -> sollten), never obligation forms muss/müssen; true doit/doivent <-> muss/müssen obligations must remain obligations. "
                + "Return only the translation.\n\n"
                + "[CURRENT_SOURCE]\n",
                "Bonjour.\nDeuxième ligne.",
            ),
        }
        for model_id, (wrapper, source) in cases.items():
            with self.subTest(model_id=model_id):
                body = {"model": model_id, "messages": [{"role": "user", "content": source}]}
                filter_instance = module.Filter()
                result = asyncio.run(filter_instance.inlet(body))
                self.assertEqual(result["messages"][-1]["content"], wrapper + source)

        wrapper = module.WRAPPERS["bc250-office-translation-de-fr"]
        guarded = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Die Regeln sollten beachtet werden."},
                {"role": "assistant", "finish_reason": "stop", "content": "Les règles doivent être respectées."},
            ],
        }
        guarded = asyncio.run(module.Filter().outlet(guarded))
        self.assertIn("Translation withheld", guarded["messages"][-1]["content"])

        exact_release_regression = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {
                    "role": "user",
                    "content": wrapper
                    + "Die Belegungsvorschriften bei Neuvermietungen sollten beachtet werden.",
                },
                {
                    "role": "assistant", "finish_reason": "stop",
                    "content": "Les règles d'occupation doivent être respectées lors de nouvelles locations.",
                },
            ],
        }
        exact_release_regression = asyncio.run(
            module.Filter().outlet(exact_release_regression)
        )
        self.assertIn(
            "recommendation strengthened to obligation",
            exact_release_regression["messages"][-1]["content"],
        )
        clean = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Die Regeln sollten beachtet werden."},
                {"role": "assistant", "finish_reason": "stop", "content": "Les règles devraient être respectées."},
            ],
        }
        clean = asyncio.run(module.Filter().outlet(clean))
        self.assertEqual(clean["messages"][-1]["content"], "Les règles devraient être respectées.")

        plural_modality_cases = (
            (
                "bc250-office-translation-de-fr",
                module.WRAPPERS["bc250-office-translation-de-fr"],
                "Wir sollten unterschreiben.",
                "Nous devons signer.",
            ),
            (
                "bc250-office-translation-fr-de",
                module.WRAPPERS["bc250-office-translation-fr-de"],
                "Vous devriez signer.",
                "Sie müssen unterschreiben.",
            ),
            (
                "bc250-office-translation-fr-de",
                module.WRAPPERS["bc250-office-translation-fr-de"],
                "Nous devrions signer.",
                "Wir müssen unterschreiben.",
            ),
        )
        for model_id, case_wrapper, source, target in plural_modality_cases:
            with self.subTest(source=source, target=target):
                plural_case = {
                    "model": model_id,
                    "messages": [
                        {"role": "user", "content": case_wrapper + source},
                        {"role": "assistant", "finish_reason": "stop", "content": target},
                    ],
                }
                guarded_plural = asyncio.run(module.Filter().outlet(plural_case))
                self.assertIn(
                    "Translation withheld", guarded_plural["messages"][-1]["content"]
                )

        weakened = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Die Mieterin muss CHF 1'250.00 bis 2026-10-01 bezahlen."},
                {"role": "assistant", "finish_reason": "stop", "content": "La locataire devrait payer CHF 1'250.00 avant le 2026-10-01."},
            ],
        }
        weakened = asyncio.run(module.Filter().outlet(weakened))
        self.assertIn("Translation withheld", weakened["messages"][-1]["content"])

        missing_identifier = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Referenz FR-MARKER-8520 gilt ab 2026-10-01."},
                {"role": "assistant", "finish_reason": "stop", "content": "La référence est valable dès le 2026-10-01."},
            ],
        }
        missing_identifier = asyncio.run(module.Filter().outlet(missing_identifier))
        self.assertIn("FR-MARKER-8520", missing_identifier["messages"][-1]["content"])

        unicode_identifier_presentation = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {
                    "role": "user",
                    "content": wrapper
                    + "Referenzen INV-4821 und ZH-204; IBAN CH93 0076 2011 6238 5295 7.",
                },
                {
                    "role": "assistant", "finish_reason": "stop",
                    "content": (
                        "Références INV‑4821 et ZH‑204 ; IBAN "
                        "CH93\u00a00076\u202f2011 6238 5295 7."
                    ),
                },
            ],
        }
        unicode_identifier_presentation = asyncio.run(
            module.Filter().outlet(unicode_identifier_presentation)
        )
        self.assertEqual(
            unicode_identifier_presentation["messages"][-1]["content"],
            "Références INV‑4821 et ZH‑204 ; IBAN CH93\u00a00076\u202f2011 6238 5295 7.",
        )

        locale_currency = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {
                    "role": "user",
                    "content": wrapper + "Der Gesamtbetrag beträgt CHF 10 450.00.",
                },
                {
                    "role": "assistant", "finish_reason": "stop",
                    "content": "Le montant total est de 10.450,00 CHF ;",
                },
            ],
        }
        locale_currency = asyncio.run(module.Filter().outlet(locale_currency))
        self.assertEqual(
            locale_currency["messages"][-1]["content"],
            "Le montant total est de 10.450,00 CHF ;",
        )

        localized_date = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {
                    "role": "user",
                    "content": wrapper + "Die Sitzung findet am 03.11.2026 statt.",
                },
                {
                    "role": "assistant", "finish_reason": "stop",
                    "content": "La séance aura lieu le 3 novembre 2026.",
                },
            ],
        }
        localized_date = asyncio.run(module.Filter().outlet(localized_date))
        self.assertEqual(
            localized_date["messages"][-1]["content"],
            "La séance aura lieu le 3 novembre 2026.",
        )

        wrong_currency = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Der Gesamtbetrag beträgt CHF 319.50."},
                {"role": "assistant", "finish_reason": "stop", "content": "Le montant total est de 391,50 CHF."},
            ],
        }
        wrong_currency = asyncio.run(module.Filter().outlet(wrong_currency))
        self.assertIn("currency amount", wrong_currency["messages"][-1]["content"])
        self.assertIn("translation integrity mismatch", wrong_currency["messages"][-1]["content"])
        self.assertNotIn("legal/contractual modality mismatch", wrong_currency["messages"][-1]["content"])

        leading_zero_percentage = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Der Satz beträgt 0.125 %."},
                {"role": "assistant", "finish_reason": "stop", "content": "Le taux est de 125 %."},
            ],
        }
        leading_zero_percentage = asyncio.run(
            module.Filter().outlet(leading_zero_percentage)
        )
        self.assertIn(
            "source percentage", leading_zero_percentage["messages"][-1]["content"]
        )

        leading_zero_currency = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Der Betrag beträgt CHF 0.125."},
                {"role": "assistant", "finish_reason": "stop", "content": "Le montant est de CHF 125."},
            ],
        }
        leading_zero_currency = asyncio.run(
            module.Filter().outlet(leading_zero_currency)
        )
        self.assertIn(
            "currency amount", leading_zero_currency["messages"][-1]["content"]
        )

        ambiguous_numeric_cases = (
            ("Der Satz beträgt 1,234 %.", "Le taux est de 1234 %.", True),
            ("Der Satz beträgt 1.234 %.", "Le taux est de 1234 %.", True),
            ("Der Satz beträgt 1,234 %.", "Le taux est de 1,234 %.", False),
            ("Der Satz beträgt 1.234 %.", "Le taux est de 1.234 %.", False),
            ("Der Betrag beträgt CHF 1,234.", "Le montant est de CHF 1234.", True),
            ("Der Betrag beträgt CHF 1.234.", "Le montant est de CHF 1234.", True),
            ("Der Betrag beträgt CHF 1,234.", "Le montant est de CHF 1,234.", False),
            ("Der Betrag beträgt CHF 1.234.", "Le montant est de CHF 1.234.", False),
        )
        for source, target, expect_mismatch in ambiguous_numeric_cases:
            with self.subTest(source=source, target=target):
                mismatch = module.literal_integrity_mismatch(source, target)
                self.assertEqual(mismatch is not None, expect_mismatch)

        clause_swap_cases = (
            (
                "bc250-office-translation-fr-de",
                "Vous devriez signer. Vous devez payer.",
                "Sie müssen unterschreiben. Sie sollten zahlen.",
            ),
            (
                "bc250-office-translation-de-fr",
                "Sie dürfen unterschreiben. Sie müssen zahlen.",
                "Vous devez signer. Vous pouvez payer.",
            ),
        )
        for model_id, source, target in clause_swap_cases:
            with self.subTest(model_id=model_id, source=source, target=target):
                body = {
                    "model": model_id,
                    "messages": [
                        {"role": "user", "content": module.WRAPPERS[model_id] + source},
                        {"role": "assistant", "finish_reason": "stop", "content": target},
                    ],
                }
                guarded_swap = asyncio.run(module.Filter().outlet(body))
                self.assertIn(
                    "translation integrity mismatch",
                    guarded_swap["messages"][-1]["content"],
                )

        permission_strengthened = {
            "model": "bc250-office-translation-de-fr",
            "messages": [
                {"role": "user", "content": wrapper + "Die Mieterin darf den Raum nutzen."},
                {"role": "assistant", "finish_reason": "stop", "content": "La locataire doit utiliser la pièce."},
            ],
        }
        permission_strengthened = asyncio.run(
            module.Filter().outlet(permission_strengthened)
        )
        self.assertIn("permission strengthened", permission_strengthened["messages"][-1]["content"])

        fr_wrapper = module.WRAPPERS["bc250-office-translation-fr-de"]
        obligation_weakened = {
            "model": "bc250-office-translation-fr-de",
            "messages": [
                {"role": "user", "content": fr_wrapper + "La locataire doit payer le dépôt."},
                {"role": "assistant", "finish_reason": "stop", "content": "Die Mieterin darf die Kaution bezahlen."},
            ],
        }
        obligation_weakened = asyncio.run(module.Filter().outlet(obligation_weakened))
        self.assertIn("obligation weakened to permission", obligation_weakened["messages"][-1]["content"])

        exact_fr_permission_source = (
            "Les employés peuvent utiliser la salle de réunion jusqu'à 18:00. "
            "Ils ne peuvent pas modifier l'identifiant AX-88-P. "
            "Le responsable doit rendre la clé ensuite."
        )
        exact_de_permission_target = (
            "Die Mitarbeiter können den Besprechungsraum bis 18:00 Uhr nutzen. "
            "Sie dürfen die Kennung AX-88-P nicht ändern. "
            "Der Verantwortliche muss den Schlüssel anschließend zurückgeben."
        )
        self.assertIsNone(
            module.modality_mismatch(
                exact_fr_permission_source,
                exact_de_permission_target,
                "bc250-office-translation-fr-de",
            )
        )
        faithful_permission = {
            "model": "bc250-office-translation-fr-de",
            "messages": [
                {"role": "user", "content": fr_wrapper + exact_fr_permission_source},
                {"role": "assistant", "finish_reason": "stop", "content": exact_de_permission_target},
            ],
        }
        faithful_permission = asyncio.run(module.Filter().outlet(faithful_permission))
        self.assertEqual(
            faithful_permission["messages"][-1]["content"],
            exact_de_permission_target.replace("ß", "ss"),  # DEC-059 Swiss spelling for German output
        )

        lost_prohibition = {
            "model": "bc250-office-translation-fr-de",
            "messages": [
                {
                    "role": "user",
                    "content": fr_wrapper + "Ils ne peuvent pas modifier l'identifiant AX-88-P.",
                },
                {
                    "role": "assistant", "finish_reason": "stop",
                    "content": "Sie können die Kennung AX-88-P ändern.",
                },
            ],
        }
        lost_prohibition = asyncio.run(module.Filter().outlet(lost_prohibition))
        self.assertIn("Translation withheld", lost_prohibition["messages"][-1]["content"])
        self.assertIn("prohibition", lost_prohibition["messages"][-1]["content"])

        # Keep this compact matrix as the regression authority for clause-local
        # modality order and polarity. In particular, ``nicht`` must bind only
        # to its owning finite modal up to the next protected modal.
        self.assertIsNone(
            module.modality_mismatch(
                "Sie darf die Küche nicht nutzen und muss sie reinigen.",
                "Vous ne pouvez pas utiliser la cuisine et devez la nettoyer.",
                "bc250-office-translation-de-fr",
            )
        )

        polarity_and_order_cases = (
            (
                "bc250-office-translation-de-fr",
                "Sie muss zahlen und darf nicht unterschreiben.",
                "Vous n'êtes pas obligé de payer et ne pouvez pas signer.",
                "obligation weakened to no-obligation",
            ),
            (
                "bc250-office-translation-de-fr",
                "Sie sollten nicht unterschreiben.",
                "Vous devriez signer.",
                "negated recommendation / temporal polarity",
            ),
            (
                "bc250-office-translation-fr-de",
                "Vous ne devriez pas signer.",
                "Sie sollten unterschreiben.",
                "negated recommendation / temporal polarity",
            ),
            (
                "bc250-office-translation-de-fr",
                "Der Lieferant sollte den Bericht nicht vor Montag einreichen.",
                "Le fournisseur devrait remettre le rapport au plus tard lundi.",
                "negated recommendation / temporal polarity",
            ),
            (
                "bc250-office-translation-fr-de",
                "Le fournisseur ne doit pas soumettre le rapport après lundi.",
                "Der Lieferant muss den Bericht nach Montag nicht einreichen.",
                "prohibition weakened to no-obligation",
            ),
            (
                "bc250-office-translation-de-fr",
                "Sie müssen nicht zahlen.",
                "Vous devez payer.",
                "no-obligation",
            ),
            (
                "bc250-office-translation-de-fr",
                "Sie dürfen unterschreiben und müssen zahlen.",
                "Vous devez signer et pouvez payer.",
                "modality order",
            ),
        )
        for model_id, source, target, expected_reason in polarity_and_order_cases:
            with self.subTest(model_id=model_id, source=source, target=target):
                mismatch = module.modality_mismatch(source, target, model_id)
                self.assertIsNotNone(mismatch)
                self.assertIn(expected_reason, mismatch)

        self.assertIsNone(
            module.modality_mismatch(
                "Sie müssen nicht zahlen.",
                "Vous n'êtes pas obligé de payer.",
                "bc250-office-translation-de-fr",
            )
        )

        generic_prohibition = module.modality_mismatch(
            "Sie darf nicht unterschreiben.",
            "Elle peut signer.",
            "bc250-office-translation-de-fr",
        )
        self.assertEqual(generic_prohibition, "clause 1: prohibition may have been weakened or lost")

        new_guard_regressions = (
            (
                "bc250-office-translation-de-fr",
                "Der Lieferant sollte den Bericht nicht vor Montag einreichen. Referenz NR-42-K bleibt unverändert.",
                "Le fournisseur devrait soumettre le rapport au plus tard lundi. La référence NR-42-K reste inchangée.",
                "negated recommendation / temporal polarity",
            ),
            (
                "bc250-office-translation-fr-de",
                "Le fournisseur ne doit pas soumettre le rapport après lundi. La référence PR-77-Z reste inchangée.",
                "Der Lieferant muss den Bericht nach Montag nicht einreichen. Die Referenz PR-77-Z bleibt unverändert.",
                "prohibition weakened to no-obligation",
            ),
        )
        for model_id, source, target, reason in new_guard_regressions:
            with self.subTest(model_id=model_id, reason=reason):
                guarded = asyncio.run(
                    module.Filter().outlet(
                        {
                            "model": model_id,
                            "messages": [
                                {"role": "user", "content": module.WRAPPERS[model_id] + source},
                                {"role": "assistant", "finish_reason": "stop", "content": target},
                            ],
                        }
                    )
                )
                self.assertIn("Translation withheld", guarded["messages"][-1]["content"])
                self.assertIn(reason, guarded["messages"][-1]["content"])

    def test_deep_residency_filter_evicts_and_verifies_competing_lanes(self) -> None:
        with mock.patch.object(DEEP, "_resident_models", side_effect=[["embed-model"], [], ["task-model"], [], []]), \
             mock.patch.object(DEEP, "_unload_embedding") as unload_embedding, \
             mock.patch.object(DEEP, "_unload_task") as unload_task:
            DEEP.ensure_competing_lanes_clear()
        unload_embedding.assert_called_once_with("embed-model")
        unload_task.assert_called_once_with("task-model")
        self.assertEqual(DEEP.EMBED_URL, "http://host.containers.internal:11437")
        self.assertEqual(DEEP.TASK_URL, "http://host.containers.internal:11435")

    def test_deep_residency_filter_waits_for_running_title_requests(self) -> None:
        # Ollama lists a busy model until its current request ends.
        with (
            mock.patch.object(DEEP, "_resident_models",
                              side_effect=[[], [], ["task-model"], ["task-model"], ["task-model"], [], []]),
            mock.patch.object(DEEP, "_unload_task") as unload_task,
            mock.patch.object(DEEP.time, "sleep") as pause,
        ):
            DEEP.ensure_competing_lanes_clear()
        unload_task.assert_called_once_with("task-model")
        self.assertEqual(pause.call_count, 2)

    def test_deep_waits_for_embedding_then_stops_at_task_deadline(self):
        with (
            mock.patch.object(DEEP, "_resident_models",
                              side_effect=[["embed"], ["embed"], [], ["task"], ["task"], ["task"]]) as check,
            mock.patch.object(DEEP, "_unload_embedding") as embed,
            mock.patch.object(DEEP, "_unload_task") as task,
            mock.patch.object(DEEP.time, "monotonic", side_effect=[0, 0, 0.25, 1, 1, 1, 20.75, 20.875, 21]),
            mock.patch.object(DEEP.time, "sleep") as pause,
            self.assertRaisesRegex(RuntimeError, "task residency.*erneut senden.*renvoyer"),
        ):
            DEEP.ensure_competing_lanes_clear()
        embed.assert_called_once_with("embed")
        task.assert_called_once_with("task")
        self.assertEqual(pause.call_args_list, [mock.call(0.25), mock.call(0.25), mock.call(0.125)])
        check.assert_called_with(DEEP.TASK_URL, timeout=0.25)

    def test_deep_residency_filter_fails_closed_when_eviction_cannot_be_verified(self) -> None:
        with (
            mock.patch.object(DEEP.time, "monotonic", side_effect=[0, 20]),
            mock.patch.object(DEEP, "_resident_models", side_effect=[["embed-model"], ["embed-model"]]),
            mock.patch.object(DEEP, "_unload_embedding"),
            self.assertRaisesRegex(RuntimeError, "embedding residency could not be cleared"),
        ):
            DEEP.ensure_competing_lanes_clear()

    def test_protected_token_write_refuses_overwrite_and_uses_0600(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "owui.key"
            OPENWEBUI.write_token_file(str(path), "secret-one", replace=False)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.read_text(encoding="utf-8"), "secret-one\n")
            with self.assertRaises(OPENWEBUI.ApiError):
                OPENWEBUI.write_token_file(str(path), "secret-two", replace=False)
            self.assertEqual(path.read_text(encoding="utf-8"), "secret-one\n")

    def test_maintenance_api_key_enables_feature_and_reuses_existing_key(self) -> None:
        class KeyClient:
            def __init__(self) -> None:
                self.admin = {"ENABLE_API_KEYS": False, "OTHER": "preserved"}
                self.posts: list[tuple[str, Any]] = []

            def get(self, path: str) -> Any:
                if path == "/api/v1/auths/admin/config":
                    return copy.deepcopy(self.admin)
                if path == "/api/v1/auths/api_key":
                    return {"api_key": "sk-" + "a" * 32}
                raise AssertionError(path)

            def post(self, path: str, payload: Any | None = None) -> Any:
                self.posts.append((path, copy.deepcopy(payload)))
                if path == "/api/v1/auths/admin/config":
                    self.admin = copy.deepcopy(payload)
                    return copy.deepcopy(self.admin)
                raise AssertionError(path)

        client = KeyClient()
        key = OPENWEBUI.maintenance_api_key(client, "temporary-jwt")
        self.assertEqual(key, "sk-" + "a" * 32)
        self.assertTrue(client.admin["ENABLE_API_KEYS"])
        self.assertEqual(client.admin["OTHER"], "preserved")
        self.assertFalse(any(path == "/api/v1/auths/api_key" for path, _ in client.posts))

    def test_maintenance_api_key_creates_key_when_none_exists(self) -> None:
        class KeyClient:
            def __init__(self) -> None:
                self.posts: list[tuple[str, Any]] = []

            def get(self, path: str) -> Any:
                if path == "/api/v1/auths/admin/config":
                    return {"ENABLE_API_KEYS": True}
                if path == "/api/v1/auths/api_key":
                    raise OPENWEBUI.ApiError(
                        'GET /api/v1/auths/api_key: HTTP 404: {"detail":"API key not found"}'
                    )
                raise AssertionError(path)

            def post(self, path: str, payload: Any | None = None) -> Any:
                self.posts.append((path, copy.deepcopy(payload)))
                if path == "/api/v1/auths/api_key":
                    return {"api_key": "sk-" + "b" * 32}
                raise AssertionError(path)

        client = KeyClient()
        key = OPENWEBUI.maintenance_api_key(client, "temporary-jwt")
        self.assertEqual(key, "sk-" + "b" * 32)
        self.assertEqual(client.posts, [("/api/v1/auths/api_key", None)])

    def test_token_file_rejects_symlink_even_to_private_regular_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "token"
            target.write_text("sk-" + "a" * 32 + "\n", encoding="utf-8")
            target.chmod(0o600)
            link = Path(temporary) / "token-link"
            link.symlink_to(target)
            with self.assertRaisesRegex(OPENWEBUI.ApiError, "must not be a symlink"):
                OPENWEBUI.read_token_file(str(link))

    def test_saved_maintenance_credential_is_real_api_key_not_session_jwt(self) -> None:
        class KeyClient:
            def get(self, path: str) -> Any:
                if path == "/api/v1/auths/admin/config":
                    return {"ENABLE_API_KEYS": True}
                if path == "/api/v1/auths/api_key":
                    return {"api_key": "sk-" + "c" * 32}
                raise AssertionError(path)

            def post(self, path: str, payload: Any | None = None) -> Any:
                raise AssertionError((path, payload))

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "openwebui-admin.key"
            with (
                mock.patch.object(OPENWEBUI, "DEFAULT_TOKEN_FILE", path),
                mock.patch.object(
                    OPENWEBUI,
                    "read_token_file",
                    side_effect=lambda token_path: Path(token_path).read_text(encoding="utf-8").strip(),
                ),
                mock.patch.object(OPENWEBUI, "verify_token") as verify,
            ):
                OPENWEBUI.save_default_maintenance_api_key(
                    "http://127.0.0.1:3000", KeyClient(), "temporary-jwt"
                )
            saved = path.read_text(encoding="utf-8").strip()
            self.assertEqual(saved, "sk-" + "c" * 32)
            self.assertNotEqual(saved, "temporary-jwt")
            self.assertEqual(verify.call_count, 2)

    def test_package_function_manifest_loads_non_global_active_filter(self) -> None:
        functions = OPENWEBUI.load_functions()
        self.assertEqual(len(functions), 3)
        by_id = {function["id"]: function for function in functions}
        self.assertEqual(set(by_id), {"bc250_translation_direction", "bc250_deep_residency", "bc250_office_quality"})
        for function in by_id.values():
            self.assertTrue(function["is_active"])
            self.assertFalse(function["is_global"])
            self.assertIn("class Filter", function["content"])


class OfficePipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import runpy
        root = ROOT / "config/openwebui/functions"
        cls.tr = runpy.run_path(str(root / "bc250_translation_direction.py"))
        cls.office = runpy.run_path(str(root / "bc250_office_quality.py"))
        cls.models = {m["id"]: m for m in desired_models()}

    def finalize(self, source, answer, reason="stop", reverse=False, display=None, tokens=32):
        role = self.tr["FR_DE_MODEL" if reverse else "DE_FR_MODEL"]
        msg = {"id": "r", "role": "assistant", "content": answer, "finish_reason": reason,
               "usage": {"completion_tokens": tokens},
               "output": [{"type": "message", "content": [
                   {"type": "output_text", "text": answer if display is None else display}]}]}
        body = {"model": role, "id": "r", "messages": [{"role": "user", "content": source}, msg]}
        result = asyncio.run(self.tr["Filter"]().outlet(body))["messages"][-1]
        self.assertEqual(self.tr["_display_text"](result), result["content"])
        return result["content"]

    def test_translation_replaces_display_text_and_handles_exhaustion(self):
        for reason in ("length", None, "max_tokens", "cancelled", "error"):
            self.assertIn("Translation withheld", self.finalize("Guten Tag", "Bonjour", reason))
        self.assertIn("Translation withheld", self.finalize("Guten Tag", "Bonjour", tokens=2048))
        self.assertIn("Translation withheld", self.finalize("Guten Tag", "Bonjour", display="CHF 500"))
        self.assertIn("Translation withheld", self.finalize("CHF 125", "CHF 152"))
        self.assertEqual(self.finalize("Salutations", "Grüße", reverse=True), "Grüsse")

    def test_translation_extra_amounts_swaps_and_equivalent_currency(self):
        for source, target in [
            ("Am Montag.", "Lundi. Frais CHF 500."),
            ("CHF 125", "125 CHF et 125 CHF"),
            ("CHF 200 für Anna und CHF 300 für Ben", "CHF 300 pour Anna et CHF 200 pour Ben"),
            ("Anna: 200 CHF, Ben: 300 CHF", "Anna: 300 CHF, Ben: 200 CHF"),
            ("Der Rabatt beträgt 10 %.", "La remise est de 10 % et les frais de 5 %."),
        ]:
            with self.subTest(target=target):
                self.assertIn("Translation withheld", self.finalize(source, target))
        ok = "300 CHF pour Ben et 200 CHF pour Anna"
        self.assertEqual(self.finalize("CHF 200 für Anna und CHF 300 für Ben", ok), ok)

    def test_translation_latest_only_explicit_cap(self):
        for role in self.tr["WRAPPERS"]:
            model = self.models[role]
            self.assertFalse(model["params"]["stream_response"])
            self.assertFalse(model["meta"]["capabilities"]["file_upload"])
            def inlet(content, role=role):
                body = {"model": role, "messages": [{"role": "system", "content": "system"},
                        {"role": "user", "content": "old"}, {"role": "assistant", "content": "old"},
                        {"role": "user", "content": content}]}
                return asyncio.run(self.tr["Filter"]().inlet(body))["messages"]
            messages = inlet("a" * 4500)
            self.assertEqual([m["role"] for m in messages], ["system", "user"])
            self.assertNotIn("old", messages[-1]["content"])
            for bad in ("", "a" * 4501, "é" * 3001):
                with self.assertRaises(ValueError):
                    inlet(bad)

    def test_documents_leaves_preprocessed_history_untouched(self):
        role = "bc250-office-documents"
        self.assertNotIn("bc250_office_quality", self.models[role]["meta"].get("filterIds", []))
        self.assertFalse(hasattr(self.office["Filter"](), "inlet"))
        body = {"model": role, "messages": [{"role": "user", "content": "Welche Spesen?"},
                {"role": "user", "content": "Und dort?"}], "files": [{"id": "current"}]}
        self.assertEqual(asyncio.run(self.office["Filter"]().outlet(copy.deepcopy(body))), body)

    def test_translation_spelled_units_and_ranges(self):
        for source, target in [
            ("Fr. 1'500.–", "1500 CHF"), ("500 Franken", "500 CHF"),
            ("200 Euro", "200 €"), ("5 Prozent", "5 %"),
            ("5 bis 10 %", "5 % à 10 %"), ("CHF 100 bis 200", "CHF 100 à CHF 200"),
            ("300 francs", "CHF 300"), ("fr. 1500.–", "CHF 1500.–"), ("3 pour cent", "3 %"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.finalize(source, target, reverse=source in
                                 ("300 francs", "fr. 1500.–", "3 pour cent")), target)
        for source, target in [
            ("1500 Schweizer Franken", "CHF 1500"), ("SFr. 500", "CHF 500"), ("500 Fr", "500 CHF"),
            ("Zwischen 5 und 10 %", "Entre 5 % et 10 %"),
            ("Zwischen CHF 100 und 200", "Entre CHF 100 et CHF 200"),
            ("Eine 5-prozentige Erhöhung", "Une augmentation de 5 %"),
            ("Termin am Fr. 12. März 2027", "Rendez-vous le ven. 12 mars 2027"),
            ("Fr. 12. Mrz. 2027, Fr. 12.50", "Ven. 12 mars 2027, CHF 12.50"),
            ("Fr. 12.03.2027", "Vendredi 12 mars 2027"),
            ("5‑prozentige Erhöhung", "augmentation de 5 %"),
            ("Zwischen 100 und 200 Franken", "Entre CHF 100 et CHF 200"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.finalize(source, target), target)
        for source, target in [("Entre 5 et 10 pour cent", "Zwischen 5 % und 10 %"),
                               ("1500 francs suisses", "1500 Schweizer Franken")]:
            self.assertEqual(self.finalize(source, target, reverse=True), target)
        for source, target in [("Zwischen 5 und 10 %", "Entre 5 % et 100 %"),
                               ("Eine 5-prozentige Erhöhung", "Une augmentation de 50 %"),
                               ("Fr. 12. März 2027", "Vendredi 13 mars 2027"),
                               ("Fr. 12.50", "CHF 1250"),
                               ("1500 Schweizer Franken", "CHF 15'000")]:
            self.assertIn("Translation withheld", self.finalize(source, target))
        for source, target in [("5 Prozent", "5 % et 5 %"), ("300 francs", "300 EUR"),
                               ("5 bis 10 %", "5 % à 100 %"), ("5 Tage", "5 CHF"),
                               ("CHF 100 bis 200 EUR", "CHF 100 à CHF 200"),
                               ("Anna: 200 Franken, Ben: 300 Franken", "Anna: 300 CHF, Ben: 200 CHF")]:
            self.assertIn("Translation withheld", self.finalize(source, target))

    def test_currency_magnitude_stays_with_each_recipient(self):
        for source, target in [
            ("CHF 2 Mio.", "2 millions CHF"),
            ("2,5 Millionen Schweizer Franken", "2,5 millions de francs suisses"),
            ("EUR 1 Mrd.", "1 milliard d’euros"),
            ("Anna: CHF 2 Mio., Ben: CHF 2", "Anna: 2 millions CHF, Ben: 2 CHF"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.finalize(source, target), target)
                self.assertEqual(self.finalize(target, source, reverse=True), source)
        for source, target in [
            ("CHF 2 Mio.", "CHF 2"), ("CHF 2", "2 millions CHF"),
            ("CHF 2 Mio.", "2 milliards CHF"), ("2 Milliarden Franken", "2 millions de francs"),
            ("Anna: CHF 2 Mio., Ben: CHF 2", "Anna: 2 CHF, Ben: 2 millions CHF"),
        ]:
            with self.subTest(source=source):
                self.assertIn("Translation withheld", self.finalize(source, target))

    def test_every_change_of_modality_is_withheld_without_failing(self):
        reason = self.tr["_modality_change_reason"]
        kinds = ("recommendation", "recommendation-negated", "obligation", "no-obligation", "permission", "prohibition")
        for before in kinds:
            for after in kinds:
                if before != after:
                    self.assertTrue(reason((before,), (after,), self.tr["DE_FR_MODEL"]))
        for source, target, reverse in [
            ("Sie müssen die Rechnung bezahlen.", "Vous ne devez pas payer la facture.", False),
            ("Sie können Einsprache erheben.", "Vous ne pouvez pas faire opposition.", False),
            ("Sie dürfen keine Haustiere halten.", "Vous pouvez avoir des animaux.", False),
            ("Wir bitten zu beachten, dass Tiere nicht gehalten werden dürfen.",
             "Veuillez noter que les animaux peuvent être détenus.", False),
            ("Sie müssen keine Unterlagen einreichen.", "Vous devez remettre des documents.", False),
            ("Les animaux ne sont pas autorisés.", "Haustiere sind erlaubt.", True),
            ("Personne ne peut entrer.", "Man darf eintreten.", True),
        ]:
            with self.subTest(source=source):
                self.assertIn("Translation withheld", self.finalize(source, target, reverse=reverse))
        for source, target, reverse in [
            ("Sie dürfen keine Haustiere halten.", "Vous ne pouvez pas avoir d'animaux.", False),
            ("Sie müssen keine Unterlagen einreichen und können sich direkt anmelden.",
             "Vous n'avez pas à remettre de documents et pouvez vous inscrire directement.", False),
            ("Niemand darf den Raum betreten.", "Personne ne peut entrer dans la pièce.", False),
            ("Les animaux ne sont pas autorisés.", "Haustiere sind nicht erlaubt.", True),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.finalize(source, target, reverse=reverse), target)

    def test_office_intro_preserves_later_obligations(self):
        intro = "Wir haben Ihnen Folgendes mitzuteilen"
        translation = "Nous vous communiquons ce qui suit"
        self.assertEqual(self.finalize(intro, translation), translation)
        source = intro + ": Sie müssen bezahlen."
        answer = translation + " : vous devez payer."
        self.assertEqual(self.finalize(source, answer), answer)
        for original, wrong in [
            (source, translation + " : vous pouvez payer."),
            ("Der Mieter hat den Umzug mitzuteilen.", "Le locataire peut annoncer le déménagement."),
            ("Die Tür ist gut zu verschliessen.", "La porte peut être bien fermée."),
        ]:
            with self.subTest(original=original):
                self.assertIn("Translation withheld", self.finalize(original, wrong))

    def test_office_forms_without_modal_verbs(self):
        for source, target, reverse in [
            ("Die Miete ist im Voraus zu bezahlen. Sie können einen Dauerauftrag einrichten.",
             "Le loyer doit être payé à l'avance. Vous pouvez établir un ordre permanent.", False),
            ("Die Anmeldung ist bis 15. März 2027 einzureichen. Das Formular darf nicht verändert werden.",
             "L'inscription doit être déposée d'ici au 15 mars 2027. Le formulaire ne doit pas être modifié.", False),
            ("Der Mieter hat Schäden zu melden. Er muss den Zutritt gewähren.",
             "Le locataire doit signaler les dommages. Il doit permettre l'accès.", False),
            ("Leider können wir dem Antrag nicht entsprechen. Sie können Einsprache erheben.",
             "Nous ne pouvons malheureusement pas donner suite à la demande. Vous pouvez faire opposition.", False),
            ("La demande doit être déposée par écrit.", "Das Gesuch ist schriftlich einzureichen.", True),
            ("Il est interdit de fumer. Les fenêtres doivent rester fermées.",
             "Rauchen ist untersagt. Die Fenster sind geschlossen zu halten.", True),
            ("Die Firma hat die Umzugskosten übernommen.",
             "L'entreprise a pris en charge les frais de déménagement.", False),
            ("Wir haben Ihre Einzugsdaten erhalten.", "Nous avons reçu vos dates d'emménagement.", False),
            ("Der Mieter hat die Umzugskosten zu tragen.",
             "Le locataire doit prendre en charge les frais de déménagement.", False),
            ("Le bureau est facile à trouver.", "Das Büro ist leicht zu finden.", True),
            ("Das Büro ist leicht zu finden.", "Le bureau est facile à trouver.", False),
            ("Das Büro ist gut zu erreichen.", "Le bureau est facile d'accès.", False),
        ]:
            with self.subTest(source=source):
                self.assertEqual(self.finalize(source, target, reverse=reverse), target)
        for source, target, reverse in [
            ("Die Rechnung ist bis 31. Januar 2027 zu bezahlen.",
             "La facture ne doit pas être payée d'ici au 31 janvier 2027.", False),
            ("Die Mieter haben die Regeln einzuhalten. Sie können den Keller nutzen.",
             "Les locataires devraient respecter les règles. Ils peuvent utiliser la cave.", False),
            ("Das Untervermieten ist untersagt. Sie müssen sich melden.",
             "La sous-location est autorisée. Vous devez vous annoncer.", False),
            ("La demande doit être déposée par écrit.", "Das Gesuch ist nicht schriftlich einzureichen.", True),
            ("La demande doit être déposée. Vous pouvez venir.", "Das Gesuch kann eingereicht werden. Sie können kommen.", True),
            ("Der Mieter hat die Umzugskosten zu tragen.",
             "Le locataire peut prendre en charge les frais de déménagement.", False),
        ]:
            with self.subTest(source=source):
                self.assertIn("Translation withheld", self.finalize(source, target, reverse=reverse))

    def test_translation_outlet_modality_matrix_in_both_directions(self):
        german = ("Sie sollten zahlen.", "Sie sollten nicht zahlen.", "Sie müssen zahlen.",
                  "Sie müssen nicht zahlen.", "Sie dürfen zahlen.", "Sie dürfen nicht zahlen.")
        french = ("Vous devriez payer.", "Vous ne devriez pas payer.", "Vous devez payer.",
                  "Vous n’êtes pas obligé de payer.", "Vous pouvez payer.", "Vous ne devez pas payer.")
        for i, de in enumerate(german):
            for j, fr in enumerate(french):
                with self.subTest(de=de, fr=fr):
                    self.assertEqual("Translation withheld" in self.finalize(de, fr), i != j)
                    self.assertEqual("Translation withheld" in self.finalize(fr, de, reverse=True), i != j)

    def test_phrases_preserve_negation_and_duties_in_both_directions(self):
        for de, fr in [
            ("Die Miete ist zu bezahlen.", "Le loyer peut être payé."),
            ("Zutritt ist nicht gestattet.", "L'accès est permis."),
            ("Rauchen ist nicht verboten.", "Il est interdit de fumer."),
            ("Sie müssen zahlen.", "Vous n'avez pas à payer."),
            ("Niemand darf eintreten.", "Vous pouvez entrer."),
            ("Sie dürfen nicht rauchen.", "Il n’est pas interdit de fumer."),
            ("Das Formular ist abzugeben. Sie können bleiben.", "Vous pouvez rester."),
            ("Sie dürfen keine Tiere halten.", "Les animaux sont autorisés."),
        ]:
            with self.subTest(de=de, fr=fr):
                self.assertIn("Translation withheld", self.finalize(de, fr))
                self.assertIn("Translation withheld", self.finalize(fr, de, reverse=True))
        for de, fr in [
            ("Der Zutritt ist nicht gestattet.", "L’accès n’est pas permis."),
            ("Das ist nicht verboten.", "Ce n'est pas interdit."),
            ("Sie sind verpflichtet zu zahlen.", "Vous devez payer."),
            ("Sie haben das Recht zu kündigen.", "Vous pouvez résilier."),
            ("Sie müssen nicht bezahlen.", "Il n’est pas nécessaire de payer."),
            ("Sie müssen zahlen und dürfen bleiben.", "Vous devez payer et pouvez rester."),
            ("Sie dürfen keine Tiere halten und müssen zahlen.", "Vous ne pouvez pas avoir d’animaux et devez payer."),
        ]:
            with self.subTest(de=de, fr=fr):
                self.assertEqual(self.finalize(de, fr), fr)
                self.assertEqual(self.finalize(fr, de, reverse=True), de)

    def test_unexpected_outlet_data_cannot_leave_unchecked_display_text(self):
        with self.assertLogs(level="ERROR") as logged:
            result = self.finalize("Quelle", "private text", display={"invalid": "private text"})
        self.assertIn("integrity check failed", result)
        self.assertNotIn("private text", result)
        self.assertNotIn("private text", str(logged.output))

    def test_failed_translation_check_withholds_the_text(self):
        outlet = self.tr["Filter"].outlet
        with mock.patch.dict(outlet.__globals__, {"translation_integrity_error": mock.Mock(side_effect=RecursionError)}), \
             self.assertLogs(level="ERROR"):
            self.assertIn("integrity check failed", self.finalize("Guten Tag", "Bonjour"))

    def test_advanced_completion_guard_keeps_valid_output(self):
        for role in self.office["ADVANCED"]:
            self.assertEqual(self.models[role]["meta"]["filterIds"], ["bc250_office_quality"])
            for text, reason, tokens, warn in [("{}", "stop", 8, False), ("", "stop", 0, True),
                                               ("{", "length", 12, True), ("{", "stop", 6144, True)]:
                msg = {"role": "assistant", "content": text, "finish_reason": reason,
                       "usage": {"completion_tokens": tokens}}
                result = asyncio.run(self.office["Filter"]().outlet({"model": role, "messages": [msg]}))
                self.assertEqual(result["messages"][0]["content"], self.office["WARNING"] if warn else text)
        self.assertIn("schema exactly", self.models["bc250-office-advanced-structured"]["params"]["system"])

    def test_deep_defers_if_retrieval_restarts_during_admission(self):
        with (
            mock.patch.object(DEEP, "_resident_models", side_effect=[[], [], [], [], ["jina"]]),
            self.assertRaisesRegex(RuntimeError, "retrieval resumed"),
        ):
            DEEP.ensure_competing_lanes_clear()

    def test_deep_measures_attachments_before_eviction(self):
        role = "bc250-office-deep-reasoning"
        def files(count):
            return [{"id": str(i), "type": "file"} for i in range(count)]
        with (
            mock.patch.object(DEEP.asyncio, "to_thread", new_callable=mock.AsyncMock) as worker,
            mock.patch.object(DEEP, "_attached_text", new_callable=mock.AsyncMock) as text,
        ):
            for count, content in [(4, "short"), (1, "x" * 30_001), (3, "x" * 10_001), (1, None)]:
                text.return_value = content
                with self.subTest(count=count), self.assertRaisesRegex(ValueError, "30 000"):
                    asyncio.run(DEEP.Filter().inlet({"model": role, "files": files(count)}))
            worker.assert_not_awaited()
            # The same upload can appear in the body and in the metadata. It counts once.
            text.return_value = "x" * 10_000
            body = asyncio.run(DEEP.Filter().inlet({"model": role, "files": files(3)}, {"files": files(3)}))
            self.assertEqual([item["context"] for item in body["files"]], ["full"] * 3)
            worker.assert_awaited_once_with(DEEP.ensure_competing_lanes_clear)

    def test_deep_reads_stored_text_and_not_the_browser_copy(self):
        stored = mock.Mock(user_id="owner", data={"content": "stored text"})
        module = mock.Mock(Files=mock.Mock(get_file_by_id=mock.AsyncMock(return_value=stored)))
        with mock.patch.dict(sys.modules, {"open_webui": mock.Mock(), "open_webui.models": mock.Mock(),
                                           "open_webui.models.files": module}):
            item = {"id": "f", "type": "file", "file": {"data": {"content": "x"}}}
            owner = {"id": "owner"}
            self.assertEqual(asyncio.run(DEEP._attached_text(item, owner)), "stored text")
            self.assertIsNone(asyncio.run(DEEP._attached_text(item)))
            body = {"files": [item, {**item, "name": "other"}]}
            asyncio.run(DEEP._prepare_files(body, {}, owner))
            self.assertEqual(body["files"], [{"type": "file", "id": "f", "context": "full"}])
            stored.data["content"] = "x" * 30_001
            with self.assertRaisesRegex(ValueError, "30 000"):
                asyncio.run(DEEP._prepare_files(body, {}, owner))
        pasted = {"type": "text", "file": {"data": {"content": "pasted"}}}
        self.assertEqual(asyncio.run(DEEP._attached_text(pasted)), "pasted")
        self.assertIsNone(asyncio.run(DEEP._attached_text({"type": "text"})))
        # Open WebUI 0.14.3 sends this shape from a temporary chat.
        temporary = {"type": "text", "id": "t", "file": "", "collection_name": "", "content": "temporary"}
        self.assertEqual(asyncio.run(DEEP._attached_text(temporary)), "temporary")
        body = {"files": [temporary]}
        asyncio.run(DEEP._prepare_files(body, {}, None))
        self.assertEqual((body["files"][0]["context"], body["files"][0]["content"]), ("full", "temporary"))
        with self.assertRaisesRegex(ValueError, "30 000"):
            asyncio.run(DEEP._prepare_files(body, {"files": [temporary | {"content": "different"}]}, None))
        for refused in (
            temporary | {"content": "x" * 30_001},
            temporary | {"collection_name": "web-search"},
            temporary | {"file": {"data": {}}},
        ):
            with self.assertRaisesRegex(ValueError, "30 000"):
                asyncio.run(DEEP._prepare_files({"files": [refused]}, {}, None))

    def test_deep_checks_file_access_and_rejects_conflicting_inline_copies(self):
        reader = mock.Mock(id="reader")
        check = mock.AsyncMock(return_value=False)
        stored = mock.Mock(user_id="owner", data={"content": "shared"})
        modules = {
            "open_webui.models.files": mock.Mock(Files=mock.Mock(get_file_by_id=mock.AsyncMock(return_value=stored))),
            "open_webui.models.users": mock.Mock(Users=mock.Mock(get_user_by_id=mock.AsyncMock(return_value=reader))),
            "open_webui.utils.access_control.files": mock.Mock(has_access_to_file=check),
        }
        request = {"model": "bc250-office-deep-reasoning", "files": [{"type": "file", "id": "shared-id"}]}
        with (
            mock.patch.dict(sys.modules, modules),
            mock.patch.object(DEEP.asyncio, "to_thread", new_callable=mock.AsyncMock) as worker,
        ):
            with self.assertRaisesRegex(ValueError, "Documents"):
                asyncio.run(DEEP.Filter().inlet(request, __user__={"id": "reader"}))
            worker.assert_not_awaited()
            check.assert_awaited_once_with("shared-id", "read", reader)
            check.return_value = True
            asyncio.run(DEEP.Filter().inlet(request, __user__={"id": "reader"}))
            worker.assert_awaited_once()
        copies = [{"type": "text", "id": "t", "file": {"data": {"content": c}}} for c in ("x" * 30_001, "x")]
        with self.assertRaisesRegex(ValueError, "Documents"):
            asyncio.run(DEEP._prepare_files({"files": copies}, {}, None))

    def test_deep_offloads_admission_and_defers_indexed_requests(self):
        role = "bc250-office-deep-reasoning"
        self.assertEqual(self.models[role]["params"]["custom_params"]["think"], "medium")
        with mock.patch.object(DEEP.asyncio, "to_thread", new_callable=mock.AsyncMock) as worker:
            with self.assertRaisesRegex(ValueError, "Documents"):
                asyncio.run(DEEP.Filter().inlet({"model": role}, {"files": [{"type": "collection"}]}))
            worker.assert_not_awaited()
            asyncio.run(DEEP.Filter().inlet({"model": role}))
            worker.assert_awaited_once_with(DEEP.ensure_competing_lanes_clear)
        with (
            mock.patch.object(DEEP, "_json_call", return_value={"models": [{}]}),
            self.assertRaises(RuntimeError),
        ):
            DEEP.ensure_competing_lanes_clear()


if __name__ == "__main__":
    unittest.main()
