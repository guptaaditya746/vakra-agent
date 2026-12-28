"""Run our agent inside VAKRA's own runner. NOT RUN YET on the benchmark; see docs/PLAN.md.

  python scripts/run_vakra.py --vakra FOLDER/vakra --capability 4 --domain airline --max-samples 5 \\
      --model MODEL_NAME --base-url http://localhost:8000/v1 --arm full

Needs: the VAKRA containers with their data, and a chat server that speaks the OpenAI format.
`--check` stops after everything is connected on our side: no container, no model and no data are needed.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vakra_agent.bridge import make_agent_class  # noqa: E402
from vakra_agent.loop import Settings  # noqa: E402
from vakra_agent.model import ChatModel  # noqa: E402
from vakra_agent.records import check_records  # noqa: E402

ARMS = {  # one part at a time, so each effect can be measured; "official" is VAKRA's own agent
    "plain": Settings(False, 0, False, False),
    "policy": Settings(True, 0, False, True),
    "shortlist": Settings(False, 20, False, False),
    "arguments": Settings(False, 0, True, False),
    "full": Settings(),
}


def connect(vakra, arm):
    """Import VAKRA's runner and make it build our agent."""
    os.chdir(vakra)  # VAKRA finds its data and config relative to its own folder
    sys.path.insert(0, str(vakra))
    import benchmark_runner as runner
    from agents.agent_interface import AgentResponse

    agent_class = make_agent_class(runner.LangGraphReActAgent, AgentResponse)
    runner._get_agent = lambda capability_id, llm, tools, *_, **__: agent_class(llm, tools, ARMS[arm])
    return runner


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vakra", type=Path, required=True)
    parser.add_argument("--capability", type=int, choices=(1, 2, 3, 4), default=4)
    parser.add_argument("--domain", action="append")
    parser.add_argument("--max-samples", type=int)
    parser.add_argument("--model", default="none")
    parser.add_argument("--base-url", default="http://localhost:8000/v1")
    parser.add_argument("--arm", choices=ARMS, default="full")
    parser.add_argument("--out", type=Path, default=ROOT / "runs")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve() / f"task{args.capability}_{args.arm}"
    runner = connect(args.vakra.resolve(), args.arm)
    if args.check:
        print("connected: VAKRA's runner builds our agent. Nothing was run.")
        return
    model = ChatModel(args.model, args.base_url)
    runner.create_llm = lambda **_: model
    config = runner.load_mcp_config(runner.DEFAULT_MCP_CONFIG)[args.capability]
    asyncio.run(runner.run_capability(args.capability, config, output_dir=str(out), domains=args.domain, max_samples_per_domain=args.max_samples))
    problems = []
    for file in sorted(out.glob("*.json")):
        if not file.name.endswith("_tools.json"):
            problems += [f"{file.name}: {p}" for p in check_records(json.loads(file.read_text(encoding="utf-8")))]
    print("\n".join(problems) or f"result files in {out} have the right format")


if __name__ == "__main__":
    main()
