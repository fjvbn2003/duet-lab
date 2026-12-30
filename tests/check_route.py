"""Exercise the real HAProxy and Lua policy against loopback fixtures only."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "approved_route" / "rehearse.py"


def check(pair):
    tool, node = pair
    cmd = [sys.executable, "-B", SCRIPT, tool, node]
    if pair == ("pgduet", "A"):
        cmd += ["--expiry"]
    if node == "B":
        cmd += ["--lang", "ko"]
    outcome = subprocess.run(cmd, capture_output=True, text=True, timeout=200, check=False)
    if outcome.returncode or "\nPASS " not in outcome.stdout or outcome.stderr:
        raise RuntimeError(f"{tool} {node}\n{outcome.stdout}\n{outcome.stderr}")
    print(f"PASS {tool} {node}", flush=True)


if __name__ == "__main__":
    tools = ("pgduet", "mariaduet", "clickduet", "valkeyduet", "weedduet")
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(check, [(tool, node) for tool in tools for node in "AB"]))
