"""Scheduled disk cleanup tests. Operate only inside temporary owned fixtures."""
from contextlib import contextmanager
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import http.server
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import plistlib
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.parse import urlsplit


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("resource_disk_cleanup"),
                             "The CLI cleanup module has not been implemented")
        self.cleanup = importlib.import_module("resource_disk_cleanup")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.state = self.home / "state"
        self.project = self.home / "project"
        self.project.mkdir()
        (self.project / "Cargo.toml").write_text("[workspace]")
        self.target = self.project / "target"
        self.target.mkdir()
        self.clock = datetime(2026, 11, 18, 9, 15, tzinfo=timezone.utc)
        self.client = self.cleanup.Cleanup(self.state, home=self.home, now=lambda: self.clock,
                                           capacity_check=lambda _: dict(decision="allow", can_start=True),
                                           backup_check=lambda _: dict(status="inactive"))

    def propose(self):
        return self.client.propose(str(self.target), "09:00", "Etc/UTC")["approval"]

    def activate(self):
        approval = self.propose()
        self.client.activate(approval["digest"])
        return approval

    def test_plan_requires_exact_consent_and_revocation_preserves_journal(self):
        self.assertEqual(self.client.status()["approval"], None)
        first = self.propose()
        with self.assertRaisesRegex(self.cleanup.PolicyError, "confirmation_mismatch"):
            self.client.activate("0"*64)
        self.assertEqual(self.client.activate(first["digest"])["approval"], first)
        self.assertEqual(self.client.status()["approval"], first)
        self.client.disable()
        self.assertIs(self.client.status()["approval"]["enabled"], False)
        with self.assertRaisesRegex(self.cleanup.PolicyError, "new_proposal_required"):
            self.client.activate(first["digest"])

    def test_journal_intent_survives_disabling_and_prevents_reactivation(self):
        approval = self.activate()
        self.client.publish(approval, "plan-one")
        self.client.disable()
        self.assertEqual(self.client.status()["run"]["pending"]["plan_id"], "plan-one")
        with self.assertRaisesRegex(self.cleanup.PolicyError, "pending_attempt"):
            self.client.activate(self.propose()["digest"])

    def test_new_generation_cannot_publish_a_stale_plan(self):
        previous = self.activate()
        self.client.activate(self.propose()["digest"])
        with self.assertRaisesRegex(self.cleanup.PolicyError, "approval_changed"):
            self.client.publish(previous, "plan-one")
        self.assertIsNone(self.client.status()["run"]["pending"])

    def test_activation_retries_same_digest_after_enospc_between_writes(self):
        first = self.activate()
        pending = self.client.publish(first, "completed-plan")
        receipt = self.client.receipt(pending, "complete", "recover", "complete")
        self.client.record(pending, receipt, resolved=True)
        previous = self.client.intent()
        second = self.propose()
        write = self.client.write

        def fail_before_approval(parent, name, value, limit):
            if name == "approval.json":
                raise OSError("injected ENOSPC before approval replacement")
            return write(parent, name, value, limit)

        with mock.patch.object(self.client, "write", side_effect=fail_before_approval):
            with self.assertRaisesRegex(OSError, "ENOSPC"):
                self.client.activate(second["digest"])
        with self.client.approval_context() as context:
            self.assertEqual(context.document, first)
        self.assertEqual(self.client.intent()["generation"], second["generation"])
        restart = self.cleanup.Cleanup(self.state, home=self.home, now=lambda: self.clock)
        self.assertEqual(restart.activate(second["digest"])["approval"], second)
        self.assertEqual(restart.status(), dict(approval=second, run=dict(previous, generation=second["generation"])))

    def test_activation_retry_after_approval_is_already_published(self):
        self.activate()
        proposal = self.propose()
        original = self.client.write

        def lose_ack_after_approval(parent, name, value, limit):
            original(parent, name, value, limit)
            if name == "approval.json":
                raise OSError("injected interruption after approval replacement")

        with mock.patch.object(self.client, "write", side_effect=lose_ack_after_approval):
            with self.assertRaisesRegex(OSError, "after approval"):
                self.client.activate(proposal["digest"])
        self.assertTrue(self.client.status()["activation_pending"])
        self.assertEqual(self.client.status()["approval"], proposal)
        self.assertEqual(self.client.activate(proposal["digest"])["approval"], proposal)
        self.assertNotIn("activation_pending", self.client.status())
        self.assertEqual(self.client.activate(proposal["digest"])["approval"], proposal)

    def test_explicit_preacceptance_rejection_resolves_without_replay(self):
        self.activate()
        with fake_panel(self, operation_state="missing",
                        at_execute=lambda: (409, dict(reason="backup_active", accepted=False,
                                                      phase="preacceptance", plan_id="plan-one"))) as trace:
            receipt = self.client.run()
        self.assertEqual((receipt["state"], receipt["reason"]), ("deferred", "backup_active"))
        self.assertEqual([route.rsplit("/", 1)[-1] for _, route, _ in trace],
                         ["capabilities", "scan", "plans", "execute"])
        self.assertIsNone(self.client.intent()["pending"])
        self.assertIsNone(self.client.intent()["cooldown_since"])
        self.assertEqual(self.client.intent()["last_receipt"], receipt)

    def test_ambiguous_execute_replies_hold_intent_and_recover_by_get_only(self):
        explicit = dict(reason="backup_active", accepted=False, phase="preacceptance", plan_id="plan-one")
        for code, payload, lost in (
            (409, dict(reason="backup_active"), False),
            (409, dict(explicit, accepted=0), False),
            (409, dict(explicit, phase=None), False),
            (409, dict(explicit, plan_id="other-plan"), False),
            (409, dict(explicit, reason="unexpected"), False),
            (507, explicit, False),
            (409, explicit, True),
        ):
            with self.subTest(code=code, payload=payload, lost=lost):
                self.activate()
                with fake_panel(self, operation_state="missing", drop_ack=lost,
                                at_execute=lambda: (code, payload)) as trace:
                    result = self.client.run()
                self.assertEqual((result["state"], result["reason"]), ("unknown", "operation_unknown"))
                self.assertEqual(self.client.intent()["pending"]["plan_id"], "plan-one")
                self.assertEqual(sum(route.endswith("/execute") for _, route, _ in trace), 1)
                with fake_panel(self, operation_state="missing") as trace:
                    result = self.client.scheduled(queue=lambda *_: self.fail("Unexpected FIFO"))
                self.assertEqual(result["state"], "unknown")
                self.assertEqual([verb for verb, _, _ in trace], ["GET", "GET"])
                with fake_panel(self, operation_state="none"):
                    self.assertEqual(self.client.run()["state"], "no_effect")

    def test_disable_cancels_interrupted_activation_and_preserves_previous_receipt(self):
        first = self.activate()
        pending = self.client.publish(first, "completed-plan")
        self.client.record(pending, self.client.receipt(pending, "complete", "recover", "complete"), resolved=True)
        previous = self.client.intent()
        second = self.propose()
        write = self.client.write

        def fail_before_approval(parent, name, value, limit):
            if name == "approval.json":
                raise OSError("injected ENOSPC before approval replacement")
            return write(parent, name, value, limit)

        with mock.patch.object(self.client, "write", side_effect=fail_before_approval):
            with self.assertRaisesRegex(OSError, "ENOSPC"):
                self.client.activate(second["digest"])
        self.assertTrue(self.client.status()["activation_pending"])
        with self.assertRaisesRegex(self.cleanup.PolicyError, "activation_pending"):
            self.propose()
        with self.assertRaisesRegex(self.cleanup.PolicyError, "activation_pending"):
            self.client.publish(first, "stale-plan")
        self.assertEqual(self.client.scheduled(queue=lambda *_: self.fail("Unexpected FIFO"))["reason"],
                         "activation_pending")

        def fail_after_cancelling(parent, name, value, limit):
            if name == "run.json":
                raise OSError("injected ENOSPC before restoring old run")
            return write(parent, name, value, limit)

        with mock.patch.object(self.client, "write", side_effect=fail_after_cancelling):
            with self.assertRaisesRegex(OSError, "ENOSPC"):
                self.client.disable()
        self.assertIs(self.client.status()["approval"]["enabled"], False)
        with self.assertRaisesRegex(self.cleanup.PolicyError, "activation_pending"):
            self.client.activate(second["digest"])
        disabled = self.client.disable()["approval"]
        self.assertIs(disabled["enabled"], False)
        self.assertEqual(self.client.status(), dict(approval=disabled, run=previous))
        third = self.propose()
        self.assertEqual(self.client.activate(third["digest"])["approval"], third)
        self.assertEqual(self.client.intent(), dict(previous, generation=third["generation"]))

    def test_first_interrupted_activation_can_be_cancelled(self):
        proposal = self.propose()
        original = self.client.write

        def fail_before_approval(parent, name, value, limit):
            if name == "approval.json":
                raise OSError("injected ENOSPC before approval replacement")
            return original(parent, name, value, limit)

        with mock.patch.object(self.client, "write", side_effect=fail_before_approval):
            with self.assertRaisesRegex(OSError, "ENOSPC"):
                self.client.activate(proposal["digest"])
        self.assertTrue(self.client.status()["activation_pending"])
        self.assertIsNone(self.client.disable()["approval"])
        self.assertIsNone(self.client.intent())
        self.assertIsNone(self.client.status()["approval"])

    def test_unproved_generation_mismatch_cannot_be_repaired(self):
        first = self.activate()
        second = self.propose()
        with self.client.lock() as parent:
            self.client.write(parent, "run.json", dict(self.client.intent(), generation=second["generation"]),
                              self.cleanup.policy.INTENT_LIMIT)
        with self.assertRaisesRegex(self.cleanup.PolicyError, "invalid_state"):
            self.client.activate(second["digest"])
        self.assertEqual(self.client.intent()["generation"], second["generation"])
        self.assertEqual(self.client.disable()["approval"]["generation"], first["generation"])
        with self.assertRaisesRegex(self.cleanup.PolicyError, "invalid_state"):
            self.client.activate(second["digest"])

    def test_job_never_takes_queue_outside_window_or_while_disabled(self):
        self.activate()
        self.clock += timedelta(hours=1)
        queue = lambda *a: self.fail("took the FIFO outside its authorization window")
        self.assertEqual(self.client.scheduled(queue=queue)["reason"], "outside_window")
        self.client.disable()
        self.assertEqual(self.client.scheduled(queue=queue)["reason"], "disabled")

    def test_review_plist_is_absolute_passive_and_separate(self):
        path = self.home / "agency.marketinc.disk-cleanup.plist"
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(self.cleanup.main(
                ["programar", "--output", str(path), "--json"], self.state, capacity_check=None,
            ), 0)
        self.assertEqual(json.loads(output.getvalue())["path"], str(path))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(self.state.exists())
        document = plistlib.loads(path.read_bytes())
        self.assertEqual(document["Label"], "agency.marketinc.disk-cleanup")
        self.assertEqual(document["StartInterval"], 1800)
        self.assertIs(document["RunAtLoad"], False)
        self.assertEqual(document["Nice"], 15)
        self.assertIs(document["LowPriorityIO"], True)
        self.assertTrue(all(Path(x).is_absolute() for x in document["ProgramArguments"][::2][:2]))
        self.assertEqual(document["WorkingDirectory"], "/")
        self.assertEqual(document["EnvironmentVariables"]["RESOURCE_GUARD_STATE"], str(self.state))

    def test_revoke_between_durable_intent_and_http_resolves_locally_without_post(self):
        self.activate()
        original = self.client.publish

        def publish_and_revoke(*args, **kwargs):
            pending = original(*args, **kwargs)
            self.client.disable()
            return pending

        with fake_panel(self) as observed, mock.patch.object(
                self.client, "publish", side_effect=publish_and_revoke):
            result = self.client.run()
        self.assertEqual((result["state"], result["reason"]), ("no_effect", "disabled"))
        self.assertFalse(any(path.endswith("/execute") for _, path, _ in observed))
        self.assertIsNone(self.client.status()["run"]["pending"])

    def test_expired_or_mismatched_generation_avoids_engine_and_queue(self):
        older = self.activate()
        self.client.activate(self.propose()["digest"])
        with fake_panel(self) as observed:
            self.assertEqual(self.client.run(generation=older["generation"])["reason"], "approval_changed")
        self.assertEqual(observed, [])
        self.clock += timedelta(days=31)
        result = self.client.scheduled(queue=lambda *a: self.fail("expired approval took FIFO"))
        self.assertEqual(result["reason"], "expired")

    def test_run_clears_only_durable_success_or_proven_no_effect(self):
        approval = self.activate()
        with fake_panel(self, drop_ack=True) as observed:
            receipt = self.client.run()
        self.assertEqual(receipt["state"], "complete")
        self.assertEqual(receipt["apparent_bytes"], 910)
        self.assertEqual(receipt["allocated_bytes"], 4096)
        self.assertEqual(receipt["observed_available_delta_bytes"], 65)
        self.assertEqual([name for verb, name, _ in observed if verb == "POST"],
                         ["/api/storage/maintenance/scan", "/api/storage/plans", "/api/storage/execute"])
        self.assertIn(("GET", "/api/storage/operation?plan_id=plan-one", None), observed)
        self.assertEqual(self.client.status()["run"]["last_receipt"], receipt)
        self.assertEqual(self.client.status()["run"]["generation"], approval["generation"])
        self.assertEqual(self.client.scheduled(queue=lambda *a: self.fail("cooldown took FIFO"))["reason"],
                         "cooldown")
        self.clock -= timedelta(minutes=2)
        self.assertEqual(self.client.scheduled(queue=lambda *a: self.fail("rollback took FIFO"))["reason"],
                         "cooldown")

    def test_lost_202_after_revocation_reconciles_without_queue_or_replay(self):
        self.activate()
        def after_execute():
            self.client.disable()
            return 202, {}
        with fake_panel(self, drop_ack=True, at_execute=after_execute, operation_state="missing") as observed:
            self.assertEqual(self.client.run()["state"], "unknown")
        self.assertEqual(sum(path.endswith("/execute") for _, path, _ in observed), 1)
        self.assertIs(self.client.status()["approval"]["enabled"], False)
        self.assertIsNotNone(self.client.status()["run"]["pending"])
        with fake_panel(self, operation_state="none") as recovery:
            second = self.client.scheduled(queue=lambda *a: self.fail("recovery took FIFO"))
        self.assertEqual(second["state"], "no_effect")
        self.assertFalse(any(verb == "POST" for verb, _, _ in recovery))
        run = self.client.status()["run"]
        self.assertIsNone(run["pending"])
        self.assertIsNone(run["cooldown_since"])

    def test_partial_result_and_unavailable_listener_preserve_intent(self):
        self.activate()
        with fake_panel(self, operation_state="partial") as observed:
            self.assertEqual(self.client.run()["state"], "partial")
        self.assertEqual(sum(path.endswith("/execute") for _, path, _ in observed), 1)
        self.assertTrue(self.client.status()["run"]["pending"])
        result = self.client.scheduled(queue=lambda *a: self.fail("recovery took FIFO"))
        self.assertEqual(result["state"], "unknown")
        self.assertEqual(result["reason"], "engine_unavailable")
        self.assertTrue(self.client.status()["run"]["pending"])

    def test_local_gates_engine_compatibility_and_queue_contention(self):
        self.activate()
        for provider, reply, reason in (
            ("capacity_check", {"decision": "defer", "can_start": False}, "capacity_defer"),
            ("capacity_check", {"decision": "unknown", "can_start": False}, "capacity_unknown"),
            ("backup_check", {"status": "unknown"}, "backup_unknown"),
            ("backup_check", {"status": "active"}, "backup_active"),
        ):
            with self.subTest(provider=provider, reason=reason), fake_panel(self) as observed:
                with mock.patch.object(self.client, provider, return_value=reply):
                    self.assertEqual(self.client.run()["reason"], reason)
                self.assertFalse(any(verb == "POST" for verb, _, _ in observed))
        with fake_panel(self, capabilities=(404, {"error": "Unknown endpoint"})) as observed:
            self.assertEqual(self.client.run()["reason"], "engine_unavailable")
            self.assertFalse(any(verb == "POST" for verb, _, _ in observed))
        self.assertEqual(self.client.scheduled(queue=lambda *_: 75)["reason"], "queue_deferred")
        self.assertIsNone(self.client.status()["run"]["pending"])
        self.assertEqual(self.client.status()["run"]["last_receipt"]["stage"], "queue")

    def test_backup_rechecked_after_plan_and_civil_clock_rollback_blocks(self):
        self.activate()
        with fake_panel(self) as observed, mock.patch.object(
                self.client, "backup_check", side_effect=({"status": "inactive"}, {"status": "active"})):
            self.assertEqual(self.client.run()["reason"], "backup_active")
        self.assertFalse(any(path.endswith("/execute") for _, path, _ in observed))

        def clock_rollback():
            self.clock -= timedelta(minutes=1)
            return {"status": "inactive"}

        with fake_panel(self) as observed, mock.patch.object(
                self.client, "backup_check", side_effect=lambda _: clock_rollback()):
            self.assertEqual(self.client.run()["reason"], "clock_changed")
        self.assertFalse(any(path.endswith("/execute") for _, path, _ in observed))
        self.assertIsNone(self.client.status()["run"]["pending"])

    def test_unverified_listener_unsafe_panel_response_and_redirect_no_forwarding(self):
        self.activate()
        for mode in ("peer", "unsafe", "host", "oversized", "duplicate", "redirect"):
            with self.subTest(mode=mode):
                route = self.cleanup.STORAGE + "/maintenance/capabilities"
                capabilities = {
                    "oversized": (200, {"value": "x"*1024}),
                    "duplicate": (200, b'{"maintenance_contract": 1, "maintenance_contract": 1}'),
                }.get(mode, (200, {"maintenance_contract": 1}))
                with fake_panel(self, capabilities=capabilities, redirect=mode == "redirect") as observed:
                    info = self.state / "panel.json"
                    if mode == "unsafe":
                        info.chmod(0o640)
                    elif mode == "host":
                        document = json.loads(info.read_text())
                        document["url"] = document["url"].replace("127.0.0.1", "localhost")
                        info.write_text(json.dumps(document))
                    with mock.patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:9",
                                                     "http_proxy": "http://127.0.0.1:9"}):
                        if mode == "peer":
                            with mock.patch.object(self.client, "peer_check", return_value=False):
                                self.assertEqual(self.client.run()["reason"], "engine_unavailable")
                        else:
                            self.assertEqual(self.client.run()["reason"], "engine_unavailable")
                    if mode in ("peer", "unsafe", "host"):
                        self.assertEqual(observed, [])
                    else:
                        self.assertEqual(observed, [("GET", route, None)])

    def test_execute_waits_for_state_fsync_and_corrupt_journal_disables_it(self):
        self.activate()
        original = self.cleanup.write_document
        def fail_before_submit(parent, name, document, limit):
            if name == "run.json" and document["pending"] is not None:
                raise OSError("injected ENOSPC")
            return original(parent, name, document, limit)
        with fake_panel(self) as observed, mock.patch.object(
                self.cleanup, "write_document", side_effect=fail_before_submit):
            result = self.client.run()
        self.assertEqual(result["reason"], "state_io")
        self.assertFalse(any(path.endswith("/execute") for _, path, _ in observed))
        (self.state / "maintenance/cleanup/run.json").write_text('{"version": true}')
        with fake_panel(self) as observed:
            self.assertEqual(self.client.run()["reason"], "invalid_state")
        self.assertEqual(observed, [])

    def test_response_with_more_than_one_target_or_wrong_path_blocks_mutation(self):
        self.activate()
        actual = str(self.target)
        for scan_path in (str(self.project / ".next"), ""):
            with self.subTest(scan_path=scan_path), fake_panel(self, report_scan_path=scan_path) as observed:
                self.assertEqual(self.client.run()["reason"], "scan_blocked")
                self.assertFalse(any(path.endswith("/execute") for _, path, _ in observed))
        with fake_panel(self, report_operation_path=actual + "-replaced"):
            self.assertEqual(self.client.run()["state"], "unknown")
        self.assertIsNotNone(self.client.status()["run"]["pending"])

    def test_active_runner_lock_is_nonblocking(self):
        self.activate()
        with self.client.lock("runner.lock"):
            self.assertEqual(self.client.run()["reason"], "runner_busy")

    def test_fifo_command_is_bounded_one_slot_and_never_uses_project_cwd(self):
        with mock.patch.object(self.cleanup.subprocess, "Popen") as run:
            run.return_value.wait.return_value = 75
            result = self.cleanup.run_fifo(self.state, time.monotonic()+10, "gen")
        self.assertEqual(result, 75)
        command = run.call_args.args[0]
        self.assertEqual(command[3:14], ["ejecutar", "--exclusivo", "--timeout", "180", "--espera-max", "0",
                                         "--hilos", "1", "--cwd", "/", "--"])
        self.assertEqual(command[-4:], ["disco", "limpieza", "ejecutar", "--json"])
        self.assertEqual(run.call_args.kwargs["cwd"], "/")
        self.assertEqual(run.call_args.kwargs["env"][self.cleanup.ENV_CLEANUP_GENERATION], "gen")

    def test_runtime_peer_uses_process_role_start_and_listener_identity(self):
        year = "Wed Nov 18 09:12:00 2026"
        valid = dict(pid=87, start=year, port=9898)
        def read_command(command, _):
            if command[0] == "/bin/ps":
                return (f"{os.getuid()} {year} /opt/local/Python "
                        f"{self.cleanup.SCRIPT} panel --port 9898\n").encode()
            return b"p87\nn127.0.0.1:9898\n"

        with mock.patch.object(self.cleanup.audit, "read_command", side_effect=read_command):
            self.assertTrue(self.cleanup.panel_peer(valid, 1))
            self.assertFalse(self.cleanup.panel_peer(dict(valid, start="wrong"), 1))
            self.assertFalse(self.cleanup.panel_peer(dict(valid, port=9899), 1))

        def wrong_role(command, seconds):
            return read_command(command, seconds).replace(b"/opt/local/Python", b"/bin/sh")

        with mock.patch.object(self.cleanup.audit, "read_command", side_effect=wrong_role):
            self.assertFalse(self.cleanup.panel_peer(valid, 1))

    def test_timeout_after_202_recovers_operation_without_mutation_replay(self):
        self.activate()
        with fake_panel(self, operation_state="running") as observed, mock.patch.object(
                self.client, "pause", side_effect=self.cleanup.PolicyError("deadline")):
            self.assertEqual(self.client.run()["state"], "unknown")
        self.assertEqual(sum(path.endswith("/execute") for _, path, _ in observed), 1)
        with fake_panel(self) as restart:
            self.assertEqual(self.client.scheduled(queue=lambda *a: self.fail("recovery took FIFO"))["state"],
                             "complete")
        self.assertFalse(any(verb == "POST" for verb, _, _ in restart))

    def test_real_storage_drops_202_and_only_removes_two_separately_approved_children(self):
        from resource_storage import StorageError, StorageService

        self.clock = datetime.now(timezone.utc) - timedelta(days=8, minutes=3)
        (self.target / "compiled").write_text("fixture binary")
        protected_file = self.project / "file"
        protected_file.write_text("keep")
        neighbor = self.project / ".next"
        neighbor.mkdir()
        (neighbor / "compiled").write_text("fixture bundle")
        (self.project / "package.json").write_text("{}")
        state = self.state / "storage"

        def activity():
            return dict(enumeration="complete", scope="all-current-effective-uid-processes",
                        effective_uid=os.geteuid(), reasons=[], processes=[])

        def engine():
            return StorageService({"Fixture": self.home}, state, activity, None, maintenance_state=self.state,
                                  home=self.home, clock=lambda: self.clock,
                                  capacity_check=self.client.capacity_check, backup_check=self.client.backup_check)

        def activate(path):
            approval = self.client.propose(str(path), self.clock.strftime("%H:00"), "Etc/UTC")["approval"]
            self.client.activate(approval["digest"])
            return approval

        def service_reply(service, *, drop_ack):
            def reply(verb, url, body):
                parsed = urlsplit(url)
                try:
                    result = service.dispatch(verb, parsed.path, parsed.query, body)
                except StorageError as exc:
                    result = (exc.status, {"error": str(exc), **exc.details})
                if drop_ack and parsed.path.endswith("/execute") and result[0] == 202:
                    return None, {}
                return result
            return reply

        def queue(state_dir, deadline, generation):
            nonlocal handed_off
            self.assertEqual(state_dir, self.state)
            handed_off = self.client.run(deadline=deadline, generation=generation)
            return 0 if handed_off["state"] == "complete" else 1

        first = activate(self.target)
        service = engine()
        handed_off = None
        with fixture_listener(self, service_reply(service, drop_ack=True)) as observed:
            result = self.client.scheduled(queue=queue)
        self.assertEqual(result, handed_off)
        self.assertEqual(result["state"], "complete", result)
        self.assertEqual(result["generation"], first["generation"])
        self.assertEqual(sum(path.endswith("/execute") for _, path, _ in observed), 1)
        self.assertFalse(self.target.exists())
        self.assertTrue(neighbor.exists())
        self.assertEqual(protected_file.read_text(), "keep")

        self.target.mkdir()
        (self.target / "later").write_text("regenerated")
        self.clock += timedelta(days=8)
        second = activate(neighbor)
        self.assertNotEqual(second["generation"], first["generation"])
        self.assertEqual(self.client.status()["run"]["last_receipt"], result)
        service = engine()
        handed_off = None
        with fixture_listener(self, service_reply(service, drop_ack=False)) as observed:
            result = self.client.scheduled(queue=queue)
        self.assertEqual(result, handed_off)
        self.assertEqual(result["state"], "complete", result)
        self.assertEqual(result["generation"], second["generation"])
        self.assertEqual(sum(path.endswith("/execute") for _, path, _ in observed), 1)
        self.assertFalse(neighbor.exists())
        self.assertEqual((self.target / "later").read_text(), "regenerated")

    def test_repack_includes_maintenance_modules_and_refuses_existing_output(self):
        build_path = Path(__file__).resolve().parents[1] / "native/build.py"
        spec = importlib.util.spec_from_file_location("resource_guard_native_build", build_path)
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        source, output = self.home / "source.app", self.home / "review.app"
        original = source / "Contents"
        seed = {"MacOS/Recursos": b"fixture main", "Helpers/RecursosFileHelper": b"fixture helper",
                "Resources/AppIcon.icns": b"fixture icon"}
        for name, content in seed.items():
            path = original / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(content)
        info = dict(CFBundleShortVersionString="0.8.0", CFBundleVersion="10",
                    CFBundleExecutable="Recursos", CFBundleIdentifier="mx.marketinc.recursos")
        (original / "Info.plist").write_bytes(plistlib.dumps(info))
        staging = self.home / "staging"
        staging.mkdir()
        with mock.patch.object(build.tempfile, "mkdtemp", return_value=str(staging)), mock.patch.object(
                build.subprocess, "run") as tool, mock.patch.object(build.subprocess, "check_output") as swift:
            self.assertEqual(build.build(output, repack_from=source), output)
            calls = [call.args[0] for call in tool.call_args_list]
            self.assertEqual([call[:2] for call in calls], [["codesign", "--verify"], ["codesign", "--verify"],
                                                           ["codesign", "--force"], ["codesign", "--verify"]])
            swift.assert_not_called()
            with self.assertRaisesRegex(SystemExit, "destino ya existe"):
                build.build(output, repack_from=source)
        contents = output / "Contents"
        for name, payload in seed.items():
            self.assertEqual((contents / name).read_bytes(), payload)
            self.assertEqual((original / name).read_bytes(), payload)
        packaged = plistlib.loads((contents / "Info.plist").read_bytes())
        self.assertEqual((packaged["CFBundleShortVersionString"], packaged["CFBundleVersion"]), ("0.9.0", "11"))
        for name in ("resource_disk_audit.py", "resource_disk_cleanup.py", "resource_cleanup_policy.py",
                     "install_disk_audit.py"):
            self.assertTrue((contents / "Resources/engine/scripts" / name).is_file())


