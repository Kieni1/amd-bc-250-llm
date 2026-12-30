from __future__ import annotations

import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOTSTRAP = ROOT / "install"
INSTALLER = ROOT / "cmd/system/install.sh"


def _run_tty_bash(body: str, *, extra_env: dict[str, str] | None = None) -> tuple[int, str]:
    env = os.environ.copy()
    env.pop("NO_COLOR", None)
    env.update(extra_env or {})
    master, slave = os.openpty()
    proc = subprocess.Popen(
        ["bash", "-c", body],
        stdin=subprocess.DEVNULL,
        stdout=slave,
        stderr=slave,
        env=env,
        close_fds=True,
    )
    os.close(slave)
    chunks: list[bytes] = []
    try:
        while True:
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(master)
    return proc.wait(timeout=10), b"".join(chunks).decode("utf-8", errors="replace")


def _write_fake_jq(fake_bin: Path) -> None:
    fake_bin.mkdir(exist_ok=True)
    jq = fake_bin / "jq"
    jq.write_text(
        r'''#!/usr/bin/env python3
import json
import sys

args = sys.argv[1:]
if len(args) != 3 or args[0] != "-r":
    raise SystemExit(64)
query, path = args[1:]
with open(path, encoding="utf-8") as handle:
    data = json.load(handle)


def emit(value):
    if not value:
        return
    if value.endswith(":latest"):
        value = value[:-7]
    print(value)


if query == '.models[] | select(.is_active == true) | .base_model_id // empty | sub(":latest$"; "")':
    for model in data.get("models", []):
        if model.get("is_active") is True:
            emit(model.get("base_model_id"))
elif query == '(.task.SYSTEM_MODEL // empty | sub(":latest$"; "")), (.embedding.RAG_EMBEDDING_MODEL // empty | sub(":latest$"; ""))':
    emit(data.get("task", {}).get("SYSTEM_MODEL"))
    emit(data.get("embedding", {}).get("RAG_EMBEDDING_MODEL"))
else:
    raise SystemExit(64)
''',
        encoding="utf-8",
    )
    jq.chmod(0o755)


