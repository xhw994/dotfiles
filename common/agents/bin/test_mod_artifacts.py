"""Tests for mod_artifacts.py. Everything happens in throwaway temp directories.

    python3 -B -m unittest test_mod_artifacts      (from this directory)
"""
from __future__ import annotations

import contextlib
import datetime
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "mod_artifacts.py")
sys.path.insert(0, HERE)
import mod_artifacts  # noqa: E402

LINUX = sys.platform.startswith("linux")
GIT_ENV = {  # keep the user's git config out of the fixtures
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.file.allow", "GIT_CONFIG_VALUE_0": "always",
}


FAKE_GH = """\
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "calls.log"), "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
with open(os.path.join(here, "answers.json")) as handle:
    answers = json.load(handle)
answer = answers.get(sys.argv[5] + "#" + sys.argv[3])
if answer is None:
    sys.exit("GraphQL: Could not resolve to an Issue")
print(answer if isinstance(answer, str) else json.dumps(answer))
"""


def install_fake_gh(folder: str) -> None:
    """A stand-in gh, so no test can ever reach GitHub."""
    script = write(os.path.join(folder, "fake_gh.py"), FAKE_GH)
    if os.name == "nt":
        write(os.path.join(folder, "gh.cmd"), f'@"{sys.executable}" "{script}" %*\n')
    else:
        os.chmod(write(os.path.join(folder, "gh"), f"#!{sys.executable}\n{FAKE_GH}"), 0o755)
    write(os.path.join(folder, "answers.json"), "{}")


def git(cwd: str, *args: str) -> str:
    run = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if run.returncode:
        raise AssertionError(f"git {args}: {run.stderr}")
    return run.stdout.strip()


def write(path: str, text: str = "x") -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def force_rmtree(path: str) -> None:
    def retry(function, target, _):
        os.chmod(target, stat.S_IRWXU)
        function(target)
    shutil.rmtree(path, onerror=retry)


def age(job: str, hours: float = 48) -> None:
    when = time.time() - hours * 3600
    for folder, dirs, files in os.walk(job, topdown=False):
        for name in files + dirs:
            path = os.path.join(folder, name)
            if not os.path.islink(path):
                os.utime(path, (when, when))
            elif os.utime in os.supports_follow_symlinks:
                os.utime(path, (when, when), follow_symlinks=False)
    os.utime(job, (when, when))


def snapshot(top: str) -> dict:
    found = {}
    for folder, dirs, files in os.walk(top):
        for name in dirs + files:
            path = os.path.join(folder, name)
            st = os.lstat(path)
            data = None
            if stat.S_ISLNK(st.st_mode):
                data = os.readlink(path)
            elif stat.S_ISREG(st.st_mode):
                with open(path, "rb") as handle:
                    data = handle.read()
            found[path] = (st.st_mode, st.st_mtime_ns, data)
    return found


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.base = os.path.realpath(tempfile.mkdtemp(prefix="modart-"))
        self.addCleanup(force_rmtree, self.base)
        self.root = os.path.join(self.base, "artifacts")
        # Outside self.base: its call log must not count as a change in snapshots.
        self.gh = tempfile.mkdtemp(prefix="modart-gh-")
        self.addCleanup(force_rmtree, self.gh)
        install_fake_gh(self.gh)
        path = self.gh + os.pathsep + os.environ["PATH"]
        patch = mock.patch.dict(os.environ, {**GIT_ENV, "MOD_ARTIFACTS": self.root, "PATH": path})
        patch.start()
        self.addCleanup(patch.stop)

    def answer(self, issue: int, state: str = "CLOSED", days: float | None = 30,
               repo: str = "xhw994/tsod-civ6-series", raw: str | None = None) -> None:
        path = os.path.join(self.gh, "answers.json")
        answers = json.loads(read(path))
        closed = None
        if days is not None:
            when = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
            closed = when.strftime("%Y-%m-%dT%H:%M:%SZ")
        answers[f"{repo}#{issue}"] = raw if raw is not None else {"state": state, "closedAt": closed}
        write(path, json.dumps(answers))

    def gh_calls(self) -> list:
        path = os.path.join(self.gh, "calls.log")
        return [json.loads(line) for line in read(path).splitlines()] if os.path.exists(path) else []

    def cli(self, *args: str, code: int = 0, cwd: str | None = None) -> str:
        run = subprocess.run([sys.executable, "-B", SCRIPT, *args], capture_output=True,
                             text=True, cwd=cwd or self.base)
        self.assertEqual(run.returncode, code, f"{args}\n{run.stdout}{run.stderr}")
        return run.stdout + run.stderr

    def new(self, job: str = "j1", game: str = "civ6") -> str:
        self.cli("new", game, job)
        return os.path.join(self.root, game, job)

    def outside(self, name: str = "outside") -> str:
        return write(os.path.join(self.base, name, "precious.txt"), "precious")

    def link(self, target: str, path: str) -> None:
        try:
            os.symlink(target, path, target_is_directory=os.path.isdir(target))
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"cannot create symlinks here: {error}")

    def assertGone(self, path: str) -> None:
        self.assertFalse(os.path.lexists(path), f"still there: {path}")

    def assertThere(self, path: str) -> None:
        self.assertTrue(os.path.lexists(path), f"deleted: {path}")


