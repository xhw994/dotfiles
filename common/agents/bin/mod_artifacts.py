#!/usr/bin/env python3
"""Job directories for mod work, and cleanup of their tmp/.

<root>/<game>/<job>/{tmp,keep}/ plus job.json
root: $MOD_ARTIFACTS, else ~/Documents/Workspace/_artifacts when that Workspace
exists, else ~/Workspace/_artifacts.

    new <game> <job> [--issue N] [--repo owner/name]
                                   create a job (or reopen it) and print its path
    done <job-path>                empty the job's tmp/
    sweep [--hours 24]             delete expired jobs; empty tmp/ of idle ones

Retention: once a job's GitHub issue has been closed for 14 days, sweep deletes
the whole job directory, keep/ included, all of it or nothing (and only after
--hours without changes). With no issue, no repository or no answer from gh the
job stays. Nothing else ever deletes keep/.

Only jobs with a valid job.json are touched. What is in use, or holds git work
that exists nowhere else, is left alone. Every command takes --dry-run.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}")
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)
REPOS = {"civ6": "xhw994/tsod-civ6-series", "stellaris": "xhw994/stellaris-nomad-merchant"}
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
RETENTION_DAYS = 14
GH_TIMEOUT = 30


class Refused(Exception):
    """Bad arguments or an unexpected layout; nothing was touched."""


class Keep(Exception):
    """Why an item must not be deleted."""


# ---------------------------------------------------------------- paths

def root_dir() -> str:
    raw = os.environ.get("MOD_ARTIFACTS")
    if raw:
        raw = os.path.expanduser(raw)
        if not os.path.isabs(raw):
            raise Refused(f"MOD_ARTIFACTS must be an absolute path: {raw}")
    else:
        home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or os.path.expanduser("~")
        workspace = os.path.join(home, "Documents", "Workspace")
        if not os.path.isdir(workspace):
            workspace = os.path.join(home, "Workspace")
        raw = os.path.join(workspace, "_artifacts")
    return os.path.realpath(raw)


def same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def inside(path: str, parent: str) -> bool:
    path = os.path.normcase(os.path.realpath(path))
    parent = os.path.normcase(os.path.realpath(parent))
    return path == parent or path.startswith(parent + os.sep)


def is_link(st: os.stat_result) -> bool:
    # A Windows junction is not S_ISLNK, so any reparse point counts.
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def mount_points() -> frozenset:
    """Linux mount points, bind mounts included (os.path.ismount misses those)."""
    try:
        with open("/proc/self/mountinfo", "rb") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return frozenset()
    octal = re.compile(rb"\\([0-7]{3})")
    return frozenset(
        os.fsdecode(octal.sub(lambda m: bytes([int(m[1], 8)]), line.split()[4])) for line in lines
    )


def check_dir(path: str) -> None:
    try:
        st = os.lstat(path)
    except OSError as error:
        raise Refused(f"{path}: {error.strerror}")
    if is_link(st):
        raise Refused(f"{path} is a link")
    if not stat.S_ISDIR(st.st_mode):
        raise Refused(f"{path} is not a directory")
    if path in mount_points():
        raise Refused(f"{path} is a mount point")


def check_name(kind: str, name: str) -> None:
    if not NAME.fullmatch(name) or ".." in name or name.endswith(".") or RESERVED.fullmatch(name):
        raise Refused(f"bad {kind} name {name!r}: use 1-40 of A-Z a-z 0-9 . _ -, starting with a letter or digit")


# ---------------------------------------------------------------- jobs

def load_meta(job_dir: str, game: str, job: str) -> dict:
    path = os.path.join(job_dir, "job.json")
    try:
        st = os.lstat(path)
        if is_link(st) or not stat.S_ISREG(st.st_mode):
            raise ValueError("not a regular file")
        with open(path, encoding="utf-8") as handle:
            meta = json.load(handle)
        if not (isinstance(meta, dict) and meta.get("game") == game and meta.get("job") == job
                and isinstance(meta.get("created"), str)):
            raise ValueError("game, job or created does not match this directory")
    except (OSError, ValueError) as error:
        raise Refused(f"no valid job.json in {job_dir}: {error}")
    return meta


def resolve_job(root: str, argument: str) -> str:
    path = os.path.abspath(argument)
    game_dir, job = os.path.split(path)
    top, game = os.path.split(game_dir)
    if not same(top, root):
        raise Refused(f"not a job directory under {root}: {path}")
    check_name("game", game)
    check_name("job", job)
    job_dir = os.path.join(root, game, job)
    check_dir(os.path.join(root, game))
    check_dir(job_dir)
    load_meta(job_dir, game, job)
    return job_dir


# ---------------------------------------------------------------- scanning

class Tree:
    def __init__(self) -> None:
        self.size = 0
        self.mtime = 0.0
        self.repos: list = []  # directories with a .git entry
        self.bare: list = []


def scan(top: str) -> Tree:
    """Walk without following links or entering mounts."""
    tree = Tree()
    seen = set()
    mounts = mount_points()
    try:
        device = os.lstat(top).st_dev
        stack = [(top, False)]
        while stack:
            path, in_git = stack.pop()
            st = os.lstat(path)
            tree.mtime = max(tree.mtime, st.st_mtime)
            if st.st_nlink < 2 or stat.S_ISDIR(st.st_mode) or (st.st_dev, st.st_ino) not in seen:
                seen.add((st.st_dev, st.st_ino))
                blocks = getattr(st, "st_blocks", None)
                tree.size += st.st_size if blocks is None else blocks * 512
            if is_link(st) or not stat.S_ISDIR(st.st_mode):
                continue
            if path in mounts or st.st_dev != device:
                raise Keep(f"mount point inside: {path}")
            names = os.listdir(path)
            if ".git" in names:
                tree.repos.append(path)
            elif not in_git and {"HEAD", "objects", "refs"} <= set(names):
                tree.bare.append(path)
                in_git = True
            stack.extend((os.path.join(path, n), in_git or n == ".git") for n in names)
    except OSError as error:
        raise Keep(f"cannot read: {error}")
    return tree


# ---------------------------------------------------------------- git

GIT_REDIRECTS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE")


def git(*args: str, cwd: str | None = None, timeout: int = 120) -> str:
    env = {k: v for k, v in os.environ.items() if k not in GIT_REDIRECTS}
    env["GIT_OPTIONAL_LOCKS"] = "0"  # status must not rewrite the index
    try:
        run = subprocess.run(["git", "-c", "core.fsmonitor=false", *args], cwd=cwd, env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        raise Keep(f"git failed: {error}")
    if run.returncode:
        lines = run.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Keep(f"git failed: {lines[0] if lines else run.returncode}")
    return run.stdout.decode("utf-8", "surrogateescape")


def check_git_dir(git_dir: str) -> None:
    """For a git dir that is about to disappear: everything in it must be on a remote."""
    check_idle(git_dir)
    if git("--git-dir", git_dir, "--work-tree", git_dir,
           "rev-list", "--max-count=1", "--all", "--not", "--remotes").strip():
        raise Keep(f"commits or stash that are on no remote ({os.path.basename(git_dir)})")


def check_idle(git_dir: str) -> None:
    for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG",
                 "rebase-merge", "rebase-apply", "sequencer"):
        if os.path.lexists(os.path.join(git_dir, name)):
            raise Keep(f"git operation in progress ({name})")


def module_dirs(git_dir: str) -> list:
    """Submodule git dirs stored under git_dir, deinitialised ones included."""
    found = []
    stack = [os.path.join(git_dir, "modules")]
    while stack:
        path = stack.pop()
        if not os.path.isdir(path) or is_link(os.lstat(path)):
            continue
        if os.path.isfile(os.path.join(path, "HEAD")) and os.path.isdir(os.path.join(path, "objects")):
            found.append(path)
            stack.append(os.path.join(path, "modules"))
        else:
            stack.extend(os.path.join(path, n) for n in os.listdir(path))
    return found


def worktree_admins(common: str) -> list:
    """(admin dir, worktree path) of every linked worktree registered in a repo."""
    base = os.path.join(common, "worktrees")
    found = []
    for name in os.listdir(base) if os.path.isdir(base) else []:
        admin = os.path.join(base, name)
        with open(os.path.join(admin, "gitdir"), encoding="utf-8", errors="surrogateescape") as handle:
            dotgit = handle.read().strip()
        found.append((admin, os.path.dirname(os.path.join(admin, dotgit))))
    return found


def check_repo(repo: str, unit: str, gone: set) -> tuple | None:
    """Raise Keep if deleting `unit` would lose work in this checkout.

    Returns (common dir, path, force) when it has to go through `git worktree remove`.
    """
    if is_link(os.lstat(os.path.join(repo, ".git"))):
        raise Keep(".git is a link")
    lines = git("-C", repo, "rev-parse", "--show-toplevel", "--absolute-git-dir",
                "--git-common-dir").splitlines()
    if len(lines) != 3 or not same(lines[0], repo):
        raise Keep("git does not see it as a repository of its own")
    git_dir = os.path.realpath(lines[1])
    common = os.path.realpath(os.path.join(repo, lines[2]))

    if git("-C", repo, "status", "--porcelain", "--untracked-files=all",
           "--ignore-submodules=none").strip():
        raise Keep("uncommitted or untracked files")
    if git("-C", repo, "rev-list", "--max-count=1", "HEAD", "--not", "--remotes").strip():
        raise Keep("HEAD is not pushed")

    submodules = False
    for record in git("-C", repo, "ls-files", "--stage", "-v", "-z").split("\0"):
        if not record:
            continue
        info, name = record.split("\t", 1)
        tag, mode = info.split()[:2]
        path = os.path.join(repo, name)
        # assume-unchanged (lower case) and skip-worktree (S) hide edits from status.
        if (tag.islower() or tag == "S") and os.path.lexists(path):
            raise Keep(f"git status cannot see changes to {name}")
        if mode == "160000":
            if os.path.lexists(os.path.join(path, ".git")):
                submodules = True
            elif os.path.isdir(path) and os.listdir(path):
                raise Keep("files inside an uninitialised submodule")

    linked = not same(git_dir, common)
    if linked:
        if os.path.lexists(os.path.join(git_dir, "locked")):
            raise Keep("worktree is locked")
        if not any(same(admin, git_dir) and same(path, repo) for admin, path in worktree_admins(common)):
            raise Keep("worktree was moved or copied; git records another path")
        check_idle(git_dir)
        # These go with the worktree, so each submodule git dir needs the full check.
        for module in module_dirs(git_dir):
            check_git_dir(module)

    if inside(common, unit):  # a clone, or a repo whose worktrees live next to it
        check_git_dir(common)
        for module in module_dirs(common):
            check_git_dir(module)
        for admin, path in worktree_admins(common):
            if os.path.exists(path) and not inside(path, unit) and os.path.realpath(path) not in gone:
                raise Keep(f"has a worktree elsewhere: {path}")
            for module in module_dirs(admin):
                check_git_dir(module)
        return None
    if linked:
        return common, repo, submodules or bool(module_dirs(git_dir))
    return None


def check_unit(unit: str, tree: Tree, gone: set) -> list:
    if tree.bare:
        raise Keep(f"bare git repository: {tree.bare[0]}")
    removals = []
    for repo in sorted(tree.repos, key=len, reverse=True):
        try:
            removal = check_repo(repo, unit, gone)
        except (Keep, OSError) as error:
            raise Keep(f"{os.path.relpath(repo, os.path.dirname(unit))}: {error}")
        if removal:
            removals.append(removal)
    return removals


# ---------------------------------------------------------------- in use?

def mentions(text: str, path: str, whole: bool = False) -> bool:
    """True if text names path or (unless whole) something below it."""
    end = r"""\s'";:,=()&|<>"""
    tail = rf"/?(?![^{end}])" if whole else rf"(?![^/{end}])"
    return re.search(re.escape(path) + tail, text) is not None


