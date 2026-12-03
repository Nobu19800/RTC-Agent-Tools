"""Wrap the generated Java-compatible PDE tabs for the headless RTC check."""
import argparse
import re
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sketch", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    name = "ProcessingLimiterMain"
    tabs = [name, "ProcessingLimiter", "ProcessingLimiterComp", "ProcessingLimiterImpl"]
    imports = {"import processing.core.PApplet;"}
    bodies = []
    for tab in tabs:
        source = (args.sketch / (tab + ".pde")).read_text(encoding="utf-8-sig")
        imports.update(re.findall(r"^import .*;", source, re.MULTILINE))
        bodies.append(re.sub(r"^import .*;", "", source, flags=re.MULTILINE))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        "\n".join(sorted(imports)) + f"\npublic class {name} extends PApplet {{\n"
        + "\n".join(bodies) + "\n}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