@contextmanager
def fixture_listener(test, reply):
    observed = []
    credential = "local-fixture-header"
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            self.reply()

        def do_POST(self):
            self.reply()

        def reply(self):
            if self.headers.get("X-Recursos-Token") != credential:
                self.send_error(403)
                return
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else None
            observed.append((self.command, self.path, body))
            code, value = reply(self.command, self.path, body)
            if code is None:
                self.close_connection = True
                return
            payload = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.send_response(code)
            if code == 302:
                self.send_header("Location", "/redirect-trap")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        thread.start()
        try:
            path = test.state / "panel.json"
            metadata = dict(pid=os.getpid(), start="fixture", url=f"http://127.0.0.1:{server.server_port}/#{credential}")
            path.write_text(json.dumps(metadata))
            path.chmod(0o600)
            test.client.peer_check = lambda info, _: (info == dict(pid=os.getpid(), start="fixture",
                                                                  port=server.server_port))
            yield observed
        finally:
            server.shutdown()
            thread.join(timeout=1)


@contextmanager
def fake_panel(test, *, drop_ack=False, at_execute=None, operation_state="complete",
               capabilities=(200, {"maintenance_contract": 1}), redirect=False,
               report_scan_path=None, report_operation_path=None):
    path = str(test.target)
    approved_path = path if report_scan_path is None else report_scan_path
    coverage = {"status": "complete"}
    selected = dict(id="object-one", path=approved_path, kind="generated", coverage=coverage,
                    supported_operations=["purge_generated"])
    scan = dict(state="complete", scan_id="scan-one", coverage=coverage, objects=[selected], next_offset=None)
    plan = dict(plan_id="plan-one", nonce="nonce-local", confirmation="Permanently delete selected generated items",
                operation="purge_generated", blocked_reasons=[], irreversible=True, objects=[selected],
                expires_at=test.cleanup.stamp(test.clock + timedelta(seconds=60)))
    volume = dict(status="ready", id="data-one", mount_path=test.cleanup.audit.VOLUME,
                  device=42, total_bytes=1000, measured_at=test.cleanup.stamp(test.clock))
    replies = {
        "complete": (200, dict(state="complete", effect_status="applied",
                               results=[dict(path=report_operation_path or path, status="succeeded",
                                             apparent_bytes=910, allocated_bytes=4096)],
                               volumes_before=[dict(volume, available_bytes=100)],
                               volumes_after=[dict(volume, available_bytes=165)])),
        "missing": (404, {"error": "Plan not found"}),
        "partial": (200, dict(state="partial", results=[dict(path=path, status="failed")])),
        "running": (200, dict(state="running", results=[])),
        "none": (200, dict(state="failed", effect_status="none", results=[dict(path=path, status="skipped",
                                                                              effect_status="none")])),
    }

    def reply(verb, route, body):
        endpoint = route.rsplit("/", 1)[-1]
        if verb == "GET" and endpoint == "capabilities":
            return (302, {}) if redirect else capabilities
        if verb == "POST" and endpoint == "scan":
            return 202, scan
        if verb == "POST" and endpoint == "plans":
            return 200, plan
        if verb == "POST" and endpoint == "execute":
            assert body["irreversible_acknowledged"] is True
            assert test.client.status()["run"]["pending"]["plan_id"] == "plan-one"
            code, payload = at_execute() if at_execute else (202, {})
            return (None, {}) if drop_ack else (code, payload)
        if verb == "GET" and endpoint == "operation?plan_id=plan-one":
            code, payload = replies[operation_state]
            return code, dict(payload, operation_id="operation-one", plan_id="plan-one")
        return 404, {"error": "Unexpected fixture route"}

    with fixture_listener(test, reply) as observed:
        yield observed