def ancestors() -> set:
    pid, found = os.getpid(), set()
    while pid > 1:
        try:
            with open(f"/proc/{pid}/stat", "rb") as handle:
                data = handle.read()
        except OSError:
            break
        pid = int(data[data.rindex(b")") + 2:].split()[1])
        found.add(pid)
    return found


def proc_snapshot() -> tuple:
    """Open paths and command lines of the other processes we are allowed to see."""
    paths, commands = [], []
    parents = ancestors()
    for entry in os.listdir("/proc"):
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        base = f"/proc/{entry}"
        links = [(f"{base}/cwd", "cwd"), (f"{base}/exe", "executable")]
        try:
            links += [(f"{base}/fd/{n}", "open file") for n in os.listdir(f"{base}/fd")]
        except OSError:
            pass
        cwd = None
        for link, what in links:
            try:
                target = os.readlink(link)
            except OSError:
                continue
            paths.append((entry, what, target))
            if what == "cwd":
                cwd = target
        try:
            with open(f"{base}/maps", "rb") as handle:
                for line in handle:
                    fields = line.rstrip(b"\n").split(None, 5)
                    if len(fields) == 6 and fields[5].startswith(b"/"):
                        paths.append((entry, "mapped file", os.fsdecode(fields[5])))
        except OSError:
            pass
        # A parent shell that merely names the job (this very command) is not using it.
        if int(entry) not in parents:
            try:
                with open(f"{base}/cmdline", "rb") as handle:
                    args = [os.fsdecode(a) for a in handle.read().split(b"\0") if a]
            except OSError:
                continue
            commands.append((entry, args, cwd))
    return paths, commands


