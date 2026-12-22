"""Resolve project-owned product and design references for each task."""
import json
from pathlib import Path
import re
import subprocess

import workspace
from project import digest, local_file


INDEX = "docs/jarvis/standards.json"
PRODUCT_WORK = {"ui", "web", "design", "api", "service", "query", "schema", "migration"}


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"중복된 기준 ID 또는 필드: {key}")
        obj[key] = value
    return obj


def strings(value):
    return isinstance(value, list) and all(isinstance(s, str) and s.strip() for s in value)


def read_member(base, index):
    records = json.loads(index.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(records, dict) or not records:
        raise ValueError(f"{index}에 기준 ID별 문서를 등록하세요.")
    for key, entry in records.items():
        if not re.fullmatch(r"[\w.-]+", key) or not isinstance(entry, dict):
            raise ValueError(f"기준 ID와 문서 형식을 확인하세요: {key}")
        if entry.get("kind") not in ("screen", "feature", "system"):
            raise ValueError(f"{key}의 kind는 screen, feature, system 중 하나입니다.")
        if entry.get("status") not in ("approved", "draft", "retired"):
            raise ValueError(f"{key}의 status를 확인하세요.")
        if entry["status"] == "approved" and not (
                isinstance(entry.get("basis"), str) and entry["basis"].strip()):
            raise ValueError(f"{key}의 확정 근거(basis)가 필요합니다.")
        path = entry.get("path")
        if (not isinstance(path, str) or Path(path).suffix.lower() not in (".md", ".mdx", ".rst")
                or not local_file(base / path).is_file()):
            raise ValueError(f"{key}의 프로젝트 내 기준 문서를 찾을 수 없습니다.")
        if not strings(entry.get("scope", [])) or not strings(entry.get("uses", [])):
            raise ValueError(f"{key}의 scope와 uses는 문자열 목록입니다.")
        for scope in entry.get("scope", []):
            local_file(base / scope)
    for key, entry in records.items():
        for ref in entry.get("uses", []):
            if ref not in records or ref == key:
                raise ValueError(f"{key}에서 잘못된 기준을 참조합니다: {ref}")
            if entry["status"] == "approved" and records[ref]["status"] != "approved":
                raise ValueError(f"{key}의 참조 {ref}가 확정되지 않았습니다.")
    if base == Path("."):
        return records
    # Resolve uses locally before qualifying IDs, so an index cannot name a sibling's rule.
    return {f"{base}:{key}": {**entry, "path": str(base / entry["path"]),
                              "scope": [str(base / scope) for scope in entry.get("scope", [])],
                              "uses": [f"{base}:{ref}" for ref in entry.get("uses", [])]}
            for key, entry in records.items()}


def scoped_indexes(paths=None):
    """Read all members for context, but only the job's members for its version."""
    space = workspace.current()
    bases = space.members.values() if space else ["."]
    selected = {Path(path).parts[0] for path in paths} if space and paths is not None else None
    records, indexes = {}, set()
    for member in bases:
        if selected is not None and member not in selected:
            continue
        base = Path(member)
        index = local_file(base / INDEX)
        if index.exists():
            records.update(read_member(base, index))
            indexes.add(str(index))
    return records, indexes


def read_index():
    return scoped_indexes()[0]


def resolve(records, keys):
    """Expand shared dependencies once, including reciprocal links."""
    pending, found = list(keys), set()
    while pending:
        key = pending.pop()
        if key in found:
            continue
        if key not in records or records[key]["status"] != "approved":
            raise ValueError(f"적용할 수 없는 기준입니다: {key}")
        found.add(key)
        pending.extend(records[key].get("uses", []))
    return sorted(found)


def used_by(records):
    """Show which screens and features may be affected by changes to each rule."""
    reverse = {key: [] for key in records}
    for key, entry in records.items():
        if entry["status"] == "approved":
            for linked in resolve(records, [key]):
                if linked != key:
                    reverse[linked].append(key)
    return reverse


def matching(records, paths, status="approved"):
    return {key for key, entry in records.items() if entry["status"] == status
            and any(Path(p).is_relative_to(scope) for p in paths for scope in entry.get("scope", []))}


def preview(paths):
    """Inspect the same rules as a single-task handoff without saving a job."""
    records, _ = scoped_indexes(paths)
    if not records:
        raise ValueError(f"등록된 기준이 없습니다. {INDEX}를 확인하세요.")
    result = {}
    for path in paths:
        local_file(path)
        direct = matching(records, [path])
        result[path] = {"direct": sorted(direct),
                        "standards": {key: records[key]["path"] for key in resolve(records, direct)},
                        "drafts": sorted(matching(records, [path], "draft"))}
    return result


def bind(data, old, assignment, paths):
    """Attach matched rules and retain bindings and document hashes on every handoff."""
    if data["flow"] == "standards":
        if data["next"] in ("review", "qa"):
            records, indexes = scoped_indexes(paths)
            if data["mode"] == "verify" and not records:
                return {}  # Existing documents can be audited before adoption.
            if not records:
                raise ValueError(f"기준 검토에 {INDEX}가 필요합니다.")
            kinds = {e["kind"] for e in records.values()}
            if "product-plan" in assignment["work"].values() and not kinds & {"screen", "feature"}:
                raise ValueError("기획 작업에는 화면 또는 기능 문서가 필요합니다.")
            if "design-system" in assignment["work"].values() and "system" not in kinds:
                raise ValueError("디자인 시스템의 근거 문서를 등록하세요.")
            paths.update(indexes)
            paths.update(item["path"] for item in records.values())
        return {}
    tasks = {k for k, domain in assignment.get("work", {}).items() if domain in PRODUCT_WORK}
    previous = old.get("bindings", {})
    incoming = data.get("bindings", {})
    if (not isinstance(incoming, dict) or incoming.keys() - tasks
            or not all(strings(ids) for ids in incoming.values())):
        raise ValueError("bindings에 작업 ID와 기준 ID 목록을 지정하세요.")
    if not tasks and (assignment or data["flow"] not in ("issue", "feature")):
        return {}
    records, indexes = scoped_indexes(paths)
    if not records and not previous and not incoming:
        return {}
    bindings = {k: resolve(records, ids) for k, ids in {**previous, **incoming}.items()}
    matches = matching(records, paths)
    missing = matches.difference(*bindings.values())
    if missing:
        if not tasks and data["next"] in ("planner", "architect", "reproduce", "blocked", "stopped"):
            return {}
        if len(tasks) != 1:
            raise ValueError(f"작업 ID에 해당 기준을 bindings로 배정하세요: {sorted(missing)}")
        task, = tasks
        bindings[task] = resolve(records, [*bindings.get(task, []), *missing])
    for task, ids in previous.items():
        if set(ids) - set(bindings.get(task, [])):
            raise ValueError("작업에 연결한 기준을 해제할 수 없습니다.")
    selected = set().union(*bindings.values())
    refs = {key: {**records[key], "digest": digest(local_file(records[key]["path"]))}
            for key in sorted(selected)}
    for key, record in old.get("standards", {}).items():
        if refs.get(key) != record:
            raise ValueError(f"{key} 기준이 바뀌었습니다. 변경 근거를 확인하고 새 작업으로 검증하세요.")
    paths.update(indexes)
    paths.update(ref["path"] for ref in refs.values())
    return {"bindings": bindings, "standards": refs}


def checks(bindings):
    if not isinstance(bindings, dict) or not all(strings(ids) for ids in bindings.values()):
        raise ValueError("기준 ID 목록을 확인하세요.")
    return {f"{task}/ref/{key}": task for task, keys in bindings.items() for key in keys}


if __name__ == "__main__":
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="기준을 조회할 프로젝트 상대 경로")
    args = parser.parse_args()
    try:
        space = workspace.enter()
        paths = [space.path(name) for name in args.paths] if space else args.paths
        print(json.dumps(preview(paths), ensure_ascii=False, indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