class NewTest(Base):
    def test_creates_job_and_prints_only_its_path(self) -> None:
        run = subprocess.run([sys.executable, "-B", SCRIPT, "new", "civ6", "i78-fest", "--issue", "78"],
                             capture_output=True, text=True)
        job = os.path.join(self.root, "civ6", "i78-fest")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, job + "\n", ""))
        self.assertTrue(os.path.isdir(os.path.join(job, "tmp")))
        self.assertTrue(os.path.isdir(os.path.join(job, "keep")))
        meta = json.loads(read(os.path.join(job, "job.json")))
        self.assertEqual((meta["game"], meta["job"], meta["issue"]), ("civ6", "i78-fest", 78))
        self.assertEqual(meta["repo"], "xhw994/tsod-civ6-series")
        self.assertTrue(meta["created"])

    def test_second_run_keeps_job_json_and_contents(self) -> None:
        self.cli("new", "civ6", "j1", "--issue", "5")
        job = os.path.join(self.root, "civ6", "j1")
        file = write(os.path.join(job, "tmp", "a"))
        before = read(os.path.join(job, "job.json"))
        out = self.cli("new", "civ6", "j1", "--issue", "9", code=2)
        self.assertIn("another job name", out)
        self.assertEqual(read(os.path.join(job, "job.json")), before)
        self.assertThere(file)

    def test_second_run_fills_a_missing_issue_only(self) -> None:
        job = self.new()
        path = os.path.join(job, "job.json")
        before = json.loads(read(path))
        self.cli("new", "civ6", "j1", "--issue", "7", "--dry-run")
        self.assertIsNone(json.loads(read(path))["issue"])
        self.cli("new", "civ6", "j1", "--issue", "7")
        self.assertEqual(json.loads(read(path)), {**before, "issue": 7})
        self.assertIn("another job name", self.cli("new", "civ6", "j1", "--issue", "8", code=2))
        self.assertEqual(json.loads(read(path))["issue"], 7)
        self.assertEqual(sorted(os.listdir(job)), ["job.json", "keep", "tmp"])

    def test_repo_defaults_and_override(self) -> None:
        for game, args, expected in [("stellaris", (), "xhw994/stellaris-nomad-merchant"),
                                     ("other", (), None),
                                     ("civ6", ("--repo", "me/fork.x"), "me/fork.x")]:
            with self.subTest(game=game, args=args):
                self.cli("new", game, "j", *args)
                self.assertEqual(json.loads(read(os.path.join(self.root, game, "j", "job.json")))["repo"], expected)
        for bad in ("noslash", "a/b/c", "a b/c", "-x/y"):
            with self.subTest(bad=bad):
                self.cli("new", "civ6", "bad", "--repo=" + bad, code=2)
        self.assertGone(os.path.join(self.root, "civ6", "bad"))

    def test_bad_names(self) -> None:
        for name in ["", ".", "..", "a/b", "a\\b", "../x", ".hidden", "-x", "a..b", "end.", "x" * 41, "con", "NUL.txt", "a b"]:
            for args in (("civ6", name), (name, "job")):
                with self.subTest(args=args):
                    self.cli("new", "--", *args, code=2)
        self.assertGone(self.root)

    def test_refuses_directory_with_other_content(self) -> None:
        mine = write(os.path.join(self.root, "civ6", "old", "notes.txt"))
        self.cli("new", "civ6", "old", code=2)
        self.assertThere(mine)
        self.assertGone(os.path.join(self.root, "civ6", "old", "job.json"))

    def test_refuses_linked_game_dir(self) -> None:
        os.makedirs(self.root)
        other = os.path.join(self.base, "elsewhere")
        os.makedirs(other)
        self.link(other, os.path.join(self.root, "civ6"))
        self.cli("new", "civ6", "j1", code=2)
        self.assertEqual(os.listdir(other), [])

    def test_dry_run_creates_nothing(self) -> None:
        out = self.cli("new", "civ6", "j1", "--dry-run")
        self.assertIn(os.path.join(self.root, "civ6", "j1"), out)
        self.assertGone(self.root)

    def test_relative_root_is_refused(self) -> None:
        os.environ["MOD_ARTIFACTS"] = "relative/dir"
        self.cli("new", "civ6", "j1", code=2)


