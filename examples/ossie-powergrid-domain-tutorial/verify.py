"""Verify the Alder Valley power-grid Apache Ossie tutorial against a real TOKN.

Standard library only (Python 3.9+). With no arguments it runs every Worked
stage command, checks exit codes and JSON fields, and writes only under a
fresh work/verify-* directory that it removes afterwards.

    python verify.py                                              Worked stage
    python verify.py --guided work/guided/alder_grid.ossie.yaml   Stage 2 (your edit)
    python verify.py --challenge work/challenge/battery_passport.ossie.yaml   Stage 3
"""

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
MODEL = HERE / "alder_grid.ossie.yaml"
BROKEN = HERE / "invalid_grid.ossie.yaml"
INSTALL = ("Install TOKN v0.3.164+ from https://github.com/bhakthan/tokn-dist/releases/latest "
           "and retry with --tokn PATH or TOKN_BIN. No model, key or converter is needed.")
GRID_TABLES = {"substations", "buses", "transmission_lines", "contingencies"}
BATTERY_TABLES = {"batteries", "cathode_batches", "carbon_declarations"}
ARTIFACTS = ("ontology.ttl", "r2rml.ttl", "shapes.ttl", "ontology.jsonld", "er.mmd",
             "report.md", "tmdl/model.tmdl")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_version(output):
    match = re.search(r"^tokn v?(\d+)\.(\d+)\.(\d+)(?=\s|[+-]|$)", output, re.MULTILINE)
    check(match, f"Could not read the TOKN release from `tokn version`. {INSTALL}")
    release = tuple(map(int, match.groups()))
    check(release >= (0, 3, 164),
          f"TOKN v{'.'.join(match.groups())} predates the Ossie commands. {INSTALL}")


class Tokn:
    def __init__(self, binary, env, cwd):
        self.binary, self.env, self.cwd = binary, env, cwd

    def run(self, *args, code=0):
        """Run a tokn command with --json appended and return the parsed stdout."""
        command = [self.binary, *map(str, args), "--json"]
        result = subprocess.run(command, cwd=self.cwd, env=self.env, capture_output=True,
                                encoding="utf-8", timeout=120)
        check(result.returncode == code,
              f"`{' '.join(command)}` exited {result.returncode}, expected {code}\n"
              f"{result.stdout}\n{result.stderr}")
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ValueError(f"`{' '.join(command)}` did not print JSON") from exc


def emit_bundles(tokn, work, out):
    """Emit and validate both compatibility shapes; return their parsed documents."""
    documents = {}
    for shape in ("main", "pinned"):
        bundle = work / f"ossie-{shape}"
        receipt = tokn.run("ontology", "ossie", "emit", "--out", out, "--compat", shape,
                           "--encoding", "json", "--dir", bundle)
        check(receipt["validation"]["valid"] and len(receipt["files"]) == 3,
              f"{shape}: emitted bundle is not valid")
        codes = {item["code"] for item in receipt["warnings"]}
        check(("PINNED_SOURCE_FLATTENED" in codes) == (shape == "pinned"),
              f"{shape}: wrong source-flattening warning")
        result = tokn.run("ontology", "ossie", "validate", bundle, "--compat", shape, "--report")
        check(result["valid"] and result["kind"] == "bundle", f"{shape}: bundle failed validation")
        if shape == "main":
            check(result["detected_shape"] == "main", "main bundle detected as another shape")
        else:
            check(result["detected_shape"].startswith("pinned"), "pinned bundle detected as another shape")
        repeat = work / f"ossie-{shape}-again"
        tokn.run("ontology", "ossie", "emit", "--out", out, "--compat", shape,
                 "--encoding", "json", "--dir", repeat)
        for path in sorted(bundle.glob("*.json")):
            data = path.read_bytes()
            check(b"\r" not in data and data == (repeat / path.name).read_bytes(),
                  f"{path.name}: output is not LF or not repeatable")
        documents[shape] = {"bundle": bundle, "codes": codes}
        for kind in ("semantic_model", "ontology", "mapping"):
            text = next(bundle.glob(f"*.{kind}.json")).read_text(encoding="utf-8")
            documents[shape][kind] = json.loads(text)
    return documents