def rename_probe(path: str) -> str | None:
    """Windows has no /proc: an open file or a cwd inside makes a rename fail.

    Misses processes that only name the path, and files opened with delete sharing.
    """
    probe = f"{path}.busy-{os.getpid()}"
    try:
        os.rename(path, probe)
    except OSError as error:
        return f"in use (rename failed: {error.strerror or error})"
    for _ in range(50):
        try:
            os.rename(probe, path)
            return None
        except OSError:
            time.sleep(0.1)
    return f"now named {probe}: renaming it back failed"


class Usage:
    def __init__(self, dry_run: bool, job_dir: str, spelled: str) -> None:
        self.dry_run = dry_run
        self.job_dir = job_dir
        self.spelled = spelled  # the same job through an unresolved (symlinked) root
        self.snapshot = None
        self.noted = False

    def reason(self, unit: str, tmp: str) -> str | None:
        if os.name == "nt":
            if not self.dry_run:
                return rename_probe(unit)
            if not self.noted:
                print("  note: in-use detection needs a rename, so a dry run does not check it")
                self.noted = True
            return None
        if not os.path.isdir("/proc/self/fd"):
            return "cannot tell whether it is in use on this platform"
        if self.snapshot is None:
            self.snapshot = proc_snapshot()
        paths, commands = self.snapshot

        def below(path: str, parent: str) -> bool:
            return path == parent or path.startswith(parent + os.sep)

        for pid, what, path in paths:
            if path == tmp or below(path, unit):
                return f"in use by pid {pid} ({what})"
        spellings = [(unit, tmp)]
        if self.spelled != self.job_dir:
            spellings.append(tuple(self.spelled + p[len(self.job_dir):] for p in (unit, tmp)))
        for pid, args, cwd in commands:
            for arg in args:
                named = any(mentions(arg, u) or mentions(arg, t, whole=True) for u, t in spellings)
                value = arg.split("=", 1)[-1]
                if not named and value and not value.startswith("-") and (cwd or value.startswith("/")):
                    joined = os.path.join(cwd or "/", value)
                    if os.path.lexists(joined):
                        full = os.path.realpath(joined)  # the caller may go through a symlink
                        named = full == tmp or below(full, unit)
                if named:
                    return f"in use by pid {pid} (command line)"
        return None


