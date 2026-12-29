"""Run VAKRA's tool servers as normal processes, for machines where Docker and Podman are not allowed.

  python scripts/local_servers.py --vakra FOLDER/vakra --python SERVER_ENV/bin/python --work FOLDER/app --train-table

It rebuilds the folder layout of VAKRA's image with links, starts the two web servers on 127.0.0.1 only, and writes
WORK/mcp_local.yaml for `scripts/run_vakra.py --mcp-config`. It stays in the foreground: Ctrl+C stops both servers.
VAKRA's code is not changed. `--train-table` replaces one VAKRA config file (task 1) with a table for the training
questions; `git checkout environment/configs` in the VAKRA folder brings the original back.
Task 1 starts through scripts/guarded_task1.py, which refuses joins that do not fit into the memory.
There is no isolation: the tool servers can read everything that your user can read.
"""
import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def layout(vakra, work):
    """The parts of /app that the two web servers look for relative to their own folder."""
    links = {"m3-rest/app.py": "environment/m3/rest/app.py", "m3-rest/server": "environment/m3/rest/server",
             "m3-rest/db": "data/databases", "retrievers/chroma_data": "data/indexed_documents", "retrievers/queries": "data/queries"}
    for name in ("server.py", "chromadb_retriever.py", "domain_description_dict.json", "domain_negatives.json"):
        links[f"retrievers/{name}"] = f"environment/retrievers/{name}"
    for link, target in links.items():
        path = work / link
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            path.unlink()
        path.symlink_to(vakra / target)


def config(vakra, python, rest_port, retriever_port):
    """One local process per task. The variables are the ones that VAKRA's own config gives its containers."""
    common = {"PYTHONPATH": str(vakra), "MCP_DB_ROOT": str(vakra / "data/databases"), "MCP_VERIFY_CHECKSUMS": "1",
              "FASTAPI_BASE_URL": f"http://127.0.0.1:{rest_port}", "M3_REST_BASE_URL": f"http://127.0.0.1:{rest_port}",
              "RETRIEVER_BASE_URL": f"http://127.0.0.1:{retriever_port}"}
    rest, bpo = vakra / "environment/m3/rest/mcp_server.py", vakra / "environment/bpo/mcp/server.py"
    start = {
        1: [str(python), str(Path(__file__).resolve().with_name("guarded_task1.py"))],  # VAKRA's server plus a size limit for joins
        2: [str(python), str(rest)],
        3: ["/bin/sh", "-c", 'if [ "$MCP_DOMAIN" = bpo ]; then exec "$0" "$1"; else exec "$0" "$2"; fi', str(python), str(bpo), str(rest)],
        4: [str(python), str(vakra / "environment/retrievers/capability_4_mcp_server.py")],
    }
    extra = {1: {"MCP_SERVER_TYPE": "router"}}
    return {"tasks": {task: {"mode": "stdio", "command": "/usr/bin/env", "args": [
        *(f"{k}={v}" for k, v in {**common, "CAPABILITY_ID": str(task), **extra.get(task, {})}.items()), *command]}
        for task, command in start.items()}}


def train_table(vakra):
    """VAKRA's own script, pointed at the training answers instead of the test answers."""
    path = vakra / "environment/configs/generate_task_1_tool_universe_mapping.py"
    spec = importlib.util.spec_from_file_location("task1_table", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUTPUT_DIRS_GLOB = "data/train/capability_1_bi_apis/output"
    module.generate_mapping()


def wait_for(url, process, seconds):
    for _ in range(seconds):
        if process.poll() is not None:
            raise SystemExit(f"the server for {url} stopped with code {process.returncode}")
        try:
            urllib.request.urlopen(url, timeout=5).close()
            return
        except OSError:
            time.sleep(1)
    raise SystemExit(f"{url} did not answer within {seconds} seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vakra", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True, help="Python with the packages of VAKRA's servers")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--rest-port", type=int, default=18000)
    parser.add_argument("--retriever-port", type=int, default=18001)
    parser.add_argument("--train-table", action="store_true")
    args = parser.parse_args()
    vakra, work, python = args.vakra.resolve(), args.work.resolve(), args.python.absolute()
    layout(vakra, work)
    if args.train_table:
        train_table(vakra)
    # JSON is valid YAML, so no extra package is needed here
    (work / "mcp_local.yaml").write_text(json.dumps(config(vakra, python, args.rest_port, args.retriever_port), indent=1))
    env = {**os.environ, "PYTHONPATH": str(vakra), "PRELOAD_COLLECTIONS": "false", "ANONYMIZED_TELEMETRY": "False"}
    servers = []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        for folder, app, port, ready in (("m3-rest", "app:app", args.rest_port, "openapi.json"),
                                         ("retrievers", "server:app", args.retriever_port, "health")):
            process = subprocess.Popen([python, "-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(port),
                                        "--log-level", "warning"], cwd=work / folder, env=env)
            servers.append((process, f"http://127.0.0.1:{port}/{ready}"))
        for process, url in servers:
            wait_for(url, process, 300)
            print("ready:", url, flush=True)
        print("config:", work / "mcp_local.yaml", flush=True)
        while all(p.poll() is None for p, _ in servers):
            time.sleep(2)
        raise SystemExit("one server stopped")
    finally:
        for process, _ in servers:
            process.terminate()


if __name__ == "__main__":
    main()
