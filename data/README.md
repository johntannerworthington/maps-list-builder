# The zip code table

`us_zips.csv` is the list `make_queries.py` uses to turn a city into zip codes. Columns: `zip, city, state_id, state_name`.
It has 33,642 rows: the 50 states and DC. It has no territories (Puerto Rico, Guam and the others).

## Where it came from

- **Which zip codes exist.** The US Census Bureau ZIP Code Tabulation Area (ZCTA) gazetteer, 2026 edition (33,791 rows):
  `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip`.
  Source: US Census Bureau. Cite the Census Bureau as the source. A ZCTA is a zip code that covers an area on the map. Zip codes that are only
  a set of PO boxes have no area, so they are not in it, and they are left out here too: a search for one would
  waste a credit.
- **The city and state of each zip code.** GeoNames postal codes, `https://download.geonames.org/export/zip/US.zip`.
  Licence: Creative Commons Attribution 4.0 (`https://creativecommons.org/licenses/by/4.0/`).
  **Attribution required: "Postal code data from GeoNames, https://www.geonames.org, CC BY 4.0."** Keep this line if
  you share the table.

We kept a zip code only if it is in both files: 149 of the 33,791 ZCTAs have no GeoNames line and are left out. When GeoNames lists a zip code twice, the first line is used.
Each zip code has one city. A zip code can cross city lines; it is listed under the one city GeoNames gives it, so
searching a city covers only the zip codes listed under that city's name.

The table was built on 1 December 2026 from the Census 2026 edition and the GeoNames file of that day. (An earlier build
from the 2025 edition gave the same 33,642 zip codes, 97 of them Houston.) Zip codes change. If you want it fresh, download the two files
again and combine them the same way.

Credit line to keep with the table: "ZIP Code Tabulation Areas: US Census Bureau. Postal code data from GeoNames, https://www.geonames.org, CC BY 4.0."

# The category counts

`us_google_maps_categories.csv` counts the businesses in the United States under each Google Maps category: 4,036
categories, largest first. It is a snapshot from late 2026. Treat the numbers as rough sizes.

| Column | What it is |
|---|---|
| `category` | The Google Maps category, in lower case with dashes (`hvac-contractor`, `doctor`). |
| `businesses_any_category` | Listings that carry this category anywhere, main or secondary. `closed_any` and `open_any` split that number. |
| `businesses_main_category` | Listings where this is the main category. `closed_main` and `open_main` split it. |

Use it to see how big your niche is before you build anything: HVAC contractor is about 98,000, dentist about
404,000, doctor about 1,320,000. A business can carry several categories, so the columns do not add up across rows.

What it cannot tell you: how much of the niche a zip code sweep will find. We looked for a size above which the
sweep stops working and did not find one (`skills/google-maps-coverage.md` has the table). The scripts do not read
this file. It is here for you and for Claude Code to look things up.
