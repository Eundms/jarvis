"""Exercise the installed draft generator against local Git histories."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jarvis import install


class ReleaseNotes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file")
        install(Path(__file__).resolve().parents[1], self.root, "issue")
        self.script = self.root / ".agents/skills/jarvis-release-notes/scripts/release_notes.py"
        self.web = self.root / "web project"
        self.api = self.root / "api"
        for repo in (self.web, self.api):
            repo.mkdir()
            self.git(repo, "init", "-qb", "main")
            self.git(repo, "commit", "--allow-empty", "-qm", "[JAR-1] 최초 설정")
        self.base = self.git(self.web, "rev-parse", "HEAD")

    def git(self, repo, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
            env=self.env, cwd=repo, text=True, stderr=subprocess.PIPE).strip()

    def notes(self, *args, reject=False):
        result = subprocess.run([sys.executable, "-B", self.script, "--version", "1.2.3-rc.1",
                                 "--range", "web", *args], cwd=self.root,
                                env=dict(self.env, GIT_DIR=str(self.api / ".git")),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2 if reject else 0, result.stderr)
        if reject:
            self.assertEqual(result.stdout, "")
            self.assertIn("error:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_ranges_ticket_index_merge_duplicate_subjects_and_missing_key(self):
        self.git(self.web, "checkout", "-qb", "change")
        (self.web / "login.txt").write_text("login")
        self.git(self.web, "add", "login.txt")
        self.git(self.web, "commit", "-qm", "[JAR-3] 로그인", "-m", "private JAR-4")
        first = self.git(self.web, "rev-parse", "HEAD")
        self.git(self.web, "checkout", "-q", "main")
        self.git(self.web, "merge", "--no-ff", "-qm", "[JAR-3] 로그인", "-m", "JAR-4", "change")
        target = self.git(self.web, "rev-parse", "HEAD")
        api_base = self.git(self.api, "rev-parse", "HEAD")
        self.git(self.api, "commit", "--allow-empty", "-qm", "[JAR-3] 인증")
        self.git(self.api, "commit", "--allow-empty", "-qm", "미분류")
        api_target = self.git(self.api, "rev-parse", "HEAD")
        (self.web / "local.txt").write_text("not committed")
        self.git(self.web, "add", "local.txt")
        index = (self.web / ".git/index").read_bytes()
        args = (self.web, self.base, target, "--range", "api", self.api, api_base, api_target)
        notes = self.notes(*args)
        self.assertEqual(notes, self.notes(*args))
        self.assertIn("릴리즈 노트 초안 · 1.2.3-rc.1", notes)
        self.assertIn(f"{self.base}..{target}", notes.split("## api")[0])
        self.assertIn(f"{api_base}..{api_target}", notes.split("## api")[1])
        self.assertEqual(notes.count("로그인"), 1)
        self.assertIn("병합 " + target[:12], notes)
        self.assertIn(first[:12], notes)
        self.assertIn("미분류` · 키 없음", notes)
        self.assertIn("Jira 키 후보 · JAR-3, JAR-4\n", notes)
        self.assertNotIn("최초 설정", notes)
        self.assertNotIn("private", notes)
        self.assertNotIn("not committed", notes)
        self.assertEqual(index, (self.web / ".git/index").read_bytes())
        self.assertEqual(target, self.git(self.web, "rev-parse", "HEAD"))

    def test_already_deployed_branch_merge_is_evidence_not_new_work(self):
        self.git(self.web, "checkout", "-qb", "deployed")
        (self.web / "calendar.txt").write_text("calendar")
        self.git(self.web, "add", "calendar.txt")
        self.git(self.web, "commit", "-qm", "[JAR-2] 달력")
        deployed = self.git(self.web, "rev-parse", "HEAD")
        self.git(self.web, "checkout", "-q", "main")
        self.git(self.web, "merge", "--no-ff", "-qm", "[JAR-2] 달력", "-m", "JAR-3", "deployed")
        merged = self.git(self.web, "rev-parse", "HEAD")
        notes = self.notes(self.web, deployed, merged)
        self.assertIn("기준과 트리 동일", notes)
        self.assertIn("병합 " + merged[:12], notes)
        self.assertIn("Jira 키 후보 · 없음", notes)
        (self.web / "calendar.txt").write_text("new calendar")
        self.git(self.web, "commit", "-aqm", "[JAR-3] 추가 변경")
        target = self.git(self.web, "rev-parse", "HEAD")
        notes = self.notes(self.web, deployed, target)
        self.assertIn("병합 " + merged[:12], notes)
        self.assertIn("Jira 키 후보 · JAR-3\n", notes)
        self.assertIn(target[:12], notes)

    def test_same_sha_and_untrusted_subject(self):
        self.assertIn("변경 없음", self.notes(self.web, self.base, self.base))
        self.git(self.web, "commit", "--allow-empty", "-qm", "제목`<img> \x1b[31m")
        notes = self.notes(self.web, self.base, self.git(self.web, "rev-parse", "HEAD"))
        self.assertNotIn("`<img>", notes)
        self.assertNotIn("\x1b", notes)

    def test_no_partial_draft_for_invalid_ranges(self):
        self.git(self.web, "commit", "--allow-empty", "-qm", "첫째")
        head = self.git(self.web, "rev-parse", "HEAD")
        self.git(self.web, "checkout", "-qb", "other", self.base)
        self.git(self.web, "commit", "--allow-empty", "-qm", "둘째")
        other = self.git(self.web, "rev-parse", "HEAD")
        child = self.web / "child"
        child.mkdir()
        for args in (("", self.base, head), (self.web, head, self.base), (self.web, head, other),
                     (self.web, self.base, "HEAD"), (self.web, self.base, head[:12]),
                     (self.web, self.base, "--all"), (child, self.base, head),
                     (self.root / "missing", self.base, head), (self.api, self.base, head),
                     (self.web, self.base, head, "--range", "web", self.api, self.base, self.base),
                     (self.web, self.base, head, "--range", "api", self.web, self.base, head),
                     (self.web, self.base, head, "--range", "api", self.api, self.base, other)):
            with self.subTest(args=args):
                self.notes(*args, reject=True)
