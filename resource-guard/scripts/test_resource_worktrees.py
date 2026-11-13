import os
import subprocess
import tempfile
import unittest
from pathlib import Path
import resource_worktrees as w


OLD = {**os.environ, "GIT_COMMITTER_DATE": "2020-01-01T00:00:00", "GIT_AUTHOR_DATE": "2020-01-01T00:00:00"}


def sh(*a, cwd=None):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True, env=OLD)


class LightenTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.repo = base / "repo"
        self.repo.mkdir()
        sh("git", "init", "-q", "-b", "main", cwd=self.repo)
        sh("git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "i", cwd=self.repo)
        (self.repo / ".gitignore").write_text("/node_modules\n.next\n")
        sh("git", "add", ".gitignore", cwd=self.repo)
        sh("git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "-m", "ig", cwd=self.repo)
        self.wt = base / "wt"
        sh("git", "worktree", "add", "-q", "-b", "feat", str(self.wt), cwd=self.repo)
        (self.wt / "feat.txt").write_text("x")  # cambio sin commit: clase `revisar`
        for d in ("node_modules", "apps/web/.next"):
            (self.wt / d).mkdir(parents=True)
            (self.wt / d / "f").write_text("y" * 10)
        (self.wt / "src").mkdir()
        (self.wt / "src" / "keep.ts").write_text("k")
        (self.wt / "tracked_dir").mkdir()
        (self.wt / "tracked_dir" / "node_modules").mkdir()  # no ignorado por git: no se toca
        self.wt_in = self.wt / "tracked_dir" / "node_modules"
        (self.wt_in / "g").write_text("z")
        for f in ("feat.txt", "src", "tracked_dir"):
            os.utime(self.wt / f, (1, 1))  # sin actividad reciente

    def tearDown(self):
        self.t.cleanup()

    def test_dry_run_keeps_everything(self):
        kb, _ = w.lighten(str(self.wt), dry_run=True)
        self.assertGreater(kb, 0)
        self.assertTrue((self.wt / "node_modules").exists())

    def test_removes_only_ignored_regenerables(self):
        w.lighten(str(self.wt))
        self.assertFalse((self.wt / "node_modules").exists())
        self.assertFalse((self.wt / "apps/web/.next").exists())
        self.assertTrue((self.wt / "src/keep.ts").exists())
        self.assertTrue((self.wt / "feat.txt").exists())
        self.assertTrue(self.wt_in.exists())

    def test_refuses_main_checkout(self):
        with self.assertRaises(ValueError):
            w.lighten(str(self.repo))


class RemoteBackupTests(unittest.TestCase):
    """Un worktree limpio cuya rama ya está en un remoto que no es main (p. ej. origin/feat/v1) es cerrable."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.origin = base / "origin.git"
        sh("git", "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.repo = base / "repo"
        sh("git", "clone", "-q", str(self.origin), str(self.repo))
        c = ("git", "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty")
        sh(*c, "-m", "i", cwd=self.repo)
        sh("git", "push", "-q", "origin", "HEAD:main", cwd=self.repo)
        sh("git", "fetch", "-q", cwd=self.repo)
        self.wt = base / "wt"
        sh("git", "worktree", "add", "-q", "-b", "agent", str(self.wt), cwd=self.repo)
        sh(*c, "-m", "work", cwd=self.wt)
        os.utime(self.wt, (1, 1))

    def tearDown(self):
        self.t.cleanup()

    def row(self):
        return next(r for r in w.inspect(self.repo, set()) if r["path"] == str(self.wt))

    def test_unpushed_stays_revisar(self):
        self.assertEqual(self.row()["clase"], "revisar")

    def test_pushed_to_other_branch_is_cerrable(self):
        sh("git", "push", "-q", "origin", "agent:feat/v1", cwd=self.wt)
        self.assertEqual(self.row()["clase"], "cerrable")


class LightenNativeTests(LightenTests):
    def test_removes_ignored_native_dirs_but_not_tracked(self):
        (self.repo / ".gitignore").write_text("/node_modules\n.next\n/apps/mobile/ios\nbuild/\n")
        for d in ("apps/mobile/ios/Pods", "mobile/build"):
            (self.wt / d).mkdir(parents=True)
            (self.wt / d / "f").write_text("y")
        (self.wt / ".gitignore").write_text("/node_modules\n.next\n/apps/mobile/ios\nbuild/\n")
        for f in (".gitignore", "apps", "mobile"):
            os.utime(self.wt / f, (1, 1))
        w.lighten(str(self.wt))
        self.assertFalse((self.wt / "apps/mobile/ios").exists())
        self.assertFalse((self.wt / "mobile/build").exists())
        self.assertTrue((self.wt / "src/keep.ts").exists())


class ActivityTests(LightenTests):
    def test_deleting_generated_dirs_does_not_count_as_activity(self):
        w.lighten(str(self.wt))  # cambia la fecha de la raíz
        row = next(iter(w.inspect(self.repo, set(), only=str(self.wt))))
        self.assertEqual(row["clase"], "revisar")


if __name__ == "__main__":
    unittest.main()


class ArchiveTests(unittest.TestCase):
    """archivar no pierde nada no regenerable; restaurar lo devuelve igual."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.repo, self.wt = base / "repo", base / "wt"
        os.environ["RECURSOS_ARCHIVO"] = str(base / "archivo")
        w.ARCHIVE = base / "archivo"
        self.repo.mkdir()
        g = ("git", "-c", "user.email=a@b", "-c", "user.name=a")
        sh("git", "init", "-q", "-b", "main", cwd=self.repo)
        (self.repo / ".gitignore").write_text("node_modules\n.env\n")
        (self.repo / "a.txt").write_text("a")
        (self.repo / "b.txt").write_text("b")
        sh("git", "add", ".", cwd=self.repo)
        sh(*g, "commit", "-q", "-m", "i", cwd=self.repo)
        sh("git", "worktree", "add", "-q", "-b", "feat", str(self.wt), cwd=self.repo)
        (self.wt / "c.txt").write_text("c")
        sh("git", "add", "c.txt", cwd=self.wt)
        sh(*g, "commit", "-q", "-m", "c", cwd=self.wt)  # commit sin mergear
        (self.wt / "a.txt").write_text("a2")             # cambio
        (self.wt / "b.txt").unlink()                     # borrado
        (self.wt / "nuevo.md").write_text("n")           # sin seguimiento
        (self.wt / ".env").write_text("S=1")             # ignorado no generado
        (self.wt / "build").mkdir()
        (self.wt / "build" / "o").write_text("x")        # sin seguimiento pero regenerable
        (self.wt / "node_modules").mkdir()
        (self.wt / "node_modules" / "m").write_text("m")
        for f in self.wt.rglob("*"):
            if ".git" not in f.parts:
                os.utime(f, (1, 1))

    def tearDown(self):
        self.t.cleanup()

    def test_round_trip(self):
        msg = w.archive(str(self.wt))
        self.assertIn("refs/archivo/", msg)
        self.assertFalse(self.wt.exists())
        w.restore(self.wt.name)
        self.assertEqual((self.wt / "a.txt").read_text(), "a2")
        self.assertFalse((self.wt / "b.txt").exists())
        self.assertEqual((self.wt / "c.txt").read_text(), "c")
        self.assertEqual((self.wt / "nuevo.md").read_text(), "n")
        self.assertEqual((self.wt / ".env").read_text(), "S=1")
        self.assertFalse((self.wt / "build").exists())
        out = subprocess.run(["git", "-C", str(self.wt), "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertEqual(sorted(out.splitlines()), [" D b.txt", " M a.txt", "?? nuevo.md"])

    def test_keeps_index_only_files(self):
        """Nuevos en el índice: staged (A), intent-to-add (add -N) y renombrado con edición (RM)."""
        (self.wt / "staged.ts").write_text("s")
        (self.wt / "ita.ts").write_text("i")
        sh("git", "add", "staged.ts", cwd=self.wt)
        sh("git", "add", "-N", "ita.ts", cwd=self.wt)
        sh("git", "mv", "c.txt", "c2.txt", cwd=self.wt)
        (self.wt / "c2.txt").write_text("c-editado")
        for f in ("staged.ts", "ita.ts", "c2.txt"):
            os.utime(self.wt / f, (1, 1))
        w.archive(str(self.wt))
        w.restore(self.wt.name)
        self.assertEqual((self.wt / "staged.ts").read_text(), "s")
        self.assertEqual((self.wt / "ita.ts").read_text(), "i")
        self.assertEqual((self.wt / "c2.txt").read_text(), "c-editado")
        self.assertFalse((self.wt / "c.txt").exists())

    def test_dry_run_touches_nothing(self):
        w.archive(str(self.wt), dry_run=True)
        self.assertTrue((self.wt / "node_modules" / "m").exists())
        self.assertIsNone(w.git(self.repo, "for-each-ref", "refs/archivo") or None)

    def test_refuses_big_uncommitted_file(self):
        with open(self.wt / "big.bin", "wb") as fh:
            fh.truncate((w.MAX_FILE_MB + 1) * 1048576)
        os.utime(self.wt / "big.bin", (1, 1))
        with self.assertRaises(ValueError):
            w.archive(str(self.wt))
        self.assertTrue(self.wt.exists())

    def test_refuses_main_checkout(self):
        with self.assertRaises(ValueError):
            w.archive(str(self.repo))


class GeneratedNamesTests(unittest.TestCase):
    def test_build_caches_are_generated(self):
        from resource_worktrees import generated
        for rel in ("walloy-app/.next-walk2", "apps/agent/.output", "packages/db/src/generated", "dev-runtime", ".next"):
            self.assertTrue(generated(rel), rel)
        for rel in (".env", ".well-known", "traces", ".nextrc"):
            self.assertFalse(generated(rel), rel)
