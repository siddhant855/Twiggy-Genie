"""Generate deterministic, aggregate-only evidence from the verified offline source."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import correlation, mean, quantiles
from typing import get_args

from app.catalogue import ROOT, City, data_dir
from app.insights import cities_csv, csv_text, summaries
from scripts.plots import bars
from scripts.source import SHA256, AuditInput, read_bounded, verify_archive


def distribution(values: list) -> dict:
    q1, mid, q3 = quantiles(values, method="inclusive")
    margin = 1.5 * (q3 - q1)
    return {
        "min": min(values), "q1": round(q1, 5), "median": round(mid, 5),
        "q3": round(q3, 5), "max": max(values), "mean": round(mean(values), 5),
        "iqr_outliers": sum(v < q1 - margin or v > q3 + margin for v in values),
    }


def duplicate_groups(records: list) -> list[list[str]]:
    groups = defaultdict(list)
    for record in records:
        groups[record.model_dump_json(exclude={"id"})].append(record.id)
    return sorted(sorted(ids) for ids in groups.values() if len(ids) > 1)


def analyze(source: AuditInput, views: dict) -> dict:
    restaurants = source.catalogue.restaurants
    dishes = source.catalogue.dishes
    intents = source.intents
    numeric = {
        key: [getattr(d, key) for d in dishes]
        for key in ("price", "prep_minutes", "rating", "spice_level")
    }
    pairs = {
        f"{x}_vs_{y}": round(correlation(numeric[x], numeric[y]), 5)
        for x in numeric for y in numeric if x < y
    }
    names = Counter((d.restaurant_id, d.name) for d in dishes)
    return {
        "archive_sha256": SHA256,
        "csv_rows_verified": {"restaurants": len(restaurants), "dishes": len(dishes)},
        "all": views[None, False].model_dump(),
        "open": views[None, True].model_dump(),
        "restaurants": {
            "price_bands": dict(Counter(r.price_band for r in restaurants)),
            "hours": dict(Counter(r.open_hours for r in restaurants)),
            "closed_ids": sorted(r.id for r in restaurants if not r.is_open),
            "atypical_description_ids": sorted(source.atypical_ids),
            "numeric": {k: distribution([getattr(r, k) for r in restaurants])
                        for k in ("lat", "lng", "rating", "price_band")},
            "duplicate_groups_ignoring_id": duplicate_groups(restaurants),
        },
        "dishes": {
            "distinct_names": len({d.name for d in dishes}),
            "repeated_names_in_restaurant": sum(n > 1 for n in names.values()),
            "duplicate_groups_ignoring_id": duplicate_groups(dishes),
            "allergens_per_dish": dict(Counter(len(d.allergens) for d in dishes)),
            "numeric": {key: distribution(values) for key, values in numeric.items()},
            "pearson": pairs,
        },
        "intents": {
            "count": len(intents),
            "distinct_texts": len({i.text for i in intents}),
            "cities": dict(Counter(i.profile.city for i in intents)),
            "diets": dict(Counter(i.profile.diet for i in intents)),
            "explicit_profile_budgets": sum(i.profile.budget is not None for i in intents),
            "outcome_counts": dict(Counter(k for i in intents for k in i.expect)),
        },
    }


def generate(source: AuditInput, root: Path) -> dict:
    views = summaries(source.catalogue)
    report = analyze(source, views)
    data = views[None, False]
    labels = dict(sorted(data.allergens.items(), key=lambda row: (-row[1], row[0])))
    city_veg = {name: views[name, True].veg_type["veg"] for name in get_args(City)}
    outputs = {
        "reports/audit.json": json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        "reports/cities.csv": cities_csv(views),
        "reports/allergens.csv": csv_text([
            {"allergen": tag, "dishes": n, "share_pct": round(100 * n / data.dishes, 2)}
            for tag, n in labels.items()
        ]),
        "reports/spice.csv": csv_text([
            {"spice_level": level, "dishes": n} for level, n in data.spice_levels.items()
        ]),
        "docs/figures/city_coverage.svg": bars(
            "Vegetarian options at open restaurants",
            "Counts by city  /  Track width represents all 500 listings in each city.",
            city_veg, 500, "#13705b",
        ),
        "docs/figures/allergens.svg": bars(
            "Dishes with each allergen label",
            "All 3,000 dishes  /  Labels may overlap. Each track represents 1,000 dishes.",
            {k.replace("_", " ").capitalize(): v for k, v in labels.items()}, 1000, "#d94b25",
        ),
    }
    for relative, content in outputs.items():
        path = root / relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    return report


def main() -> None:
    try:
        source = verify_archive(read_bounded(data_dir() / "twiggy_genie_v1.zip"))
        report = generate(source, ROOT)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Audit failed. {error}\nPrepare the v1 dataset first.") from None
    data = report["all"]
    print(f'{data["restaurants"]} restaurants, {data["dishes"]} dishes, '
          f'{report["intents"]["count"]} intents. Wrote reports/ and docs/figures/.')


if __name__ == "__main__":
    main()