def check_shape(shape, docs):
    sm, ont, mapping = docs["semantic_model"], docs["ontology"], docs["mapping"]
    check({d["name"] for d in sm["datasets"]} == GRID_TABLES, f"{shape}: lost or renamed a dataset")
    check(all(not d.get("primary_key") and not d.get("unique_keys") for d in sm["datasets"]),
          f"{shape}: keys were republished without verified rows")
    check(not sm.get("metrics") and all(not d.get("metrics") for d in sm["datasets"]),
          f"{shape}: metrics should not round-trip")
    check(mapping["concept_mappings"] == [], f"{shape}: concept mappings need verified row identifiers")
    check(mapping["semantic_model_ref"]["name"] == sm["name"] and
          mapping["ontology_ref"]["name"] == ont["name"], f"{shape}: broken document references")
    sources = [d["source"] for d in sm["datasets"]]
    if shape == "main":
        check(all(s["kind"] == "table" and s["identifier"][0] == "planning" for s in sources)
              and "concepts" in ont and all("name" in c for c in ont["concepts"]),
              "main requires structured sources and concepts[].name")
    else:
        check(all(isinstance(s, str) and s.startswith("planning.") for s in sources)
              and "concepts" not in ont and all("concept" in c for c in ont["ontology"]),
              "pinned requires string sources and ontology[].concept")


def worked(tokn, work):
    demo = tokn.run("community", "demo", "--domain", "powergrid")
    check([c["verdict"] for c in demo["cases"]] == ["accepted", "blocked"], "powergrid preview verdicts changed")
    check(any("UNDERVOLTAGE at BUS_230_ALDER" in f for f in demo["cases"][1]["findings"] or []),
          "N-1 undervoltage finding is missing")

    valid = tokn.run("ontology", "ossie", "validate", MODEL, "--report")
    check(valid["valid"] and valid["portability"]["vendors"] == ["ValleyBI"], "alder_grid did not validate")
    meta = tokn.run("ontology", "ossie", "inspect", MODEL)
    check((meta["detected_shape"], meta["datasets"], meta["fields"], meta["metrics"],
           meta["model_relationships"], meta["ontology_relationships"]) == ("main", 4, 20, 4, 4, 0),
          "alder_grid inventory changed")
    broken = tokn.run("ontology", "ossie", "validate", BROKEN, code=3)
    pointers = {d["code"]: d["pointer"] for d in broken["diagnostics"]}
    check(not broken["valid"] and
          pointers.get("OSSIE_SM_PRIMARY_KEY_UNKNOWN_FIELD") == "/datasets/1/primary_key/0" and
          pointers.get("OSSIE_SM_REL_COLUMN_ARITY_MISMATCH") == "/relationships/0",
          "invalid_grid diagnostics changed")

    out = work / "grid-ontology"
    built = tokn.run("ontology", "build", "--source", f"ossie:{MODEL}", "--out", out)
    check((built["classes"], built["object_properties"], built["proposed"]) == (4, 4, 4),
          "build counts changed")
    check(all((out / name).exists() for name in ARTIFACTS), "build is missing a reviewable artifact")
    path = tokn.run("ontology", "join-path", "Bus", "Substation", "--out", out)
    check(len(path["steps"]) == 1 and path["steps"][0]["from_columns"] == ["substation_id"]
          and "JOIN" in path["sql"], "Bus to Substation join changed")
    graph = tokn.run("ontology", "graph", "--out", out)
    edges = sorted((e["from"], e["to"]) for e in graph["edges"])
    check(edges == sorted([("buses", "substations"), ("contingencies", "transmission_lines"),
                           ("transmission_lines", "buses"), ("transmission_lines", "buses")]),
          "graph edges changed")
    check([sorted(c) for c in graph["components"]] == [sorted(GRID_TABLES)], "graph is not one component")

    emitted = emit_bundles(tokn, work, out)
    for shape, docs in emitted.items():
        check("INFORMATIONAL_KEYS_OMITTED" in docs["codes"], f"{shape}: expected the unique-key warning")
        check_shape(shape, docs)
    load = tokn.run("ontology", "ossie", "load-rdf", emitted["main"]["bundle"],
                    "--dataset", "alder_grid", "--base-dir", work / "rdf")
    nq = (work / "rdf" / "alder_grid.nq").read_text(encoding="utf-8").splitlines()
    check(load["dataset"] == "alder_grid" and load["triples"] == len(nq) > 0,
          "RDF receipt and local dataset disagree")

    catalog = tokn.run("ontology", "ossie", "converters")
    check(len({item["name"] for item in catalog}) == 35, "converter catalog size changed")
    detail = tokn.run("ontology", "ossie", "converters", "microsoft")
    check(detail["native_alternative"] and "--compat pinned" in detail["pin_note"],
          "converter guidance changed")

    chain = tokn.run("chain", "plan",
                     "git status; then /powergrid check N-1 bus voltages; then /geospatial validate substation CRS")
    check(chain["step_count"] == 3 and [s.get("domain") for s in chain["steps"]] ==
          [None, "grideng", "geospatial"], "chain routing changed")
    check(all(t["handoff_kind"] == "fenced_untrusted_data" for t in chain["transitions"]),
          "cross-domain handoffs are no longer fenced")
    deck = tokn.run("flightdeck", "status")
    check(deck["contract_version"] == "flightdeck/v1" and "hard_deny" in deck["safety_gate"]["layers"],
          "FlightDeck contract changed")

    battery = tokn.run("community", "demo", "--domain", "batterypass")
    check([c["verdict"] for c in battery["cases"]] == ["accepted", "blocked"],
          "batterypass preview verdicts changed")
    print(f"PASS: 4 datasets, 4 relationships, both shapes reproduced, {len(nq)} RDF triples, "
          "35 converters, chain and FlightDeck checked.")