class DoneTest(Base):
    def test_empties_tmp_and_keeps_keep(self) -> None:
        job = self.new()
        write(os.path.join(job, "tmp", "a.log"))
        write(os.path.join(job, "tmp", "build", "deep", "b.blp"), "y" * 5000)
        write(os.path.join(job, "tmp", ".hidden"))
        readonly = write(os.path.join(job, "tmp", "ro", "c"))
        os.chmod(readonly, stat.S_IREAD)
        os.chmod(os.path.dirname(readonly), stat.S_IREAD | stat.S_IEXEC)
        kept = write(os.path.join(job, "keep", "proof.png"))
        out = self.cli("done", job)
        self.assertEqual(os.listdir(os.path.join(job, "tmp")), [])
        self.assertThere(kept)
        self.assertThere(os.path.join(job, "job.json"))
        self.assertIn(os.path.join(job, "keep"), out)
        self.assertIn("freed", out)
        self.assertEqual(os.listdir(job).count("tmp"), 1)

    def test_nothing_without_valid_job_json(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        meta = os.path.join(job, "job.json")
        for bad in [None, "not json", "[]", '{"game": "civ6", "job": "other", "created": "x"}',
                    '{"game": "civ6", "job": "j1"}']:
            with self.subTest(meta=bad):
                if bad is None:
                    os.remove(meta)
                else:
                    write(meta, bad)
                self.cli("done", job, code=2)
                age(job)
                self.cli("sweep")
                self.assertThere(file)

    def test_job_json_link_is_not_valid(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        meta = os.path.join(job, "job.json")
        real = os.path.join(self.base, "meta.json")
        shutil.move(meta, real)
        self.link(real, meta)
        self.cli("done", job, code=2)
        self.assertThere(file)

    def test_only_job_directories_under_the_root(self) -> None:
        job = self.new()
        stray = os.path.join(self.base, "civ6", "j1")
        shutil.copytree(job, stray)
        file = write(os.path.join(stray, "tmp", "a"))
        self.cli("done", stray, code=2)
        self.assertThere(file)
        inner = write(os.path.join(job, "tmp", "a"))
        for path in [self.root, os.path.dirname(job), os.path.join(job, "tmp"), os.path.join(job, "keep")]:
            with self.subTest(path=path):
                self.cli("done", path, code=2)
                self.assertThere(inner)

    def test_relative_job_path(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        self.cli("done", "j1", cwd=os.path.dirname(job))
        self.assertGone(file)


class LinkTest(Base):
    def test_links_in_tmp_are_removed_not_followed(self) -> None:
        job = self.new()
        precious = self.outside()
        kept = write(os.path.join(job, "keep", "proof"))
        tmp = os.path.join(job, "tmp")
        self.link(precious, os.path.join(tmp, "file-link"))
        self.link(os.path.dirname(precious), os.path.join(tmp, "dir-link"))
        os.makedirs(os.path.join(tmp, "sub"))
        self.link(os.path.dirname(precious), os.path.join(tmp, "sub", "nested"))
        self.link(os.path.join(job, "keep"), os.path.join(tmp, "to-keep"))
        self.link(os.path.join(self.base, "nowhere"), os.path.join(tmp, "broken"))
        self.cli("done", job)
        self.assertEqual(os.listdir(tmp), [])
        self.assertEqual(read(precious), "precious")
        self.assertThere(kept)

    def test_linked_job_or_tmp_or_game_is_skipped(self) -> None:
        for which in ("job", "tmp", "game"):
            with self.subTest(which=which):
                job = self.new("j-" + which, game="g-" + which)
                file = write(os.path.join(job, "tmp", "a"))
                path = {"job": job, "tmp": os.path.join(job, "tmp"), "game": os.path.dirname(job)}[which]
                moved = os.path.join(self.base, "moved-" + which)
                age(job)
                shutil.move(path, moved)
                self.link(moved, path)
                real = moved + file[len(path):]
                self.cli("done", job, code=2)
                self.cli("sweep")
                self.assertThere(real)

    def test_symlinked_root_works(self) -> None:
        real = os.path.join(self.base, "real-root")
        os.makedirs(real)
        self.link(real, self.root)
        self.cli("new", "civ6", "j1")
        file = write(os.path.join(self.root, "civ6", "j1", "tmp", "a"))
        self.cli("done", os.path.join(self.root, "civ6", "j1"))
        self.assertGone(file)

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows thing")
    def test_junction_is_not_followed(self) -> None:
        import _winapi
        job = self.new()
        precious = self.outside()
        _winapi.CreateJunction(os.path.dirname(precious), os.path.join(job, "tmp", "junction"))
        self.cli("done", job)
        self.assertEqual(os.listdir(os.path.join(job, "tmp")), [])
        self.assertThere(precious)


class BusyTest(Base):
    HOLD = ("import os, sys\n"
            "held = open(os.environ['HOLD']) if os.environ.get('HOLD') else None\n"
            "print('ready', flush=True)\n"
            "sys.stdin.read()\n")

    def start(self, *argv: str, cwd: str | None = None, hold: str = "") -> subprocess.Popen:
        process = subprocess.Popen([sys.executable, "-B", "-c", self.HOLD, *argv], cwd=cwd or self.base,
                                   env={**os.environ, "HOLD": hold}, text=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(self.stop, process)
        self.assertEqual(process.stdout.readline(), "ready\n")
        return process

    def stop(self, process: subprocess.Popen) -> None:
        if process.poll() is None:
            process.kill()
        process.wait()
        process.stdin.close()
        process.stdout.close()

    def entries(self, *names: str) -> tuple:
        job = self.new()
        tmp = os.path.join(job, "tmp")
        for name in names:
            write(os.path.join(tmp, name, "file"))
        return job, tmp

    @unittest.skipUnless(LINUX or os.name == "nt", "no detection on this platform")
    def test_cwd_and_open_file_are_skipped(self) -> None:
        job, tmp = self.entries("cwd", "open", "free")
        holders = [self.start(cwd=os.path.join(tmp, "cwd")),
                   self.start(hold=os.path.join(tmp, "open", "file"))]
        out = self.cli("done", job)
        self.assertEqual(sorted(os.listdir(tmp)), ["cwd", "open"], out)
        self.assertIn("in use", out)
        age(job)
        self.cli("sweep")
        self.assertEqual(sorted(os.listdir(tmp)), ["cwd", "open"])
        for process in holders:
            self.stop(process)
        self.cli("done", job)
        self.assertEqual(os.listdir(tmp), [])

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_reference_through_a_symlink_to_a_real_root(self) -> None:
        job, tmp = self.entries("probe", "free")
        alias = os.path.join(self.base, "alias")
        self.link(self.root, alias)
        self.start("--out=" + os.path.join(alias, "civ6", "j1", "tmp", "probe", "file"))
        out = self.cli("done", job)
        self.assertEqual(os.listdir(tmp), ["probe"], out)
        self.assertIn("command line", out)

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_command_line_reference(self) -> None:
        job, tmp = self.entries("abs", "rel", "opt", "pkg", "pkg2")
        self.start(os.path.join(tmp, "abs", "file"))
        self.start(os.path.join("tmp", "rel"), cwd=job)
        self.start("--out=" + os.path.join(tmp, "opt"))
        self.start(os.path.join(tmp, "pkg2"))
        out = self.cli("done", job)
        self.assertEqual(sorted(os.listdir(tmp)), ["abs", "opt", "pkg2", "rel"], out)

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_naming_tmp_itself_or_sitting_in_it_blocks_everything(self) -> None:
        job, tmp = self.entries("a", "b")
        process = self.start(tmp)
        self.cli("done", job)
        self.assertEqual(sorted(os.listdir(tmp)), ["a", "b"])
        self.stop(process)
        process = self.start(cwd=tmp)
        self.cli("done", job)
        self.assertEqual(sorted(os.listdir(tmp)), ["a", "b"])
        self.stop(process)
        self.start(job)  # naming the job directory is not using tmp/
        self.cli("done", job)
        self.assertEqual(os.listdir(tmp), [])

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_running_executable(self) -> None:
        job, tmp = self.entries("bin", "free")
        tool = os.path.join(tmp, "bin", "sleep")
        shutil.copy(shutil.which("sleep"), tool)
        process = subprocess.Popen(["sleep", "60"], executable=tool, cwd=self.base)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        out = self.cli("done", job)
        self.assertEqual(os.listdir(tmp), ["bin"], out)

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_parent_command_line_does_not_count(self) -> None:
        job, tmp = self.entries("a")
        wrapper = "import subprocess, sys; sys.exit(subprocess.call([sys.executable, '-B', *sys.argv[1:3], sys.argv[3]]))"
        subprocess.run([sys.executable, "-c", wrapper, SCRIPT, "done", job, os.path.join(tmp, "a")],
                       check=True, capture_output=True, cwd=self.base)
        self.assertEqual(os.listdir(tmp), [])


class GitBase(Base):
    def setUp(self) -> None:
        super().setUp()
        self.job = self.new()
        self.tmp = os.path.join(self.job, "tmp")

    def repo(self, name: str) -> tuple:
        """A bare "remote" and a clone of it with one pushed commit, both outside the root."""
        origin, main = os.path.join(self.base, name + ".git"), os.path.join(self.base, name)
        git(self.base, "init", "-q", "--bare", "-b", "main", origin)
        git(self.base, "clone", "-q", origin, main)
        write(os.path.join(main, "file.txt"))
        git(main, "add", "-A")
        git(main, "commit", "-qm", "init")
        git(main, "push", "-q", "-u", "origin", "HEAD:main")
        return origin, main

    def worktree(self, main: str, *parts: str) -> str:
        path = os.path.join(self.tmp, *parts)
        git(main, "worktree", "add", "-q", "--detach", path, "origin/main")
        return path

    def commit(self, repo: str, name: str = "more.txt") -> None:
        write(os.path.join(repo, name), "more")
        git(repo, "add", name)
        git(repo, "commit", "-qm", name)

    def done(self) -> str:
        return self.cli("done", self.job)


class WorktreeTest(GitBase):
    def test_clean_and_pushed_is_removed_by_git(self) -> None:
        _, main = self.repo("series")
        git(main, "branch", "local-only-work")  # branches stay with the main repo
        wt = self.worktree(main, "wt")
        write(os.path.join(wt, ".gitignore"), "Cooked/\n")
        git(wt, "add", ".gitignore")
        git(wt, "commit", "-qm", "ignore")
        git(wt, "push", "-q", "origin", "HEAD:main")
        write(os.path.join(wt, "Cooked", "x.blp"))
        out = self.done()
        self.assertIn("git worktree remove", out)
        self.assertGone(wt)
        self.assertNotIn(wt, git(main, "worktree", "list"))
        self.assertIn("local-only-work", git(main, "branch"))

    def test_unsafe_worktrees_are_kept(self) -> None:
        _, main = self.repo("series")

        def unpushed(wt):
            self.commit(wt)

        def modified(wt):
            write(os.path.join(wt, "file.txt"), "changed")

        def untracked(wt):
            write(os.path.join(wt, "new.txt"))

        def staged(wt):
            write(os.path.join(wt, "new.txt"))
            git(wt, "add", "new.txt")

        def locked(wt):
            git(main, "worktree", "lock", wt)

        def merging(wt):
            git_dir = git(wt, "rev-parse", "--absolute-git-dir")
            write(os.path.join(git_dir, "MERGE_HEAD"), git(wt, "rev-parse", "HEAD") + "\n")

        cases = (unpushed, modified, untracked, staged, locked, merging)
        paths = {}
        for spoil in cases:
            paths[spoil] = self.worktree(main, spoil.__name__)
            spoil(paths[spoil])
        out = self.done()
        for spoil, path in paths.items():
            self.assertThere(path)
            self.assertIn(f"skipped      tmp/{spoil.__name__}", out)

    def test_changes_hidden_from_status(self) -> None:
        _, main = self.repo("series")
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                wt = self.worktree(main, flag.strip("-"))
                git(wt, "update-index", flag, "file.txt")
                write(os.path.join(wt, "file.txt"), "edited")
                self.assertEqual(git(wt, "status", "--porcelain"), "")
                self.assertIn("cannot see changes", self.done())
                self.assertThere(wt)

    def test_moved_worktree_is_kept(self) -> None:
        _, main = self.repo("series")
        wt = self.worktree(main, "wt")
        moved = os.path.join(self.tmp, "moved")
        os.rename(wt, moved)
        self.assertIn("records another path", self.done())
        self.assertThere(moved)

    def test_dirty_worktree_protects_its_whole_entry(self) -> None:
        _, main = self.repo("series")
        clean = self.worktree(main, "review", "clean")
        dirty = self.worktree(main, "review", "dirty")
        write(os.path.join(dirty, "new.txt"))
        sibling = write(os.path.join(self.tmp, "review", "shot.png"))
        other = write(os.path.join(self.tmp, "other"))
        self.done()
        for path in (clean, dirty, sibling):
            self.assertThere(path)
        self.assertGone(other)

    def test_nested_worktrees_are_all_removed(self) -> None:
        _, main = self.repo("series")
        self.worktree(main, "review", "a")
        self.worktree(main, "review", "deep", "b")
        self.done()
        self.assertEqual(os.listdir(self.tmp), [])
        self.assertEqual(len(git(main, "worktree", "list").splitlines()), 1)

    def test_ignored_nested_repo_is_checked_too(self) -> None:
        _, main = self.repo("series")
        write(os.path.join(main, ".gitignore"), "scratch/\n")
        git(main, "add", ".gitignore")
        git(main, "commit", "-qm", "ignore")
        git(main, "push", "-q", "origin", "HEAD:main")
        wt = self.worktree(main, "wt")
        nested = os.path.join(wt, "scratch", "repo")
        git(self.base, "init", "-q", nested)
        self.commit(nested)
        self.done()
        self.assertThere(nested)

    def test_tmp_itself_as_worktree(self) -> None:
        _, main = self.repo("series")
        git(main, "worktree", "add", "-q", "--detach", self.tmp, "origin/main")
        write(os.path.join(self.tmp, "new.txt"))
        self.done()
        self.assertThere(os.path.join(self.tmp, "file.txt"))
        os.remove(os.path.join(self.tmp, "new.txt"))
        self.done()
        self.assertEqual(os.listdir(self.tmp), [])
        self.assertEqual(len(git(main, "worktree", "list").splitlines()), 1)


class SubmoduleTest(GitBase):
    def setUp(self) -> None:
        super().setUp()
        suite_origin, _ = self.repo("suite")
        _, self.main = self.repo("series")
        git(self.main, "submodule", "add", "-q", suite_origin, "vendor/suite")
        git(self.main, "commit", "-qm", "suite")
        git(self.main, "push", "-q", "origin", "HEAD:main")

    def with_submodule(self, name: str = "wt") -> tuple:
        wt = self.worktree(self.main, name)
        git(wt, "submodule", "update", "-q", "--init")
        return wt, os.path.join(wt, "vendor", "suite")

    def local_branch(self, sub: str) -> None:
        pinned = git(sub, "rev-parse", "HEAD")
        git(sub, "checkout", "-q", "-b", "local")
        self.commit(sub)
        git(sub, "checkout", "-q", "--detach", pinned)

    def assertKept(self, wt: str, why: str) -> None:
        out = self.done()
        self.assertThere(wt)
        self.assertIn(why, out)

    def test_clean_and_pushed_is_removed(self) -> None:
        wt, sub = self.with_submodule()
        self.assertThere(os.path.join(sub, "file.txt"))
        out = self.done()
        self.assertGone(wt)
        self.assertIn("git worktree remove", out)
        self.assertEqual(len(git(self.main, "worktree", "list").splitlines()), 1)

    def test_uninitialised_submodule_is_removed(self) -> None:
        wt = self.worktree(self.main, "wt")
        self.done()
        self.assertGone(wt)

    def test_files_in_uninitialised_submodule(self) -> None:
        wt = self.worktree(self.main, "wt")
        write(os.path.join(wt, "vendor", "suite", "copied.py"))
        self.assertKept(wt, "uninitialised submodule")

    def test_dirty_submodule(self) -> None:
        wt, sub = self.with_submodule()
        write(os.path.join(sub, "file.txt"), "changed")
        self.assertKept(wt, "uncommitted")

    def test_unpushed_commit_checked_out(self) -> None:
        wt, sub = self.with_submodule()
        self.commit(sub)
        self.assertKept(wt, "skipped")

    def test_unpushed_branch_not_checked_out(self) -> None:
        wt, sub = self.with_submodule()
        self.local_branch(sub)
        self.assertEqual(git(wt, "status", "--porcelain"), "")
        self.assertKept(wt, "on no remote")

    def test_stash_in_submodule(self) -> None:
        wt, sub = self.with_submodule()
        write(os.path.join(sub, "file.txt"), "changed")
        git(sub, "stash", "-q")
        self.assertEqual(git(wt, "status", "--porcelain"), "")
        self.assertKept(wt, "on no remote")

    def test_deinitialised_submodule_still_has_its_git_dir(self) -> None:
        wt, sub = self.with_submodule()
        self.local_branch(sub)
        git(wt, "submodule", "deinit", "-q", "-f", "vendor/suite")
        self.assertKept(wt, "on no remote")

    def test_deinitialised_and_pushed_is_removed(self) -> None:
        wt, _ = self.with_submodule()
        git(wt, "submodule", "deinit", "-q", "-f", "vendor/suite")
        out = self.done()
        self.assertGone(wt)
        self.assertIn("removed", out)

    def test_clone_with_submodule(self) -> None:
        clean, dirty = os.path.join(self.tmp, "clean"), os.path.join(self.tmp, "dirty")
        for path in (clean, dirty):
            git(self.base, "clone", "-q", "--recurse-submodules", os.path.join(self.base, "series.git"), path)
        self.local_branch(os.path.join(dirty, "vendor", "suite"))
        out = self.done()
        self.assertEqual(os.listdir(self.tmp), ["dirty"], out)


class CloneTest(GitBase):
    def clone(self, name: str) -> str:
        path = os.path.join(self.tmp, name)
        git(self.base, "clone", "-q", os.path.join(self.base, "series.git"), path)
        return path

    def test_clone_rules(self) -> None:
        _, _ = self.repo("series")
        self.clone("clean")
        self.commit(self.clone("unpushed"))
        stashed = self.clone("stash")
        write(os.path.join(stashed, "file.txt"), "changed")
        git(stashed, "stash", "-q")
        write(os.path.join(self.clone("dirty"), "new.txt"))
        branch = self.clone("branch")
        git(branch, "checkout", "-q", "-b", "side")
        self.commit(branch)
        git(branch, "checkout", "-q", "main")
        away = self.clone("has-worktree")
        outside = os.path.join(self.base, "outside-wt")
        git(away, "worktree", "add", "-q", "--detach", outside)
        lone = os.path.join(self.tmp, "no-remote")
        git(self.base, "init", "-q", lone)
        self.commit(lone)
        git(self.base, "init", "-q", "--bare", os.path.join(self.tmp, "bare", "r.git"))
        write(os.path.join(self.tmp, "broken", ".git"), "gitdir: /nowhere/at/all\n")
        os.makedirs(os.path.join(self.tmp, "hollow", ".git"))
        out = self.done()
        self.assertEqual(sorted(os.listdir(self.tmp)), sorted(
            ["unpushed", "stash", "dirty", "branch", "has-worktree", "no-remote", "bare", "broken", "hollow"]), out)

    def test_clone_and_its_worktree_both_in_tmp(self) -> None:
        self.repo("series")
        clone = self.clone("a-clone")
        git(clone, "worktree", "add", "-q", "--detach", os.path.join(self.tmp, "b-wt"))
        dry = self.cli("done", self.job, "--dry-run")
        self.assertNotIn("skipped", dry)
        self.done()
        self.assertEqual(os.listdir(self.tmp), [])

    def test_missing_git_keeps_repositories(self) -> None:
        self.repo("series")
        clone = self.clone("clone")
        plain = write(os.path.join(self.tmp, "plain"))
        empty = os.path.join(self.base, "empty-path")
        os.makedirs(empty)
        with mock.patch.dict(os.environ, {"PATH": empty}):
            out = self.done()
        self.assertThere(clone)
        self.assertGone(plain)
        self.assertIn("git failed", out)

    def test_inherited_git_dir_is_ignored(self) -> None:
        _, main = self.repo("series")
        clean, unpushed = self.clone("clean"), self.clone("unpushed")
        self.commit(unpushed)
        with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(main, ".git"), "GIT_WORK_TREE": main}):
            self.done()
        self.assertGone(clean)
        self.assertThere(unpushed)


class SweepTest(Base):
    def test_only_stale_jobs(self) -> None:
        stale, fresh, kept_busy = self.new("stale"), self.new("fresh"), self.new("recent-keep")
        files = {job: write(os.path.join(job, "tmp", "d", "a")) for job in (stale, fresh, kept_busy)}
        proof = write(os.path.join(stale, "keep", "proof"))
        age(stale)
        age(kept_busy)
        write(os.path.join(kept_busy, "keep", "just-now"))
        out = self.cli("sweep")
        self.assertGone(files[stale])
        self.assertThere(files[fresh])
        self.assertThere(files[kept_busy])
        self.assertThere(proof)
        self.assertThere(os.path.join(stale, "job.json"))
        self.assertIn(stale, out)

    def test_hours(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        age(job, hours=5)
        self.cli("sweep", "--hours", "6")
        self.assertThere(file)
        self.cli("sweep", "--hours", "4")
        self.assertGone(file)
        self.cli("sweep", "--hours", "-1", code=2)

    def test_one_recent_file_deep_in_tmp_counts(self) -> None:
        job = self.new()
        old = write(os.path.join(job, "tmp", "old"))
        deep = write(os.path.join(job, "tmp", "a", "b", "c"))
        age(job)
        os.utime(deep)
        self.cli("sweep")
        self.assertThere(old)

    def test_reopening_a_job_protects_it(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        age(job)
        self.cli("new", "civ6", "j1")
        self.cli("sweep")
        self.assertThere(file)

    def test_directory_without_job_json(self) -> None:
        job = os.path.join(self.root, "civ6", "manual")
        file = write(os.path.join(job, "tmp", "a"))
        age(job)
        out = self.cli("sweep")
        self.assertThere(file)
        self.assertIn("no valid job.json", out)

    def test_empty_root(self) -> None:
        self.assertIn("freed 0 B", self.cli("sweep"))


class DryRunTest(GitBase):
    def test_changes_nothing(self) -> None:
        suite_origin, _ = self.repo("suite")
        _, main = self.repo("series")
        git(main, "submodule", "add", "-q", suite_origin, "vendor/suite")
        git(main, "commit", "-qm", "suite")
        git(main, "push", "-q", "origin", "HEAD:main")
        wt = self.worktree(main, "wt")
        git(wt, "submodule", "update", "-q", "--init")
        os.utime(os.path.join(wt, "file.txt"))  # a plain `git status` would now rewrite the index
        write(os.path.join(self.worktree(main, "dirty"), "new.txt"))
        write(os.path.join(self.tmp, "d", "a"))
        write(os.path.join(self.job, "keep", "proof"))
        age(self.job)
        os.utime(os.path.join(wt, "file.txt"), (1, 1))
        before = snapshot(self.base)
        for args in (("done", self.job), ("sweep",), ("new", "civ6", "j1"), ("new", "civ6", "j2")):
            with self.subTest(args=args):
                out = self.cli(*args, "--dry-run")
                if args[0] != "new":
                    self.assertIn("would remove", out)
                    self.assertIn("skipped      tmp/dirty", out)
                self.assertEqual(snapshot(self.base), before)


class RetentionTest(GitBase):
    """sweep deletes a whole job 14 days after its issue closed."""

    def setUp(self) -> None:
        Base.setUp(self)

    def issue_job(self, name: str = "j1", issue: int | None = 78, game: str = "civ6",
                  *extra: str) -> str:
        args = [] if issue is None else ["--issue", str(issue)]
        self.cli("new", game, name, *args, *extra)
        job = os.path.join(self.root, game, name)
        write(os.path.join(job, "keep", "proof.png"))
        write(os.path.join(job, "tmp", "scratch"))
        age(job)
        self.job, self.tmp = job, os.path.join(job, "tmp")
        return job

    def assertKeptJob(self, job: str, why: str) -> str:
        out = self.cli("sweep")
        self.assertThere(os.path.join(job, "keep", "proof.png"))
        self.assertThere(os.path.join(job, "job.json"))
        self.assertIn("job kept", out)
        self.assertIn(why, out)
        return out

    def test_closed_long_enough_removes_the_whole_job(self) -> None:
        job = self.issue_job()
        precious = self.outside()
        self.link(os.path.dirname(precious), os.path.join(job, "keep", "link"))
        write(os.path.join(job, "notes.txt"))
        age(job)
        self.answer(78, days=14.01)
        out = self.cli("sweep")
        self.assertGone(job)
        self.assertEqual(read(precious), "precious")
        self.assertIn("whole job", out)
        self.assertEqual(self.gh_calls(), [["issue", "view", "78", "--repo", "xhw994/tsod-civ6-series",
                                            "--json", "state,closedAt"]])

    def test_recently_closed_is_kept_but_stale_tmp_still_goes(self) -> None:
        job = self.issue_job()
        self.answer(78, days=13.9)
        self.assertKeptJob(job, "closed 13 days ago")
        self.assertGone(os.path.join(job, "tmp", "scratch"))

    def test_recent_file_outside_tmp_and_keep_counts(self) -> None:
        job = self.issue_job()
        write(os.path.join(job, "out", "result.txt"))
        age(job)
        os.utime(os.path.join(job, "out", "result.txt"))
        self.answer(78)
        self.assertKeptJob(job, "touched in the last")

    def test_job_name_is_not_reused_for_another_issue(self) -> None:
        job = self.issue_job()
        out = self.cli("new", "civ6", "j1", "--issue", "79", code=2)
        self.assertNotIn(job + "\n", out)  # nothing for JOB=$(...) to pick up
        self.cli("new", "civ6", "j1", "--repo", "me/fork", code=2)

    def test_open_or_reopened_is_kept(self) -> None:
        job = self.issue_job()
        self.answer(78, state="OPEN", days=None)
        self.assertKeptJob(job, "is open")

    def test_reopened_after_the_job_expired_elsewhere(self) -> None:
        job = self.issue_job()
        self.answer(78, state="OPEN", days=90)  # stale closedAt must not matter
        self.assertKeptJob(job, "is open")

    def test_failed_or_unreadable_query_keeps(self) -> None:
        job = self.issue_job()
        self.assertKeptJob(job, "cannot check")  # no answer: gh exits non-zero
        for raw in ("<html>", "[]", "{}", '{"state": "CLOSED"}', '{"state": "CLOSED", "closedAt": null}',
                    '{"state": "CLOSED", "closedAt": "yesterday"}',
                    '{"state": "CLOSED", "closedAt": "2000-01-01T00:00:00"}'):
            with self.subTest(raw=raw):
                age(job)
                self.answer(78, raw=raw)
                self.assertKeptJob(job, "unreadable answer")

    def test_gh_timeout_and_missing_gh(self) -> None:
        with mock.patch.object(mod_artifacts.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("gh", 30)):
            expired, why = mod_artifacts.issue_status("o/n", 1)
        self.assertEqual((expired, why), (False, "cannot check o/n#1: TimeoutExpired"))
        job = self.issue_job()
        self.answer(78)
        empty = os.path.join(self.base, "empty-path")
        os.makedirs(empty)
        with mock.patch.dict(os.environ, {"PATH": empty}):
            self.assertKeptJob(job, "gh is not installed")

    def test_no_issue_number_is_kept_without_asking(self) -> None:
        job = self.issue_job(issue=None)
        self.assertKeptJob(job, "no issue number")
        self.assertEqual(self.gh_calls(), [])

    def test_repository_comes_from_job_json_or_game(self) -> None:
        other = self.issue_job("a", 5, "other")
        self.assertKeptJob(other, "no repository known")
        self.assertEqual(self.gh_calls(), [])
        forked = self.issue_job("b", 6, "civ6", "--repo", "me/fork")
        self.answer(6, repo="me/fork")
        old = self.issue_job("c", 7, "stellaris")
        meta = os.path.join(old, "job.json")
        data = json.loads(read(meta))
        del data["repo"]  # written before the field existed
        write(meta, json.dumps(data))
        age(old)
        self.answer(7, repo="xhw994/stellaris-nomad-merchant")
        self.cli("sweep")
        self.assertGone(forked)
        self.assertGone(old)
        self.assertThere(other)

    def test_only_the_expired_job_goes(self) -> None:
        gone, stays = self.issue_job("gone", 1), self.issue_job("stays", 2)
        stray = write(os.path.join(self.root, "civ6", "old-layout", "keep", "x"))
        self.answer(1)
        self.answer(2, state="OPEN", days=None)
        out = self.cli("sweep")
        self.assertGone(gone)
        self.assertThere(stays)
        self.assertThere(stray)
        self.assertIn("no valid job.json", out)

    def test_done_never_touches_keep(self) -> None:
        job = self.issue_job()
        self.answer(78)
        self.cli("done", job)
        self.assertThere(os.path.join(job, "keep", "proof.png"))
        self.assertEqual(self.gh_calls(), [])

    def test_recently_touched_job_is_not_removed(self) -> None:
        job = self.issue_job()
        self.answer(78)
        self.cli("new", "civ6", "j1", "--issue", "78")  # follow-up work on a closed issue
        self.assertKeptJob(job, "touched in the last 24 h")
        self.assertThere(os.path.join(job, "tmp", "scratch"))

    @unittest.skipUnless(LINUX or os.name == "nt", "no detection on this platform")
    def test_in_use_keeps_everything(self) -> None:
        for where, hold in (("keep", False), ("tmp", False), ("keep", True)):
            with self.subTest(where=where, open_file=hold):
                name = f"j-{where}-{int(hold)}"
                job = self.issue_job(name)
                self.answer(78)
                target = os.path.join(job, where, "proof.png" if where == "keep" else "scratch")
                process = subprocess.Popen(
                    [sys.executable, "-B", "-c", BusyTest.HOLD],
                    cwd=self.base if hold else os.path.dirname(target),
                    env={**os.environ, "HOLD": target if hold else ""}, text=True,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                try:
                    self.assertEqual(process.stdout.readline(), "ready\n")
                    self.assertKeptJob(job, "in use")
                finally:
                    process.kill()
                    process.wait()
                    process.stdin.close()
                    process.stdout.close()
                age(job)
                self.cli("sweep")
                self.assertGone(job)

    def test_unsafe_git_work_anywhere_keeps_everything(self) -> None:
        _, main = self.repo("series")
        for where in ("keep", "tmp"):
            with self.subTest(where=where):
                job = self.issue_job("wt-" + where)
                wt = os.path.join(job, where, "wt")
                git(main, "worktree", "add", "-q", "--detach", wt, "origin/main")
                self.commit(wt)
                age(job)
                self.answer(78)
                self.assertKeptJob(job, "HEAD is not pushed")
                self.assertThere(wt)
        job = self.issue_job("clone")
        clone = os.path.join(job, "keep", "clone")
        git(self.base, "clone", "-q", os.path.join(self.base, "series.git"), clone)
        write(os.path.join(clone, "new.txt"))
        age(job)
        self.assertKeptJob(job, "uncommitted or untracked")

    def test_clean_worktree_in_keep_is_unregistered_with_the_job(self) -> None:
        _, main = self.repo("series")
        job = self.issue_job()
        git(main, "worktree", "add", "-q", "--detach", os.path.join(job, "keep", "wt"), "origin/main")
        age(job)
        self.answer(78)
        self.cli("sweep")
        self.assertGone(job)
        self.assertEqual(len(git(main, "worktree", "list").splitlines()), 1)

    def test_linked_keep_or_tmp_or_job(self) -> None:
        for which in ("keep", "tmp", "job"):
            with self.subTest(which=which):
                job = self.issue_job("j-" + which)
                self.answer(78)
                path = job if which == "job" else os.path.join(job, which)
                moved = os.path.join(self.base, "moved-" + which)
                shutil.move(path, moved)
                self.link(moved, path)
                age(job)
                out = self.cli("sweep")
                self.assertThere(os.path.join(job, "keep", "proof.png"))
                self.assertThere(os.path.join(job, "job.json"))
                self.assertNotIn("whole job", out)
                if which == "job":
                    self.assertNotIn(job, out)  # a linked job dir is not even looked into
                else:
                    self.assertIn(f"but {path} is a link", out)
                if which == "keep":  # the 24 h rule for tmp/ still applies
                    self.assertGone(os.path.join(job, "tmp", "scratch"))
                if which == "tmp":
                    self.assertThere(os.path.join(moved, "scratch"))
                os.remove(path)  # keep the next case's sweep to itself
                if which != "job":
                    force_rmtree(job)

    def test_dry_run_reports_and_changes_nothing(self) -> None:
        _, main = self.repo("series")
        job = self.issue_job()
        git(main, "worktree", "add", "-q", "--detach", os.path.join(job, "keep", "wt"), "origin/main")
        age(job)
        self.answer(78)
        before = snapshot(self.base)
        out = self.cli("sweep", "--dry-run")
        self.assertIn("would remove whole job", out)
        self.assertEqual(snapshot(self.base), before)
        self.assertEqual(len(self.gh_calls()), 1)


class InProcessTest(Base):
    def main(self, *args: str) -> tuple:
        buffer = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(buffer):
            code = mod_artifacts.main(list(args))
        buffer.flush()
        return code, buffer.buffer.getvalue().decode("utf-8")

    def test_mount_point_is_not_entered(self) -> None:
        job = self.new()
        mounted = write(os.path.join(job, "tmp", "a", "mnt", "file"))
        other = write(os.path.join(job, "tmp", "b"))
        fake = frozenset([os.path.dirname(mounted)])
        with mock.patch.object(mod_artifacts, "mount_points", return_value=fake):
            code, out = self.main("done", job)
        self.assertEqual(code, 0)
        self.assertIn("mount point", out)
        self.assertThere(mounted)
        self.assertGone(other)

    def test_mounted_tmp_is_refused(self) -> None:
        job = self.new()
        file = write(os.path.join(job, "tmp", "a"))
        fake = frozenset([os.path.join(job, "tmp")])
        with mock.patch.object(mod_artifacts, "mount_points", return_value=fake), \
                contextlib.redirect_stderr(io.TextIOWrapper(io.BytesIO())):
            code, _ = self.main("done", job)
        self.assertEqual(code, 2)
        self.assertThere(file)

    def test_one_failure_does_not_stop_the_rest(self) -> None:
        job = self.new()
        bad = write(os.path.join(job, "tmp", "a-bad"))
        good = write(os.path.join(job, "tmp", "b-good"))
        real = mod_artifacts.remove

        def flaky(path):
            if path == bad:
                raise OSError("boom")
            real(path)

        with mock.patch.object(mod_artifacts, "remove", flaky):
            code, out = self.main("done", job)
        self.assertEqual(code, 1)
        self.assertIn("boom", out)
        self.assertThere(bad)
        self.assertGone(good)

    def test_rename_probe(self) -> None:
        folder = os.path.dirname(write(os.path.join(self.base, "probe", "a")))
        self.assertIsNone(mod_artifacts.rename_probe(folder))
        self.assertThere(os.path.join(folder, "a"))
        with mock.patch.object(mod_artifacts.os, "rename", side_effect=PermissionError("held")):
            self.assertIn("in use", mod_artifacts.rename_probe(folder))

    def test_default_root(self) -> None:
        home = os.path.join(self.base, "home")
        os.makedirs(home)
        with mock.patch.dict(os.environ, {"HOME": home}):
            del os.environ["MOD_ARTIFACTS"]
            self.assertEqual(mod_artifacts.root_dir(), os.path.join(home, "Workspace", "_artifacts"))
            os.makedirs(os.path.join(home, "Documents", "Workspace"))
            self.assertEqual(mod_artifacts.root_dir(),
                             os.path.join(home, "Documents", "Workspace", "_artifacts"))


if __name__ == "__main__":
    unittest.main()
