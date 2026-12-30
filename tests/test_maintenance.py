from __future__ import annotations

import gzip
import json
import os
import subprocess
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_HELPER_DIR = tempfile.TemporaryDirectory()
# Prune dry runs read the Knowledge inventory like real runs (N1). These tests
# exercise file-list behaviour, so they use an inventory with no linked files.
EMPTY_KNOWLEDGE_HELPER = Path(_HELPER_DIR.name) / "no-knowledge-refs.py"
EMPTY_KNOWLEDGE_HELPER.write_text(
    'import sys\nopen(sys.argv[1], "w").close()\n', encoding="utf-8"
)


def tearDownModule() -> None:
    _HELPER_DIR.cleanup()


class MaintenanceTests(unittest.TestCase):
    def test_public_helper_and_conservative_office_defaults(self) -> None:
        result = subprocess.run(
            [str(ROOT / "cmd/maintenance/maintenance.sh"), "--help"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("setup --defaults", result.stdout)

        dispatcher = (ROOT / "packaging/bc250").read_text(encoding="utf-8")
        defaults = (ROOT / "config/maintenance/owui-maintenance.env").read_text(
            encoding="utf-8"
        )
        self.assertIn('"maintenance|$LIBEXEC/maintenance.sh"', dispatcher)
        self.assertIn("DRY_RUN=1", defaults)
        self.assertIn("WARMUP_KEEP_ALIVE=15m", defaults)
        self.assertIn("NIGHT_POWER_ACTION=poweroff", defaults)
        self.assertIn("REQUIRE_WOL=0", defaults)

    def test_companion_contract_uses_safe_shutdown_and_only_office_network_paths(self) -> None:
        maintenance = (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8")
        companion = (ROOT / "cmd/maintenance/maintenance-companion.sh").read_text(encoding="utf-8")
        contract = (ROOT / "docs/OPERATIONS.md").read_text(encoding="utf-8")
        self.assertIn("request-shutdown", maintenance)
        self.assertIn("bc250-night-shutdown.service", maintenance)
        self.assertIn("--add-service=\"$service\"", companion)
        self.assertIn("for service in http ssh", companion)
        self.assertIn("--get-zone-of-interface", companion)
        self.assertIn("HTTP http://<BC250_HOST>/", contract)
        self.assertIn("3000", contract)
        self.assertIn("not part of the companion readiness contract", contract)
        self.assertIn('request-shutdown-companion', companion)
        self.assertIn('env_keep += "SSH_CONNECTION"', companion)
        self.assertIn('request-shutdown-companion', contract)
        self.assertIn('exempts only that', contract)
        self.assertNotIn('command="/usr/bin/sudo /usr/bin/systemctl poweroff"', companion)

    def test_backup_export_is_optional_read_only_and_publishes_group_rights(self) -> None:
        companion = (ROOT / "cmd/maintenance/maintenance-companion.sh").read_text(encoding="utf-8")
        config = (ROOT / "cmd/maintenance/backup-config.sh").read_text(encoding="utf-8")
        users = (ROOT / "cmd/maintenance/backup-users.sh").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/rrsync -ro $BACKUP_ROOT/config", companion)
        self.assertIn("/usr/bin/rrsync -ro $BACKUP_ROOT/users", companion)
        self.assertIn("sudo dnf install rsync-rrsync", companion)
        self.assertIn("rollback backups:      not exported", companion)
        for producer in (config, users):
            self.assertIn('EXPORT_USER="${BC250_BACKUP_EXPORT_USER:-bc250-backup-export}"', producer)
            self.assertIn('EXPORT_GROUP="${BC250_BACKUP_EXPORT_GROUP:-bc250-backup-export}"', producer)
            self.assertIn('id "$EXPORT_USER"', producer)
        # Group rights on the published pair are exercised by
        # test_backup_roundtrip_02005.ConfigBackupRestoreRoundTrip.

    def test_backup_producers_preserve_export_directory_modes_behaviorally(self) -> None:
        producers = (
            (ROOT / "cmd/maintenance/backup-config.sh", "CFG_OUT_DIR"),
            (ROOT / "cmd/maintenance/backup-users.sh", "USERS_OUT_DIR"),
        )
        for script, output_variable in producers:
            for group_present, initial_mode, expected_mode in (
                (True, 0o700, 0o750),
                (False, 0o750, 0o700),
            ):
                with (
                    self.subTest(script=script.name, group_present=group_present),
                    tempfile.TemporaryDirectory() as temporary,
                ):
                    tmp = Path(temporary)
                    fake_bin = tmp / "bin"
                    fake_bin.mkdir()
                    data = tmp / "owui"
                    data.mkdir()
                    db = data / "webui.db"
                    db.write_bytes(b"placeholder")
                    out_dir = tmp / "backup"
                    out_dir.mkdir(mode=initial_mode)
                    out_dir.chmod(initial_mode)
                    install_log = tmp / "install.args"

                    (fake_bin / "sqlite3").write_text(
                        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8"
                    )
                    (fake_bin / "mktemp").write_text(
                        "#!/usr/bin/env bash\nexit 97\n", encoding="utf-8"
                    )
                    (fake_bin / "getent").write_text(
                        "#!/usr/bin/env bash\n"
                        + (
                            "[[ ${1-} == group && ${2-} == bc250-backup-export ]] && exit 0\n"
                            if group_present
                            else "[[ ${1-} == group && ${2-} == bc250-backup-export ]] && exit 2\n"
                        )
                        + "exec /usr/bin/getent \"$@\"\n",
                        encoding="utf-8",
                    )
                    (fake_bin / "install").write_text(
                        "#!/usr/bin/env bash\n"
                        "printf '%s\n' \"$*\" >> \"$INSTALL_LOG\"\n"
                        "args=()\n"
                        "while (($#)); do\n"
                        "  case $1 in\n"
                        "    -o) shift 2 ;;\n"
                        "    -g) shift 2 ;;\n"
                        "    *) args+=(\"$1\"); shift ;;\n"
                        "  esac\n"
                        "done\n"
                        "exec /usr/bin/install \"${args[@]}\"\n",
                        encoding="utf-8",
                    )
                    for fake in fake_bin.iterdir():
                        fake.chmod(0o755)

                    env = os.environ | {
                        "PATH": f"{fake_bin}:{os.environ['PATH']}",
                        "OWUI_DATA": str(data),
                        "OWUI_DB": str(db),
                        output_variable: str(out_dir),
                        "INSTALL_LOG": str(install_log),
                    }
                    result = subprocess.run(
                        [str(script)],
                        env=env,
                        text=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(out_dir.stat().st_mode & 0o777, expected_mode)
                    install_args = install_log.read_text(encoding="utf-8")
                    if group_present:
                        self.assertIn("-g bc250-backup-export", install_args)
                    else:
                        self.assertNotIn("bc250-backup-export", install_args)

    def test_contract_default_path_matches_installed_document_hierarchy(self) -> None:
        maintenance = (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8")
        manifest = (ROOT / "packaging/install-manifest.tsv").read_text(encoding="utf-8")
        self.assertIn(
            "/usr/share/doc/bc250-llm-server/docs/OPERATIONS.md",
            maintenance,
        )
        self.assertIn("docs/*.md\t{docdir}/docs/", manifest)

    def test_interactive_maintenance_values_reprompt_instead_of_aborting(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        command = (
            "source " + str(script) + "; "
            "if ask_yes_no 'Continue' yes; then echo YES; else echo NO; fi; "
            "action=$(ask_power_action poweroff); "
            "when=$(ask_power_time 18:30); "
            "count=$(ask_nonnegative_integer 'Count' 7); "
            "printf 'ACTION=%s\nTIME=%s\nCOUNT=%s\n' \"$action\" \"$when\" \"$count\""
        )
        result = subprocess.run(
            ["bash", "-c", command],
            input="maybe\ny\ny\n2\n25:00\n19:15\nnope\n5\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Please answer yes or no.", result.stdout)
        self.assertIn("Please choose 1 for power off or 2 for suspend.", result.stdout)
        self.assertIn("Please use 24-hour HH:MM", result.stdout)
        self.assertIn("Please enter a non-negative whole number.", result.stdout)
        self.assertIn("YES", result.stdout)
        self.assertIn("ACTION=suspend", result.stdout)
        self.assertIn("TIME=19:15", result.stdout)
        self.assertIn("COUNT=5", result.stdout)

    def test_pruning_setup_migrates_legacy_inline_key_to_shared_protected_file(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            config = tmp / "maintenance.env"
            token_file = tmp / "openwebui-admin.key"
            token_file.write_text("shared-package-key\n", encoding="utf-8")
            token_file.chmod(0o600)
            config.write_text(
                f"OWUI_API_KEY_FILE={token_file}\n"
                "OWUI_API_KEY=legacy-inline-key\n"
                "MAX_AGE_DAYS=90\n"
                "MAX_TOTAL_GB=20\n"
                "DRY_RUN=1\n",
                encoding="utf-8",
            )
            command = (
                "source " + str(script) + "; "
                "enable_units() { :; }; "
                "setup_pruning"
            )
            result = subprocess.run(
                ["bash", "-c", command],
                input="y\n\n\n",
                env=os.environ | {"BC250_MAINTENANCE_CONFIG": str(config)},
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Removed the legacy inline Open WebUI key", result.stdout)
            current = config.read_text(encoding="utf-8")
            self.assertIn(f"OWUI_API_KEY_FILE={token_file}", current)
            self.assertNotIn("OWUI_API_KEY=legacy-inline-key", current)
            self.assertIn("DRY_RUN=1", current)

    def test_wol_interface_prompt_explains_ip_address_and_reprompts(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        command = (
            "source " + str(script) + "; "
            "default_route_interface() { echo enp0s16f0u1; }; "
            "interface_ipv4_address() { echo 192.168.1.191; }; "
            "network_interface_exists() { [[ $1 == enp0s16f0u1 ]]; }; "
            "nic=$(ask_wol_interface); printf 'NIC=%s\n' \"$nic\""
        )
        result = subprocess.run(
            ["bash", "-c", command],
            input="n\n192.168.1.191\nenp0s16f0u1\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("detected: enp0s16f0u1", result.stdout)
        self.assertIn("address:  192.168.1.191", result.stdout)
        self.assertIn("That looks like an IP address.", result.stdout)
        self.assertIn("NIC=enp0s16f0u1", result.stdout)

    def test_open_webui_model_import_preserves_package_request_policies(self) -> None:
        helper = (ROOT / "cmd/openwebui/openwebui-setup.py").read_text(encoding="utf-8")
        models = json.loads((ROOT / "config/openwebui/models.json").read_text(encoding="utf-8"))
        maintenance = (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8")
        manifest = (ROOT / "packaging/install-manifest.tsv").read_text(encoding="utf-8")
        by_id = {model["id"]: model for model in models["models"]}
        self.assertIs(by_id["bc250-office-advanced"]["params"]["custom_params"]["think"], True)
        self.assertIs(
            models["testing_model_policies"]["exp-qwen38-27b-ista-gsq-rco-iq3-xxs:latest"]["custom_params"]["think"],
            False,
        )
        self.assertIn('/api/v1/models/import', helper)
        self.assertIn('openwebui/models.json', manifest)
        self.assertNotIn('model-baseline', maintenance)
        self.assertNotIn('owui-model-baseline.py', manifest)

    def test_backup_log_is_scoped_to_current_systemd_invocation(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            systemctl = tmp / "systemctl"
            journalctl = tmp / "journalctl"
            args_log = tmp / "journal.args"
            systemctl.write_text(
                "#!/usr/bin/env bash\n"
                "if [[ $1 == show ]]; then echo invocation-test; fi\n"
                "exit 0\n",
                encoding="utf-8",
            )
            journalctl.write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\\n' \"$*\" > \"$JOURNAL_ARGS\"\n"
                "echo CURRENT-RUN\n",
                encoding="utf-8",
            )
            systemctl.chmod(0o755)
            journalctl.chmod(0o755)
            command = (
                "source " + str(script) + "; "
                "systemd_available() { return 0; }; run_task backup-config"
            )
            result = subprocess.run(
                ["bash", "-c", command],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "JOURNAL_ARGS": str(args_log),
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("CURRENT-RUN", result.stdout)
            args = args_log.read_text(encoding="utf-8")
            self.assertIn("_SYSTEMD_INVOCATION_ID=invocation-test", args)
            self.assertNotIn("-n 20", args)

    def test_prune_preflight_rejects_missing_key_without_exposing_credentials(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "maintenance.env"
            config.write_text(
                f"OWUI_API_KEY_FILE={Path(temporary) / 'missing-openwebui-admin.key'}\n"
                "MAX_AGE_DAYS=90\nMAX_TOTAL_GB=20\nDRY_RUN=1\n",
                encoding="utf-8",
            )
            command = (
                "source " + str(script) + "; CONFIG="
                + str(config) + "; preflight_prune"
            )
            result = subprocess.run(
                ["bash", "-c", command],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("protected Open WebUI maintenance credential is unavailable or invalid", result.stdout)
            self.assertIn("Dry run: enabled", result.stdout)
            self.assertIn("sudo bc250 advanced openwebui init", result.stdout)

        source = script.read_text(encoding="utf-8")
        self.assertIn("prune) preflight_prune && run_task prune-uploads", source)

    def test_backups_are_persistent_and_serialized(self) -> None:
        config_timer = (ROOT / "config/systemd/maintenance/owui-backup-config.timer").read_text()
        users_timer = (ROOT / "config/systemd/maintenance/owui-backup-users.timer").read_text()
        service = (ROOT / "config/systemd/maintenance/owui-maintenance@.service").read_text()
        self.assertIn("Persistent=true", config_timer)
        self.assertIn("Persistent=true", users_timer)
        self.assertIn("/usr/bin/flock --wait 1800", service)
        self.assertIn("IOSchedulingClass=idle", service)

    def test_cache_cleanup_is_explicit_and_keeps_persistent_model_data(self) -> None:
        source = (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8")
        self.assertIn("clean-cache", source)
        self.assertIn("system-wide journal archives", source)
        self.assertIn("/var/cache/bc250-llm-server/huggingface", source)
        self.assertIn("podman image prune -f", source)
        self.assertIn("journalctl --vacuum-size=512M", source)
        self.assertNotIn("find /var/lib/bc250-llm-server/gguf", source)
        self.assertNotIn("find /var/lib/bc250-llm-server/ollama", source)

    def test_power_action_is_explicit_and_wol_is_optional(self) -> None:
        source = (ROOT / "cmd/maintenance/safe-power.sh").read_text(encoding="utf-8")
        self.assertIn("22 80 443 3000 8090 11434 11435 11436 11437", source)
        self.assertIn("poweroff or suspend", source)
        self.assertIn("REQUIRE_WOL", source)
        self.assertIn("active protected", source)
        self.assertIn("configured remote endpoint", source)
        self.assertIn('local_endpoint="${fields[${#fields[@]}-2]}"', source)
        self.assertIn('systemctl --no-block "$NIGHT_POWER_ACTION"', source)
        self.assertNotIn(
            "safe-suspend.sh", (ROOT / "packaging/install-manifest.tsv").read_text()
        )

    def test_safe_power_defers_when_tcp_inspection_fails(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text("#!/usr/bin/env bash\nexit 2\n", encoding="utf-8")
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("TCP activity inspection failed", result.stdout)
            self.assertNotIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def _safe_power(self, ss_lines: list[str], now: str, *, recent_log: bool | None = None,
                    start: str = "18:30", log_text: str | None = None) -> tuple[str, str]:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            calls.write_text("", encoding="utf-8")
            body = "".join(f"printf '%s\\n' '{line}'\n" for line in ss_lines)
            (tmp / "ss").write_text("#!/usr/bin/env bash\n" + body, encoding="utf-8")
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\nprintf '%s\\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\nexit 0\n", encoding="utf-8")
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            access = tmp / "access.log"
            if log_text is not None:
                access.write_text(log_text, encoding="utf-8")
            if recent_log is not None:
                access.write_text("GET /api/chat\n", encoding="utf-8")
                if not recent_log:
                    old = time.time() - 3600
                    os.utime(access, (old, old))
            result = subprocess.run(
                [str(script)],
                env=os.environ | {"PATH": f"{tmp}:{os.environ['PATH']}", "SYSTEMCTL_CALLS": str(calls),
                                  "REQUIRE_WOL": "0", "BC250_SAFE_POWER_NOW": now, "NIGHT_POWER_START": start,
                                  "BC250_HTTP_ACCESS_LOG": str(access)},
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
            self.assertEqual(result.returncode, 0, result.stdout)
            return result.stdout, calls.read_text(encoding="utf-8")

    def test_n8_idle_browser_tab_defers_for_at_most_two_hours(self) -> None:
        tab = "0 0 192.168.1.191:443 192.168.1.50:51000"
        out, calls = self._safe_power([tab], "19:15")
        self.assertIn("active protected HTTPS connection", out)
        self.assertNotIn("--no-block poweroff", calls)
        out, calls = self._safe_power([tab], "20:30", recent_log=False)
        self.assertIn("Ignoring 1 idle browser connection(s): more than 120 minutes after 18:30 (N8).", out)
        self.assertIn("--no-block poweroff", calls)
        out, calls = self._safe_power(["0 0 192.168.1.191:80 192.168.1.50:51001"], "20:45")
        self.assertIn("--no-block poweroff", calls, "no access log means no evidence of activity")

    def test_n8_session_renewal_of_an_idle_tab_is_not_activity(self) -> None:
        tab = "0 0 192.168.1.191:443 192.168.1.50:51000"
        def line(age: int, request: str) -> str:
            stamp = time.strftime("%d/%b/%Y:%H:%M:%S +0000", time.gmtime(time.time() - age * 60))
            return f'192.168.1.50 - - [{stamp}] "{request} HTTP/1.1" 200 40 "-" "-"\n'
        renewal = "POST /api/v1/auths/sessions/refresh/browser"
        poll = "".join(line(age, "GET /_app/version.json") for age in range(20, 0, -1))
        idle = line(90, "GET /api/v1/chats/") + line(17, renewal) + poll + line(0, renewal)
        _out, calls = self._safe_power([tab], "20:30", log_text=idle)
        self.assertIn("--no-block poweroff", calls)
        _out, calls = self._safe_power([tab], "20:30", log_text=line(3, renewal))
        self.assertIn("--no-block poweroff", calls)
        busy = line(5, "POST /api/chat/completions") + poll + line(0, renewal)
        out, calls = self._safe_power([tab], "20:30", log_text=busy)
        self.assertIn("browser sessions sent requests within the last 15 minutes", out)
        self.assertNotIn("--no-block poweroff", calls)

    def test_n8_only_successful_version_polls_are_idle(self) -> None:
        tab = "0 0 192.168.1.191:443 192.168.1.50:51000"
        stamp = time.strftime("%d/%b/%Y:%H:%M:%S +0000", time.gmtime(time.time() - 60))
        poll = f'192.168.1.50 - - [{stamp}] "GET /_app/version.json?v=1 HTTP/1.1" 304 0 "-" "-"\n'
        _, calls = self._safe_power([tab], "20:30", log_text=poll)
        self.assertIn("--no-block poweroff", calls)
        for entry in (poll.replace("304", "503"), poll.replace("GET", "POST"),
                      poll.replace("version.json", "version.json.bak"),
                      poll.replace("GET /_app/version.json", "POST /api/v1/auths/sessions/refresh/browser")):
            _, calls = self._safe_power([tab], "20:30", log_text=entry)
            self.assertNotIn("--no-block poweroff", calls)

    def test_n8_proxy_and_activity_boundaries(self) -> None:
        frontend = '0 0 192.168.1.191:443 192.168.1.50:51000 users:(("nginx",pid=10,fd=1))'
        proxy = '0 0 127.0.0.1:51312 127.0.0.1:3000 users:(("nginx",pid=10,fd=2))'
        backend = '0 0 127.0.0.1:3000 127.0.0.1:51312 users:(("rootlessport",pid=11,fd=3))'
        sockets = [proxy, backend, frontend]
        stamp = time.strftime("%d/%b/%Y:%H:%M:%S +0200", time.gmtime(time.time() + 7140))
        url = "/api/v1/auths/sessions/refresh/browser"
        renewal = f'192.168.1.50 - - [{stamp}] "POST {url}?x=1 HTTP/2.0" 200 50 "-" "-"\n'
        _, calls = self._safe_power(sockets, "20:30", log_text=renewal)
        self.assertIn("--no-block poweroff", calls)
        for entries in (renewal.replace("POST", "GET"), renewal.replace(" 200 ", " 401 "),
                        renewal.replace("+0200", "-0200"), renewal.replace(url, url + "-other"), "broken\n" + renewal,
                        renewal.replace(url, "/api/chat") + renewal * 500, renewal.rstrip()):
            _, calls = self._safe_power(sockets, "20:30", log_text=entries)
            self.assertNotIn("--no-block poweroff", calls)
        for lines in ([backend, proxy], [frontend, proxy.replace("nginx", "curl")],
                      [frontend, proxy.split(" users:")[0]], [*sockets, proxy.replace("3000", "11434")]):
            _, calls = self._safe_power(lines, "20:30", log_text=renewal)
            self.assertNotIn("--no-block poweroff", calls)

    def test_first_power_setup_after_missing_pruning_key_spans_midnight(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            config = tmp / "maintenance.env"
            config.write_text(f"DRY_RUN=0\nNIGHT_POWER_START=23:00\nOWUI_API_KEY_FILE={tmp}/missing\n", encoding="utf-8")
            command = """
                source "$1"
                ask_yes_no() { [[ "$1" != "Configure Wake"* ]]; }
                ask_power_action() { echo poweroff; }
                ask_power_time() { echo "$1"; }
                disable_units() { echo "disabled $*"; }
                enable_units() { echo "enabled $*"; }
                systemctl() { :; }
                setup_pruning
                setup_power
            """
            result = subprocess.run(
                ["bash", "-c", command, "maintenance-test", str(ROOT / "cmd/maintenance/maintenance.sh")],
                env=os.environ | {"BC250_MAINTENANCE_CONFIG": str(config), "BC250_POWER_DROPIN_DIR": str(tmp)},
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("skipping upload pruning", result.stdout)
            self.assertNotIn("enabled owui-prune", result.stdout)
            self.assertIn("disabled owui-prune.timer", result.stdout)
            self.assertIn("DRY_RUN=1", config.read_text(encoding="utf-8"))
            self.assertIn("enabled bc250-night-shutdown.timer", result.stdout)
            schedule = (tmp / "schedule.conf").read_text(encoding="utf-8")
            self.assertEqual(schedule.count("OnCalendar=Mon..Fri "), 4)
            self.assertEqual(schedule.count("OnCalendar=Tue..Sat "), 5)
            self.assertIn("OnCalendar=Tue..Sat 01:00:00", schedule)

    def test_n8_recent_requests_or_other_activity_still_defer_after_grace(self) -> None:
        tab = "0 0 192.168.1.191:443 192.168.1.50:51000"
        out, calls = self._safe_power([tab], "20:30", recent_log=True)
        self.assertIn("browser sessions sent requests within the last 15 minutes", out)
        self.assertNotIn("--no-block poweroff", calls)
        out, calls = self._safe_power([tab, "0 0 127.0.0.1:11434 127.0.0.1:52000"], "20:30", recent_log=False)
        self.assertIn("main Ollama connection", out)
        self.assertNotIn("--no-block poweroff", calls)
        out, calls = self._safe_power([tab, "0 0 192.168.1.191:22 192.168.1.118:39396"], "21:00")
        self.assertIn("SSH connection", out)
        self.assertNotIn("--no-block poweroff", calls)
        out, calls = self._safe_power(["0 0 192.168.1.191:45000 203.0.113.10:443"], "21:00")
        self.assertIn("configured remote endpoint", out, "outbound HTTPS is not a browser tab")

    def test_n8_grace_window_follows_configured_start_across_midnight(self) -> None:
        tab = "0 0 192.168.1.191:443 192.168.1.50:51000"
        _out, calls = self._safe_power([tab], "00:30", start="23:00")
        self.assertNotIn("--no-block poweroff", calls)
        _out, calls = self._safe_power([tab], "01:00", start="23:00")
        self.assertIn("--no-block poweroff", calls)
        _out, calls = self._safe_power([tab], "12:00", start="18:30")
        self.assertNotIn("--no-block poweroff", calls, "outside the night window tabs keep deferring")
        schedule = (ROOT / "examples/raspi-wol/bc250-night-shutdown.timer").read_text(encoding="utf-8")
        self.assertEqual(schedule.count("OnCalendar=Mon..Fri "), 9)
        self.assertIn("OnCalendar=Mon..Fri 20:30:00", schedule)
        self.assertIn("range(0, 121, 15)", (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8"))

    def test_safe_power_detects_local_ssh_endpoint_and_defers(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text(
                "#!/usr/bin/env bash\nprintf '%s\n' '0 36 192.168.1.191:22 192.168.1.118:39396'\n",
                encoding="utf-8",
            )
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Deferring poweroff: active protected SSH connection detected on local port 22.", result.stdout)
            self.assertNotIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def test_safe_power_keeps_conservative_remote_https_deferral(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text(
                "#!/usr/bin/env bash\nprintf '%s\n' '0 0 192.168.1.191:45000 203.0.113.10:443'\n",
                encoding="utf-8",
            )
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Deferring poweroff: protected TCP activity detected on a configured remote endpoint.", result.stdout)
            self.assertNotIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def test_safe_power_exempts_only_companion_control_ssh(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text(
                "#!/usr/bin/env bash\nprintf '%s\n' '0 36 192.168.1.191:22 192.168.1.118:39396'\n",
                encoding="utf-8",
            )
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                    "BC250_SAFE_POWER_EXEMPT_SSH": "192.168.1.118 39396 192.168.1.191 22",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Ignoring only the authenticated companion control SSH", result.stdout)
            self.assertIn("requesting poweroff", result.stdout)
            self.assertIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def test_safe_power_companion_exemption_does_not_hide_second_ssh_session(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' '0 0 192.168.1.191:22 192.168.1.118:39396'\n"
                "printf '%s\n' '0 0 192.168.1.191:22 192.168.1.120:40100'\n",
                encoding="utf-8",
            )
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                    "BC250_SAFE_POWER_EXEMPT_SSH": "192.168.1.118 39396 192.168.1.191 22",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Deferring poweroff: active protected SSH connection detected on local port 22.", result.stdout)
            self.assertNotIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def test_safe_power_refuses_missing_companion_connection(self) -> None:
        script = ROOT / "cmd/maintenance/safe-power.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            calls = tmp / "systemctl.calls"
            (tmp / "ss").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "logger").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            (tmp / "systemctl").write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\n' \"$*\" >> \"$SYSTEMCTL_CALLS\"\n"
                "[[ ${1-} == is-active ]] && exit 1\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for helper in tmp.iterdir():
                helper.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{tmp}:{os.environ['PATH']}",
                    "SYSTEMCTL_CALLS": str(calls),
                    "REQUIRE_WOL": "0",
                    "BC250_SAFE_POWER_EXEMPT_SSH": "192.168.1.118 39396 192.168.1.191 22",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("was not found exactly once", result.stdout)
            self.assertNotIn("--no-block poweroff", calls.read_text(encoding="utf-8"))

    def test_companion_shutdown_keeps_configured_safe_power_policy(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            config = tmp / "maintenance.env"
            helper = tmp / "safe-power"
            config.write_text(
                'SAFE_POWER_PORTS="22 8443"\n'
                "NIGHT_POWER_ACTION=suspend\n"
                "REQUIRE_WOL=1\n"
                "NIGHT_POWER_START=22:45\nBROWSER_DEFER_MINUTES=60\nBROWSER_ACTIVE_MINUTES=9\n"
                "OWUI_API_KEY=must-not-be-forwarded\n",
                encoding="utf-8",
            )
            helper.write_text(
                "#!/usr/bin/env bash\n"
                'echo "$NIGHT_POWER_START $BROWSER_DEFER_MINUTES $BROWSER_ACTIVE_MINUTES"\n'
                "printf 'ports=%s\naction=%s\nrequire_wol=%s\nssh=%s\napi_key=%s\n' \"${SAFE_POWER_PORTS-}\" \"${NIGHT_POWER_ACTION-}\" \"${REQUIRE_WOL-}\" \"${BC250_SAFE_POWER_EXEMPT_SSH-}\" \"${OWUI_API_KEY-}\"\n",
                encoding="utf-8",
            )
            helper.chmod(0o755)
            result = subprocess.run(
                [
                    "bash", "-c",
                    'source "$1"; require_root() { :; }; main request-shutdown-companion',
                    "maintenance-test", str(script),
                ],
                env=os.environ | {
                    "BC250_MAINTENANCE_CONFIG": str(config),
                    "BC250_SAFE_POWER_HELPER": str(helper),
                    "SUDO_USER": "bc250-power-control",
                    "SSH_CONNECTION": "192.168.1.118 39396 192.168.1.191 22",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("22:45 60 9", result.stdout)
            self.assertIn("ports=22 8443", result.stdout)
            self.assertIn("action=suspend", result.stdout)
            self.assertIn("require_wol=1", result.stdout)
            self.assertIn("ssh=192.168.1.118 39396 192.168.1.191 22", result.stdout)
            self.assertIn("api_key=", result.stdout)
            self.assertNotIn("must-not-be-forwarded", result.stdout)

    def test_companion_shutdown_rejects_non_companion_sudo_user(self) -> None:
        script = ROOT / "cmd/maintenance/maintenance.sh"
        with tempfile.TemporaryDirectory() as temporary:
            helper = Path(temporary) / "safe-power"
            helper.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            helper.chmod(0o755)
            result = subprocess.run(
                [
                    "bash", "-c",
                    'source "$1"; require_root() { :; }; main request-shutdown-companion',
                    "maintenance-test", str(script),
                ],
                env=os.environ | {
                    "BC250_SAFE_POWER_HELPER": str(helper),
                    "SUDO_USER": "llm_admin",
                    "SSH_CONNECTION": "192.168.1.118 39396 192.168.1.191 22",
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("restricted to the forced SSH power-control identity", result.stdout)

    def test_maintenance_status_labels_disabled_configured_policies(self) -> None:
        source = (ROOT / "cmd/maintenance/maintenance.sh").read_text(encoding="utf-8")
        self.assertIn("Warm-up:            disabled (configured model=", source)
        self.assertIn("Night power:        disabled (configured action=", source)
        self.assertIn("last_scheduled=%s", source)

    def test_pruning_protected_credential_rejects_symlink_and_broad_permissions(self) -> None:
        script = ROOT / "cmd/maintenance/prune-uploads.sh"
        with tempfile.TemporaryDirectory() as temporary:
            tmp = Path(temporary)
            target = tmp / "token-target"
            target.write_text("valid-token\n", encoding="utf-8")
            target.chmod(0o600)
            link = tmp / "token-link"
            link.symlink_to(target)
            base_env = os.environ | {
                "OWUI_API_KEY_FILE": str(link),
                "MAX_AGE_DAYS": "1",
                "MAX_TOTAL_GB": "0",
                "DRY_RUN": "1",
                "BC250_KNOWLEDGE_PRUNE_HELPER": str(EMPTY_KNOWLEDGE_HELPER),
            }
            symlinked = subprocess.run(
                [str(script)], env=base_env, text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, check=False
            )
            self.assertNotEqual(symlinked.returncode, 0)
            self.assertIn("must not be a symlink", symlinked.stdout)

            broad = tmp / "broad-token"
            broad.write_text("valid-token\n", encoding="utf-8")
            broad.chmod(0o640)
            broadly_accessible = subprocess.run(
                [str(script)],
                env=base_env | {"OWUI_API_KEY_FILE": str(broad)},
                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False
            )
            self.assertNotEqual(broadly_accessible.returncode, 0)
            self.assertIn("must not be group/world accessible", broadly_accessible.stdout)

    def test_pruning_reports_small_files_without_rounding_to_zero_mib(self) -> None:
        script = ROOT / "cmd/maintenance/prune-uploads.sh"
        with tempfile.TemporaryDirectory() as temporary:
            fake = Path(temporary) / "curl"
            fake.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    printf '%s\n' '[{"id":"tiny-old","created_at":"2026-01-01T00:00:00Z","meta":{"size":512}}]'
                    """
                ),
                encoding="utf-8",
            )
            fake.chmod(0o755)
            result = subprocess.run(
                [str(script)],
                env=os.environ | {
                    "PATH": f"{temporary}:{os.environ['PATH']}",
                    "OWUI_API_KEY": "test-key",
                    "MAX_AGE_DAYS": "1",
                    "MAX_TOTAL_GB": "0",
                    "DRY_RUN": "1",
                "BC250_KNOWLEDGE_PRUNE_HELPER": str(EMPTY_KNOWLEDGE_HELPER),
                },
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("known_total=512B", result.stdout)
            self.assertIn("DRY RUN — no files will be deleted", result.stdout)
            self.assertIn("id=tiny-old size=512B", result.stdout)
            self.assertIn("actual_deleted=0 planned_candidates=1", result.stdout)
            self.assertNotIn("size=0MiB", result.stdout)

    def test_pruning_disables_zero_rules_and_preserves_uncertain_metadata(self) -> None:
        script = ROOT / "cmd/maintenance/prune-uploads.sh"
        with tempfile.TemporaryDirectory() as temporary:
            fake = Path(temporary) / "curl"
            fake.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    printf '%s\\n' '[
                      {"id":"known-old","created_at":"2026-01-01T00:00:00Z","meta":{"size":2147483648}},
                      {"id":"unknown-size-old","created_at":"2026-01-01T00:00:00Z","meta":{}},
                      {"id":"uncertain","created_at":null,"meta":{"size":2147483648}}
                    ]'
                    """
                ),
                encoding="utf-8",
            )
            fake.chmod(0o755)
            env = os.environ | {
                "PATH": f"{temporary}:{os.environ['PATH']}",
                "OWUI_API_KEY": "test-key",
                "MAX_AGE_DAYS": "0",
                "MAX_TOTAL_GB": "1",
                "DRY_RUN": "1",
                "BC250_KNOWLEDGE_PRUNE_HELPER": str(EMPTY_KNOWLEDGE_HELPER),
            }
            result = subprocess.run(
                [str(script)],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("WOULD delete [size-ceiling] id=known-old", result.stdout)
            self.assertNotIn("WOULD delete [size-ceiling] id=uncertain", result.stdout)
            self.assertNotIn("id=unknown-size-old", "\n".join(
                line for line in result.stdout.splitlines() if "WOULD delete" in line
            ))
            self.assertIn("preserving uncertain metadata", result.stdout)

            # Exercise the age-pruning path independently: an old file with a
            # known timestamp but unknown size must still be preserved.
            env["MAX_AGE_DAYS"] = "1"
            env["MAX_TOTAL_GB"] = "0"
            aged = subprocess.run(
                [str(script)],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(aged.returncode, 0, aged.stdout)
            self.assertIn("WOULD delete [age>1d] id=known-old", aged.stdout)
            age_deletes = "\n".join(
                line for line in aged.stdout.splitlines() if "WOULD delete" in line
            )
            self.assertNotIn("id=unknown-size-old", age_deletes)
            self.assertNotIn("id=uncertain", age_deletes)

            env["MAX_AGE_DAYS"] = "0"
            env["MAX_TOTAL_GB"] = "0"
            disabled = subprocess.run(
                [str(script)],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertNotEqual(disabled.returncode, 0)
            self.assertIn("cannot both be disabled", disabled.stdout)

    def test_pruning_fetches_all_open_webui_file_pages_before_selection(self) -> None:
        script = ROOT / "cmd/maintenance/prune-uploads.sh"
        with tempfile.TemporaryDirectory() as temporary:
            fake = Path(temporary) / "curl"
            log = Path(temporary) / "pages.log"
            fake.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    url="${@: -1}"
                    page="${url##*page=}"
                    printf '%s\\n' "$page" >> "$CURL_LOG"
                    python3 - "$page" <<'PY'
                    import json, sys
                    page = int(sys.argv[1])
                    total = 120
                    start = (page - 1) * 50
                    stop = min(start + 50, total)
                    items = [
                        {"id": f"file-{i:03d}", "created_at": 1_700_000_000 + i, "meta": {"size": 10 * 1024 * 1024}}
                        for i in range(start, stop)
                    ]
                    print(json.dumps({"items": items, "total": total}))
                    PY
                    """
                ),
                encoding="utf-8",
            )
            fake.chmod(0o755)
            env = os.environ | {
                "PATH": f"{temporary}:{os.environ['PATH']}",
                "CURL_LOG": str(log),
                "OWUI_API_KEY": "test-key",
                "MAX_AGE_DAYS": "0",
                "MAX_TOTAL_GB": "1",
                "DRY_RUN": "1",
                "BC250_KNOWLEDGE_PRUNE_HELPER": str(EMPTY_KNOWLEDGE_HELPER),
            }
            result = subprocess.run(
                [str(script)],
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Files=120", result.stdout)
            self.assertEqual(
                log.read_text(encoding="utf-8").splitlines(), ["1", "2", "3"]
            )

    def test_restore_users_is_sourceable_without_running_restore(self) -> None:
        script = ROOT / "cmd/maintenance/restore-users.sh"
        result = subprocess.run(
            ["bash", "-c", 'source "$1"; printf "SOURCED\n"', "restore-source-test", str(script)],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout, "SOURCED\n")

    def test_identity_restore_compares_new_fk_violations_against_baseline(self) -> None:
        script = ROOT / "cmd/maintenance/restore-users.sh"
        baseline = "knowledge_file\t1\tfile\t0\nknowledge_file\t2\tfile\t0\n"
        cases = (
            ("unchanged", baseline, baseline, "ok", 0, False),
            (
                "new-violation",
                baseline,
                baseline + "user\t7\tgroup\t1\n",
                "ok",
                1,
                True,
            ),
            (
                "same-count-different-member",
                baseline,
                "knowledge_file\t1\tfile\t0\nuser\t7\tgroup\t1\n",
                "ok",
                1,
                True,
            ),
            (
                "baseline-violation-disappears",
                baseline,
                "knowledge_file\t1\tfile\t0\n",
                "ok",
                0,
                False,
            ),
            ("integrity-failure", baseline, baseline, "corrupt", 1, True),
        )
        for name, before, after, post_integrity, expected_rc, expect_rollback in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temporary:
                tmp = Path(temporary)
                fake_bin = tmp / "bin"
                fake_bin.mkdir()
                db = tmp / "webui.db"
                db.write_text("db\n", encoding="utf-8")
                backup = tmp / "users.sql.gz"
                with gzip.open(backup, "wt", encoding="utf-8") as handle:
                    handle.write("-- OWUI_SCHEMA_REVISION=rev-test\nBEGIN;\nCOMMIT;\n")
                before_path = tmp / "before.tsv"
                after_path = tmp / "after.tsv"
                before_path.write_text(before, encoding="utf-8")
                after_path.write_text(after, encoding="utf-8")
                restored = tmp / "restored"
                rollback = tmp / "rollback"
                rollback_dir = tmp / "rollback-dir"

                sqlite3 = fake_bin / "sqlite3"
                sqlite3.write_text(
                    textwrap.dedent(
                        r'''\
                        #!/usr/bin/env bash
                        set -e
                        joined="$*"
                        if [[ "$joined" == *"SELECT version_num FROM alembic_version"* ]]; then
                          echo rev-test
                          exit 0
                        fi
                        if [[ "$joined" == *"PRAGMA wal_checkpoint(TRUNCATE);"* ]]; then
                          printf '0|0|0\n'
                          exit 0
                        fi
                        if [[ "$joined" == *".backup '"* ]]; then
                          src="$1"
                          dest="${@: -1}"
                          dest="$(printf '%s\n' "$dest" | sed -n "s/^\.backup '\(.*\)'$/\1/p")"
                          cp -- "$src" "$dest"
                          if [[ "$src" == *"webui.db.pre-users-restore-"* ]]; then
                            rm -f -- "$RESTORED_MARKER"
                            : > "$ROLLBACK_MARKER"
                          fi
                          exit 0
                        fi
                        if [[ "$joined" == *"PRAGMA integrity_check;"* ]]; then
                          if [[ "$joined" == *"$TEST_DB"* && -e "$RESTORED_MARKER" && "$POST_INTEGRITY" != ok ]]; then
                            echo "$POST_INTEGRITY"
                          else
                            echo ok
                          fi
                          exit 0
                        fi
                        if [[ "$joined" == *"PRAGMA foreign_key_check;"* ]]; then
                          if [[ "$joined" == *"webui.db.pre-users-restore-"* ]]; then
                            cat "$FK_BEFORE"
                          else
                            cat "$FK_AFTER"
                          fi
                          exit 0
                        fi
                        if [[ $# -eq 1 && "$1" == "$TEST_DB" ]]; then
                          cat >/dev/null
                          : > "$RESTORED_MARKER"
                          exit 0
                        fi
                        exit 0
                        '''
                    ),
                    encoding="utf-8",
                )
                systemctl = fake_bin / "systemctl"
                systemctl.write_text("#!/usr/bin/env bash\nexit 3\n", encoding="utf-8")
                sqlite3.chmod(0o755)
                systemctl.chmod(0o755)

                env = os.environ | {
                    "PATH": f"{fake_bin}:{os.environ['PATH']}",
                    "OWUI_DB": str(db),
                    "USERS_ROLLBACK_DIR": str(rollback_dir),
                    "ALLOW_UNVERIFIED_BACKUP": "1",
                    "CONFIRM_RESTORE": "YES",
                    "FK_BEFORE": str(before_path),
                    "FK_AFTER": str(after_path),
                    "TEST_DB": str(db),
                    "RESTORED_MARKER": str(restored),
                    "ROLLBACK_MARKER": str(rollback),
                    "POST_INTEGRITY": post_integrity,
                }
                result = subprocess.run(
                    [
                        "bash", "-c",
                        'source "$1"; require_root() { :; }; main "$2"',
                        "restore-users-test", str(script), str(backup),
                    ],
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
                self.assertEqual(result.returncode, expected_rc, result.stdout)
                self.assertEqual(rollback.exists(), expect_rollback, result.stdout)
                if name in {"new-violation", "same-count-different-member"}:
                    self.assertIn("introduced 1 new foreign-key violation", result.stdout)
                    self.assertIn("user\t7\tgroup\t1", result.stdout)
                    self.assertIn("Automatic rollback: successful", result.stdout)
                elif name == "integrity-failure":
                    self.assertIn("failed integrity_check", result.stdout)
                    self.assertIn("Automatic rollback: successful", result.stdout)
                else:
                    self.assertIn("Integrity: OK", result.stdout)
                    self.assertIn("Baseline FK violations: 2", result.stdout)
                    self.assertIn("New FK violations: 0", result.stdout)
                    self.assertIn("Restore: successful", result.stdout)

    def test_pruning_without_total_does_not_assume_a_fixed_page_size(self) -> None:
        script = ROOT / "cmd/maintenance/prune-uploads.sh"
        with tempfile.TemporaryDirectory() as temporary:
            fake = Path(temporary) / "curl"
            log = Path(temporary) / "pages.log"
            fake.write_text(
                textwrap.dedent(
                    r"""\
                    #!/usr/bin/env bash
                    url="${@: -1}"
                    page="${url##*page=}"
                    printf '%s\n' "$page" >> "$CURL_LOG"
                    case "$page" in
                      1) printf '%s\n' '[{"id":"a","created_at":1700000001,"meta":{"size":1}}]' ;;
                      2) printf '%s\n' '[{"id":"b","created_at":1700000002,"meta":{"size":1}}]' ;;
                      3) printf '%s\n' '[{"id":"c","created_at":1700000003,"meta":{"size":1}}]' ;;
                      *) printf '%s\n' '[]' ;;
                    esac
                    """
                ),
                encoding="utf-8",
            )
            fake.chmod(0o755)
            env = os.environ | {
                "PATH": f"{temporary}:{os.environ['PATH']}",
                "CURL_LOG": str(log),
                "OWUI_API_KEY": "test-key",
                "MAX_AGE_DAYS": "0",
                "MAX_TOTAL_GB": "1",
                "DRY_RUN": "1",
                "BC250_KNOWLEDGE_PRUNE_HELPER": str(EMPTY_KNOWLEDGE_HELPER),
            }
            result = subprocess.run(
                [str(script)], env=env, text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, check=False
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Files=3", result.stdout)
            self.assertEqual(log.read_text().splitlines(), ["1", "2", "3", "4"])
        self.assertNotIn("page_count < 50", script.read_text(encoding="utf-8"))



if __name__ == "__main__":
    unittest.main()
