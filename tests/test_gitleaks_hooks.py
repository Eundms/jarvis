"""Exercise installed Git hooks with a real local scanner, without pushing refs."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "jarvis.py"
BINARY = shutil.which(os.environ.get("GITLEAKS_BIN", "gitleaks"))


@unittest.skipUnless(BINARY, "Set GITLEAKS_BIN to a local Gitleaks executable")
class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        seed = self.base / "seed"
        seed.mkdir()
        self.repo = seed
        self.git("init", "-q")
        (seed / "app.txt").write_text("ordinary change\n")
        self.initial = self.snapshot("base")
        self.repo = self.base / "fresh clone"
        subprocess.run(["git", "clone", "-q", str(seed), str(self.repo)], check=True)
        self.env = dict(os.environ, GIT_ALLOW_PROTOCOL="file")

    def git(self, *args):
        cmd = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
               "-c", "commit.gpgSign=false", *args]
        return subprocess.check_output(cmd, cwd=self.repo, text=True).strip()

    def snapshot(self, message):
        self.git("add", "-A")
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def install(self, *extra):
        subprocess.run([sys.executable, CLI, "install-hooks", self.repo, "--gitleaks", BINARY, *extra],
                       check=True, env={**self.env, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True)

    def run_hook(self, name, *args, data=None):
        path = self.git("rev-parse", "--path-format=absolute", "--git-path", "hooks/" + name)
        return subprocess.run([path, *args], cwd=self.repo, text=True, env=self.env,
                              input=data, capture_output=True)

    def test_staged_content_history_and_filenames(self):
        self.install()
        self.install()
        app = self.repo / "app.txt"
        dummy = hashlib.sha256(b"synthetic scanner test").hexdigest()
        app.write_text("TEST_PASSWORD=" + dummy + "\n")
        self.git("add", "app.txt")
        app.write_text("ordinary change\n")
        blocked = self.run_hook("pre-commit")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("vvue-literal-credential", blocked.stderr)
        self.assertNotIn(dummy, blocked.stderr + blocked.stdout)
        # Exercise Git's normal hook entry point with a clean worktree and a dirty index.
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("commit", "-qm", "must be blocked")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)
        self.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "fixture")
        clean_tip = self.snapshot("remove fixture")
        self.assertEqual(self.git("rev-parse", "HEAD^{tree}"), self.git("rev-parse", self.initial+"^{tree}"))
        for old in [self.initial, "0" * len(self.initial)]:
            data = f"refs/heads/main {clean_tip} refs/heads/main {old}\n"
            result = self.run_hook("pre-push", "origin", str(self.base/"seed"), data=data)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("vvue-literal-credential", result.stderr)
            self.assertNotIn(dummy, result.stderr + result.stdout)
        (self.repo / ".env").write_text("# fixture\n")
        self.git("add", ".env")
        self.assertIn("민감 파일명", self.run_hook("pre-commit").stderr)

    def test_existing_hooks_rules_and_input(self):
        hooks = self.repo / ".githooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", ".githooks")
        def hook(name, code):
            path = hooks / name
            path.write_text("#!/bin/sh\n" + code + "\n")
            path.chmod(0o755)
        hook("pre-commit", "echo existing > .git/old-commit; exit 0")
        hook("pre-push", 'printf "%s\\n" "$@" > .git/old-args; cat > .git/old-input; exit 23')
        hook("post-commit", "echo post > .git/old-post")
        rules = hooks / "gitleaks.toml"
        rules.write_text('title="project"\n[[rules]]\nid="project-sentinel"\n'
                         'description="fixture"\nregex="SAMPLE_[A-Z]{8}"\n')
        original = {p:p.read_bytes() for p in hooks.iterdir()}
        self.install()
        self.install()
        self.assertEqual(original, {p:p.read_bytes() for p in hooks.iterdir()})
        self.assertEqual(self.run_hook("pre-commit").returncode, 0)
        self.assertEqual((self.repo/".git/old-commit").read_text(), "existing\n")
        self.assertEqual(self.run_hook("post-commit").returncode, 0)
        self.assertTrue((self.repo/".git/old-post").is_file())
        clean = self.snapshot("hooks")
        data = f"refs/heads/main {clean} refs/heads/main {self.initial}\n"
        self.assertEqual(self.run_hook("pre-push", "origin", "offline", data=data).returncode, 23)
        self.assertEqual((self.repo/".git/old-input").read_text(), data)
        self.assertEqual((self.repo/".git/old-args").read_text(), "origin\noffline\n")
        # A pre-existing formatter can change the index. Inspect it after the hook.
        hook("pre-commit", "printf 'SAMPLE_%s\\n' ABCDEFGH > app.txt; git add app.txt")
        self.assertIn("project-sentinel", self.run_hook("pre-commit").stderr)
        rules.unlink()
        self.assertIn("규칙 파일 누락", self.run_hook("pre-commit").stderr)

    def test_explicit_rules_and_linked_checkout(self):
        main = self.repo
        default_hooks = self.git("rev-parse", "--path-format=absolute", "--git-path", "hooks")
        linked = self.base / "linked"
        self.git("worktree", "add", "--detach", str(linked), "HEAD")
        self.repo = linked
        rules = linked / "extra.toml"
        rules.write_text('title="extra"\n[[rules]]\nid="extra-check"\ndescription="fixture"\n'
                         'regex="SAMPLE_[A-Z]{8}"\n')
        self.install("--config", "extra.toml")
        (linked / "app.txt").write_text("SAMPLE_" + "ABCDEFGH\n")
        self.git("add", "app.txt")
        self.assertIn("extra-check", self.run_hook("pre-commit").stderr)
        self.repo = main
        self.assertEqual(self.git("rev-parse", "--path-format=absolute", "--git-path", "hooks"),
                         default_hooks)


if __name__ == "__main__":
    unittest.main()
