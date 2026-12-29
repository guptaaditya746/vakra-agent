"""Run our agent on all four tasks, inside VAKRA's own runner. NOT RUN YET on the benchmark; see docs/PLAN.md.

  python scripts/run_vakra.py --vakra FOLDER/vakra --task 1 2 3 4 --max-samples 1 \\
      --model MODEL_NAME --base-url http://localhost:8000/v1 --arm full

Needs: the VAKRA containers with their data, and a chat server that speaks the OpenAI format.
`--wandb` shows counts and times live on Weights & Biases (never questions or answers).
`--check` stops after everything is connected on our side: no container, no model and no data are needed.
"""
import argparse
import asyncio
import dataclasses
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vakra_agent import dashboard  # noqa: E402
from vakra_agent.bridge import make_agent_class  # noqa: E402
from vakra_agent.loop import Settings  # noqa: E402
from vakra_agent.model import ChatModel  # noqa: E402
from vakra_agent.records import check_records  # noqa: E402

ARMS = {  # one part at a time, so each effect can be measured; "official" is VAKRA's own agent
    "plain": Settings(False, 0, False, False, submit_tries=0),
    "policy": Settings(True, 0, False, True, submit_tries=0),
    "shortlist": Settings(False, 80, False, False, submit_tries=0),
    "arguments": Settings(False, 0, True, False, submit_tries=0),
    "submit": Settings(False, 0, False, False, submit_tries=2),
    "full": Settings(),
}


def connect(vakra, settings, on_result=None):
    """Import VAKRA's runner and make it build our agent. For task 1, the tool list is read again for every question."""
    os.chdir(vakra)  # VAKRA finds its data and config relative to its own folder
    sys.path.insert(0, str(vakra))
    import benchmark_runner as runner
    from agents.agent_interface import AgentResponse

    current = {}

    class Wrapper(runner.MCPToolWrapper):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            current["wrapper"] = self

    async def refresh():
        current["wrapper"]._tools_cache = None
        return await current["wrapper"].get_tools()

    def build(capability_id, llm, tools, *_, **__):
        agent_class = make_agent_class(runner.LangGraphReActAgent, AgentResponse, refresh if capability_id == 1 else None, on_result)
        return agent_class(llm, tools, settings)

    runner.MCPToolWrapper, runner._get_agent = Wrapper, build
    return runner


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vakra", type=Path, required=True)
    parser.add_argument("--task", type=int, nargs="+", choices=(1, 2, 3, 4), default=[1, 2, 3, 4])
    parser.add_argument("--domain", action="append")
    parser.add_argument("--max-samples", type=int, help="questions per domain")
    parser.add_argument("--split", choices=("test", "train"), default="test")
    parser.add_argument("--mcp-config", help="other server config, for example from scripts/local_servers.py")
    parser.add_argument("--model", default="none")
    parser.add_argument("--base-url", default="http://localhost:8000/v1")
    parser.add_argument("--arm", choices=ARMS, default="full")
    parser.add_argument("--shortlist", type=int, help="the same number of tools for every arm, for models that cannot read the full list")
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    parser.add_argument("--wandb", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    base = args.out.resolve()
    settings = ARMS[args.arm] if args.shortlist is None else dataclasses.replace(ARMS[args.arm], shortlist_size=args.shortlist)
    live = {}  # the W&B run and the counter of the current task

    def on_result(result, seconds):
        if live:
            live["run"].log(live["counter"].add(result, seconds))

    folders = {1: "bi_apis", 2: "dashboard_apis", 3: "multihop_reasoning", 4: "multiturn"}
    for task, name in folders.items():  # VAKRA reads these variables when it is imported
        os.environ.setdefault(f"CAPABILITY_{task}_DIR", str(args.vakra.resolve() / "data" / args.split / f"capability_{task}_{name}"))
    mcp_config = Path(args.mcp_config).resolve() if args.mcp_config else None
    runner = connect(args.vakra.resolve(), settings, on_result)
    if args.check:
        print("connected: VAKRA's runner builds our agent. Nothing was run.")
        return
    model = ChatModel(args.model, args.base_url)
    runner.create_llm = lambda **_: model
    configs = runner.load_mcp_config(mcp_config or runner.DEFAULT_MCP_CONFIG)
    for task in args.task:
        out = base / f"task{task}_{args.arm}"
        if args.wandb:
            config = {"task": task, "arm": args.arm, "model": args.model, "max_samples_per_domain": args.max_samples, **vars(settings)}
            live.update(run=dashboard.start(f"task {task}: {args.arm}, {args.model}", f"task {task}", config), counter=dashboard.Counter())
        asyncio.run(runner.run_capability(task, configs[task], output_dir=str(out), domains=args.domain, max_samples_per_domain=args.max_samples))
        files = [f for f in sorted(out.glob("*.json")) if not f.name.endswith("_tools.json")]
        problems = [f"{f.name}: {p}" for f in files for p in check_records(json.loads(f.read_text(encoding="utf-8")))]
        print("\n".join(problems) or f"task {task}: {len(files)} result files in {out}, the format is right")
        if live:
            live["run"].summary["format_problems"] = len(problems)
            live.pop("run").finish()
            live.clear()


if __name__ == "__main__":
    main()
