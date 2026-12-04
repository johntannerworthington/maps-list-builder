#!/usr/bin/env python3
"""
make_queries.py: step 1. Turn your searches and your places into one search per zip code.

  searches.txt   one search per line, the way a customer would type it     (hvac contractor)
  places.txt     one place per line                                        (Houston, TX)

Why zip codes? Google Maps shows only part of the list for one search, however many businesses are really there. A search for "hvac contractor in Houston" gets you the
top of the list and nothing underneath it. A search for "hvac contractor in Houston, TX 77002" is a small area, so its
top of the list is a different set of businesses. Run it for every zip code and the small lists add up to the whole city.

A place can be:
  Houston, TX     every zip code of that city        (the state can be TX or Texas)
  TX              every zip code of that state       (or Texas)
  77002           one zip code
  all             every zip code in the country

Output: out/<name>_queries.csv with the columns query, search, city, state, zip. It is ordered search by search
(every zip code for search 1, then for search 2 ...). run_queries.py relies on that order.

usage:
  python3 make_queries.py
  python3 make_queries.py --name hvac-houston
Standard library only.
"""
import argparse, csv, difflib, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'out'
MAX_PAGES = 20                    # run_queries.py stops a query after this many pages unless told otherwise
LIKELY_PAGES = (8, 13)            # credits a query on average: 8.04 and 10.96 in the 1 Dec 2026 runs, 12.9 on 4 Dec 2026 (with pages asked again)


def read_lines(path):
    if not path.exists():
        sys.exit(f'I cannot find {path.name}. Make it with one line per entry.')
    lines = [l.strip() for l in path.read_text(encoding='utf-8-sig').splitlines()]   # utf-8-sig: ignore the invisible mark some editors add
    return [l for l in lines if l and not l.startswith('#')]


def load_master():
    with open(HERE / 'data' / 'us_zips.csv', newline='', encoding='utf8') as f:
        return list(csv.DictReader(f))


def find_places(place, master):
    """-> list of master rows for one line of places.txt. A place that matches nothing stops the run."""
    p = place.strip()
    states = {r['state_id'].lower(): r['state_id'] for r in master}
    names = {r['state_name'].lower(): r['state_id'] for r in master}

    if p.lower() == 'all':
        return list(master)
    if re.fullmatch(r'\d{5}', p):
        rows = [r for r in master if r['zip'] == p]
        if not rows:
            sys.exit(f'"{p}" is not in the zip code table (data/us_zips.csv). Check the number.')
        return rows
    if ',' not in p:                                   # a whole state
        sid = states.get(p.lower()) or names.get(p.lower())
        if not sid:
            sys.exit(f'I do not know "{p}". Write a city and a state ("Houston, TX"), a state ("TX"), a zip code '
                     f'("77002") or "all".')
        return [r for r in master if r['state_id'] == sid]

    city, state = [x.strip() for x in p.rsplit(',', 1)]
    sid = states.get(state.lower()) or names.get(state.lower())
    if not sid:
        sys.exit(f'I do not know the state "{state}" in "{p}". Use the two letters (TX) or the full name (Texas).')
    rows = [r for r in master if r['state_id'] == sid and r['city'].lower() == city.lower()]
    if not rows:
        cities = sorted({r['city'] for r in master if r['state_id'] == sid})
        close = difflib.get_close_matches(city, cities, n=5, cutoff=0.5)
        hint = ('Closest city names in ' + sid + ': ' + ', '.join(close)) if close else f'No close city names in {sid}.'
        sys.exit(f'No city called "{city}" in {sid} in the zip code table. {hint}')
    return rows


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def main():
    ap = argparse.ArgumentParser(description='Make one search per zip code from searches.txt and places.txt.')
    ap.add_argument('--name', help='name of this run (default: made from the first search and first place)')
    args = ap.parse_args()

    searches = list(dict.fromkeys(read_lines(HERE / 'searches.txt')))      # drop repeats, keep the order
    places = read_lines(HERE / 'places.txt')
    if not searches or not places:
        sys.exit('searches.txt and places.txt each need at least one line.')
    master = load_master()

    zips, seen = [], set()
    for place in places:
        for r in find_places(place, master):
            if r['zip'] not in seen:                   # Houston plus 77002 must not search 77002 twice
                seen.add(r['zip'])
                zips.append(r)

    name = args.name or slug(f'{searches[0]} {places[0]}') or 'run'
    if not re.fullmatch(r'[A-Za-z0-9._-]+', name) or '..' in name:
        sys.exit('The name can use letters, numbers, dots, dashes and underscores only (no spaces or slashes).')
    OUT.mkdir(exist_ok=True)
    path = OUT / f'{name}_queries.csv'
    with open(path, 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow(['query', 'search', 'city', 'state', 'zip'])
        for s in searches:                             # search by search
            for r in zips:
                w.writerow([f"{s} in {r['city']}, {r['state_id']} {r['zip']}", s, r['city'], r['state_id'], r['zip']])

    n = len(searches) * len(zips)
    print(f'{len(searches)} searches x {len(zips):,} zip codes = {n:,} queries')
    print(f'Written to {path.relative_to(HERE)}')
    print(f'Cost: at least {n:,} Serper credits (one credit is one page, and every query is at least one page).')
    print(f'      At most {n * MAX_PAGES:,} if every query ran {MAX_PAGES} pages.')
    print(f'      Likely about {n * LIKELY_PAGES[0]:,} to {n * LIKELY_PAGES[1]:,} credits: the example runs took '
          f'{LIKELY_PAGES[0]} to {LIKELY_PAGES[1]} credits a query on average. Yours can differ.')


if __name__ == '__main__':
    main()
