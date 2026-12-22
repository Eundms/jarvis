"""Index project conventions and report which sources changed since the last scan."""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

import workspace
from project import database, digest, git
from route_qa import has_text, read_object
from standards import read_index, used_by


EXCLUDED = {".git", ".agents", ".claude", ".jarvis", ".secrets", ".venv", ".next",
            "node_modules", "vendor", "dist", "build", "target", "__pycache__"}
MANIFESTS = {"package.json", "pyproject.toml", "pom.xml", "go.mod", "Cargo.toml",
             "build.gradle", "build.gradle.kts", "Chart.yaml", "Dockerfile", "Makefile"}


def candidates(space):
    # Spec Kit's local constitution may be intentionally excluded from Git.
    if not space and not Path(".git").exists():
        yield Path(".specify/memory/constitution.md")
        for root, dirs, files in os.walk("."):
            dirs[:] = [d for d in dirs if d not in EXCLUDED]
            for name in files:
                yield Path(root, name)
        return
    # A workspace root may contain other, unrelated projects. Never walk that root.
    for member in space.members.values() if space else ["."]:
        yield Path(member, ".specify/memory/constitution.md")
        names = git("-C", member, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        for name in names.split(b"\0"):
            if name:
                yield Path(member, os.fsdecode(name))


def categories(path):
    name = path.name.lower()
    dirs = {part.lower() for part in path.parts[:-1]}
    if (name in {"spec.md", "requirements.md", "prd.md", "product.md"} or
            (dirs & {"product", "features", "screens", "specs"} and path.suffix in {".md", ".mdx", ".rst"})):
        yield "product-specs"
    web_entry = dirs & {"public", "workers"} and path.suffix in {".js", ".ts", ".mjs"}
    if web_entry or path.name in MANIFESTS or name in {"layout.tsx", "main.ts", "main.py", "main.go"}:
        yield "architecture"
    if dirs & {"components", "ui", "widgets"}:
        yield "components"
    if (name in {"design.md", "design-system.md"} or dirs & {"theme", "tokens", "design-system", "styles"} or
            name.startswith(("tailwind.config.", "globals.", "theme.", "tokens.", "palette."))):
        yield "design-system"
    if (dirs & {"apis", "api", "controllers", "controller", "contracts", "proto"} or
            name.startswith(("openapi", "swagger")) or name.endswith((".proto", ".graphql", "controller.java"))):
        yield "api-contracts"
    if (dirs & {"migration", "migrations", "repository", "repositories", "prisma"} or
            name in {"schema.sql", "schema.rb"} or name.endswith("repository.java")):
        yield "database"
    if (dirs & {"monitoring", "observability", "grafana", "prometheus", "alerts"}
            or any(d.endswith("-monitoring") for d in dirs)
            or name.startswith(("prometheus.", "otel-collector.", "alertmanager."))):
        yield "observability"
    readme = name == "readme" or name.startswith("readme.")
    if (name in {"jenkinsfile", "codeowners", "pull_request_template.md", "agents.md",
                 "agents.override.md", "contributing.md", "changelog.md", "release.md"}
            or name.startswith("jenkinsfile.")
            or (".github" in dirs and dirs & {"workflows", "rulesets", "pull_request_template"})
            or ("docs" in dirs and path.suffix == ".md"
                and any(word in name for word in ("branch", "release", "rollback", "deploy")))):
        yield "devops"
    if readme or (path.suffix.lower() in {".md", ".mdx", ".rst"} and "docs" in dirs):
        yield "documentation"
    if (readme or name in {"agents.md", "claude.md", "contributing.md", "constitution.md",
                 ".editorconfig", "tsconfig.json"} or name.startswith((".eslint", "eslint.", ".prettier"))):
        yield "conventions"
    if (name == "package.json" or dirs & {"harness", "test", "tests", "__tests__", ".storybook"} or
            name.startswith(("test_", "playwright.", "vitest.", "jest.")) or
            any(marker in name for marker in (".test.", ".spec.", ".stories."))):
        yield "testing"
    if (name in {"chart.yaml", "kustomization.yaml"} or name.startswith("values.") or
            "argocd" in dirs or ("charts" in dirs and "templates" in dirs)):
        yield "infrastructure"


def scan(db, notes):
    db.execute("CREATE TABLE IF NOT EXISTS context (path TEXT PRIMARY KEY, hash TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS notes (topic TEXT PRIMARY KEY, hash TEXT, summary TEXT)")
    db.execute("BEGIN IMMEDIATE")
    previous = dict(db.execute("SELECT path, hash FROM context"))
    current = {}
    groups = {}
    scripts = {}
    space = workspace.current()
    paths = set(candidates(space))
    try:
        records = read_index()
        reference_info = {"standards": records, "used_by": used_by(records)}
        # Project references may be intentionally local and excluded from Git.
        paths.update(Path(record["path"]) for record in records.values())
    except (ValueError, OSError) as error:
        reference_info = {"standards_error": str(error)}
    for path in sorted(paths):
        name = path.name.lower()
        if (EXCLUDED.intersection(path.parts) or name.startswith(".env") or "secret" in name
                or path.suffix.lower() in {".pem", ".p12", ".key", ".jks", ".der", ".pfx"}):
            continue
        # A repository called "api" does not make every file an API contract.
        labels = list(categories(path.relative_to(path.parts[0]) if space else path))
        if not labels or not path.is_file() or path.resolve() != Path.cwd() / path:
            continue
        key = path.as_posix()
        current[key] = digest(path)
        for label in labels:
            groups.setdefault(label, []).append(key)
        if name == "package.json":
            try:
                package = json.loads(path.read_bytes())
            except (UnicodeError, ValueError):
                continue
            if isinstance(package, dict) and isinstance(package.get("scripts"), dict):
                scripts[key] = sorted(package["scripts"])
    changed = {k for k in current if previous.get(k) != current[k]}
    removed = previous.keys() - current.keys()
    db.executemany("INSERT OR REPLACE INTO context VALUES (?, ?)",
                   ((name, current[name]) for name in changed))
    db.executemany("DELETE FROM context WHERE path = ?", ((name,) for name in removed))
    versions = {}
    for topic, files in groups.items():
        inputs = [(name, current[name]) for name in files]
        versions[topic] = hashlib.sha256(json.dumps(inputs).encode()).hexdigest()
    for topic, entry in notes.items():
        if (topic not in versions or not isinstance(entry, dict)
                or entry.get("version") != versions[topic] or not has_text(entry.get("summary"))):
            raise ValueError(f"현재 소스 버전과 요약을 확인하세요: {topic}")
        db.execute("INSERT OR REPLACE INTO notes VALUES (?, ?, ?)",
                   (topic, versions[topic], entry["summary"]))
    summaries = {topic: text for topic, key, text in db.execute("SELECT * FROM notes")
                 if versions.get(topic) == key}
    return {**reference_info, "sources": groups, "versions": versions, "summaries": summaries,
            "package_scripts": scripts, "changed": sorted(changed),
            "removed": sorted(removed)}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--notes", type=Path, help="주제별 버전과 검토한 요약을 담은 JSON")
    args = parser.parse_args()
    try:
        notes = read_object(args.notes) if args.notes else {}
        workspace.enter()
        with database() as db:
            result = scan(db, notes)
    except (ValueError, OSError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))
