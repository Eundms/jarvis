"""Validate the Jira hierarchy using a live reader pinned at hook installation."""
import base64
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import subprocess


CLOUD = re.compile(r"https://[a-z0-9][a-z0-9-]*\.atlassian\.net")
KEY = re.compile(r"([A-Z][A-Z0-9_]*)-[1-9][0-9]*")
PREFIX = re.compile(r"\[([A-Z][A-Z0-9_]*-[1-9][0-9]*)\]")
TITLE = re.compile(PREFIX.pattern + r"[ \t]+(\S.*)")
TYPES = {"task": {"작업", "Task"}, "story": {"스토리", "Story"}, "epic": {"에픽", "Epic"}}


def policy(project, reader=None):
    config = project / ".jarvis/config.json"
    if config.is_symlink() or config.parent.is_symlink():
        raise ValueError("프로젝트 설정에 심볼릭 링크를 사용할 수 없습니다.")
    data = json.loads(config.read_bytes()) if config.exists() else {"tracker": "local"}
    if not isinstance(data, dict) or data.get("tracker") not in ("jira", "github", "local"):
        raise ValueError("프로젝트의 tracker 설정을 확인하세요.")
    if data["tracker"] != "jira":
        if reader:
            raise ValueError("--jira-reader에는 Jira 프로젝트 설정이 필요합니다.")
        return None
    site = str(data.get("site_url", "")).rstrip("/")
    project_key = str(data.get("project_key", ""))
    if not CLOUD.fullmatch(site) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", project_key):
        raise ValueError("Jira Cloud site_url과 project_key를 확인하세요.")
    if reader:
        path = Path(reader)
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError("Jira 조회 프로그램은 실행 가능한 절대 경로여야 합니다.")
        if path.resolve().is_relative_to(project):
            raise ValueError("신뢰하는 조회 프로그램을 대상 저장소 외부에 두세요.")
        reader = str(path.resolve())
    return {"site": site, "project": project_key, "reader": reader}


def ticket_key(subject, project):
    match = TITLE.fullmatch(subject)
    if not match or not match[1].startswith(project + "-"):
        raise ValueError(f"커밋 제목에 진행 중인 Task를 지정하세요. 예: [{project}-123] 변경 설명")
    if PREFIX.match(match[2]):
        raise ValueError("커밋 제목 첫머리에 담당 Task 키 하나만 지정하세요.")
    return match[1]


def project_issue(key, project):
    if not isinstance(key, str) or not KEY.fullmatch(key) or not key.startswith(project + "-"):
        raise ValueError("같은 프로젝트의 유효한 Jira 키가 필요합니다.")
    return key


def parents(fields, project):
    epic = project_issue(fields.get("parent", {}).get("key"), project)
    stories = set()
    for link in fields.get("issuelinks", []):
        if link["type"]["name"] != "Relates":
            continue
        other = link.get("outwardIssue") or link["inwardIssue"]
        if other["fields"]["issuetype"]["name"] in TYPES["story"]:
            stories.add(project_issue(other["key"], project))
    if len(stories) != 1:
        raise ValueError("Task를 같은 에픽의 Story 한 건과 Relates로 연결하세요.")
    return stories.pop(), epic


def rest_issue(site, key):
    email = os.environ.get("JARVIS_JIRA_EMAIL")
    token = os.environ.get("JARVIS_JIRA_API_TOKEN")
    if not email or not token:
        raise ValueError("Jira 인증 정보가 없습니다. JARVIS_JIRA_EMAIL과 JARVIS_JIRA_API_TOKEN 또는 설치한 조회 프로그램을 확인하세요.")
    auth = base64.b64encode(f"{email}:{token}".encode()).decode("ascii")
    # Only the pinned Cloud host receives credentials. Never follow redirects.
    connection = HTTPSConnection(site.removeprefix("https://"), timeout=10)
    try:
        fields = "project,issuetype,status,parent,issuelinks,subtasks"
        connection.request("GET", f"/rest/api/3/issue/{key}?fields={fields}",
                           headers={"Accept": "application/json", "Authorization": "Basic " + auth})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"{key} Jira 조회 실패 (HTTP {response.status}). 권한과 티켓을 확인하세요.")
        issue = json.loads(response.read())
        if issue["key"] != key:
            raise ValueError(f"{key} Jira 응답 키가 일치하지 않습니다.")
        return issue
    finally:
        connection.close()


def fetch(config, key):
    reader = config["reader"]
    if reader:
        result = subprocess.run([reader, config["site"], key], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=True)
        return json.loads(result.stdout)["issues"]
    task = rest_issue(config["site"], key)
    story, epic = parents(task["fields"], config["project"])
    return [task, rest_issue(config["site"], story), rest_issue(config["site"], epic)]


def validate(config, key):
    project = config["project"]
    project_issue(key, project)
    try:
        issues = fetch(config, key)
        by_key = {item["key"]: item["fields"] for item in issues}
        if len(by_key) != len(issues):
            raise ValueError("Jira 응답에 중복된 키가 있습니다.")

        def checked(issue_key, kind):
            fields = by_key[issue_key]
            if fields["project"]["key"] != project or fields["issuetype"]["name"] not in TYPES[kind]:
                raise ValueError(f"{issue_key}의 프로젝트 또는 유형({kind})을 확인하세요.")
            state = fields["status"]["statusCategory"]["key"]
            if state not in ("new", "indeterminate"):
                raise ValueError(f"{issue_key}은 열린 티켓이어야 합니다.")
            if kind == "task" and (state != "indeterminate" or
                                   fields["status"]["name"] not in ("진행 중", "In Progress")):
                raise ValueError(f"{issue_key} Task를 진행 중으로 전환하세요.")
            return fields

        task = checked(key, "task")
        story_key, epic_key = parents(task, project)
        story = checked(story_key, "story")
        if story["parent"]["key"] != epic_key:
            raise ValueError(f"{key}와 {story_key}의 에픽이 다릅니다.")
        checked(epic_key, "epic")
        if not task.get("subtasks"):
            raise ValueError(f"{key} 아래에 실행 단계별 Subtask를 등록하세요.")
        for child in task["subtasks"]:
            child_key = project_issue(child["key"], project)
            kind = child["fields"]["issuetype"]
            if child_key in (key, story_key, epic_key) or not (
                    kind.get("subtask") is True or kind.get("hierarchyLevel") == -1 or
                    kind.get("name") in ("Subtask", "Sub-task", "하위 작업")):
                raise ValueError(f"{key}의 하위 작업을 확인하세요.")
        return story_key, epic_key
    except (OSError, HTTPException, subprocess.SubprocessError, KeyError, TypeError,
            AttributeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{key} Jira 조회 또는 응답 검증에 실패했습니다. 커밋이나 푸시를 중단합니다.") from exc
