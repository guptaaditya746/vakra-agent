"""Live numbers on Weights & Biases, one run per task and arm. Counts and times only: never a question, an answer or a tool result.

Switched on with `--wandb` in scripts/run_vakra.py. Needs: pip install wandb, and a login (`wandb login` or WANDB_API_KEY).
"""
PROJECT = "vakra-agent"
KINDS = ("blocked", "repaired", "sent back", "refused")  # what the safety parts can do, see loop.py


class Counter:
    """Turns finished questions into running averages."""

    def __init__(self):
        self.questions = self.crashed = self.calls = 0
        self.seconds = 0.0
        self.with_event = dict.fromkeys(KINDS, 0)

    def add(self, result, seconds):
        """`result`: loop.Result, or None if the agent crashed on this question."""
        self.questions += 1
        self.seconds += seconds
        if result is None:
            self.crashed += 1
        else:
            self.calls += len(result.calls)
            for kind in KINDS:
                self.with_event[kind] += any(e.startswith(kind) for e in result.events)
        n = self.questions
        return {"questions": n, "crashed": self.crashed, "seconds_last": seconds, "seconds_mean": self.seconds / n,
                "tool_calls_mean": self.calls / n, **{f"share_{k.replace(' ', '_')}": v / n for k, v in self.with_event.items()}}


def start(name, group, config):
    """A W&B run that sends no code, console text, host name or machine details."""
    import wandb

    quiet = wandb.Settings(console="off", save_code=False, disable_git=True, x_disable_meta=True, x_disable_stats=True, host="private")
    return wandb.init(project=PROJECT, name=name, group=group, config=config, settings=quiet)