def source_probe(body: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        fake_bin = Path(tmp) / "bin"
        _write_fake_jq(fake_bin)
        env = os.environ.copy()
        env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"
        env["BC250_RUNTIME_DIR"] = tmp
        return subprocess.run(
            [
                "bash",
                "-c",
                f'source "$1"\nOWUI_VERIFY_TOKEN_FILE="$2/install-openwebui-token"\nHF_SESSION_FILE="$2/install-hf-session"\n{body}',
                "installer-test",
                str(INSTALLER),
                tmp,
            ],
            stdin=subprocess.DEVNULL,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            check=False,
        )


class InstallerTests(unittest.TestCase):
    def test_openwebui_token_validator_rejects_symlink(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        start = source.index("validate_owui_token_file() {")
        end = source.index("\ncleanup_sensitive_runtime() {", start)
        function = source[start:end]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "token"
            target.write_text("secret\n", encoding="utf-8")
            target.chmod(0o600)
            link = Path(tmp) / "token-link"
            link.symlink_to(target)
            command = (
                "DEFAULT_OWUI_TOKEN_FILE=/var/lib/bc250-llm-server/secrets/openwebui-admin.key\n"
                + function
                + '\nvalidate_owui_token_file "$1"'
            )
            result = subprocess.run(
                ["bash", "-c", command, "test", str(link)],
                text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must not be a symlink", result.stderr)

    def test_bootstrap_selects_by_header_and_verifies_handoff(self) -> None:
        source = BOOTSTRAP.read_text()
        body = source[source.index("query="):source.index("exec bc250 install")]
        harness = r"""
set -Eeuo pipefail
RPM_PATH="$1"
rpm() {
  if [[ "$1" == -q ]]; then
    printf '%s' "$INSTALLED_HEADER"
  else
    cat "${!#}"
  fi
}
dnf() { echo "selected:${!#}"; }
"""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            header = "bc250-llm-server|x86_64|0|0.21.0|1.fc45"
            main = directory / "bc250-llm-server-0.21.0-1.fc45.x86_64.rpm"
            main.write_text(header)
            debug = directory / "bc250-llm-server-debugsource-0.21.0-1.fc45.x86_64.rpm"
            debug.write_text(header.replace("server|", "server-debugsource|"))

            def probe(target: Path, installed: str = header) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    ["bash", "-c", harness + body, "bootstrap", str(target)],
                    env={**os.environ, "INSTALLED_HEADER": installed},
                    text=True, capture_output=True, check=False,
                )

            result = probe(directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"selected:{main}", result.stdout)
            self.assertEqual(probe(debug).returncode, 2)
            self.assertEqual(probe(main, "stale").returncode, 1)
            (directory / "bc250-llm-server-older.x86_64.rpm").write_text(header)
            self.assertEqual(probe(directory).returncode, 2)

    def test_failed_runtime_swap_restores_previous_binary_and_libraries(self) -> None:
        helper = (ROOT / "cmd/system/install-ollama.sh").read_text()
        swap = helper[helper.index('  stage="$(mktemp'):helper.index('\nfi\n\n[[ -x /usr/local/bin/ollama')]
        harness = r"""
set -Eeuo pipefail
install_root="$1"
tmp="$1/archive"
etc_unit="$1/override"
systemctl() {
  if [[ "$1" == is-active ]]; then [[ "$3" == ollama.service ]]; return; fi
  echo "$*"
}
restorecon() { :; }
tar() {
  mkdir -p "$stage/bin" "$stage/lib/ollama"
  printf new > "$stage/bin/ollama"
  chmod 755 "$stage/bin/ollama"
  printf new > "$stage/lib/ollama/test"
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = [root / "bin/ollama", root / "lib/ollama/test"]
            for file in files:
                file.parent.mkdir(parents=True)
                file.write_text("old")
            result = subprocess.run(
                ["bash", "-c", harness + swap + '\n[[ $(cat "$1/bin/ollama") == new ]]\nexit 42',
                 "swap", str(root)], capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 42, result.stderr)
            self.assertIn("start ollama.service", result.stdout)
            for file in files:
                self.assertEqual(file.read_text(), "old")
            self.assertFalse(list(root.glob(".bc250-ollama.*")))

    def test_bootstrap_only_installs_rpm_and_hands_off(self) -> None:
        source = BOOTSTRAP.read_text()
        self.assertNotIn("dnf upgrade", source)
        self.assertIn("--setopt=install_weak_deps=False --exclude=ollama", source)
        self.assertIn("exec bc250 install", source)
        self.assertIn("exec bc250 install", source)
        self.assertLess(len(source.splitlines()), 50)
        self.assertLess(source.index("--help"), source.index("EUID"))

    def test_packaged_installer_is_pre_v1_greenfield_and_uses_package_runtime_pins(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("pre-1.0", source)
        self.assertIn('source "$runtime_env"', source)
        self.assertNotIn('BC250_OLLAMA_VERSION="0.34.0"', source)
        result = subprocess.run(["bash", str(INSTALLER), "--help"], text=True, stdout=subprocess.PIPE, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("sudo bc250 install", result.stdout)

    def test_installer_cleans_stale_package_python_bytecode_in_bounded_roots(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            libexec = root / "libexec"
            share = root / "share"
            outside = root / "outside"
            for base in (libexec, share, outside):
                (base / "__pycache__").mkdir(parents=True)
                (base / "__pycache__/module.cpython-314.pyc").write_bytes(b"cache")
                (base / "module.pyo").write_bytes(b"cache")
            env = {**os.environ, "BC250_LIBEXEC": str(libexec), "BC250_SHARE": str(share)}
            result = subprocess.run(["bash", "-c", 'source "$1"; cleanup_package_python_bytecode', "installer-bytecode-test", str(INSTALLER)], env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
            self.assertEqual(result.returncode, 0, result.stdout)
            for base in (libexec, share):
                self.assertFalse((base / "__pycache__").exists())
                self.assertFalse((base / "module.pyo").exists())
            self.assertTrue((outside / "__pycache__/module.cpython-314.pyc").exists())
            self.assertTrue((outside / "module.pyo").exists())

    def test_installer_bytecode_cleanup_fails_closed_when_scan_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            libexec = root / "libexec"
            share = root / "share"
            fake_bin = root / "bin"
            libexec.mkdir()
            share.mkdir()
            fake_bin.mkdir()
            fake_find = fake_bin / "find"
            fake_find.write_text(
                "#!/usr/bin/env bash\necho 'simulated find failure' >&2\nexit 1\n",
                encoding="utf-8",
            )
            fake_find.chmod(0o755)
            env = {
                **os.environ,
                "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}",
                "BC250_LIBEXEC": str(libexec),
                "BC250_SHARE": str(share),
            }
            result = subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1"; cleanup_package_python_bytecode',
                    "installer-bytecode-failure-test",
                    str(INSTALLER),
                ],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(
                "ERROR: failed to remove stale Python cache directories",
                result.stdout,
            )

    def test_official_ollama_install_keeps_conflict_guard(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("rpm -e --test ollama", source)
        self.assertIn("Refusing to install a second Ollama copy", source)
        self.assertIn('requested="$BC250_OLLAMA_VERSION"', source)

    def test_ollama_payload_is_exact_version_and_hash_pinned(self) -> None:
        helper = (ROOT / "cmd/system/install-ollama.sh").read_text()
        runtime = (ROOT / "config/runtime.env").read_text()
        self.assertIn("BC250_OLLAMA_PAYLOAD_URL=", runtime)
        self.assertIn("BC250_OLLAMA_PAYLOAD_SHA256=", runtime)
        self.assertIn("ollama-linux-amd64.tar.zst", runtime)
        self.assertIn("Ollama payload SHA-256 mismatch", helper)
        self.assertIn("tar --zstd -xf", helper)
        self.assertIn("systemctl stop ollama-agent.service", helper)
        self.assertIn("systemctl restart ollama.service ollama-task.service ollama-embedding.service", helper)
        self.assertIn("package-owned Ollama service is missing", helper)
        self.assertIn("refusing to overwrite a custom Ollama service override", helper)
        self.assertNotIn("ollama.com/install.sh", helper)

    def test_ollama_unit_recognizer_rejects_upstream_like_customization(self) -> None:
        helper = (ROOT / "cmd/system/install-ollama.sh").read_text()
        start = helper.index("is_upstream_generated_unit() {")
        end = helper.index("\n}", start) + 2
        function = helper[start:end]
        upstream = """[Unit]\nDescription=Ollama Service\nAfter=network-online.target\n[Service]\nExecStart=/usr/local/bin/ollama serve\nUser=ollama\nGroup=ollama\nRestart=always\nRestartSec=3\nEnvironment=\"PATH=/usr/local/bin:/usr/bin\"\n[Install]\nWantedBy=default.target\n"""
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "ollama.service"
            unit.write_text(upstream)
            accepted = subprocess.run(["bash", "-c", function + '\nis_upstream_generated_unit "$1"', "unit-test", str(unit)], check=False)
            self.assertEqual(accepted.returncode, 0)
            unit.write_text(upstream.replace("[Install]", 'Environment=\"OLLAMA_DEBUG=1\"\n[Install]'))
            rejected = subprocess.run(["bash", "-c", function + '\nis_upstream_generated_unit "$1"', "unit-test", str(unit)], check=False)
            self.assertNotEqual(rejected.returncode, 0)
        self.assertLess(helper.index('if [[ -e "$etc_unit"'), helper.index("if ((run_install))"))
        self.assertIn('rm -f -- "$etc_unit"', helper)

    def test_installer_update_ollama_flag_reaches_pinned_helper(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn('INSTALL_OLLAMA="$LIBEXEC_DIR/install-ollama.sh"', source)
        self.assertIn('OLLAMA_REINSTALL="${BC250_UPDATE_OLLAMA:-0}" "$INSTALL_OLLAMA"', source)
        self.assertIn('INSTALL_OLLAMA="$LIBEXEC_DIR/install-ollama.sh"', source)


    def test_command_reference_marks_critical_mutations_with_sudo(self) -> None:
        commands = (ROOT / "docs/OPERATIONS.md").read_text()
        for example in (
            "sudo bc250 install",
            "sudo bc250 install",
            "sudo bc250 advanced ollama-profile balanced",
            "sudo bc250-40cu status",
            "sudo bc250-cu-live-manager",
            "sudo bc250 advanced agent enter",
            "sudo bc250 storage dedupe",
            "sudo bc250 maintenance status",
            "sudo bc250 reset [--yes]",
        ):
            self.assertIn(example, commands)
        self.assertIn("bc250 advanced agent topology", commands)
        self.assertIn("bc250 storage status", commands)

    def test_one_unified_model_selection_is_used_after_required_active_roles(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("bc250 model status all --include-disabled --compact", source)
        self.assertNotIn("bc250 model status all --compact", source)
        self.assertIn("BC250_MODEL_SELECTION", source)
        self.assertIn("select(.is_active == true)", source)
        self.assertIn(".task.SYSTEM_MODEL", source)
        self.assertIn(".embedding.RAG_EMBEDDING_MODEL", source)
        self.assertNotIn("PACKAGE_DEFAULT_AGENT_MODEL", source)
        self.assertIn("Optional Agent models remain add-ons and are not downloaded by the baseline installer.", source)
        self.assertIn('bc250 model apply all "$required_csv"', source)
        self.assertIn('bc250 model install "$selection"', source)
        self.assertNotIn('bc250 model apply all "$selection"', source)
        self.assertIn('BC250_MODELCTL_CURRENT_SUMMARY=1', source)
        self.assertIn('standalone MTP artifacts are included in the same catalog overview', source)
        self.assertIn('MTP requires explicit selection', source)
        self.assertIn('Standalone MTP artifacts remain explicit opt-ins', source)
        self.assertIn('Review, reconcile, or install optional models now? [y/N]:', source)
        self.assertIn('Already-installed optional models may have package-owned registrations/Modelfiles reconciled', source)
        self.assertIn('package-update=${package_update_count:-0}', source)
        self.assertIn('local-drift=${local_drift_count:-0}', source)
        self.assertNotIn('bc250 model apply mtp', source)
        for old in ("BC250_PRODUCTION_SELECTION", "BC250_TASK_SELECTION", "BC250_AGENTIC_SELECTION", "BC250_EMBEDDING_SELECTION", "BC250_EXPERIMENT_SELECTION", "BC250_MTP_SELECTION"):
            self.assertNotIn(old, source)

    def test_noninteractive_unselected_models_install_baseline_without_reading_stdin(self) -> None:
        result = source_probe('''
input_is_interactive() { return 1; }
require_progress_terminal() { :; }
prepare_hf_authentication() { :; }
bc250() { local cmd="$1"; shift; [[ "$cmd" == model ]] || return 64; printf 'model:%s\n' "$*"; }
step_7_models
''')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("model:status all --compact", result.stdout)
        self.assertNotIn("model:status mtp --include-disabled --compact", result.stdout)
        for model in (
            "prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl",
            "prod-gemma4-e4b-unsloth-qat-ud-q4-k-xl",
            "prod-translate-gemma4-sub-e4b-17s-q4-k-xl",
            "prod-qwen35-9b-unsloth-q6-k",
            "prod-gpt-oss20b-ggml-org-mxfp4",
            "task-lfm25-1.2b-instruct-liquidai-q6-k",
            "embed-jina-v5-small-retrieval-q4-k-m",
        ):
            self.assertIn(model, result.stdout)
        self.assertNotIn("agentic-ornith15-9b-ornith-q5-k-m", result.stdout)
        self.assertIn("no additional models selected", result.stdout)
        self.assertEqual(result.stdout.count("model:apply"), 1)

    def test_noninteractive_unified_selection_dispatches_once(self) -> None:
        result = source_probe('''
input_is_interactive() { return 1; }
require_progress_terminal() { :; }
prepare_hf_authentication() { :; }
bc250() { local cmd="$1"; shift; [[ "$cmd" == model ]] || return 64; printf 'model:%s\\n' "$*"; }
BC250_MODEL_SELECTION='recommended,19-20'
step_7_models
''')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("model:install recommended,19-20", result.stdout)
        self.assertNotIn("model:status mtp --include-disabled --compact", result.stdout)
        self.assertNotIn("model:apply mtp", result.stdout)
        self.assertIn("prod-translate-gemma4-sub-e4b-17s-q4-k-xl", result.stdout)
        self.assertIn("task-lfm25-1.2b-instruct-liquidai-q6-k", result.stdout)
        self.assertIn("embed-jina-v5-small-retrieval-q4-k-m", result.stdout)
        self.assertEqual(result.stdout.count("model:apply"), 1)
        self.assertEqual(result.stdout.count("model:install"), 1)

    def test_installer_mtp_inventory_is_visible_only_after_optional_review(self) -> None:
        result = source_probe(r'''
input_is_interactive() { return 0; }
require_progress_terminal() { :; }
prepare_hf_authentication() { :; }
read_count=0
read() {
  read_count=$((read_count + 1))
  local target="${@: -1}"
  if ((read_count == 1)); then
    printf -v "$target" '%s' y
  else
    printf -v "$target" '%s' ''
  fi
}
bc250() {
  local cmd="$1"; shift
  [[ "$cmd" == model ]] || return 64
  if [[ "$1 $2 $3" == "status all --include-disabled" ]]; then
    printf 'Production models:\n  0) prod-a [CURRENT]\nMTP models:\n  33) qwen3.5-9b-mtp [FETCHED, VERIFIED]\n'
  else
    printf 'model:%s\n' "$*"
  fi
}
step_7_models
''')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Model catalog/status", result.stdout)
        self.assertIn("MTP models:", result.stdout)
        self.assertIn("33) qwen3.5-9b-mtp", result.stdout)
        self.assertIn("[FETCHED, VERIFIED]", result.stdout)
        self.assertIn("explicit opt-ins", result.stdout)

    def test_original_noninteractive_input_survives_transcript_pty(self) -> None:
        result = source_probe('''
BC250_INPUT_INTERACTIVE=0
input_is_interactive && exit 9 || exit 0
''')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("BC250_INPUT_INTERACTIVE", INSTALLER.read_text())

    def test_model_download_progress_terminal_is_explicit(self) -> None:
        source = INSTALLER.read_text()
        block = source[source.index("step_7_models() {"):source.index("step_8_application_services() {")]
        self.assertIn("require_progress_terminal", block)
        self.assertLess(block.index("require_progress_terminal"), block.index("bc250 model apply all"))

    def test_runtime_topology_is_established_before_model_registration(self) -> None:
        source = INSTALLER.read_text()
        main = source[source.index("main() {"):]
        order = [main.index(name) for name in (
            "step_6_runtime_topology",
            "step_7_models",
            "step_8_application_services",
            "step_9_open_webui",
            "step_10_verify",
            "step_11_maintenance",
        )]
        self.assertEqual(order, sorted(order))
        plan = source[source.index("show_plan() {"):source.index("wait_for_open_webui() {")]
        self.assertLess(plan.index("core verification"), plan.index("local maintenance"))
        help_text = subprocess.run(
            ["bash", str(INSTALLER), "--help"],
            text=True, stdout=subprocess.PIPE, check=False,
        ).stdout
        self.assertIn("verifies the core appliance", help_text)
        topology = source[source.index("step_6_runtime_topology() {"):source.index("step_7_models() {")]
        self.assertIn("ollama.service ollama-task.service ollama-embedding.service ollama-agent.service", topology)
        self.assertIn("systemctl enable ollama.service ollama-task.service ollama-embedding.service", topology)
        self.assertIn('FragmentPath --value "$unit"', topology)
        self.assertIn('/usr/lib/systemd/system/$unit', topology)
        self.assertIn("bc250 advanced agent leave", topology)

    def test_agent_mode_switches_static_topology_and_restores_normal(self) -> None:
        script = ROOT / "cmd/system/agent-mode.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            log = tmpdir / "systemctl.log"
            state = tmpdir / "state"
            state.mkdir()
            for unit in ("ollama.service", "ollama-task.service", "ollama-embedding.service"):
                (state / unit).touch()
            systemctl = tmpdir / "systemctl"
            systemctl.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    printf 'systemctl:%s\n' "$*" >> "$BC250_TEST_LOG"
                    cmd=${1:-}; shift || true
                    case "$cmd" in
                      cat|status) exit 0 ;;
                      start)
                        if [[ " $* " == *' ollama-agent.service '* ]]; then
                          rm -f "$BC250_TEST_STATE/ollama.service" \
                            "$BC250_TEST_STATE/ollama-task.service" \
                            "$BC250_TEST_STATE/ollama-embedding.service"
                          touch "$BC250_TEST_STATE/ollama-agent.service"
                        else
                          rm -f "$BC250_TEST_STATE/ollama-agent.service"
                          for unit in "$@"; do touch "$BC250_TEST_STATE/$unit"; done
                        fi
                        exit 0 ;;
                      is-active)
                        [[ ${1:-} == --quiet ]] && shift
                        [[ -f "$BC250_TEST_STATE/${1:-}" ]] && exit 0
                        exit 3 ;;
                    esac
                    exit 0
                    """
                ),
                encoding="utf-8",
            )
            curl = tmpdir / "curl"
            curl.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    url=${@: -1}
                    case "$url" in
                      *:11434/*) unit=ollama.service ;;
                      *:11435/*) unit=ollama-task.service ;;
                      *:11436/*) unit=ollama-agent.service ;;
                      *:11437/*) unit=ollama-embedding.service ;;
                      *) exit 1 ;;
                    esac
                    [[ -f "$BC250_TEST_STATE/$unit" ]]
                    """
                ),
                encoding="utf-8",
            )
            systemctl.chmod(0o755)
            curl.chmod(0o755)
            env = {
                "PATH": f"{tmpdir}:/usr/bin:/bin",
                "BC250_TEST_LOG": str(log),
                "BC250_TEST_STATE": str(state),
            }
            result = subprocess.run(
                [
                    "bash", "-c",
                    'script="$1"; set --; source "$script"; enter_agent; leave_agent',
                    "agent-mode-test", str(script),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            calls = log.read_text()
            self.assertIn("systemctl:start ollama-agent.service", calls)
            self.assertIn(
                "systemctl:start ollama.service ollama-task.service ollama-embedding.service",
                calls,
            )
            self.assertFalse((state / "ollama-agent.service").exists())
            for unit in ("ollama.service", "ollama-task.service", "ollama-embedding.service"):
                self.assertTrue((state / unit).exists())

    def test_agent_mode_normal_alias_reuses_leave_convergence(self) -> None:
        source = (ROOT / "cmd/system/agent-mode.sh").read_text(encoding="utf-8")
        self.assertIn("enter|leave|normal|status", source)
        self.assertIn("leave|normal) need_root; leave_agent", source)
        self.assertIn("Normal runtime topology restored.", source)
        self.assertIn("Return to normal mode with: sudo bc250 advanced agent normal", source)

    def test_agent_mode_rejects_nonexclusive_service_state(self) -> None:
        script = ROOT / "cmd/system/agent-mode.sh"
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            systemctl = tmpdir / "systemctl"
            systemctl.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    case "${1:-}" in
                      cat|start|status) exit 0 ;;
                      is-active) exit 0 ;;
                    esac
                    exit 0
                    """
                ),
                encoding="utf-8",
            )
            curl = tmpdir / "curl"
            curl.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            systemctl.chmod(0o755)
            curl.chmod(0o755)
            result = subprocess.run(
                [
                    "bash", "-c", 'script="$1"; set --; source "$script"; enter_agent',
                    "agent-mode-test", str(script),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env={"PATH": f"{tmpdir}:/usr/bin:/bin"},
                check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("restoring normal mode", result.stdout)
            self.assertIn("not exclusive", result.stdout)


    def test_fresh_install_lifecycle_defers_open_webui_until_models(self) -> None:
        # First invocation reaches the primary reboot boundary before topology,
        # model or application phases. This is a hermetic lifecycle contract,
        # not a VM/reboot integration framework.
        first = source_probe('''
require_root() { :; }
capture_input_mode() { :; }
start_transcript() { :; }
show_plan() { printf 'phase:plan\n'; }
step_1_grow_root_filesystem() { printf 'phase:grow\n'; }
step_2_update_fedora() { printf 'phase:update\n'; }
step_3_install_ollama() { printf 'phase:ollama\n'; }
step_4_memory_and_swap() { printf 'phase:memory\n'; }
request_primary_reboot_if_needed() { printf 'phase:reboot\n'; exit 10; }
step_5_prepare_40cu() { printf 'UNEXPECTED:40cu\n'; }
step_6_runtime_topology() { printf 'UNEXPECTED:topology\n'; }
step_7_models() { printf 'UNEXPECTED:models\n'; }
step_8_application_services() { printf 'UNEXPECTED:applications\n'; }
main
''')
        self.assertEqual(first.returncode, 10, first.stdout)
        self.assertIn("phase:reboot", first.stdout)
        self.assertNotIn("UNEXPECTED:", first.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            log = tmpdir / "lifecycle.log"
            enable_target = tmpdir / "open-webui.container.d" / "90-enable.conf"
            enable_source = ROOT / "config/openwebui/open-webui-enable.conf"
            body = r'''
systemctl() {
  printf 'systemctl:%s\n' "$*" >> "$BC250_TEST_LOG"
  case "${1:-}" in
    cat) return 0 ;;
    show) printf '/usr/lib/systemd/system/%s\n' "${!#}"; return 0 ;;
    is-active) return 0 ;;
  esac
  return 0
}
bc250() {
  local cmd="$1"; shift
  case "$cmd" in
    advanced)
      local sub="$1"; shift
      case "$sub" in
        agent) printf 'mode:%s\n' "$*" >> "$BC250_TEST_LOG" ;;
        openwebui) printf 'openwebui:%s\n' "$*" >> "$BC250_TEST_LOG" ;;
        *) return 64 ;;
      esac
      ;;
    model) printf 'model:%s\n' "$*" >> "$BC250_TEST_LOG" ;;
    *) return 64 ;;
  esac
}
firewall-cmd() { printf 'firewall:%s\n' "$*" >> "$BC250_TEST_LOG"; }
setsebool() { :; }
podman() {
  case "$*" in
    "inspect --format {{.ImageName}} tika")
      printf 'apache/tika:4.3.0-full@sha256:877baa00c9d3af6106224467c7c3e15a11a676ec0c81681edf9fd6d54c400e7e\n'
      ;;
    "image inspect --format {{.Digest}} "*)
      printf 'sha256:d7607239d4e9c2dc1fd396f41a370576a334aef28f767e5bc5511247a1e1adf7\n'
      ;;
    "exec open-webui getent hosts "*) return 0 ;;
    "exec open-webui python -c "*) printf 'Apache Tika 4.3.0\n' ;;
    *) return 0 ;;
  esac
}
require_progress_terminal() { :; }
prepare_hf_authentication() { :; }
input_is_interactive() { return 1; }
step_6_runtime_topology
step_7_models
step_8_application_services
'''
            fake_bin = tmpdir / "bin"
            _write_fake_jq(fake_bin)
            test_run = tmpdir / "run"
            test_run.mkdir()
            env = {
                "PATH": f"{fake_bin}:/usr/bin:/bin",
                "BC250_TEST_LOG": str(log),
                "BC250_TEST_RUN_DIR": str(test_run),
                "BC250_RUNTIME_DIR": str(test_run),
                "BC250_OWUI_ENABLE_SOURCE": str(enable_source),
                "BC250_OWUI_ENABLE_DROPIN": str(enable_target),
            }
            resumed = subprocess.run(
                [
                    "bash",
                    "-c",
                    'source "$1"\nOWUI_VERIFY_TOKEN_FILE="$BC250_TEST_RUN_DIR/install-openwebui-token"\nHF_SESSION_FILE="$BC250_TEST_RUN_DIR/install-hf-session"\n' + body,
                    "lifecycle-test",
                    str(INSTALLER),
                ],
                stdin=subprocess.DEVNULL,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                check=False,
            )
            self.assertEqual(resumed.returncode, 0, resumed.stdout)
            calls = log.read_text()
            required = calls.index("model:apply all prod-gemma4-e2b-unsloth-qat-ud-q4-k-xl")
            owui = calls.index("systemctl:start tika.service open-webui.service")
            self.assertLess(required, owui)
            self.assertIn("mode:leave", calls)
            self.assertFalse(enable_target.exists())

    def test_stale_tika_identity_restarts_only_tika_when_network_is_healthy(self) -> None:
        result = source_probe(r'''
systemctl() {
  case "$1" in
    is-active) return 0 ;;
    show) return 0 ;;
    restart)
      printf 'restart:%s\n' "$2"
      [[ "$2" == tika.service ]] && TIKA_REFRESHED=1
      return 0
      ;;
    *) return 0 ;;
  esac
}
firewall-cmd() { [[ "$*" == *--query-service=http* ]] && return 0; return 0; }
setsebool() { :; }
prepare_openwebui_migration_backup() { :; }
hold_open_webui_publication() { :; }
application_network_healthy() { return 0; }
tika_expected_version() { printf '4.3.0\n'; }
tika_running_version() { [[ ${TIKA_REFRESHED:-0} == 1 ]] && printf 'Apache Tika 4.3.0\n' || printf 'Apache Tika 4.0.0\n'; }
tika_container_digest() { [[ ${TIKA_REFRESHED:-0} == 1 ]] && printf '%s\n' "$BC250_TIKA_IMAGE_DIGEST" || printf 'sha256:%064d\n' 0; }
tika_runtime_identity_match() { [[ ${TIKA_REFRESHED:-0} == 1 ]]; }
wait_for_tika_runtime_identity() { tika_runtime_identity_match; }
step_8_application_services
''')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout.count("restart:tika.service"), 1)
        self.assertNotIn("restart:open-webui.service", result.stdout)
        self.assertIn("Tika runtime identity differs from the package pin", result.stdout)
        self.assertIn("Tika runtime identity: current", result.stdout)

    def test_tika_upgrade_convergence_is_identity_aware_and_targeted(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        block = source[source.index("step_8_application_services() {"): source.index("show_plan() {")]
        self.assertIn("tika_runtime_identity_match", block)
        self.assertIn("Tika runtime identity differs from the package pin; recreating tika.service.", block)
        self.assertIn("systemctl restart tika.service", block)
        self.assertIn("Runtime identities: checking...", block)
        self.assertIn("wait_for_tika_runtime_identity", block)
        self.assertNotIn("networking is healthy; restart not required", block.lower())
        self.assertIn("Optional catalog entries unavailable for registration:", source)
        self.assertIn("(non-blocking)", source)

    def test_setup_plan_covers_resume_decision_points(self) -> None:
        source = INSTALLER.read_text()
        block = source[source.index("show_plan() {"):source.index("wait_for_open_webui() {")]
        for label in ("root grow", "Fedora update", "Ollama", "TTM profile", "swap", "40-CU", "root filesystem available", "VG expansion available", "root grow required", "Reboot required"):
            self.assertIn(label, block)
        self.assertIn("repository check/update in step 2", block)
        self.assertNotIn("${kernel:-current}", block)

    def test_primary_reboot_happens_after_update_ollama_and_memory(self) -> None:
        source = INSTALLER.read_text()
        main = source[source.index("main() {"):]
        order = [main.index(name) for name in ("step_2_update_fedora", "step_3_install_ollama", "step_4_memory_and_swap", "request_primary_reboot_if_needed", "step_5_check_cu_routing")]
        self.assertEqual(order, sorted(order))

    def test_cu_setup_uses_live_manager_without_kernel_module_build(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("step_5_check_cu_routing", source)
        self.assertIn("Optional configuration:", source)
        self.assertIn("sudo bc250-cu-live-manager", source)
        self.assertIn("Live SPI-routed CUs", source)
        self.assertNotIn("bc250-40cu prepare", source)
        self.assertNotIn("kernel-devel-$kernel", source)
        self.assertNotIn("bc250_cc_write_mode", source)
        self.assertNotIn("Persistent boot module", source)

    def test_root_growth_skips_lvm_when_no_free_extents(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("vg_free", source)
        self.assertIn("Root LV already uses available volume-group space.", source)

    def test_greenfield_installer_has_no_historical_ownership_database(self) -> None:
        source = INSTALLER.read_text()
        for legacy in ("fresh-package", "packages-added.txt", "firewall-http-before", "selinux-httpd-before", "PACKAGE_BASELINE"):
            self.assertNotIn(legacy, source)
        self.assertIn('"$MEMORY_PROFILE" ensure', source)
        self.assertIn('"$SWAP_PROFILE" ensure', source)

    def test_installer_uses_compact_verifier_without_duplicate_parity_report(self) -> None:
        source = INSTALLER.read_text()
        block = source[source.index("step_10_verify() {"):source.index("run_models_only() {")]
        self.assertIn("bc250 verify --summary", block)
        self.assertIn("Detailed diagnostics remain available with: sudo bc250 verify", block)
        self.assertNotIn("bc250 advanced benchmark parity --no-load", block)

    def test_full_installer_separates_local_maintenance_from_pi_setup(self) -> None:
        source = INSTALLER.read_text()
        block = source[
            source.index("step_11_maintenance() {"):
            source.index("run_models_only() {")
        ]
        self.assertIn('heading "11. OPTIONAL LOCAL MAINTENANCE"', block)
        self.assertIn('heading "12. OPTIONAL RASPBERRY PI / COMPANION INTEGRATION"', block)
        self.assertNotIn("Configure optional maintenance or Raspberry Pi integration now?", block)
        self.assertIn("Configure local BC-250 maintenance now?", block)
        self.assertIn("Review or change existing local BC-250 maintenance settings now?", block)
        self.assertIn("Configure Raspberry Pi / companion integration now?", block)
        self.assertLess(block.index("bc250 maintenance setup"), block.index("Configure Raspberry Pi / companion integration now?"))
        self.assertIn("bc250 maintenance companion enable", block)
        self.assertIn("bc250 maintenance backup-export enable", block)
        self.assertIn('ensure_optional_ssh_server "read-only backup export"', block)
        self.assertIn("dnf install -y rsync-rrsync", block)
        self.assertIn("Optional setup verification", block)
        self.assertIn("verify_local_maintenance_setup", source)
        self.assertIn("verify_pi_companion_setup", source)
        self.assertIn("verify_backup_export_setup", source)
        self.assertNotIn("11434", block)
        self.assertNotIn("11435", block)
        self.assertNotIn("11437", block)

    def test_installer_completion_has_plain_overview_and_amber_next_steps(self) -> None:
        source = INSTALLER.read_text()
        main = source[source.index("main() {"):]
        for heading in (
            'echo "OVERVIEW"',
            'echo "Administration"',
            'echo "Storage & cleanup"',
            'echo "NEXT STEPS"',
            'echo "System status / validation"',
            'echo "Setup / repair"',
            'echo "Models"',
            'echo "Optional improvements"',
        ):
            self.assertIn(heading, main)
        self.assertIn("completion_emphasis_begin", main)
        self.assertIn("completion_emphasis_end", main)
        self.assertLess(main.index('echo "OVERVIEW"'), main.index("completion_emphasis_begin"))
        self.assertLess(main.index("completion_emphasis_begin"), main.index('echo "NEXT STEPS"'))
        self.assertNotIn('echo "Further setup"', main)
        self.assertNotIn('echo "Validation / benchmark"', main)
        self.assertNotIn('echo "Models / runtime lanes"', main)

    def test_c5b_installer_completion_is_grouped_and_model_oriented(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        main = source[source.index("main() {"): ]
        for heading in (
            'echo "OVERVIEW"',
            'echo "Administration"',
            'echo "Storage & cleanup"',
            'echo "NEXT STEPS"',
            'echo "System status / validation"',
            'echo "Setup / repair"',
            'echo "Models"',
            'echo "Optional improvements"',
        ):
            self.assertIn(heading, main)
        for item in (
            "sudo bc250 advanced openwebui status",
            "sudo bc250 model install",
            "sudo bc250 model status",
            "bc250 document --help",
            "sudo bc250 maintenance --help",
            "sudo bc250 storage --help",
            "sudo bc250-cu-live-manager",
            "sudo bc250 status",
            "sudo bc250 health",
            "sudo bc250 verify",
            "sudo bc250 advanced revalidate start",
            "bc250 advanced benchmark --help",
            "sudo bc250 install",
        ):
            self.assertIn(item, main)
        next_steps = main[main.index('echo "NEXT STEPS"'):]
        self.assertLess(next_steps.index('echo "System status / validation"'), next_steps.index('echo "Setup / repair"'))
        self.assertLess(next_steps.index('echo "Setup / repair"'), next_steps.index('echo "Models"'))
        self.assertLess(next_steps.index('echo "Models"'), next_steps.index('echo "Optional improvements"'))
        self.assertIn("/usr/share/doc/bc250-llm-server/docs/OPERATIONS.md", main)
        self.assertIn("completion_emphasis_begin", main)
        self.assertIn("completion_emphasis_end", main)
        self.assertNotIn("gfx" + "1013", next_steps.lower())

    def test_c5b_installer_next_steps_color_is_tty_only_and_no_color_safe(self) -> None:
        body = f'source "{INSTALLER}"; completion_emphasis_begin; printf "NEXT STEPS"; completion_emphasis_end'
        plain = subprocess.run(
            ["bash", "-c", body],
            text=True,
            capture_output=True,
            env={**os.environ, "TERM": "xterm"},
            check=False,
        )
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertEqual(plain.stdout, "NEXT STEPS")
        self.assertNotIn("\x1b", plain.stdout)

        rc, tty = _run_tty_bash(body, extra_env={"TERM": "xterm"})
        self.assertEqual(rc, 0, tty)
        self.assertIn("\x1b[1;33m", tty)
        self.assertIn("NEXT STEPS", tty)
        self.assertIn("\x1b[0m", tty)

        rc, no_color = _run_tty_bash(body, extra_env={"TERM": "xterm", "NO_COLOR": "1"})
        self.assertEqual(rc, 0, no_color)
        self.assertIn("NEXT STEPS", no_color)
        self.assertNotIn("\x1b", no_color)

    def test_c5b_installer_reconciles_and_verifies_desired_ollama_version(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        block = source[source.index("step_3_install_ollama() {"):source.index("step_4_memory_and_swap() {")]
        self.assertIn('echo "Ollama desired:  $requested"', block)
        self.assertIn('echo "Ollama observed: $observed_before"', block)
        self.assertIn('echo "Ollama observed after reconciliation: ${observed_after:-unknown}"', block)
        self.assertIn('if [[ "$observed_after" != "$requested" ]]; then', block)
        self.assertIn("does not match package desired version", block)

    def test_installer_ollama_version_ignores_multiline_connection_wording(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        start = source.index("ollama_version() {")
        end = source.index("\n}", start) + 2
        function = source[start:end]
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "ollama"
            fake.write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' 'Warning: could not connect to a running Ollama instance'\n"
                "printf '%s\n' 'Warning: client version is 0.40.13'\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            result = subprocess.run(
                ["bash", "-c", f"{function}\nollama_version {fake!s}"],
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "0.40.13")
        self.assertNotIn("instance", result.stdout)

    def test_installer_distinguishes_backend_from_usable_front_door(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("wait_for_openwebui_front_door()", source)
        self.assertIn("127.0.0.1:3000/api/version", source)
        self.assertIn("127.0.0.1:80/api/version", source)
        self.assertIn("HTTP 502/other proxy errors are not readiness", source)
        self.assertIn('owui_state="WEB INTERFACE READY"', source)
        self.assertIn("Open WebUI web interface is not yet usable", source)
        self.assertIn("backend and usable web interface are ready", source)
        self.assertNotIn("Open WebUI front door is not yet usable", source)

    def test_installer_final_summary_reports_openwebui_completion_state(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn('OWUI_SETUP_STATE="not-run"', source)
        self.assertIn('OWUI_SETUP_STATE="applied"', source)
        self.assertIn('OWUI_SETUP_STATE="skipped"', source)
        self.assertIn('OWUI_SETUP_STATE="retry-required"', source)
        self.assertIn("Open WebUI baseline: APPLIED + VERIFIED", source)
        self.assertIn("Open WebUI baseline: NOT REQUESTED", source)
        self.assertIn("Open WebUI baseline: RETRY REQUIRED", source)
        self.assertIn("Open WebUI service", source)
        self.assertIn("Open WebUI package baseline", source)
        self.assertIn("Authenticated verification", source)
        self.assertIn("HELD until package baseline converges", source)
        self.assertIn("BC-250 SETUP SUMMARY", source)
        self.assertIn("Core verification", source)
        self.assertNotIn("Core installation and verification completed successfully.", source)
        self.assertNotIn("Installation and verification completed successfully.", source)
        self.assertIn('/root/owui-test.key', source)
        self.assertIn("Checking optional model state in parallel", source)
        self.assertIn("standalone MTP artifacts are included in the same catalog overview", source)
        for current_label in (
            "Live SPI-routed CUs",
            "Saved boot profile",
            "Boot restore service",
        ):
            self.assertIn(current_label, source)
        for obsolete_label in (
            "CU performance profile",
            "CU profile consistency",
            "CU performance enhancement",
            "Live CU manager service is not installed",
            "live manager not-found",
        ):
            self.assertNotIn(obsolete_label, source)

    def test_optional_local_and_pi_setup_can_both_be_skipped(self) -> None:
        result = source_probe(r"""
