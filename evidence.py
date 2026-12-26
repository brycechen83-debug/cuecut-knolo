"""Build or replay a local Knolo pack. Only six fixed guide texts are eligible for export."""
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from threading import Timer
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "evidence"
BOX, MCP, CLI = [
    ROOT / "node_modules" / "@knolo" / pkg / "bin" / (name + ".mjs")
    for pkg, name in (("box", "knolo-box"), ("mcp", "knolo-mcp"), ("cli", "knolo"))
]
QUERIES = {
    "CLOCK_GUARD": "variable frame rate",
    "CUE_IDENTITY": "repeated text",
    "CUT_BOUNDARY": "exclusive end",
    "FRAME_LOSS": "unsampled source",
    "LAYER_CLASH": "enclosing captions",
    "EXPORT_ROUNDTRIP": "decode emitted integer",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def node(program, *args):
    raw = subprocess.check_output(["node", program, *args], timeout=40)
    return json.loads(raw)


def receipt(bundle, pin, rule):
    """Check the question, scope and returned object in addition to the CLI verdict."""
    record = read(bundle)["receipt"]
    require(record["query"] == QUERIES[rule], f"{rule} got the wrong question")
    require(record["imageId"] == "files" and record["match"] == "all"
            and record["hitCount"] == 1, f"{rule} requires one full result")
    hits = record["returned"]
    require(len(hits) == 1 and hits[0]["objectId"] == pin["objects"][rule],
            f"{rule} points to a different guide")
    return record["receiptId"]


def search(config, pin):
    """Search via the pinned server. Match actual excerpts to the shipped source."""
    with subprocess.Popen(["node", MCP, "--config", config], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, encoding="utf-8") as proc:
        timer = Timer(45, proc.kill)
        timer.start()
        try:
            def rpc(seq, method, params):
                msg = dict(jsonrpc="2.0", method=method, params=params)
                if seq:
                    msg["id"] = seq
                proc.stdin.write(json.dumps(msg) + "\n")
                proc.stdin.flush()
                if seq:
                    for line in proc.stdout:
                        result = json.loads(line)
                        if result.get("id") == seq:
                            return result["result"]
                    raise RuntimeError("MCP stream ended")

            rpc(1, "initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                      clientInfo=dict(name="cuecut", version="1.0.0")))
            rpc(0, "notifications/initialized", {})
            ids = {}
            for i, (rule, query) in enumerate(QUERIES.items(), 2):
                result = rpc(i, "tools/call", dict(name="knolo_search",
                                                   arguments=dict(query=query)))
                item, = result["structuredContent"]["hits"]
                source = (ROOT / "guide" / (rule + ".md")).read_text(encoding="utf-8")
                body = item["excerpt"].partition("\n\n")[2].strip()
                require(item["match"] == "all" and item["stateRoot"] == pin["stateRoot"]
                        and item["imageId"] == "files" and body == source.strip(),
                        f"{rule} did not retrieve its full guide")
                pin["objects"][rule] = item["objectId"]
                ids[rule] = item["receiptId"]
            return ids
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            timer.cancel()


def proof(directory, pin, rule, create):
    here = directory / rule
    image = directory / "files.v5"
    bundle = here / "bundle.json"
    rid = receipt(bundle, pin, rule)
    verify = node(CLI, "receipt", "verify", bundle, "--pack", image)
    require(verify["ok"] and verify["integrity"] == "record-and-replay"
            and verify["decision"] == "allow" and verify["redactedCaller"]
            and verify["receiptId"] == rid and verify["stateRoot"] == pin["stateRoot"]
            and verify["byteSha256"] == pin["sha256"], rule + " verification mismatch")
    cite = node(CLI, "receipt", "cite", bundle, "--pack", image)
    require(cite["pack"] == dict(byteSha256=pin["sha256"], stateRoot=pin["stateRoot"])
            and cite["bundleSha256"] == "sha256-" + digest(bundle),
            rule + " citation mismatch")
    for filename, data in (("verify.json", verify), ("cite.json", cite)):
        if create:
            write(here / filename, data)
        else:
            require(read(here / filename) == data, rule + " saved output mismatch")
    return f"{rule}  {rid}  {verify['decision']}  {verify['integrity']}"


def run(create):
    with TemporaryDirectory(prefix="cuecut-") as tmp:
        scratch = Path(tmp)
        directory = scratch / "proof" if create else OUT
        if create:
            source = scratch / "guide"
            source.mkdir()
            for rule in QUERIES:
                path = ROOT / "guide" / (rule + ".md")
                require(path.resolve().parent == ROOT / "guide" and not path.is_symlink(),
                        "Refusing external guide")
                shutil.copyfile(path, source / path.name)
            box = scratch / "box"
            cfg = scratch / "box.json"
            scopes = {key: {"roots": []} for key in ("skills", "memory", "transcripts")}
            scopes["files"] = {"roots": [str(source)]}
            write(cfg, dict(grokHome=str(scratch), output=str(box), agentId="cuecut",
                            agents=["cuecut"], autoRebuild=False, scopes=scopes))
            node(BOX, "build", "--config", cfg)
            report = node(BOX, "export", "--config", cfg, "--out", directory,
                          "--scope", "files", "--license", "Apache-2.0")
            require(report["ok"] and not report["overrides"] and not report["findings"],
                    "The pack did not pass the publication check")
            (directory / "export-report.json").unlink()  # contains local absolute paths
            meta, = report["images"]
            require(meta["chunks"] == len(QUERIES), "Expected exactly six guide chunks")
            pin = dict(sha256=meta["sha256"], stateRoot=meta["stateRoot"], objects={})
            config = box / "knolo-mcp.json"
        else:
            pin = read(directory / "pin.json")
            config = scratch / "mount.json"
            policy = scratch / "policy.json"
            write(policy, read(directory / "CLOCK_GUARD" / "bundle.json")["policy"])
            mount = dict(id="files", path=str(directory / "files.v5"),
                         sha256=pin["sha256"], stateRoot=pin["stateRoot"],
                         policyPath=str(policy), agents=["cuecut"], principal="box:reader")
            write(config, dict(agentId="cuecut", auditDir=str(scratch / "audit"),
                               mounts=[mount]))
        require(digest(directory / "files.v5") == pin["sha256"], "Image pin mismatch")
        actual = {**pin, "objects": {}}
        ids = search(config, actual)
        require(len(set(actual["objects"].values())) == len(QUERIES), "Guide collision")
        if create:
            pin = actual
            write(directory / "pin.json", pin)
        else:
            require(actual == pin, "Source and evidence disagree")

        def one(rule):
            if create:
                (directory / rule).mkdir()
                node(CLI, "receipt", "export", ids[rule], "--config", config,
                     "--out", directory / rule / "bundle.json", "--redact")
            return proof(directory, pin, rule, create)

        with ThreadPoolExecutor(max_workers=3) as pool:
            for summary in pool.map(one, QUERIES):
                print(summary)
        # A perfectly valid receipt for a different question must never pass.
        for rule, other in zip(QUERIES, list(QUERIES)[1:] + [next(iter(QUERIES))]):
            try:
                receipt(directory / other / "bundle.json", pin, rule)
            except ValueError:
                continue
            raise ValueError("Unrelated receipt was accepted")
        print("Six cross-rule substitutions rejected.")
        if create:
            require(not OUT.exists(), "Keep the shipped evidence. Rebuild in a fresh copy.")
            shutil.copytree(directory, OUT)


if __name__ == "__main__":
    if sys.argv[1:] not in (["build"], ["check"]):
        sys.exit("Usage: python3 evidence.py build|check")
    run(sys.argv[1] == "build")
