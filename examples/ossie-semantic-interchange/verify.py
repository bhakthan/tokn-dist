"""Exercise the local Apache Ossie walkthrough with just Python and TOKN."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid


HERE = Path(__file__).resolve().parent
INSTALL = ("Install TOKN v0.3.164+ from https://github.com/bhakthan/tokn-dist/releases/latest "
           "and retry with --tokn PATH. No model or converter packages are needed.")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_version(output):
    """Compare numeric release components, not strings.

    >>> check_version("tokn v0.3.164\\n  variant: public")
    >>> check_version("tokn 0.4.0")
    >>> check_version("tokn v0.3.99")  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: TOKN v0.3.99 predates `tokn ontology ossie`...
    """
    match = re.search(r"^tokn v?(\d+)\.(\d+)\.(\d+)(?=\s|[+-]|$)", output, re.MULTILINE)
    check(match, f"Could not verify the TOKN release with `tokn version`. {INSTALL}")
    release = tuple(map(int, match.groups()))
    check(release >= (0, 3, 164),
          f"TOKN v{'.'.join(match.groups())} predates `tokn ontology ossie`. {INSTALL}")


def verify(binary, work, env):
    def run(*args, code=0):
        command = [binary, "ontology", *map(str, args)]
        if args[0] != "export":
            command.append("--json")
        result = subprocess.run(command, cwd=work, env=env, capture_output=True,
                                encoding="utf-8", timeout=90)
        check(result.returncode == code,
              f"{' '.join(command)}: expected exit {code}, got {result.returncode}\n"
              f"{result.stdout}\n{result.stderr}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{' '.join(command)}: expected JSON, got {result.stdout!r}") from exc

    model = HERE / "shop.ossie.yaml"
    valid = run("ossie", "validate", model, "--report")
    check(valid["valid"] and valid["portability"]["vendors"] == ["PaperKite"],
          "expected one vendor-specific extension")
    meta = run("ossie", "inspect", model)
    check((meta["kind"], meta["version"], meta["detected_shape"]) ==
          ("semantic_model", "0.3.0.dev0", "main"), "unexpected input shape")
    check((meta["datasets"], meta["fields"], meta["metrics"], meta["model_relationships"],
           meta["ontology_relationships"]) == (3, 12, 2, 2, 0), "unexpected shop inventory")
    invalid = run("ossie", "validate", HERE / "invalid_shop.ossie.yaml", code=3)
    codes = {item["code"] for item in invalid["diagnostics"]}
    check(not invalid["valid"] and {"OSSIE_SM_PRIMARY_KEY_UNKNOWN_FIELD",
          "OSSIE_SM_REL_COLUMN_ARITY_MISMATCH"} <= codes, f"unexpected errors: {codes}")

    out = work / "ir"
    build = run("build", "--source", f"ossie:{model}", "--out", out)
    check(build["classes"] == 3 and build["object_properties"] == 2, "unexpected ontology")
    path = run("join-path", "Order", "Customer", "--out", out)
    check(len(path["steps"]) == 1 and path["steps"][0]["from_columns"] == ["customer_id"]
          and "JOIN" in path["sql"], "wrong order/customer join")
    graph = run("graph", "--out", out)
    check({(edge["from"], edge["to"]) for edge in graph["edges"]} ==
          {("orders", "products"), ("orders", "customers")}, "wrong graph edges")

    for shape in ("main", "pinned"):
        bundle = work / shape
        args = ("ossie", "emit", "--out", out, "--compat", shape, "--encoding", "json")
        receipt = run(*args, "--dir", bundle)
        check(receipt["validation"]["valid"] and len(receipt["files"]) == 3,
              f"{shape}: missing bundle files")
        warnings = {d["code"] for d in receipt["warnings"]}
        check(("PINNED_SOURCE_FLATTENED" in warnings) == (shape == "pinned"),
              f"{shape}: incorrect source-flattening disclosure")
        result = run("ossie", "validate", bundle, "--compat", shape, "--report")
        if shape == "main":
            detected = result["detected_shape"] == "main"
        else:
            detected = result["detected_shape"].startswith("pinned")
        check(result["valid"] and result["kind"] == "bundle" and detected, f"{shape}: invalid bundle")
        repeat = work / (shape + "-again")
        run(*args, "--dir", repeat)
        docs = {}
        for kind in ("semantic_model", "ontology", "mapping"):
            name = f"shop.{kind}.json"
            data = (bundle / name).read_bytes()
            check(b"\r" not in data and data == (repeat / name).read_bytes(),
                  f"non-LF or nondeterministic output: {name}")
            docs[kind] = json.loads(data)
        sm, ont, mapping = docs["semantic_model"], docs["ontology"], docs["mapping"]
        for dataset in sm["datasets"]:
            if dataset["name"] in {"customers", "products"}:
                check(bool(dataset.get("primary_key")) == bool(dataset.get("unique_keys")),
                      f"{shape}: only one kind of informational key survived")
        single = run("export", "--format", "ossie-json", "--out", out, "--compat", shape)
        check(single == sm, f"{shape}: standalone export differs from its bundle")
        check(mapping["semantic_model_ref"]["name"] == sm["name"] and
              mapping["ontology_ref"]["name"] == ont["name"], "broken document references")
        sources = [d["source"] for d in sm["datasets"]]
        check(len(sources) == 3, "lost a dataset")
        if shape == "main":
            check(all(s["kind"] == "table" and s["identifier"][0] == "retail" for s in sources)
                  and "ontology" not in ont and all("name" in c for c in ont["concepts"]),
                  "main requires structured sources and concepts[].name")
        else:
            check(all(isinstance(s, str) and s.startswith("retail.") for s in sources)
                  and "concepts" not in ont and all("concept" in c for c in ont["ontology"]),
                  "pinned requires string sources and ontology[].concept")

    rdf = work / "rdf"
    load = run("ossie", "load-rdf", work / "main", "--dataset", "shop", "--base-dir", rdf)
    lines = (rdf / "shop.nq").read_text(encoding="utf-8").splitlines()
    check(load["dataset"] == "shop" and load["triples"] == len(lines) > 0,
          "RDF receipt and local dataset disagree")
    catalog = run("ossie", "converters")
    check(len({item["name"] for item in catalog}) == 35, "expected 35 converters")
    detail = run("ossie", "converters", "microsoft")
    check("--compat pinned" in detail["pin_note"] and detail["native_alternative"],
          "missing compatibility or native alternative guidance")
    print(f"PASS: 3 datasets, 2 joins, both shapes reproduced, {len(lines)} RDF triples.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokn", default=os.environ.get("TOKN_BIN", "tokn"),
                        help="TOKN executable (default: TOKN_BIN or tokn on PATH)")
    args = parser.parse_args()
    executable = shutil.which(args.tokn)
    if not executable:
        parser.error(f"TOKN was not found. {INSTALL}")
    binary = str(Path(executable).resolve())
    env = dict(os.environ, TOKN_NO_REGISTER="1", TOKN_NO_UPDATE_CHECK="1")
    version = subprocess.run([binary, "version"], env=env, capture_output=True,
                             encoding="utf-8", timeout=30)
    check(version.returncode == 0, f"`tokn version` failed. {INSTALL}")
    if "tokn dev" in version.stdout.splitlines():
        # Development builds have no comparable release number. Probe the
        # walkthrough's command surface before creating any artifacts.
        help_result = subprocess.run([binary, "ontology", "ossie", "inspect", "--help"],
                                     env=env, capture_output=True, encoding="utf-8", timeout=30)
        check(help_result.returncode == 0 and "--max-nodes" in help_result.stdout,
              f"This development build lacks the required Ossie commands. {INSTALL}")
    else:
        check_version(version.stdout)
    work = HERE / "work" / ("verify-" + uuid.uuid4().hex)
    work.mkdir(parents=True)
    try:
        verify(binary, work, env)
    finally:
        shutil.rmtree(work)
        try:
            (HERE / "work").rmdir()
        except OSError:
            pass


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Verification failed: {exc}")
