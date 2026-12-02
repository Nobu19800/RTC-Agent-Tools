"""Record the wall time of one CMake compile or link command."""
import subprocess
import sys
import time


if __name__ == "__main__":
    log, phase, *command = sys.argv[1:]
    start = time.perf_counter()
    try:
        result = subprocess.run(command)
    finally:
        with open(log, "a", encoding="utf-8") as stream:
            stream.write(f"{phase}\t{time.perf_counter() - start:.6f}\n")
    raise SystemExit(result.returncode)
