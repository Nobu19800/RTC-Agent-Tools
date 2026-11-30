"""Run the Windows omniidl with ASCII paths and return its generated files."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    source = Path(sys.argv[1]).resolve()
    compiler, *flags = sys.argv[2:]
    output = Path.cwd()
    temp_root = Path(os.environ.get("RTC_AGENT_TOOLS_IDL_TEMP_DIR") or tempfile.gettempdir()).resolve()
    if not str(temp_root).isascii():
        raise SystemExit("Set RTC_AGENT_TOOLS_IDL_TEMP_DIR to a writable ASCII-only directory.")

    with tempfile.TemporaryDirectory(prefix="rtm-idl-", dir=temp_root) as temporary:
        stage = Path(temporary)
        shutil.copytree(source.parent, stage / "source")
        command = [compiler]
        # Normalize the separate and joined forms of omniidl's include flag.
        arguments = iter(flags)
        for flag in arguments:
            if not flag.startswith("-I"):
                command.append(flag)
                continue
            include = Path(flag[2:] or next(arguments)).resolve()
            if not str(include).isascii():
                staged_include = stage / f"include-{len(command)}"
                shutil.copytree(include, staged_include)
                include = staged_include
            command.append(f"-I{include}")
        subprocess.run([*command, f"source/{source.name}"], cwd=stage, check=True)
        for generated in stage.iterdir():
            if generated.is_file():
                shutil.copy2(generated, output / generated.name)


if __name__ == "__main__":
    main()
