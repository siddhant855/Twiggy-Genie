"""Run from the complete local project with the seeded API already running."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from zipfile import ZIP_DEFLATED, ZipFile

from app.catalogue import ROOT, data_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--eval", action="store_true", help="Also run 40 intents and write README results.")
    parser.add_argument("--delay", type=float, default=2)
    parser.add_argument("--lifecycle", action="store_true", help="Requires ORDER_STEP_SECONDS=5.")
    parser.add_argument("--browser", action="store_true", help="Requires Playwright Chromium and the Vite dev server.")
    args = parser.parse_args()
    python = sys.executable
    npm = shutil.which("npm.cmd" if os.name=="nt" else "npm") or "npm"
    base = ["--base-url", args.base_url]
    results = []

    def check(label, command, cwd=ROOT):
        print(f"\n----- {label} -----", flush=True)
        start = time.monotonic()
        try:
            code = subprocess.run(command, cwd=cwd).returncode
        except OSError:
            print("Missing executable. See README prerequisites.")
            code = 127
        results.append({"check":label,"exit_code":code,"seconds":round(time.monotonic()-start,2)})

    check("Dependencies", [python,"-m","pip","check"])
    check("Python tests", [python,"-m","unittest","discover","-s","tests","-v"])
    check("Catalogue export", [python,"-m","scripts.standalone"])
    check("Catalogue JS", ["node","tests/report.cjs",str(data_dir()/"Twiggy-Catalogue.html")])
    check("React build", [npm,"run","build"], ROOT/"frontend")
    check("Commerce API", [python,"-m","scripts.commerce_smoke",*base]+(["--lifecycle"] if args.lifecycle else []))
    check("MCP", [python,"-m","scripts.mcp_smoke",*base])
    check("Genie", [python,"-m","scripts.chat_smoke",*base])
    if args.browser:
        check("Browser", [npm,"run","e2e"], ROOT/"frontend")
    artifacts=[]
    if args.eval and all(entry["exit_code"]==0 for entry in results):
        output=ROOT/"reports/evals.json"
        old_time=output.stat().st_mtime_ns if output.exists() else None
        check("40 intents", [python,"-m","scripts.evaluate",*base,"--delay",str(args.delay),"--update-readme"])
        if output.exists() and output.stat().st_mtime_ns != old_time:
            artifacts.extend([output, ROOT/"reports/evals.csv"])
    elif args.eval:
        print("Evaluation skipped because an earlier check failed. Fix that check first.")
    report=ROOT/"reports/checks.json"
    report.write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    artifacts.append(report)
    data_dir().mkdir(parents=True,exist_ok=True)
    with ZipFile(data_dir()/"twiggy-results.zip","w",ZIP_DEFLATED) as archive:
        for path in artifacts:
            archive.write(path,path.name)
    print(json.dumps(results,indent=2))
    print("Saved twiggy-results.zip inside the private data directory. No credentials or raw messages included.")
    if any(row["exit_code"] for row in results):
        raise SystemExit(1)


if __name__=="__main__":
    main()
