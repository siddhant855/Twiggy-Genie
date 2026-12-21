# Catalogue audit · Twiggy Genie v1

Source · [competition ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) and its README. The exact uploaded archive was used.

```text
SHA-256  c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f
```

Run `python -m scripts.prepare_data --source <path-to-original-zip>` once and `python -m scripts.audit` to reproduce the [full aggregate JSON](../reports/audit.json), three CSVs and both charts. The runtime consumes a reduced file. Never put the private archive in Git.

## How many options are available?

The dataset contains six cities, eight cuisines and 20 restaurants per city. Each restaurant lists 25 dishes. Nine restaurants are marked closed. Their 225 dishes remain in the catalogue, leaving 2,775 listings at 111 open restaurants. An open flag is a snapshot. It does not represent a real-time check of operating hours. Twelve opening-hour strings span midnight.

![Vegetarian menu listings at open restaurants by city](figures/city_coverage.svg)

| City | Open restaurants | Open dishes | Vegetarian | Jain-friendly | Median price |
|---|---:|---:|---:|---:|---:|
| Bengaluru | 18 | 450 | 358 | 140 | ₹228 |
| Chennai | 19 | 475 | 282 | 130 | ₹319 |
| Delhi | 18 | 450 | 319 | 82 | ₹231 |
| Hyderabad | 19 | 475 | 278 | 146 | ₹341 |
| Mumbai | 18 | 450 | 276 | 114 | ₹322 |
| Pune | 19 | 475 | 365 | 113 | ₹228 |

All columns above use open restaurants only. [Download the city table](../reports/cities.csv). Even with identical listing counts, cities can have different inventory. The supplied Pune office request has no local Paneer Biryani. An unavailable dish should not be silently substituted.

## What do the labels tell us?

Across all 3,000 rows, 2,032 are veg, 775 nonveg and 193 egg. All 768 Jain-friendly records are veg. Egg occurs in 255 allergen lists. Diet alone cannot determine allergen safety.

![Allergen counts across all dish records](figures/allergens.svg)

The [allergen CSV](../reports/allergens.csv) counts each marked dish once per label. 875 rows have an empty list, 1,180 have one label, 882 have two, and 63 have three. A missing allergen field is invalid. An empty list means no recorded allergens. The source does not establish real-world safety or cross-contact.

## What had to be preserved?

| Check | Observation | Import decision |
|---|---|---|
| Format parity | All 120 restaurant and 3,000 dish CSV rows agree with JSON | Parse typed JSON, compare every CSV row, treat empty CSV allergen cells as empty lists |
| Completeness | Zero missing required values, duplicate keys, complete duplicate rows or orphan dishes | Reject malformed input before writing |
| Dish identity | 230 names, 739 repeated restaurant/name pairs. D0763/D0774 and D2284/D2286 share all other fields | Preserve every ID. Names cannot be primary keys |
| Spice | 430 records have 0 despite the stated 1–5 range | Keep 0–5 exactly. [See frequencies](../reports/spice.csv) |
| Band | Source permits 1–4, observed 1–3 | Retain full documented domain |
| Free text | Eight off-template descriptions contain instructions | Exclude all descriptions from runtime. Pattern counts are diagnostic only |
| Prices | ₹92–706 with median ₹277, quartiles ₹187 and ₹343 | Retain the 121 observations above the 1.5 IQR upper fence of ₹577 |
| Time | 10–30 minutes of prep, median 18 | Label prep separately. Delivery additionally needs travel time |

The anomalous description IDs are R007, R023, R041, R058, R077, R096, R111 and R118. The source name for R007 differs from the restaurant named in intent 6. Do not automatically resolve by suffix.

Price vs prep has Pearson r = 0.00863, price vs dish rating −0.01186, and price vs spice 0.21592. Apply filters to the actual fields. Do not infer faster service from price. Pooled latitude has 20 IQR outliers from the Delhi cluster. These are valid locations.

## Raw schema

| Source | Dimensions | Typed fields |
|---|---|---|
| restaurants | 120 × 11 | id, name, city, cuisine, description and open_hours strings. lat, lng and rating numbers. is_open boolean. price_band integer |
| dishes | 3,000 × 10 | id, restaurant_id, name and veg_type strings. jain_friendly boolean. spice_level, price and prep_minutes integers. allergens string list. rating number |
| intents | 40 × 4 | id integer. profile object with diet, allergens, city and optional budget. text string. expect assertion map |

## Evaluation implications

The 40 profiles include 22 veg, 12 nonveg and 6 Jain requests. No eggetarian profile appears. Only one has a budget field. The 40 cases use 13 distinct request texts. Test extra diet and budget boundaries separately.

There is no training target. Randomly splitting repeated templates would leak near-identical requests. Reserve these cases for end-to-end checks, develop against separate fixtures and report per-template results alongside row counts. The audit measures data properties. No agent success rate, latency, tool-call cost or hidden-test outcome has been measured here.
