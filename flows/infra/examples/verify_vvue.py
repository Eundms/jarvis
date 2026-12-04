"""Check the two in-repository VVUE Helm charts locally. Requires Helm and PyYAML."""
import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess

import yaml


def check_render(chart, values, release, namespace):
    args = ["--namespace", namespace, "-f", str(values)]
    env = {**os.environ, "KUBECONFIG": os.devnull}
    subprocess.run(["helm", "lint", str(chart), *args], env=env, check=True)
    rendered = subprocess.check_output(
        ["helm", "template", release, str(chart), "--dry-run=client", *args], env=env
    )
    resources = [doc for doc in yaml.safe_load_all(rendered) if doc is not None]
    kinds = Counter(resource["kind"] for resource in resources)
    if not kinds["Deployment"] or not kinds["Service"]:
        raise ValueError(f"{release}: expected Deployment and Service resources")

    workloads = []
    identities = set()
    for resource in resources:
        meta = resource["metadata"]
        ns = meta.get("namespace", namespace)
        key = (resource["apiVersion"], resource["kind"], ns, meta["name"])
        if key in identities:
            raise ValueError(f"Duplicate rendered identity: {key}")
        identities.add(key)
        if resource["kind"] == "Deployment":
            spec = resource["spec"]
            labels = spec["template"]["metadata"]["labels"]
            selector = spec["selector"]["matchLabels"]
            if not selector or not selector.items() <= labels.items():
                raise ValueError(f"Deployment selector mismatch: {key}")
            workloads.append((ns, labels))

    for service in (r for r in resources if r["kind"] == "Service"):
        selector = service["spec"]["selector"]
        ns = service["metadata"].get("namespace", namespace)
        if not selector or not any(ns == n and selector.items() <= labels.items()
                                   for n, labels in workloads):
            raise ValueError(f"Service has no matching workload: {service['metadata']['name']}")
    counts = ", ".join(f"{kind}={count}" for kind, count in sorted(kinds.items()))
    print(f"{release} [{values}] {len(resources)} resources ({counts})", flush=True)


def verify(root):
    for group, name, staging_values, staging_namespace in [
        ("apps", "vvue-apps", "apps/environments/staging/values.yaml", "vvue-staging"),
        ("platform", "vvue-monitoring", "platform/environments/staging/monitoring/values.yaml",
         "monitoring-staging"),
    ]:
        app = yaml.safe_load((root / group / "argocd/local" / f"{name}.yaml").read_text())
        spec = app["spec"]
        sources = spec["sources"] if "sources" in spec else [spec["source"]]
        for source in sources:
            if not (root / source["path"]).is_dir():
                raise ValueError(f"{name}: missing source path {source['path']}")
        chart_source, = [s for s in sources if "helm" in s]
        chart = root / chart_source["path"]
        helm = chart_source["helm"]
        # These two Applications at the documented revision use one values file.
        # Stop if that contract changes instead of silently dropping Helm overrides.
        if set(helm) - {"valueFiles", "releaseName"}:
            raise ValueError(f"{name}: review additional Helm overrides")
        values_file, = helm["valueFiles"]
        release = helm.get("releaseName", app["metadata"]["name"])
        check_render(chart, (chart / values_file).resolve(), release, spec["destination"]["namespace"])
        check_render(chart, root / staging_values, release, staging_namespace)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gitops_root", type=Path)
    verify(parser.parse_args().gitops_root.resolve())
