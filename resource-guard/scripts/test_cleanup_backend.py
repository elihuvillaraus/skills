"""Scheduled Recovery tests backed by tiny, disposable filesystem fixtures."""
import datetime
import errno
import hashlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
import os
import stat
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import resource_cleanup_policy as policy
import resource_storage as storage


class CleanupBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.state = self.home / "state"
        self.parent = self.home / "project"
        self.parent.mkdir()
        self.target = self.parent / "target"
        self.target.mkdir()
        (self.parent / "Cargo.toml").touch()
        (self.target / "fixture").write_text("disposable")
        self.now = datetime.datetime(2026, 11, 18, 15, 15, tzinfo=datetime.timezone.utc)
        self.cleanup = self.state / "maintenance" / "cleanup"
        for directory in (self.state, self.cleanup.parent, self.cleanup):
            directory.mkdir(mode=0o700)

    def put(self, name, document):
        temporary = self.cleanup / (name + ".temporary")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump(document, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.cleanup / name)
        parent = os.open(self.cleanup, storage.FLAGS)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)

    def propose(self):
        return policy.propose(str(self.target), home=self.home, uid=os.geteuid(), generated=storage.GENERATED,
                              markers=storage.MARKERS, local_start="15:00", timezone="UTC", now=self.now)

    def approve(self):
        self.approval = self.propose()
        self.put("approval.json", self.approval)
        self.run_state = dict(version=1, generation=self.approval["generation"], pending=None,
                              cooldown_since=None, last_receipt=None)
        self.put("run.json", self.run_state)

    def pending(self, plan):
        self.run_state["pending"] = dict(plan_id=plan["plan_id"], path=str(self.target),
                                         generation=self.approval["generation"],
                                         submitted_at=self.now.isoformat().replace("+00:00", "Z"))
        self.put("run.json", self.run_state)

    def wait(self, service):
        service._worker.join(2)
        self.assertFalse(service._worker.is_alive())

    def scan(self, service):
        code, accepted = service.dispatch("POST", "/api/storage/maintenance/scan", body={})
        self.assertEqual(code, 202)
        self.wait(service)
        return service.scan(accepted["scan_id"])

    def plan(self, service, scan=None):
        scan = scan or self.scan(service)
        self.assertEqual(scan["state"], "complete", scan)
        child = next(row for row in scan["objects"] if row["path"] == str(self.target))
        return service.create_plan(scan["scan_id"], [child["id"]], "purge_generated")

    def get(self, service, plan):
        return service.dispatch("GET", "/api/storage/operation", query="plan_id=" + plan["plan_id"])[1]

    def accept(self, service, plan, *, start=True):
        self.assertFalse(plan["blocked_reasons"], plan)
        args = (plan["plan_id"], plan["nonce"], plan["confirmation"], True)
        if start:
            return service.execute_plan(*args)
        with mock.patch.object(storage.threading.Thread, "start"):
            return service.execute_plan(*args)

    def execute(self, service, plan):
        self.pending(plan)
        operation = self.accept(service, plan)
        self.wait(service)
        result = self.get(service, plan)
        self.assertEqual(result["operation_id"], operation["operation_id"])
        return result

    def service(self, **kwargs):
        options = dict(home=self.home, clock=lambda: self.now,
                       capacity_check=lambda remaining: {"decision": "allow", "can_start": True},
                       backup_check=lambda remaining: {"status": "inactive"})
        options.update(kwargs)
        return storage.StorageService({}, self.state / "storage", lambda: {
            "enumeration": "complete", "scope": "all-current-effective-uid-processes",
            "effective_uid": os.geteuid(), "processes": [], "reasons": [],
        }, None, **options)

    def test_maintenance_handshake_and_schema(self):
        service = self.service()
        self.assertEqual(service.dispatch("GET", "/api/storage/maintenance/capabilities"),
                         (200, {"maintenance_contract": 1}))
        with self.assertRaises(storage.StorageError) as error:
            service.dispatch("POST", "/api/storage/maintenance/scan", body={"path": str(self.target)})
        self.assertEqual(error.exception.status, 400)

    def test_absent_approval_blocks_scan(self):
        service = self.service()
        with self.assertRaises(storage.StorageError) as error:
            service.dispatch("POST", "/api/storage/maintenance/scan", body={})
        self.assertEqual(error.exception.status, 409)
        self.assertTrue(self.target.is_dir())

    def test_only_exact_child_is_measured_and_may_be_selected(self):
        for index in range(100):
            sibling = self.parent / f"sibling-{index}"
            sibling.mkdir()
            (sibling / "precious").write_text("preserve")
        inside = self.target / ".next"
        inside.mkdir()
        (inside / "inside").touch()
        self.approve()
        service = self.service()
        walked = []
        original_walk = service._walk

        def trace(ctx, fd, path, *args, **kwargs):
            walked.append(Path(path))
            return original_walk(ctx, fd, path, *args, **kwargs)

        with mock.patch.object(service, "_walk", side_effect=trace):
            scan = self.scan(service)
        self.assertEqual(walked, [self.target, inside])
        self.assertEqual({row["path"] for row in scan["objects"]}, {str(self.target), str(self.parent)})
        child = next(row for row in scan["objects"] if row["path"] == str(self.target))
        parent = next(row for row in scan["objects"] if row["path"] == str(self.parent))
        self.assertEqual(parent["supported_operations"], [])
        self.assertEqual(child["parent_id"], parent["id"])
        self.assertEqual(child["supported_operations"], ["purge_generated"])
        for object_ids, action in (([parent["id"]], "purge_generated"), ([child["id"]], "trash_generated"),
                                   ([child["id"], parent["id"]], "purge_generated"), (["unknown"], "purge_generated")):
            with self.subTest(action=action, object_ids=object_ids), self.assertRaises(storage.StorageError):
                service.create_plan(scan["scan_id"], object_ids, action)
        plan = self.plan(service, scan)
        result = self.execute(service, plan)
        self.assertEqual((result["state"], result["results"][0]["status"]), ("complete", "succeeded"), result)
        self.assertEqual(result["results"][0]["path"], str(self.target))
        self.assertGreater(result["results"][0]["apparent_bytes"], 0)
        self.assertFalse(self.target.exists())
        self.assertTrue((self.parent / "sibling-99" / "precious").is_file())
        self.assertEqual(self.get(self.service(), plan), result)

    def test_next_under_package_marker_and_confirmed_absence(self):
        self.target = self.parent / ".next"
        (self.parent / "Cargo.toml").rename(self.parent / "package.json")
        self.approve()
        service = self.service()
        absent = self.scan(service)
        self.assertEqual((absent["state"], absent["objects"]), ("absent", []), absent)
        self.target.mkdir()
        (self.target / "data").write_text("next fixture")
        result = self.execute(service, self.plan(service))
        self.assertEqual(result["state"], "complete", result)
        self.assertFalse(self.target.exists())
        self.assertTrue((self.parent / "target/fixture").is_file())

    def test_child_substitution_between_scan_and_plan(self):
        self.approve()
        service = self.service()
        scan = self.scan(service)
        self.target.rename(self.parent / "prior-generated")
        self.target.mkdir()
        (self.target / "fresh").touch()
        plan = self.plan(service, scan)
        self.assertIn("Approved child changed since scan", plan["blocked_reasons"][0])
        self.assertTrue((self.target / "fresh").is_file())

    def test_parent_substitution_blocks_scan_and_plan(self):
        self.approve()
        service = self.service()
        scan = self.scan(service)
        self.parent.rename(self.home / "prior-project")
        self.parent.mkdir()
        self.target.mkdir()
        (self.parent / "Cargo.toml").touch()
        plan = self.plan(service, scan)
        self.assertIn("parent_changed", plan["blocked_reasons"][0])
        failed = self.scan(service)
        self.assertEqual(failed["state"], "failed", failed)
        self.assertIn("parent_changed", failed["error"])

    def test_reserved_scope_nonliteral_alias_symlink_and_unsafe_marker(self):
        for name in ("Library", "library", ".Trash", ".TRASH", ".CoDeX", ".CLAUDE"):
            with self.subTest(name=name), self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
                policy.propose(str(self.home / name / "app" / "target"), home=self.home, uid=os.geteuid(),
                               generated=storage.GENERATED, markers=storage.MARKERS, local_start="15:00",
                               timezone="UTC", now=self.now)
        with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
            policy.propose(str(self.parent / ".Git" / "target"), home=self.home, uid=os.geteuid(),
                           generated=storage.GENERATED, markers=storage.MARKERS, local_start="15:00",
                           timezone="UTC", now=self.now)
        self.approve()
        original = self.target.rename(self.parent / "generated")
        self.target.symlink_to(original, target_is_directory=True)
        with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
            self.propose()
        service = self.service()
        self.assertEqual(self.scan(service)["state"], "failed")
        self.target.unlink()
        original.rename(self.target)
        (self.parent / "Cargo.toml").rename(self.parent / "marker")
        (self.parent / "Cargo.toml").symlink_to(self.parent / "marker")
        self.assertEqual(self.scan(service)["state"], "failed")
        with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
            self.propose()

    def test_case_insensitive_alias_cannot_be_selected(self):
        self.target = self.parent / ".next"
        upper = self.target.with_name(".NEXT")
        upper.mkdir()
        descriptor = os.open(self.parent, storage.FLAGS)
        self.addCleanup(os.close, descriptor)
        options = dict(uid=os.geteuid(), generated=storage.GENERATED, deadline=time.monotonic() + 2)
        if self.target.exists():
            with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
                policy.open_child(descriptor, ".next", **options)
        else:
            self.assertIsNone(policy.open_child(descriptor, ".next", **options))
        stat = os.stat

        def insensitive(name, *args, **kwargs):
            if name == ".next" and kwargs.get("dir_fd") == descriptor:
                name = ".NEXT"
            return stat(name, *args, **kwargs)

        with mock.patch.object(policy.os, "stat", side_effect=insensitive):
            with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
                policy.open_child(descriptor, ".next", **options)

    def require_case_insensitive_fixture(self):
        if not self.home.with_name(self.home.name.upper()).exists():
            self.skipTest("Requires a case-insensitive temporary volume")

    def test_child_case_changes_between_listing_and_open(self):
        self.require_case_insensitive_fixture()
        literal = self.target.rename(self.parent / ".next")
        upper = literal.with_name(".NEXT")
        descriptor = os.open(self.parent, storage.FLAGS)
        self.addCleanup(os.close, descriptor)
        real_stat = os.stat
        renamed = False

        def change_before_stat(name, *args, **kwargs):
            nonlocal renamed
            if name == ".next" and kwargs.get("dir_fd") == descriptor and not renamed:
                literal.rename(upper)
                renamed = True
            return real_stat(name, *args, **kwargs)

        with mock.patch.object(policy.os, "stat", side_effect=change_before_stat):
            with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
                child = policy.open_child(descriptor, ".next", uid=os.geteuid(),
                                          generated=storage.GENERATED, deadline=time.monotonic() + 2)
                if child is not None:
                    os.close(child)
        self.assertIn(".NEXT", os.listdir(self.parent))
        self.assertTrue((upper / "fixture").is_file())

    def test_proposal_rejects_case_alias_above_parent(self):
        self.require_case_insensitive_fixture()
        self.target = self.parent.with_name("PROJECT") / self.target.name
        with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
            self.propose()

    def test_firmlink_equivalent_requires_literal_path_and_matching_identity(self):
        physical = policy.DATA_VOLUME / self.parent.relative_to("/")
        if not physical.exists():
            self.skipTest("Requires the macOS data volume view of the temporary fixture")
        descriptor = os.open(self.parent, storage.FLAGS)
        self.addCleanup(os.close, descriptor)
        wrong = os.open(self.target, storage.FLAGS)
        self.addCleanup(os.close, wrong)
        policy.check_directory_path(descriptor, physical)
        with mock.patch.object(policy, "_descriptor_path", return_value=physical):
            policy.check_directory_path(descriptor, self.parent)
            with self.assertRaises(OSError):
                policy.check_directory_path(descriptor, self.parent.with_name("PROJECT"))
            with self.assertRaises(OSError):
                policy.check_directory_path(wrong, self.parent)

    def test_path_unicode_normalization_preserves_case(self):
        project = self.home / "café"
        project.mkdir()
        descriptor = os.open(project, storage.FLAGS)
        self.addCleanup(os.close, descriptor)
        policy.check_directory_path(descriptor, self.home / "cafe\u0301")
        with self.assertRaises(OSError):
            policy.check_directory_path(descriptor, self.home / "Cafe\u0301")

    def test_unavailable_descriptor_path_blocks_scan(self):
        self.approve()
        with mock.patch.object(policy.fcntl, "fcntl", side_effect=OSError(errno.EOPNOTSUPP, "fixture")):
            blocked = self.scan(self.service())
        self.assertEqual((blocked["state"], blocked["error"]), ("failed", "parent_changed"), blocked)
        self.assertTrue((self.target / "fixture").is_file())

    def test_partial_scan_cannot_downgrade_to_manual_purge(self):
        self.approve()
        service = self.service()
        with mock.patch.object(storage, "MAINTENANCE_SCAN_STEPS", 1):
            scan = self.scan(service)
        self.assertEqual(scan["state"], "partial", scan)
        child = next(row for row in scan["objects"] if row["path"] == str(self.target))
        self.assertFalse(child["supported_operations"])
        with self.assertRaisesRegex(storage.StorageError, "incomplete"):
            service.create_plan(scan["scan_id"], [child["id"]], "purge_generated")

    def test_approval_read_uses_identity_from_same_fd(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        disabled = dict(self.approval, enabled=False)
        disabled["digest"] = policy.digest(disabled)
        real_read = policy._read_file

        def replace_after_read(descriptor, name, limit, uid):
            result = real_read(descriptor, name, limit, uid)
            if name == "approval.json" and result[0]["enabled"]:
                self.put("approval.json", disabled)
            return result

        with mock.patch.object(policy, "_read_file", side_effect=replace_after_read):
            service._recovery._run(accepted["operation_id"], time.monotonic() + 70)
        result = self.get(service, plan)
        self.assertEqual(result["effect_status"], "none", result)
        self.assertTrue((self.target / "fixture").is_file())

    def test_protected_names_are_blocked_by_measurement_and_mutator(self):
        (self.target / "fixture").rename(self.parent / "preserved-fixture")
        self.approve()
        service = self.service()
        descriptor = os.open(self.parent, storage.FLAGS)
        self.addCleanup(os.close, descriptor)
        for name in (".Git", ".ENV", ".SSH"):
            with self.subTest(name=name):
                protected = self.target / name
                protected.mkdir()
                evidence = self.plan(service)["blocked_reasons"]
                self.assertIn("Protected repository or credential", evidence[0])
                root = storage.identity(self.target.stat())
                manifest = {"": root, name: storage.identity(protected.stat())}
                with self.assertRaisesRegex(OSError, "Protected descendant"):
                    storage.purge_entry(descriptor, self.target.name, root, root["device"], manifest=manifest)
                self.assertTrue(protected.is_dir())
                protected.rmdir()

    def test_actual_receiver_fd_is_checked_before_calling_mutator(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        wrong = self.home / "unapproved"
        wrong.mkdir()
        foreign_descriptor = os.open(wrong, storage.FLAGS)
        self.addCleanup(os.close, foreign_descriptor)
        engine = service._recovery
        recorded = {}
        open_chain = storage.open_chain
        fresh = engine._fresh

        def record_receiver(path):
            result = open_chain(path)
            if recorded.get("next_parent") and Path(path) == self.parent:
                recorded["mutator_fd"] = result[0]
                recorded["next_parent"] = False
            return result

        def replace_receiver(*args, **kwargs):
            result = fresh(*args, **kwargs)
            if "next_parent" not in recorded:
                recorded["next_parent"] = True
            else:
                os.dup2(foreign_descriptor, recorded["mutator_fd"])
            return result

        with (mock.patch.object(storage, "open_chain", side_effect=record_receiver),
              mock.patch.object(engine, "_fresh", side_effect=replace_receiver),
              mock.patch.object(storage, "purge_entry", wraps=storage.purge_entry) as mutator):
            engine._run(accepted["operation_id"], time.monotonic() + 70)
        mutator.assert_not_called()
        result = self.get(service, plan)
        self.assertEqual(result["effect_status"], "unknown", result)
        self.assertIn("parent_changed", result["results"][0]["reason"])
        self.assertTrue((self.target / "fixture").is_file())

    def test_parent_renamed_after_intent_is_rejected_before_unlink(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        engine = service._recovery
        checkpoint = engine._checkpoint

        def move_parent(operation, target, state, **values):
            result = checkpoint(operation, target, state, **values)
            if state == "purge_intent":
                self.parent.rename(self.home / "moved-project")
                self.parent.mkdir()
                self.target.mkdir()
                (self.parent / "Cargo.toml").touch()
                (self.target / "other").touch()
            return result

        with mock.patch.object(engine, "_checkpoint", side_effect=move_parent):
            result = self.execute(service, plan)
        self.assertEqual(result["effect_status"], "unknown", result)
        self.assertTrue((self.home / "moved-project/target/fixture").is_file())
        self.assertTrue((self.target / "other").is_file())

    def after_first_unlink(self, folder, action):
        inode = folder.stat().st_ino
        unlink = os.unlink
        effects = []

        def observe(name, *args, **kwargs):
            result = unlink(name, *args, **kwargs)
            descriptor = kwargs.get("dir_fd")
            if descriptor is not None and os.fstat(descriptor).st_ino == inode:
                effects.append(name)
                if len(effects) == 1:
                    action()
            return result

        return effects, mock.patch.object(storage.os, "unlink", side_effect=observe)

    def test_open_descendant_moved_after_first_effect_preserves_remaining_files(self):
        receiver = self.target / "nested"
        receiver.mkdir()
        for number in range(4):
            (receiver / str(number)).touch()
        self.approve()
        service = self.service()
        plan = self.plan(service)
        moved = self.home / "moved-generated"
        effects, watcher = self.after_first_unlink(receiver, lambda: receiver.rename(moved))
        with watcher:
            result = self.execute(service, plan)
        self.assertEqual(result["effect_status"], "unknown", result)
        self.assertEqual(len(effects), 1)
        self.assertEqual(len(list(moved.iterdir())), 3)

    def run_case_rename_during_purge(self, source, receiver, files):
        self.require_case_insensitive_fixture()
        for number in range(files):
            (receiver / str(number)).touch()
        self.approve()
        service = self.service()
        plan = self.plan(service)
        renamed = source.with_name(source.name.upper())
        destination = renamed / receiver.relative_to(source)
        remaining = sorted(os.listdir(receiver))
        effects, watcher = self.after_first_unlink(receiver, lambda: source.rename(renamed))
        with watcher:
            result = self.execute(service, plan)
        self.assertEqual((result["state"], result["effect_status"]), ("partial", "unknown"), result)
        self.assertEqual(len(effects), 1)
        self.assertIn(renamed.name, os.listdir(renamed.parent))
        remaining.remove(effects[0])
        self.assertEqual(sorted(os.listdir(destination)), remaining)

    def test_receiver_case_change_preserves_remaining_files(self):
        receiver = self.target / "nested"
        receiver.mkdir()
        self.run_case_rename_during_purge(receiver, receiver, 4)

    def test_empty_renamed_receiver_is_preserved_before_rmdir(self):
        receiver = self.target / "nested"
        receiver.mkdir()
        self.run_case_rename_during_purge(receiver, receiver, 1)

    def test_ancestor_case_change_preserves_remaining_files(self):
        ancestor = self.home / "projects"
        ancestor.mkdir()
        self.parent = self.parent.rename(ancestor / "project")
        self.target = self.parent / self.target.name
        self.run_case_rename_during_purge(ancestor, self.target, 4)

    def test_revocation_stops_next_effect(self):
        (self.target / "another").touch()
        self.approve()
        service = self.service()
        plan = self.plan(service)
        replacement = dict(self.approval, enabled=False)
        replacement["digest"] = policy.digest(replacement)
        effects, watcher = self.after_first_unlink(self.target, lambda: self.put("approval.json", replacement))
        with watcher:
            result = self.execute(service, plan)
        self.assertEqual(result["effect_status"], "unknown", result)
        self.assertEqual(len(effects), 1)
        self.assertEqual(len(list(self.target.iterdir())), 1)
        self.assertIn("disabled", result["results"][0]["reason"])

    def test_backward_clock_cannot_extend_accepted_deadline(self):
        (self.target / "another").touch()
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        self.now = self.now.replace(minute=59, second=55)
        monotonic = time.monotonic
        offset = 0

        def roll_back():
            nonlocal offset
            self.now = self.now.replace(minute=40, second=0)
            offset = 6

        effects, watcher = self.after_first_unlink(self.target, roll_back)
        with mock.patch.object(storage.time, "monotonic", side_effect=lambda: monotonic() + offset), watcher:
            self.accept(service, plan)
            self.wait(service)
        result = self.get(service, plan)
        self.assertEqual(result["effect_status"], "unknown", result)
        self.assertEqual(len(effects), 1)
        self.assertIn("deadline", result["results"][0]["reason"])

    def test_capacity_backup_and_pending_attempt_are_required_at_acceptance(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        with self.assertRaisesRegex(storage.StorageError, "pending_attempt"):
            self.accept(service, plan)
        for attribute, response, reason in (
            ("_capacity_check", {"decision": "unknown"}, "capacity_unknown"),
            ("_capacity_check", {"decision": "allow", "can_start": 1}, "capacity_unknown"),
            ("_capacity_check", {"decision": "defer", "can_start": False}, "capacity_defer"),
            ("_backup_check", {"status": "unknown"}, "backup_unknown"),
            ("_backup_check", {"status": "active"}, "backup_active"),
        ):
            self.run_state["pending"] = None
            self.put("run.json", self.run_state)
            plan = self.plan(service)
            self.pending(plan)
            with (mock.patch.object(service, attribute, return_value=response),
                  self.assertRaisesRegex(storage.StorageError, reason) as rejected):
                self.accept(service, plan)
            self.assertEqual(rejected.exception.status, 409)
            self.assertEqual(rejected.exception.details,
                             dict(reason=reason, accepted=False, plan_id=plan["plan_id"], phase="preacceptance"))
            with self.assertRaises(storage.StorageError) as attempted_retry:
                self.accept(service, plan)
            self.assertEqual(attempted_retry.exception.status, 404)
            self.assertNotIn("accepted", attempted_retry.exception.details)
        with self.assertRaises(storage.StorageError) as failed:
            self.get(service, plan)
        self.assertEqual(failed.exception.status, 404)
        self.assertTrue(self.target.is_dir())

    def test_capacity_repeated_before_durable_intent(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        with mock.patch.object(service, "_capacity_check", return_value={"decision": "defer", "can_start": False}):
            service._recovery._run(accepted["operation_id"], time.monotonic() + 70)
        result = self.get(service, plan)
        self.assertEqual((result["state"], result["effect_status"]), ("failed", "none"), result)
        self.assertTrue(self.target.is_dir())

    def test_planned_acceptance_survives_lost_response_and_reconciles_durably(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        restarted = self.service()
        result = self.get(restarted, plan)
        self.assertEqual(result["operation_id"], accepted["operation_id"])
        self.assertEqual((result["state"], result["effect_status"]), ("failed", "none"), result)
        self.assertEqual(self.get(self.service(), plan), result)
        self.assertIsNone(restarted._worker)
        self.assertTrue((self.target / "fixture").is_file())

    def test_intent_restart_never_infers_success_from_absent_child(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        engine = service._recovery
        operation = engine.operations[accepted["operation_id"]]
        operation["state"] = "running"
        engine._checkpoint(operation, operation["_targets"][0], "purge_intent")
        self.target.rename(self.parent / "unknown-location")
        result = self.get(self.service(), plan)
        self.assertEqual(result["operation_id"], accepted["operation_id"])
        self.assertEqual((result["state"], result["effect_status"]), ("partial", "unknown"), result)
        self.assertNotEqual(result["results"][0]["status"], "succeeded")
        self.assertTrue((self.parent / "unknown-location/fixture").is_file())

    def test_parent_fsync_precedes_purge_done_and_failure_is_unknown(self):
        for fail in (False, True):
            with self.subTest(fail=fail):
                if fail:
                    self.target.mkdir()
                    (self.target / "new-fixture").touch()
                self.approve()
                service = self.service()
                plan = self.plan(service)
                engine = service._recovery
                parent_inode = self.parent.stat().st_ino
                timeline = []
                fsync = os.fsync
                checkpoint = engine._checkpoint

                def sync_parent(descriptor):
                    if os.fstat(descriptor).st_ino == parent_inode:
                        timeline.append("fsync")
                        if fail:
                            raise OSError(errno.EIO, "fixture parent synchronization failed")
                    return fsync(descriptor)

                def record(operation, target, state, **values):
                    if state == "purge_done":
                        timeline.append(state)
                    return checkpoint(operation, target, state, **values)

                with (mock.patch.object(storage.os, "fsync", side_effect=sync_parent),
                      mock.patch.object(engine, "_checkpoint", side_effect=record)):
                    result = self.execute(service, plan)
                self.assertEqual(timeline, ["fsync"] if fail else ["fsync", "purge_done"])
                self.assertEqual(result["effect_status"], "unknown" if fail else "applied", result)
                self.assertFalse(self.target.exists())
                self.assertEqual(self.get(self.service(), plan), result)

    def test_reconciliation_sync_failure_blocks_lookup_and_new_effects(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        fsync = os.fsync

        def fail_reconciled_document(descriptor):
            info = os.fstat(descriptor)
            if stat.S_ISREG(info.st_mode) and 0 < info.st_size < 1048576:
                raise OSError(errno.EIO, "fixture journal fsync failed")
            return fsync(descriptor)

        with mock.patch.object(storage.os, "fsync", side_effect=fail_reconciled_document):
            restarted = self.service()
        with self.assertRaises(storage.StorageError) as result:
            self.get(restarted, plan)
        self.assertEqual(result.exception.status, 503)
        with self.assertRaises(storage.StorageError) as result:
            restarted.start_maintenance_scan()
        self.assertEqual(result.exception.status, 409)
        raw = json.loads((self.state / "storage/recovery.json").read_text())
        self.assertEqual(raw["operations"][accepted["operation_id"]]["_targets"][0]["checkpoint"], "planned")
        self.assertTrue(self.target.is_dir())

    def test_journal_enospc_prevents_initial_acceptance_and_worker(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        previous = service._worker
        fsync = os.fsync

        def error(descriptor):
            if os.fstat(descriptor).st_size == 1048576:
                raise OSError(errno.ENOSPC, "fixture reserve could not be fsynced")
            return fsync(descriptor)

        with mock.patch.object(storage.os, "fsync", side_effect=error):
            with self.assertRaises(storage.StorageError) as result:
                self.accept(service, plan)
        self.assertEqual(result.exception.status, 507)
        self.assertNotIn("accepted", result.exception.details)
        self.assertIs(service._worker, previous)
        self.assertFalse((self.state / "storage/recovery.json").exists())
        self.assertTrue(self.target.is_dir())

    def test_corrupt_full_or_duplicate_plan_journal_prohibits_new_effects(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        location = self.state / "storage/recovery.json"
        data = json.loads(location.read_text())
        operation = data["operations"][accepted["operation_id"]]
        duplicate = dict(operation, operation_id="another")
        ambiguous = dict(version=1, operations={operation["operation_id"]: operation, "another": duplicate})
        for invalid in ("null", "x" * (1048576 + 1), json.dumps(ambiguous)):
            with self.subTest(size=len(invalid)):
                location.write_text(invalid)
                restarted = self.service()
                with self.assertRaises(storage.StorageError) as result:
                    self.get(restarted, plan)
                self.assertEqual(result.exception.status, 503)
                with self.assertRaisesRegex(storage.StorageError, "journal unavailable or inconsistent"):
                    restarted.start_maintenance_scan()
                self.assertTrue(self.target.is_dir())

    def test_incomplete_scheduled_intent_blocks_lookup_replay_and_new_effects(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        engine = service._recovery
        ident = accepted["operation_id"]
        operation = engine.operations[ident]
        operation["state"] = "running"
        engine._checkpoint(operation, operation["_targets"][0], "purge_intent")
        journal = self.state / "storage/recovery.json"
        original = journal.read_bytes()
        self.target.rename(self.home / "moved")
        self.target.mkdir()
        (self.target / "new").touch()
        self.approve()
        missing = object()
        corruptions = (
            (("_maintenance",), missing),
            (("plan_id",), missing),
            (("plan_id",), "different-plan"),
            (("_action",), "purge_receipts"),
            (("_approval",), missing),
            (("_approval", "irreversible_acknowledged"), 1),
            (("_approval", "confirmation"), "wrong confirmation"),
            (("_approval", "approved_at"), None),
            (("_approval", "selected", 0, "path"), str(self.home / "elsewhere")),
            (("_maintenance", "generation"), ""),
            (("_maintenance", "path"), None),
            (("_maintenance", "parent", "inode"), -1),
            (("_targets", 0, "approval"), missing),
            (("_targets", 0, "approval", "approved_at"), "2000-01-01T00:00:00Z"),
            (("_targets", 0, "checkpoint"), "planned"),
            (("_targets", 0, "row", "id"), "different-object"),
            (("_targets", 0, "evidence", "tree_digest"), missing),
        )
        for keys, replacement in corruptions:
            with self.subTest(keys=keys):
                data = json.loads(original)
                record = data["operations"][ident]
                for key in keys[:-1]:
                    record = record[key]
                if replacement is missing:
                    del record[keys[-1]]
                else:
                    record[keys[-1]] = replacement
                invalid = json.dumps(data).encode()
                journal.write_bytes(invalid)
                restarted = self.service()
                for query, status in (
                    (lambda: self.get(restarted, plan), 503),
                    (lambda: self.accept(restarted, plan, start=False), 409),
                    (restarted.start_maintenance_scan, 409),
                ):
                    with self.assertRaises(storage.StorageError) as result:
                        query()
                    self.assertEqual(result.exception.status, status)
                    self.assertEqual(result.exception.details["reason"], "invalid_state")
                self.assertIsNone(restarted._worker)
                self.assertEqual(journal.read_bytes(), invalid)
                self.assertTrue((self.target / "new").is_file())
                self.assertTrue((self.home / "moved/fixture").is_file())

    def assert_invalid_journal(self, journal, invalid, plan):
        journal.write_bytes(invalid)
        restarted = self.service()
        for call, expected in ((lambda: self.get(restarted, plan), 503),
                               (lambda: self.accept(restarted, plan, start=False), 409),
                               (restarted.start_maintenance_scan, 409)):
            with self.assertRaises(storage.StorageError) as result:
                call()
            self.assertEqual(result.exception.status, expected)
            self.assertEqual(result.exception.details["reason"], "invalid_state")
        self.assertIsNone(restarted._worker)
        self.assertEqual(journal.read_bytes(), invalid)
        self.assertEqual((self.target / "new").read_text(), "preserve")
        self.assertEqual((self.home / "moved-after-effect/survivor").read_text(), "survivor")

    def journal_after_first_effect(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        ident = accepted["operation_id"]
        unlink = os.unlink

        def interrupt(name, *args, **kwargs):
            unlink(name, *args, **kwargs)
            if name == "fixture":
                raise SystemExit

        with (mock.patch.object(storage.os, "unlink", side_effect=interrupt),
              self.assertRaises(SystemExit)):
            service._recovery._run(ident, time.monotonic() + 60)
        self.assertFalse((self.target / "fixture").exists())
        self.assertTrue(self.target.is_dir())
        journal = self.state / "storage/recovery.json"
        original = journal.read_bytes()
        record = json.loads(original)["operations"][ident]
        self.assertEqual((record["state"], record["_targets"][0]["checkpoint"]), ("running", "purge_intent"))
        self.assertIsNone(record["results"][0]["reason"])
        self.target.rename(self.home / "moved-after-effect")
        (self.home / "moved-after-effect/survivor").write_text("survivor")
        self.target.mkdir()
        (self.target / "new").write_text("preserve")
        self.approve()
        return plan, ident, journal, original

    @staticmethod
    def journal_digest(document):
        payload = {key: value for key, value in document.items() if key != "digest"}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=True, allow_nan=False).encode()).hexdigest()

    def test_real_intent_corruption_blocks_effects_and_preserves_bytes(self):
        plan, ident, journal, original = self.journal_after_first_effect()
        for case in ("checkpoint", "both-markers", "private-selection", "approval", "projection",
                     "volume-evidence", "missing-digest"):
            with self.subTest(case=case):
                document = json.loads(original)
                record = document["operations"][ident]
                target = record["_targets"][0]
                if case == "checkpoint":
                    target["checkpoint"] = "failed"
                elif case == "both-markers":
                    del record["_maintenance"]
                    del record["plan_id"]
                elif case == "private-selection":
                    del record["_maintenance"]
                elif case == "approval":
                    del record["_approval"]
                elif case == "projection":
                    record["results"][0]["status"] = "succeeded"
                elif case == "volume-evidence":
                    record["volumes_before"].append({"changed": True})
                else:
                    document.pop("digest", None)
                self.assert_invalid_journal(journal, json.dumps(document).encode(), plan)
        document = json.loads(original)
        self.assertEqual(document["version"], 2)
        self.assertEqual(document["digest"], self.journal_digest(document))

    def test_scheduled_journal_transition_and_kind_remain_validated_after_checksum(self):
        plan, ident, journal, original = self.journal_after_first_effect()
        for case in ("no-kind", "false-manual", "no-effect", "queued-intent", "terminal-intent",
                     "duplicate-plan", "v1-scheduled", "v1-stripped"):
            with self.subTest(case=case):
                document = json.loads(original)
                record = document["operations"][ident]
                target = record["_targets"][0]
                if case == "no-kind":
                    record.pop("_kind", None)
                elif case == "false-manual":
                    record["_kind"] = "manual"
                    del record["_maintenance"], record["plan_id"]
                elif case == "no-effect":
                    target["checkpoint"] = "failed"
                elif case == "queued-intent":
                    record["state"] = "queued"
                elif case == "terminal-intent":
                    record["state"] = "partial"
                    record["effect_status"] = "unknown"
                    record["results"][0].update(effect_status="unknown",
                                                 allocated_bytes=target["evidence"]["allocated_bytes"],
                                                 apparent_bytes=target["evidence"]["apparent_bytes"])
                elif case == "duplicate-plan":
                    document["operations"]["duplicate"] = dict(record, operation_id="duplicate")
                else:
                    document["version"] = 1
                    record.pop("_kind", None)
                    if case == "v1-stripped":
                        del record["_maintenance"], record["plan_id"]
                if document["version"] == 2:
                    document["digest"] = self.journal_digest(document)
                else:
                    document.pop("digest", None)
                self.assert_invalid_journal(journal, json.dumps(document).encode(), plan)

    def test_intact_real_intent_remains_uncertain_and_prevents_another_attempt(self):
        plan, ident, journal, original = self.journal_after_first_effect()
        self.assertEqual(journal.read_bytes(), original)
        restarted = self.service()
        outcome = self.get(restarted, plan)
        self.assertEqual(outcome["operation_id"], ident)
        self.assertEqual((outcome["state"], outcome["effect_status"]), ("partial", "unknown"))
        self.assertIsNone(restarted._worker)
        self.assertEqual(self.get(self.service(), plan), outcome)
        new_plan = self.plan(restarted)
        self.pending(new_plan)
        with self.assertRaisesRegex(storage.StorageError, "earlier scheduled operation") as result:
            self.accept(restarted, new_plan)
        self.assertEqual(result.exception.status, 409)
        self.assertEqual((self.target / "new").read_text(), "preserve")

    def test_durable_pre_effect_failure_and_cancellation(self):
        self.approve()
        service = self.service()
        failed_plan = self.plan(service)
        self.pending(failed_plan)
        accepted = self.accept(service, failed_plan, start=False)
        engine = service._recovery
        checkpoint = engine._checkpoint

        def interrupt(operation, target, state, **values):
            checkpoint(operation, target, state, **values)
            if state == "failed":
                raise SystemExit

        with (mock.patch.object(engine, "_fresh", side_effect=OSError("review changed")),
              mock.patch.object(engine, "_checkpoint", side_effect=interrupt),
              self.assertRaises(SystemExit)):
            engine._run(accepted["operation_id"], time.monotonic() + 60)
        restarted = self.service()
        failed = self.get(restarted, failed_plan)
        self.assertEqual((failed["state"], failed["effect_status"]), ("failed", "none"))
        self.assertEqual(failed["operation_id"], accepted["operation_id"])
        self.assertEqual(failed["results"][0]["reason"], "review changed")
        self.assertIsNone(restarted._worker)
        self.assertEqual(self.get(self.service(), failed_plan), failed)

        self.approve()
        cancelled_plan = self.plan(restarted)
        self.pending(cancelled_plan)
        accepted = self.accept(restarted, cancelled_plan, start=False)
        restarted.cancel_operation(accepted["operation_id"])
        restarted._recovery._run(accepted["operation_id"], time.monotonic() + 60)
        cancelled = self.get(self.service(), cancelled_plan)
        self.assertEqual(cancelled["operation_id"], accepted["operation_id"])
        self.assertEqual((cancelled["state"], cancelled["effect_status"]), ("cancelled", "none"))
        self.assertEqual(cancelled["results"][0]["reason"], "Cancelled before this target; no effect")
        self.assertEqual((self.target / "fixture").read_text(), "disposable")

    def test_enospc_at_purge_done_uses_reserve_and_requires_restart(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        ident = accepted["operation_id"]
        engine = service._recovery
        fsync = os.fsync
        injected = False

        def exhaust(descriptor):
            nonlocal injected
            target = engine.operations[ident]["_targets"][0]
            if not injected and target["checkpoint"] == "purge_done" and stat.S_ISREG(os.fstat(descriptor).st_mode):
                injected = True
                raise OSError(errno.ENOSPC, "fixture full at outcome fsync")
            fsync(descriptor)

        with mock.patch.object(storage.os, "fsync", side_effect=exhaust):
            engine._run(ident, time.monotonic() + 60)
        self.assertTrue(injected)
        self.assertFalse(self.target.exists())
        with self.assertRaises(storage.StorageError) as result:
            self.get(service, plan)
        self.assertEqual(result.exception.status, 503)
        self.assertFalse((self.state / "storage/.recovery-reserve").exists())
        restored = self.get(self.service(), plan)
        self.assertEqual(restored["operation_id"], ident)
        self.assertEqual((restored["state"], restored["effect_status"]), ("complete", "applied"))
        self.assertEqual(self.get(self.service(), plan), restored)

    def test_durable_done_before_terminal_recovers_applied(self):
        self.approve()
        service = self.service()
        plan = self.plan(service)
        self.pending(plan)
        accepted = self.accept(service, plan, start=False)
        engine = service._recovery
        ident = accepted["operation_id"]
        checkpoint = engine._checkpoint

        def interrupt(operation, target, state, **values):
            checkpoint(operation, target, state, **values)
            if state == "purge_done":
                raise SystemExit

        with (mock.patch.object(engine, "_checkpoint", side_effect=interrupt),
              self.assertRaises(SystemExit)):
            engine._run(ident, time.monotonic() + 60)
        self.assertFalse(self.target.exists())
        record = json.loads((self.state / "storage/recovery.json").read_bytes())["operations"][ident]
        self.assertEqual((record["state"], record["_targets"][0]["checkpoint"]), ("running", "purge_done"))

        restarted = self.service()
        result = self.get(restarted, plan)
        self.assertEqual(result["operation_id"], ident)
        self.assertEqual((result["state"], result["effect_status"]), ("complete", "applied"))
        self.assertEqual(self.get(self.service(), plan), result)
        self.assertIsNone(restarted._worker)

    def test_pre_p1_manual_receipt_and_pending_operation_migrate_on_next_write(self):
        source = (Path(__file__).resolve().parents[1] / "docs/tasks/disk-maintenance-20261117"
                  / "baseline/p1/scripts__resource_storage.py.before")
        loader = SourceFileLoader("pre_p1_storage", str(source))
        legacy = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(legacy)
        activity = lambda: dict(enumeration="complete", scope="all-current-effective-uid-processes",
                                effective_uid=os.geteuid(), processes=[], collector_children=[], reasons=[])
        state = self.state / "storage"
        catalog = {"Development": self.parent}
        old = legacy.StorageService(catalog, state, activity, None)
        helper = self.home / "fixture-native-helper"
        helper.touch(mode=0o700)
        destination = self.home / "fixture-trash"
        popen = legacy.subprocess.Popen

        class TrashBridge:
            returncode = 0

            def communicate(self, request):
                body = json.loads(request)
                os.rename(body["escrow_path"], destination)
                info = destination.stat()
                return json.dumps(dict(version=1, request_id=body["request_id"], status="succeeded",
                                       resulting_path=str(destination), device=info.st_dev,
                                       inode=info.st_ino)).encode(), b""

        def launch(argv, *args, **kwargs):
            if argv == [str(helper)]:
                return TrashBridge()
            return popen(argv, *args, **kwargs)

        def manual_plan(service, action):
            scan = service.start_scan([], ["folders"])
            self.wait(service)
            scan = service.scan(scan["scan_id"])
            row = next(item for item in scan["objects"] if item["path"] == str(self.target))
            plan = service.create_plan(scan["scan_id"], [row["id"]], action)
            self.assertFalse(plan["blocked_reasons"], plan)
            return plan

        def submit(service, plan, *ack):
            return service.execute_plan(plan["plan_id"], plan["nonce"], plan["confirmation"], *ack)

        with (mock.patch.object(legacy, "HELPER", helper),
              mock.patch.object(legacy.subprocess, "Popen", side_effect=launch)):
            trashed = submit(old, manual_plan(old, "trash_generated"))
            self.wait(old)
        trash_id = trashed["operation_id"]
        self.assertEqual(old.operation(trash_id)["state"], "complete", old.operation(trash_id))
        self.assertEqual((destination / "fixture").read_text(), "disposable")

        self.target.mkdir()
        (self.target / "new").write_text("preserve")
        old_plan = manual_plan(old, "purge_generated")
        with mock.patch.object(storage.threading.Thread, "start"):
            pending = submit(old, old_plan, True)
        pending_id = pending["operation_id"]
        journal = state / "recovery.json"
        original = journal.read_bytes()
        self.assertEqual(json.loads(original)["version"], 1)
        receipt = json.loads(original)["operations"][trash_id]["_targets"][0]["receipt"]

        current = storage.StorageService(catalog, state, activity, None)
        self.assertIsNone(current._recovery.corrupt)
        self.assertEqual(current.operation(trash_id), old.operation(trash_id))
        self.assertEqual(current.operation(pending_id)["results"][0]["reason"],
                         "Cancelled at restart before mutation")
        self.assertEqual(current.cancel_operation(pending_id), current.operation(pending_id))
        self.assertEqual(journal.read_bytes(), original)

        plan = manual_plan(current, "purge_generated")
        with mock.patch.object(storage.threading.Thread, "start"):
            written = submit(current, plan, True)
        raw = json.loads(journal.read_bytes())
        self.assertEqual(raw["version"], 2)
        self.assertEqual(raw["digest"], self.journal_digest(raw))
        self.assertEqual(set(raw["operations"]), {trash_id, pending_id, written["operation_id"]})
        self.assertEqual(raw["operations"][trash_id]["_targets"][0]["receipt"], receipt)
        restarted = storage.StorageService(catalog, state, activity, None)
        self.assertIsNone(restarted._recovery.corrupt)
        self.assertEqual(restarted.operation(trash_id), old.operation(trash_id))
        self.assertEqual(restarted._recovery._receipts(), [receipt])
        self.assertEqual((self.target / "new").read_text(), "preserve")

    def test_noncanonical_zone_and_repeated_civil_window(self):
        options = dict(home=self.home, uid=os.geteuid(), generated=storage.GENERATED,
                       markers=storage.MARKERS, local_start="01:00",
                       now=datetime.datetime(2026, 11, 1, 4, tzinfo=datetime.timezone.utc))
        with self.assertRaisesRegex(policy.PolicyError, "invalid_scope"):
            policy.propose(str(self.target), timezone="america/new_york", **options)
        approval = policy.propose(str(self.target), timezone="America/New_York", **options)
        run = dict(generation=approval["generation"], cooldown_since=None, pending=None)
        first_hour = options["now"].replace(hour=5, minute=30)
        close = policy.eligible(approval, run, now=first_hour)
        self.assertEqual(close, first_hour.replace(hour=6, minute=0))
        with self.assertRaisesRegex(policy.PolicyError, "outside_window"):
            policy.eligible(approval, run, now=first_hour.replace(hour=6))

    def test_missing_or_unsafe_run_state_blocks_backend(self):
        self.approve()
        service = self.service()
        path = self.cleanup / "run.json"
        path.rename(self.cleanup / "run-away")
        with self.assertRaisesRegex(storage.StorageError, "invalid_state"):
            service.start_maintenance_scan()
        path.symlink_to(self.cleanup / "run-away")
        with self.assertRaisesRegex(storage.StorageError, "state_io"):
            service.start_maintenance_scan()
        self.assertTrue(self.target.is_dir())
