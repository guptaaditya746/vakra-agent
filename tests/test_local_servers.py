"""The container-free launcher: right processes, right variables, only links. No server is started."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("local_servers", ROOT / "scripts/local_servers.py")
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


def test_every_task_has_a_local_process_with_its_own_number(tmp_path):
    tasks = local.config(tmp_path, tmp_path / "python", 1, 2)["tasks"]
    assert sorted(tasks) == [1, 2, 3, 4]
    for number, task in tasks.items():
        assert task["mode"] == "stdio" and f"CAPABILITY_ID={number}" in task["args"]
        assert "MCP_VERIFY_CHECKSUMS=1" in task["args"], "VAKRA's check of the tool list must stay on"
    assert "MCP_SERVER_TYPE=router" in tasks[1]["args"]


def test_servers_are_reached_on_this_machine_only(tmp_path):
    for task in local.config(tmp_path, "python", 1, 2)["tasks"].values():
        assert all("127.0.0.1" in a for a in task["args"] if "://" in a)


def test_layout_only_makes_links_and_can_run_twice(tmp_path):
    for _ in range(2):
        local.layout(tmp_path / "vakra", tmp_path / "work")
    made = [p for p in (tmp_path / "work").rglob("*") if not p.is_dir() or p.is_symlink()]
    assert len(made) == 9 and all(p.is_symlink() for p in made)
