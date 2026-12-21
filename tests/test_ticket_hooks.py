"""Exercise Jira enforcement using real Git, a local Jira reader and no network."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from jarvis_gitleaks import tickets


CLI = Path(__file__).resolve().parents[1] / "jarvis.py"
SITE = "https://example.atlassian.net"
VALID = "[ABC-3] 구현 검증"


def issues():
    def item(n, kind, **fields):
        return {"key": f"ABC-{n}", "fields": {
            "project": {"key": "ABC"},
            "issuetype": {"name": kind, "hierarchyLevel": 1 if kind == "Epic" else 0},
            "status": {"name": "In Progress", "statusCategory": {"key": "indeterminate"}},
            **fields}}
    epic = item(1, "Epic")
    story = item(2, "Story", parent={"key": epic["key"]})
    link = {"type": {"name": "Relates"}, "outwardIssue": story}
    step = {"key": "ABC-4", "fields": {"issuetype": {"name": "Subtask", "subtask": True}}}
    task = item(3, "Task", parent={"key": epic["key"]}, issuelinks=[link], subtasks=[step])
    return [task, story, epic]


def script(path, body):
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)
    return path


class RestChecks(unittest.TestCase):
    @patch.dict(os.environ, clear=True)
    @patch.object(tickets, "HTTPSConnection")
    def test_missing_credentials_http_errors_and_live_lookup(self, connect):
        config = dict(site=SITE, project="ABC", reader=None)
        with self.assertRaises(ValueError):
            tickets.validate(config, "ABC-3")
        connect.assert_not_called()
        os.environ.update(JARVIS_JIRA_EMAIL="test@example.invalid", JARVIS_JIRA_API_TOKEN="dummy")
        response = connect.return_value.getresponse.return_value
        for status in (302, 401, 403, 404, 503):
            response.status = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                tickets.validate(config, "ABC-3")
        response.read.assert_not_called()
        response.status = 200
        response.read.side_effect = [json.dumps(item).encode() for item in issues()]
        self.assertEqual(tickets.validate(config, "ABC-3"), ("ABC-2", "ABC-1"))
        for call in connect.call_args_list:
            self.assertEqual(call.args[0], "example.atlassian.net")


class TicketHooks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "working tree"
        self.repo.mkdir()
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("GIT_", "JARVIS_JIRA_"))}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", PYTHONDONTWRITEBYTECODE="1")
        self.git("init", "-q")
        self.hooks = self.repo / ".githooks"
        self.hooks.mkdir()
        self.git("config", "core.hooksPath", ".githooks")
        self.git("commit", "--allow-empty", "-qm", "before installation")
        self.base = self.git("rev-parse", "HEAD")
        self.config = self.repo / ".jarvis/config.json"
        self.config.parent.mkdir()
        self.config.write_text(json.dumps(dict(tracker="jira", site_url=SITE, project_key="ABC")))
        self.response = self.root / "response.json"
        self.response.write_text(json.dumps({"issues": issues()}))
        self.reader = script(self.root / "jira reader",
                             f'test "$1" = "{SITE}" && test -n "$2" && cat "$(dirname "$0")/response.json"')
        scanner = shutil.which(os.environ.get("GITLEAKS_BIN", "gitleaks"))
        self.scanner = scanner or script(self.root / "scanner", "exit 0")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
             "-c", "commit.gpgSign=false", *args], cwd=self.repo, env=self.env,
            text=True, stderr=subprocess.PIPE).strip()

    def install(self, *options):
        subprocess.run([sys.executable, CLI, "install-hooks", self.repo, "--gitleaks", self.scanner,
                        *(options or ("--jira-reader", self.reader))], env=self.env, check=True,
                       capture_output=True)

    def reject(self, message=VALID, *flags):
        head = self.git("rev-parse", "HEAD")
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.git("commit", "--allow-empty", *flags, "-qm", message)
        self.assertNotIn("Traceback", failure.exception.stderr)
        self.assertNotIn("reader-private-detail", failure.exception.stderr + failure.exception.stdout)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_only_real_tasks_with_a_subject_can_commit(self):
        self.install()
        for title in ("no ticket", "title\n\n[ABC-3] body", "[ABC-3]", "[XYZ-3] foreign",
                      "[ABC-3]   [ABC-999] duplicate", "[ABC-3] [XYZ-3]",
                      "[ABC-999] missing", "[ABC-1] epic", "[ABC-2] story", "[ABC-4] subtask"):
            with self.subTest(title=title):
                self.reject(title)
        self.reject("no ticket", "--no-verify")
        self.reject("[ABC-999] fake", "--no-verify")
        self.git("commit", "--allow-empty", "-qm", VALID)
        self.assertEqual(self.git("log", "-1", "--format=%s"), VALID)

    def test_localized_inward_link_and_reader_selection(self):
        rows = issues()
        for item, kind in zip(rows, ("작업", "스토리", "에픽")):
            item["fields"]["issuetype"]["name"] = kind
            item["fields"]["status"]["name"] = "진행 중"
        link = rows[0]["fields"]["issuelinks"][0]
        link["inwardIssue"] = link.pop("outwardIssue")
        self.response.write_text(json.dumps({"issues": rows}))
        with self.assertRaises(subprocess.CalledProcessError):
            self.install("--jira-reader", script(self.repo / "untrusted", "exit 0"))
        self.install()
        self.git("commit", "--allow-empty", "-qm", VALID)
        self.install("--jira-rest")
        self.reject()  # No credentials are inherited by the temporary repository.

    def test_inactive_or_disconnected_tasks_fail_closed(self):
        self.install()
        closed = {"status": {"name": "Done", "statusCategory": {"key": "done"}}}
        for index, change in [
            (0, closed), (1, closed), (2, closed),
            (0, {"status": {"name": "To Do", "statusCategory": {"key": "new"}}}),
            (0, {"project": {"key": "XYZ"}}), (0, {"subtasks": []}),
            (0, {"issuelinks": []}), (0, {"parent": {}}),
            (1, {"parent": {"key": "ABC-99"}}),
            (2, {"issuetype": {"name": "Task", "hierarchyLevel": 0}}),
        ]:
            with self.subTest(index=index, change=change):
                rows = issues()
                rows[index]["fields"].update(change)
                self.response.write_text(json.dumps({"issues": rows}))
                self.reject()
        for relation in ("Blocks", "Relates"):
            rows = issues()
            link = rows[0]["fields"]["issuelinks"][0]
            link["type"]["name"] = relation
            if relation == "Relates":
                second = dict(rows[1], key="ABC-5")
                rows.append(second)
                rows[0]["fields"]["issuelinks"].append({"type": link["type"], "inwardIssue": second})
            self.response.write_text(json.dumps({"issues": rows}))
            self.reject()
        self.response.write_text("not JSON")
        self.reject()
        script(self.reader, "echo 'reader-private-detail' >&2; exit 1")
        self.reject()

    def test_existing_hooks_and_final_message_survive_reinstall(self):
        prepare = script(self.hooks / "prepare-commit-msg", 'echo "$2" >> .git/prepared')
        final = script(self.hooks / "commit-msg", 'cat "$1" > .git/final')
        originals = (prepare.read_bytes(), final.read_bytes())
        # Upgrade an installation that predates the project's Jira setting.
        jira = self.config.read_text()
        self.config.write_text('{"tracker":"local"}')
        subprocess.run([sys.executable, CLI, "install-hooks", self.repo, "--gitleaks", self.scanner],
                       env=self.env, check=True, stdout=subprocess.PIPE)
        self.config.write_text(jira)
        self.install()
        self.install()
        self.git("commit", "--allow-empty", "-qm", VALID)
        self.assertEqual(originals, (prepare.read_bytes(), final.read_bytes()))
        self.assertEqual((self.repo / ".git/prepared").read_text(), "message\n")
        self.assertEqual((self.repo / ".git/final").read_text().strip(), VALID)
        script(final, 'echo stripped > "$1"')
        self.reject()
        script(final, "exit 23")
        self.reject()

    def test_push_checks_intermediate_commits(self):
        self.install()
        path = self.git("rev-parse", "--path-format=absolute", "--git-path", "hooks/pre-push")

        def check():
            tip = self.git("rev-parse", "HEAD")
            return subprocess.run([path, "origin", "offline"], env=self.env, cwd=self.repo,
                                  input=f"refs/heads/main {tip} refs/heads/main {self.base}\n",
                                  text=True, capture_output=True)

        self.git("commit", "--allow-empty", "-qm", VALID)
        self.assertEqual(check().returncode, 0)
        self.git("-c", "core.hooksPath=/dev/null", "commit", "--allow-empty", "-qm", "[ABC-999] fake")
        self.git("commit", "--allow-empty", "-qm", VALID)
        self.assertNotEqual(check().returncode, 0)