def guided(tokn, work, model):
    tokn.run("ontology", "ossie", "validate", model)
    meta = tokn.run("ontology", "ossie", "inspect", model)
    check((meta["datasets"], meta["model_relationships"]) == (5, 5),
          "expected 5 datasets and 5 relationships: add generators and one generators-to-buses relationship")
    out = work / "guided-ontology"
    tokn.run("ontology", "build", "--source", f"ossie:{model}", "--out", out)
    graph = tokn.run("ontology", "graph", "--out", out)
    check(("generators", "buses") in {(e["from"], e["to"]) for e in graph["edges"]},
          "the graph has no generators-to-buses edge")
    check(len(graph["components"]) == 1 and "generators" in graph["components"][0],
          "generators is not connected to the rest of the grid")
    path = tokn.run("ontology", "join-path", "Generator", "Bus", "--out", out)
    check(path["steps"][0]["from_columns"] == ["bus_id"], "Generator to Bus should join on bus_id")
    emit_bundles(tokn, work, out)
    print("PASS: generators joins buses, the graph has five tables, and both shapes validate.")


def challenge(tokn, work, model):
    tokn.run("ontology", "ossie", "validate", model)
    out = work / "challenge-ontology"
    tokn.run("ontology", "build", "--source", f"ossie:{model}", "--out", out)
    check(all((out / name).exists() for name in ("ontology.ttl", "shapes.ttl", "tmdl/model.tmdl")),
          "build did not write OWL, SHACL and TMDL artifacts")
    graph = tokn.run("ontology", "graph", "--out", out)
    check([sorted(c) for c in graph["components"]] == [sorted(BATTERY_TABLES)],
          "all three datasets must form one connected graph")
    emitted = emit_bundles(tokn, work, out)
    check({d["name"] for d in emitted["main"]["semantic_model"]["datasets"]} == BATTERY_TABLES,
          "dataset names must be batteries, cathode_batches and carbon_declarations")
    load = tokn.run("ontology", "ossie", "load-rdf", emitted["pinned"]["bundle"],
                    "--dataset", "battery_passport", "--base-dir", work / "rdf")
    check(load["triples"] > 0, "no RDF triples were loaded")
    print(f"PASS: zero validation errors, one connected graph, OWL/SHACL/TMDL built, "
          f"pinned bundle emitted, {load['triples']} RDF triples loaded.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tokn", default=os.environ.get("TOKN_BIN", "tokn"),
                        help="TOKN executable (default: TOKN_BIN or tokn on PATH)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--guided", type=Path, metavar="FILE",
                      help="check your edited copy of alder_grid.ossie.yaml (Stage 2)")
    mode.add_argument("--challenge", type=Path, metavar="FILE",
                      help="check your battery passport model (Stage 3)")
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
        help_result = subprocess.run([binary, "ontology", "ossie", "inspect", "--help"],
                                     env=env, capture_output=True, encoding="utf-8", timeout=30)
        check(help_result.returncode == 0 and "--max-nodes" in help_result.stdout,
              f"This development build lacks the required Ossie commands. {INSTALL}")
    else:
        check_version(version.stdout)

    work_root = HERE / "work" / ("verify-" + uuid.uuid4().hex)
    work_root.mkdir(parents=True)
    tokn = Tokn(binary, env, work_root)
    try:
        if args.guided:
            guided(tokn, work_root, args.guided.resolve())
        elif args.challenge:
            challenge(tokn, work_root, args.challenge.resolve())
        else:
            worked(tokn, work_root)
    finally:
        shutil.rmtree(work_root)
        try:
            (HERE / "work").rmdir()
        except OSError:
            pass


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Verification failed: {exc}")
