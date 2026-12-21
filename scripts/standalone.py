"""Package the read-only dashboard with verified aggregate views for offline use."""

import json
from pathlib import Path
from typing import get_args
from urllib.parse import quote

from app.catalogue import ROOT, Catalogue, City, data_dir, load_catalogue
from app.insights import cities_csv, summaries


def render(catalogue: Catalogue) -> str:
    static = ROOT / "app/static"
    html = (static / "index.html").read_text(encoding="utf-8")
    css = (static / "report.css").read_text(encoding="utf-8")
    js = (static / "report.js").read_text(encoding="utf-8")
    views = summaries(catalogue)
    data = {
        "cities": list(get_args(City)),
        "views": {
            name or "": {
                "all": views[name, False].model_dump(),
                "open": views[name, True].model_dump(),
            } for name in (None, *get_args(City))
        },
    }
    encoded = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    replacements = {
        '<link rel="stylesheet" href="/static/report.css">': f"<style>{css}</style>",
        '<script src="/static/report.js"></script>': (
            f'<script type="application/json" id="snapshot">{encoded}</script>\n<script>{js}</script>'
        ),
        'href="/api/catalogue/cities.csv"': f'href="data:text/csv;charset=utf-8,{quote(cities_csv(views))}"',
        '<a href="/openapi.json">API schema ↗</a>': '<span>Offline report</span>',
    }
    for old, new in replacements.items():
        if old not in html:
            raise ValueError("Dashboard template changed. Review the offline export.")
        html = html.replace(old, new)
    return html


def main() -> None:
    target: Path = data_dir() / "Twiggy-Catalogue.html"
    try:
        target.write_text(render(load_catalogue()), encoding="utf-8", newline="\n")
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Export failed. {error}") from None
    print(f"Saved {target.name} in the private data directory.")


if __name__ == "__main__":
    main()
