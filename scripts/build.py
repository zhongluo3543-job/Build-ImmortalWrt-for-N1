"""Stream concise progress; preserve every build line and the real exit status."""
from collections import deque
from pathlib import Path
import os
import re
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
STAGE = re.compile(r"^\s*make\[\d+\] -C \S+ (?:compile|install|prepare|configure|check)(?:/\S+)?\s*$")
ERROR = re.compile(r"^\s*(?:ERROR:|make(?:\[\d+\])?: \*\*\*|[^\s]+:\d+(?::\d+)?: (?:fatal )?error:|collect2: error:|.*undefined reference to|.*No space left on device|.*Killed signal)")


def stream_build(command, cwd, log):
    log.parent.mkdir(parents=True, exist_ok=True)
    context = deque(maxlen=8)
    with log.open("w") as output:
        process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
        for line in process.stdout:
            output.write(line)
            if STAGE.search(line):
                print(line.rstrip(), flush=True)
            elif ERROR.search(line):
                # A command merely containing echo "ERROR:" is not an error.
                for previous in context:
                    print(previous.rstrip(), flush=True)
                context.clear()
                print(line.rstrip(), flush=True)
            context.append(line)
        process.stdout.close()
        status = process.wait()
    if status:
        print(f"Build failed (exit {status}); last lines follow:", flush=True)
        for line in context:
            print(line.rstrip(), flush=True)
    else:
        print("Build completed successfully.", flush=True)
    return status if status >= 0 else 128 - status


def main():
    os.umask(0o022)
    mode = sys.argv[1] if len(sys.argv) > 1 else "compile"
    jobs = os.environ.get("BUILD_JOBS", "2")
    if jobs not in {"1", "2", "3", "4"} or mode not in {"compile", "download"}:
        raise SystemExit("Expected compile/download and BUILD_JOBS=1..4")
    command = ["make", f"-j{jobs}", "V=s"]
    if mode == "download":
        command.append("download")
    raise SystemExit(stream_build(command, PROJECT / "firmware",
                                  PROJECT / "build-info" / f"{mode}.log"))


if __name__ == "__main__":
    main()