# ---------------------------------------------------------------- deleting

def unlink_one(operation, path: str) -> None:
    try:
        operation(path)
    except PermissionError:
        # Read-only file (git objects on Windows) or read-only parent inside tmp/.
        parent = os.path.dirname(path)
        os.chmod(parent, os.stat(parent).st_mode | stat.S_IWUSR | stat.S_IXUSR)
        st = os.lstat(path)
        if not is_link(st):
            os.chmod(path, st.st_mode | stat.S_IWUSR)
        operation(path)


def remove(path: str) -> None:
    """Delete a tree; links and junctions are removed themselves, never followed."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return
    if is_link(st):
        directory = getattr(st, "st_file_attributes", 0) & 0x10
        unlink_one(os.rmdir if directory else os.unlink, path)
    elif stat.S_ISDIR(st.st_mode):
        for name in os.listdir(path):
            remove(os.path.join(path, name))
        unlink_one(os.rmdir, path)
    else:
        unlink_one(os.unlink, path)


def remove_worktrees(removals: list) -> None:
    for common, repo, force in removals:
        flags = ["--force"] if force else []  # only for submodules, all checked beforehand
        git("--git-dir", common, "worktree", "remove", *flags, repo, cwd=common, timeout=600)


def human(size: float) -> str:
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def line(action: str, name: str, detail: str) -> None:
    print(f"  {action:<13}{name}  {detail}")


def clean_tmp(job_dir: str, dry_run: bool, spelled: str) -> tuple:
    """Empty one job's tmp/. Returns (bytes freed, number of errors)."""
    tmp = os.path.join(job_dir, "tmp")
    if not os.path.lexists(tmp):
        return 0, 0
    check_dir(tmp)
    names = sorted(os.listdir(tmp))
    # tmp/ can itself be a checkout; then it is judged as a whole.
    units = [tmp] if ".git" in names else [os.path.join(tmp, n) for n in names]

    def label(unit: str) -> str:
        return os.path.relpath(unit, job_dir).replace(os.sep, "/")

    scanned, errors, freed = [], 0, 0
    for unit in units:
        try:
            scanned.append((unit, scan(unit)))
        except Keep as reason:
            line("skipped", label(unit), str(reason))
    # Worktrees first, so a clone beside them is judged after they are gone.
    scanned.sort(key=lambda item: any(os.path.isdir(os.path.join(r, ".git")) for r in item[1].repos))

    usage = Usage(dry_run, job_dir, spelled)
    gone: set = set()
    for unit, tree in scanned:
        try:
            removals = check_unit(unit, tree, gone)
            reason = usage.reason(unit, tmp)
            if reason:
                raise Keep(reason)
            if not dry_run:
                remove_worktrees(removals)
                if unit != tmp:
                    remove(unit)
                elif os.path.isdir(tmp):
                    for name in os.listdir(tmp):
                        remove(os.path.join(tmp, name))
                else:
                    os.mkdir(tmp)
            gone.update(os.path.realpath(repo) for _, repo, _ in removals)
            freed += tree.size
            detail = human(tree.size) + (" (git worktree remove)" if removals else "")
            line("would remove" if dry_run else "removed", label(unit), detail)
        except Keep as reason:
            line("skipped", label(unit), str(reason))
        except (OSError, RecursionError) as error:
            errors += 1
            line("error", label(unit), str(error))
    return freed, errors