input_is_interactive() { return 0; }
yes_no() { return 1; }
yes_no_default_yes() { return 1; }
bc250() { printf 'UNEXPECTED:%s\n' "$*"; return 99; }
step_11_maintenance
""")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Local maintenance: NOT REQUESTED", result.stdout)
        self.assertIn("Raspberry Pi / companion integration: NOT REQUESTED", result.stdout)
        self.assertNotIn("UNEXPECTED:", result.stdout)

    def test_models_only_resume_is_public(self) -> None:
        source = INSTALLER.read_text()
        self.assertIn("sudo bc250 install [--models-only]", source)
        self.assertIn('if [[ "$INSTALL_MODE" == models ]]; then', source)
        self.assertIn("run_models_only", source)


    def test_optional_key_failure_allows_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            command = """
                source "$1"
                OWUI_SETUP_STATE=applied
                OWUI_VERIFY_TOKEN_FILE="$2/session"
                DEFAULT_OWUI_TOKEN_FILE="$2/missing"
                echo temporary > "$OWUI_VERIFY_TOKEN_FILE"
                input_is_interactive() { :; }
                systemctl() { :; }
                yes_no_default_yes() { :; }
                bc250() { return 1; }
                BC250_ASSUME_YES=0
                maybe_save_default_owui_token
                echo continued
            """
            result = subprocess.run(
                ["bash", "-ec", command, "install-test", str(INSTALLER), directory],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("init --save-default-token", result.stdout)
            self.assertIn("save-key --token-file FILE", result.stdout)
            self.assertIn("continued", result.stdout)
            self.assertFalse((Path(directory) / "missing").exists())

    def test_maintenance_key_creation_only_runs_after_successful_publication(self) -> None:
        source = INSTALLER.read_text()
        helper = source[source.index("maybe_save_default_owui_token() {"):source.index("print_openwebui_completion_status() {")]
        self.assertIn('[[ "$OWUI_SETUP_STATE" == "applied" ]] || return 0', helper)
        self.assertIn("systemctl is-active --quiet open-webui.service", helper)
        self.assertIn('bc250 advanced openwebui save-key --token-file "$OWUI_VERIFY_TOKEN_FILE"', helper)
        models_only = source[source.index("run_models_only() {"):source.index("print_40cu_completion_status() {")]
        self.assertLess(models_only.index("step_9_open_webui"), models_only.index("maybe_save_default_owui_token"))
        # Open WebUI 0.14 refuses key creation five minutes after sign-in. That must not stop verification.
        failed_save = helper[helper.index("save-key --token-file"):helper.index('validate_owui_token_file "$DEFAULT_OWUI_TOKEN_FILE"\n')]
        self.assertIn("--save-default-token", failed_save)
        self.assertNotIn("return 1", failed_save)


    def test_openwebui_upgrade_backup_precedes_private_start_and_verified_publication(self) -> None:
        source = (ROOT / "cmd/system/install.sh").read_text(encoding="utf-8")
        step8 = source[source.index("step_8_application_services() {"):source.index("show_plan() {")]
        backup = step8.index("prepare_openwebui_migration_backup")
        hold = step8.index("hold_open_webui_publication", backup)
        start = step8.index("systemctl start tika.service open-webui.service", hold)
        self.assertLess(backup, hold)
        self.assertLess(hold, start)
        self.assertNotIn("enable_open_webui_boot", step8)
        self.assertNotIn("systemctl enable --now nginx.service", step8)
        publish = source[source.index("publish_openwebui_after_convergence() {"):source.index("application_network_healthy() {")]
        self.assertLess(publish.index("bc250 advanced openwebui apply"), publish.index("bc250 advanced openwebui status"))
        self.assertLess(publish.index("bc250 advanced openwebui status"), publish.index("enable_open_webui_boot"))
        self.assertLess(publish.index("enable_open_webui_boot"), publish.index("systemctl enable --now nginx.service"))
        self.assertIn("if ! enable_open_webui_boot; then", publish)
        self.assertNotIn("systemctl enable open-webui.service", publish)
        self.assertNotIn("systemctl is-enabled --quiet open-webui.service", publish)
        self.assertIn("if ! systemctl enable --now nginx.service; then", publish)
        boot = source[source.index("openwebui_boot_enabled() {"):source.index("hold_open_webui_publication() {")]
        self.assertIn("systemctl show -p WantedBy --value open-webui.service", boot)
        self.assertIn("grep -Fxq multi-user.target", boot)
        hold_block = source[source.index("hold_open_webui_publication() {"):source.index("publish_openwebui_after_convergence() {")]
        self.assertNotIn("systemctl disable open-webui.service", hold_block)
        self.assertIn('rm -f "$target"', hold_block)
        self.assertIn("systemctl daemon-reload", hold_block)
        self.assertIn("public/boot publication remains held", source)
        self.assertIn("verified Open WebUI upgrade backup was not produced", source)

    def test_rpm_preupgrade_captures_package_modelfile_provenance(self) -> None:
        spec = (ROOT / "packaging/bc250-llm-server.spec").read_text(encoding="utf-8")
        pre = spec.split("%pre\n", 1)[1].split("%post\n", 1)[0]
        self.assertIn("preupgrade-package-modelfiles.json", pre)
        self.assertIn("directories=[module.PACKAGED_MODEL_DIR]", pre)
        self.assertIn("/usr/libexec/bc250-llm-server/modelctl", pre)
        self.assertIn("inspect_runtime_modelfile", pre)
        self.assertIn('status != "current"', pre)
        self.assertIn('"runtime_modelfiles": entries', pre)
        self.assertIn("temporary.chmod(0o600)", pre)
        self.assertIn("valid_entry", pre)

    def test_rpm_preupgrade_captures_openwebui_version_before_stop(self) -> None:
        spec = (ROOT / "packaging/bc250-llm-server.spec").read_text(encoding="utf-8")
        pre = spec.split("%pre\n", 1)[1].split("%post\n", 1)[0]
        capture = pre.index("owui_previous_version=")
        live_probe = pre.index("http://127.0.0.1:3000/api/version", capture)
        preserved_capture = pre.index("owui_existing_version", live_probe)
        packaged_fallback = pre.index("/usr/share/bc250-llm-server/runtime.env", preserved_capture)
        write_capture = pre.index('"proven": proven_text == "true"', packaged_fallback)
        stop = pre.index("systemctl stop open-webui.service", write_capture)
        self.assertLess(capture, live_probe)
        self.assertLess(live_probe, preserved_capture)
        self.assertLess(preserved_capture, packaged_fallback)
        self.assertLess(packaged_fallback, write_capture)
        self.assertLess(write_capture, stop)
        self.assertIn("live-runtime", pre)
        self.assertIn("previous-capture", pre)
        self.assertIn("old-package-hint", pre)
        self.assertIn('owui_previous_proven=false', pre)
        self.assertIn("chmod 0600", pre)
        self.assertIn('mv -f "$owui_version_tmp" "$owui_version_state"', pre)

    def test_installer_uses_only_proven_openwebui_version_to_skip_backup(self) -> None:
        source = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("openwebui_captured_previous_provenance()", source)
        self.assertIn('provenance="$(openwebui_previous_provenance)"', source)
        backup = source[
            source.index("prepare_openwebui_migration_backup() {"):
            source.index("step_8_application_services() {")
        ]
        self.assertIn('[[ "$proven" == true', backup)
        self.assertIn('backup_from=unknown', backup)
        self.assertIn("unproven previous-version hint", backup)
        verify = backup.index('[[ -f "$OWUI_UPGRADE_BACKUP" && -f "$OWUI_UPGRADE_BACKUP.sha256" ]]')
        cleanup = backup.rindex('rm -f -- "$OWUI_PREUPGRADE_VERSION_FILE"')
        self.assertLess(verify, cleanup)

    def test_installer_structured_previous_version_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "previous-version"
            body = (
                f'OWUI_PREUPGRADE_VERSION_FILE="{state}"\n'
                "openwebui_running_version() { return 0; }\n"
                "openwebui_previous_provenance\n"
            )

            state.write_text(
                '{"schema":1,"version":"0.12.4","source":"live-runtime","proven":true}\n',
                encoding="utf-8",
            )
            result = source_probe(body)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(result.stdout.strip(), "0.12.4\tlive-runtime\ttrue")

            state.write_text("0.12.4\n", encoding="utf-8")
            result = source_probe(body)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(result.stdout.strip(), "0.12.4\tlegacy-capture\tfalse")

            state.write_text("bad version / injection\n", encoding="utf-8")
            result = source_probe(body)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(result.stdout.strip(), "")

    def test_unproven_equal_openwebui_hint_still_creates_conservative_backup(self) -> None:
        body = r'''
OWUI_DATA="$2/openwebui"
OWUI_DB="$OWUI_DATA/webui.db"
OWUI_PREUPGRADE_VERSION_FILE="$2/previous-version"
BC250_OPEN_WEBUI_VERSION=0.12.5
mkdir -p "$OWUI_DATA"
: > "$OWUI_DB"
printf '%s\n' '{"schema":1,"version":"0.12.5","source":"old-package-hint","proven":false}' > "$OWUI_PREUPGRADE_VERSION_FILE"
helper="$2/backup-helper"
cat > "$helper" <<'SH'
#!/usr/bin/env bash
set -e
archive="$BC250_TEST_TMP/openwebui-$1-to-$2.tar.gz"
: > "$archive"
: > "$archive.sha256"
printf 'Open WebUI upgrade backup: %s\n' "$archive"
SH
chmod +x "$helper"
export BC250_TEST_TMP="$2"
openwebui_running_version() { return 0; }
openwebui_upgrade_backup_helper() { printf '%s\n' "$BC250_TEST_TMP/backup-helper"; }
systemctl() { return 0; }
prepare_openwebui_migration_backup
[[ ! -e "$OWUI_PREUPGRADE_VERSION_FILE" ]]
'''
        result = source_probe(body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("unproven previous-version hint", result.stdout)
        self.assertIn("openwebui-unknown-to-0.12.5.tar.gz", result.stdout)
        self.assertNotIn("migration rollback snapshot not required", result.stdout)

    def test_proven_equal_openwebui_version_safely_skips_backup(self) -> None:
        body = r'''
OWUI_DATA="$2/openwebui"
OWUI_DB="$OWUI_DATA/webui.db"
OWUI_PREUPGRADE_VERSION_FILE="$2/previous-version"
BC250_OPEN_WEBUI_VERSION=0.12.5
mkdir -p "$OWUI_DATA"
: > "$OWUI_DB"
printf '%s\n' '{"schema":1,"version":"0.12.5","source":"live-runtime","proven":true}' > "$OWUI_PREUPGRADE_VERSION_FILE"
openwebui_running_version() { return 0; }
openwebui_upgrade_backup_helper() { echo "backup helper must not run" >&2; return 1; }
prepare_openwebui_migration_backup
[[ ! -e "$OWUI_PREUPGRADE_VERSION_FILE" ]]
'''
        result = source_probe(body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Open WebUI data is already at version 0.12.5", result.stdout)
        self.assertIn("migration rollback snapshot not required", result.stdout)
        self.assertNotIn("backup helper must not run", result.stdout)

    def test_openwebui_upgrade_backup_is_full_stopped_state_and_self_verified(self) -> None:
        source = (ROOT / "cmd/maintenance/backup-upgrade-state.sh").read_text(encoding="utf-8")
        self.assertIn("open-webui.service must be stopped", source)
        self.assertIn("PRAGMA integrity_check", source)
        self.assertIn("tar --xattrs --acls --numeric-owner", source)
        self.assertIn("unsupported backup member", source)
        self.assertIn("upgrade backup does not contain webui.db", source)
        self.assertIn('sha256sum -c "$out.sha256"', source)

    def test_rpm_upgrade_holds_openwebui_runtime_before_new_quadlet_reload(self) -> None:
        spec = (ROOT / "packaging/bc250-llm-server.spec").read_text(encoding="utf-8")
        self.assertIn('[ "$1" -gt 1 ] && [ -f /var/lib/open-webui/webui.db ]', spec)
        pre = spec.split("%pre\n", 1)[1].split("%post\n", 1)[0]
        post = spec.split("%post\n", 1)[1].split("%preun\n", 1)[0]
        self.assertIn("systemctl stop open-webui.service", pre)
        self.assertNotIn("systemctl is-active --quiet open-webui.service", pre)
        self.assertIn("systemctl show -p ActiveState --value open-webui.service", pre)
        self.assertIn('[ "$owui_active_state" != "inactive" ]', pre)
        self.assertIn("rm -f /etc/containers/systemd/open-webui.container.d/90-enable.conf", pre)
        self.assertIn("Open WebUI inactive and boot-held for migration safety", pre)
        self.assertLess(pre.index("systemctl stop open-webui.service"), pre.index("systemctl show -p ActiveState --value open-webui.service"))
        self.assertLess(pre.index("systemctl show -p ActiveState --value open-webui.service"), pre.index("rm -f /etc/containers/systemd/open-webui.container.d/90-enable.conf"))
        self.assertIn("%systemd_post", post)
        self.assertIn("systemctl daemon-reload", post)
        self.assertLess(spec.index("systemctl stop open-webui.service"), spec.index("%systemd_post"))
        self.assertLess(spec.index("systemctl stop open-webui.service"), spec.index("systemctl daemon-reload"))
        self.assertNotIn("open-webui.service", spec.split("%global bc250_units", 1)[1].split("\n", 1)[0])

if __name__ == "__main__":
    unittest.main()
