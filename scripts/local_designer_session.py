"""Create or retrieve a session on the local Designer integration server."""

import argparse
import json
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5173)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("proposal", type=Path)
    create.add_argument("--pages", action="store_true", help="Return a GitHub Pages link using this local API")
    create.add_argument("--lang", choices=("ja", "en"), help="Language of the returned Designer link")
    download = commands.add_parser("get")
    download.add_argument("session_id")
    download.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    url = f"http://127.0.0.1:{args.port}/api/sessions"
    try:
        if args.command == "create":
            proposal = json.loads(args.proposal.read_text(encoding="utf-8-sig"))
            request = Request(
                url,
                data=json.dumps(proposal).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
        else:
            request = Request(f"{url}/{quote(args.session_id, safe='')}")
        opener = build_opener(ProxyHandler({}))
        with opener.open(request, timeout=10) as response:
            result = json.load(response)
        if args.command == "create" and args.pages:
            pages_url = result.get("pagesDesignerUrl")
            if not pages_url:
                raise ValueError("The running local server does not provide GitHub Pages links")
            result["designerUrl"] = pages_url
        if args.command == "create" and args.lang and result.get("designerUrl"):
            designer_url = urlsplit(result["designerUrl"])
            query = [(key, value) for key, value in parse_qsl(designer_url.query, keep_blank_values=True)
                     if key != "lang"]
            query.append(("lang", args.lang))
            result["designerUrl"] = designer_url._replace(query=urlencode(query)).geturl()
        content = json.dumps(result, indent=2, ensure_ascii=False)
        if args.command == "get" and args.output:
            args.output.write_text(content + "\n", encoding="utf-8")
        else:
            print(content)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Local Designer session request failed: {error}\n")


if __name__ == "__main__":
    main()