def remove_job(job_dir: str, dry_run: bool, spelled: str) -> int:
    """Delete an expired job, all of it or nothing. Returns the bytes freed."""
    for name in ("tmp", "keep"):
        path = os.path.join(job_dir, name)
        if os.path.lexists(path):
            check_dir(path)
    tree = scan(job_dir)
    removals = check_unit(job_dir, tree, set())
    reason = Usage(dry_run, job_dir, spelled).reason(job_dir, job_dir)
    if reason:
        raise Keep(reason)
    if not dry_run:
        remove_worktrees(removals)
        # job.json goes last: after a failure part-way the job is still recognised.
        for name in os.listdir(job_dir):
            if name != "job.json":
                remove(os.path.join(job_dir, name))
        remove(os.path.join(job_dir, "job.json"))
        os.rmdir(job_dir)
    return tree.size


# ---------------------------------------------------------------- retention

def issue_status(repo: str, issue: int) -> tuple:
    """(expired, explanation), asking GitHub through gh. Read-only."""
    name = f"{repo}#{issue}"
    gh = shutil.which("gh")
    if not gh:
        return False, f"cannot check {name}: gh is not installed"
    env = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"}
    try:
        run = subprocess.run([gh, "issue", "view", str(issue), "--repo", repo, "--json", "state,closedAt"],
                             env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=GH_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"cannot check {name}: {type(error).__name__}"
    if run.returncode:
        lines = run.stderr.decode("utf-8", "replace").strip().splitlines()
        return False, f"cannot check {name}: {lines[0] if lines else f'gh exit {run.returncode}'}"
    try:
        answer = json.loads(run.stdout)
        state = answer["state"].upper()
        if state != "CLOSED":
            return False, f"issue {name} is {state.lower()}"
        closed = datetime.datetime.fromisoformat(answer["closedAt"].replace("Z", "+00:00"))
        days = (datetime.datetime.now(datetime.timezone.utc) - closed).total_seconds() / 86400
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, f"cannot check {name}: unreadable answer from gh"
    whole = max(0, int(days))
    ago = f"issue {name} closed {whole} day{'' if whole == 1 else 's'} ago"
    if days < RETENTION_DAYS:
        return False, f"{ago}, job goes after {RETENTION_DAYS}"
    return True, ago


def retention(meta: dict, answers: dict) -> tuple:
    issue = meta.get("issue")
    if type(issue) is not int or issue < 1:
        return False, "no issue number in job.json"
    repo = meta.get("repo") or REPOS.get(meta["game"])
    if not repo:
        return False, f"no repository known for issue #{issue}"
    if not isinstance(repo, str) or not REPO.fullmatch(repo):
        return False, f"bad repo in job.json: {repo!r}"
    if (repo, issue) not in answers:
        answers[repo, issue] = issue_status(repo, issue)
    return answers[repo, issue]


# ---------------------------------------------------------------- commands

def cmd_new(args: argparse.Namespace) -> int:
    check_name("game", args.game)
    check_name("job", args.job)
    if args.issue is not None and args.issue < 1:
        raise Refused("--issue must be a positive number")
    if args.repo is not None and not REPO.fullmatch(args.repo):
        raise Refused(f"--repo must look like owner/name: {args.repo!r}")
    root = root_dir()
    job_dir = os.path.join(root, args.game, args.job)
    tmp, keep = os.path.join(job_dir, "tmp"), os.path.join(job_dir, "keep")
    for path in (os.path.join(root, args.game), job_dir, tmp, keep):
        if os.path.lexists(path):
            check_dir(path)
    meta_path = os.path.join(job_dir, "job.json")
    exists = os.path.lexists(meta_path)
    if exists:
        meta = load_meta(job_dir, args.game, args.job)
        filled = False
        for key in ("issue", "repo"):
            asked = getattr(args, key)
            if asked is None or meta.get(key) == asked:
                continue
            if meta.get(key) is None:  # a missing value may be added, never replaced
                meta[key], filled = asked, True
            else:
                raise Refused(f"job {args.job!r} already has {key} {meta.get(key)}, not {asked}: "
                              "use another job name")
    elif os.path.isdir(job_dir) and set(os.listdir(job_dir)) - {"tmp", "keep"}:
        raise Refused(f"{job_dir} holds other files and has no job.json")

    if args.dry_run:
        print(f"dry run: would {'reopen' if exists else 'create'} the job", file=sys.stderr)
    else:
        os.makedirs(tmp, exist_ok=True)
        os.makedirs(keep, exist_ok=True)
        if exists:
            if filled:
                with open(meta_path + ".new", "w", encoding="utf-8", newline="\n") as handle:
                    json.dump(meta, handle, indent=2)
                    handle.write("\n")
                os.replace(meta_path + ".new", meta_path)
            os.utime(meta_path)  # reopening is activity: keeps the next sweep away
        else:
            if args.issue is None:
                print("no --issue: this job's keep/ will never expire", file=sys.stderr)
            meta = {"game": args.game, "job": args.job, "issue": args.issue,
                    "repo": args.repo or REPOS.get(args.game),
                    "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
            with open(meta_path, "x", encoding="utf-8", newline="\n") as handle:
                json.dump(meta, handle, indent=2)
                handle.write("\n")
    print(job_dir)
    return 0


def cmd_done(args: argparse.Namespace) -> int:
    root = root_dir()
    job_dir = resolve_job(root, args.job)
    print(job_dir)
    spelled = os.path.abspath(args.job)
    freed, errors = clean_tmp(job_dir, args.dry_run, spelled)
    keep = os.path.join(job_dir, "keep")
    try:
        size = human(scan(keep).size) if os.path.isdir(keep) else "none"
    except Keep as reason:
        size = f"unknown ({reason})"
    line("kept", "keep/", f"{size}  {keep}")
    print(f"{'would free' if args.dry_run else 'freed'} {human(freed)}")
    return 1 if errors else 0


def sweep_job(job_dir: str, args: argparse.Namespace, spelled: str, answers: dict) -> tuple:
    """One registered job. Returns (bytes freed, number of errors)."""
    game_dir, job = os.path.split(job_dir)
    meta = load_meta(job_dir, os.path.basename(game_dir), job)
    idle = scan(job_dir).mtime <= time.time() - args.hours * 3600
    expired, why = retention(meta, answers)
    if expired and not idle:
        expired, why = False, f"{why}, but the job was touched in the last {args.hours:g} h"
    if expired:
        try:
            size = remove_job(job_dir, args.dry_run, spelled)
            line("would remove" if args.dry_run else "removed", "whole job", f"{human(size)}  ({why})")
            return size, 0
        except (Keep, Refused) as reason:
            why = f"{why}, but {reason}"
    print(f"  {'job kept':<13}{why}")
    # The tmp/ rule does not depend on the issue.
    if idle and os.path.lexists(os.path.join(job_dir, "tmp")):
        return clean_tmp(job_dir, args.dry_run, spelled)
    return 0, 0


def cmd_sweep(args: argparse.Namespace) -> int:
    if not args.hours >= 0:
        raise Refused("--hours must be 0 or more")
    root = root_dir()
    spelled_root = os.path.abspath(os.path.expanduser(os.environ.get("MOD_ARTIFACTS") or root))
    freed = errors = 0
    answers: dict = {}

    def subdirs(path: str) -> list:
        with os.scandir(path) as entries:
            return sorted(e.name for e in entries if e.is_dir(follow_symlinks=False))

    for game in subdirs(root) if os.path.isdir(root) else []:
        try:
            jobs = subdirs(os.path.join(root, game))
        except OSError as error:
            errors += 1
            line("error", game, str(error))
            continue
        for job in jobs:
            job_dir = os.path.join(root, game, job)
            if not any(os.path.lexists(os.path.join(job_dir, n)) for n in ("job.json", "tmp", "keep")):
                continue
            try:
                resolve_job(root, job_dir)
                print(job_dir)
                size, failed = sweep_job(job_dir, args, os.path.join(spelled_root, game, job), answers)
                freed += size
                errors += failed
            except (Refused, Keep) as reason:
                line("skipped", job_dir, str(reason))
            except (OSError, RecursionError) as error:
                errors += 1
                line("error", job_dir, str(error))
    print(f"{'would free' if args.dry_run else 'freed'} {human(freed)}")
    return 1 if errors else 0


def main(argv: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        # "\n" keeps JOB=$(... new ...) clean in Git Bash.
        stream.reconfigure(errors="backslashreplace", newline="\n")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dry-run", action="store_true", help="change nothing, only report")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", parents=[common], help="create a job and print its path")
    new.add_argument("game")
    new.add_argument("job")
    new.add_argument("--issue", type=int, help="GitHub issue; the job expires 14 days after it closes")
    new.add_argument("--repo", help="owner/name of the issue (defaults for civ6 and stellaris)")
    new.set_defaults(run=cmd_new)
    done = commands.add_parser("done", parents=[common], help="empty a job's tmp/")
    done.add_argument("job", help="job directory printed by new")
    done.set_defaults(run=cmd_done)
    sweep = commands.add_parser("sweep", parents=[common],
                                help="delete jobs whose issue closed 14+ days ago; empty tmp/ of idle jobs")
    sweep.add_argument("--hours", type=float, default=24)
    sweep.set_defaults(run=cmd_sweep)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
