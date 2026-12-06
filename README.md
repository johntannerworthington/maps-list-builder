# Build a list of companies from Google Maps

You give it a kind of business and a place. It gives you a spreadsheet of every business it can find, with the
website, phone number, rating and a link to the listing on Google Maps. One example runs through this folder:
HVAC companies in Houston, Texas.

You use it by opening this folder in Claude Code and talking to it. You do not need a terminal. (If you like terminals,
see "Or run it yourself".)

## What is in this folder

| File | What it is |
|---|---|
| `CLAUDE.md` | The instructions Claude Code reads when you open the folder: what to ask you, in what order, and when to stop for a yes. |
| `README.md` | This page. |
| `searches.txt` | Your searches, one per line. It ships with the HVAC example. |
| `places.txt` | Where to search, one place per line: a city, a state, a zip code or `all`. It ships with `Houston, TX`. |
| `make_queries.py` | Step 1. Turns your searches and places into one search per zip code. |
| `run_queries.py` | Step 2. Sends the searches to Serper and writes one row per business. |
| `skills/serper-api.md` | What Claude Code needs to know about Serper: addresses, prices, limits, errors. |
| `skills/google-maps-coverage.md` | What we measured in Houston: how much of a niche each way of searching finds, and what it costs. Claude Code reads it before it plans your list. |
| `data/us_zips.csv` | Every zip code in the 50 states and DC with its city and state (33,642 rows). `make_queries.py` reads it. |
| `data/us_google_maps_categories.csv` | How many US businesses sit in each Google Maps category (4,036 categories). For sizing your niche. |
| `data/README.md` | Where the two data files came from and the credit lines to keep. |
| `.env.example` | Copy it to `.env` and put your Serper key in the copy. `.env` stays on your computer. |
| `out/` | Made by the first run. Your lists land here. |

## How much of a niche this finds

We tested it in Houston, Texas, in December 2026, on HVAC companies. "Real HVAC companies" means companies whose website says they do heating or air conditioning: we read all 4,698 websites that any of our Houston HVAC runs returned, and 1,517 were. The search figures are the average of three runs made with the retry for empty pages.

Each search you add finds fewer new companies than the one before, and costs more for each one:

| Search | Credits | New HVAC companies | Share so far | Credits per new company |
|---|---|---|---|---|
| 1. hvac contractor | about 1,040 | 885 | 58% | 1.2 |
| 2. ac repair | about 1,020 | 127 | 67% | 7 to 10 |
| 3. air duct cleaning | about 1,120 | 113 | 74% | 9 to 11 |
| 4. air conditioning repair | about 940 | 51 | 78% | 16 to 21 |
| 5. heating contractor | about 1,050 | 66 | 82% | 14 to 18 |

Getting more is possible and it gets expensive fast:

| Pass | Credits so far | Share of the real HVAC companies |
|---|---|---|
| Five searches, one per zip code, run once (what this folder runs) | about 5,100 | 82% |
| The same five searches run a second time | about 10,300 | 88% |
| Run a third time | about 15,500 | 91% |
| Plus the same searches sent a second way | about 21,700 | 92% |
| Plus one Google Maps tile search over the whole city | about 40,900 | 98% |

One search does not return the same list twice, which is why a second run of the same searches still finds more. One
Google Maps tile search over the city cost 19,167 credits and found 59% on its own, about what one zip code search
found for about 1,040.

It differs by niche, so you decide where to stop. Ask Claude Code "how much am I paying for each extra company?"
after a run, or tell it a limit before one.

So this folder runs the first pass and stops. It is one city and one test: your niche will differ. The full tables,
and how to do the other passes if a business is worth that much to you, are in `skills/google-maps-coverage.md`.
The example below was run with three searches, before that test. Start with about five, and word them differently.

## What it does

Two steps. Each one has a reason.

**Step 1: `make_queries.py` writes one search for every zip code.**
Google Maps will not show you everything for one search. You get part of the list: the top of it. Search "hvac contractor
in Houston" and you see the top of the list, and nothing beneath it, even though there are many more HVAC companies
in Houston. A small area has a top of the list too, but a different one. So the script searches every zip code
on its own: `hvac contractor in Houston, TX 77002`, then `77003`, and so on. Zip codes are the grid. Houston has 97 of
them. The table of zip codes is in `data/` (the README there says where it came from).

You can give it several searches, and that is on purpose. Different words find different businesses. "hvac
contractor", "ac repair" and "heating and cooling" each bring up some companies the others miss.

**Step 2: `run_queries.py` sends the searches to Serper and writes the file.**
Serper is a service that asks Google Maps for you and hands the answer back. It costs credits: one credit is one page
of ten businesses.

- **Pages.** One search can have many pages. The script asks for page 1, then 2, then 3, and stops when a page has
  fewer than ten businesses in it. That was the last page. It also stops at `--max-pages` (20), so one search cannot
  run forever. If a search reaches 20, it may have had more to give.
- **Repeats.** The same business comes back again and again, for other zip codes and other searches. Every listing has
  an ID number. The script remembers the IDs it has seen. If an ID shows up again, the script counts it and throws it
  away. Why the ID and not the name or the address? Names repeat ("Comfort Air" is many companies, and a chain has
  one name for every branch). And many businesses have no address: Google shows none for a company that comes to your
  house (641 of the 2,570 rows in the example). The ID is the one thing every listing has. If a listing has no ID,
  the script cannot tell whether it is a repeat, so it drops it and counts it (0 times in the example).
- **Only the IDs are kept in memory.** The script does not hold the businesses in memory. It holds one number for
  each, and the list of searches it has to send. As soon as a new business passes the filters, its row is written to
  the file and forgotten. So the file is already free of repeats and a stop loses no finished work. The only thing that
  grows with the size of your list is one number per business. We measured 114 MB for a set of one million numbers
  like these. The example's 5,684 numbers take well under one MB. (The example run peaked at 388 MB in all. Most of
  that is Python itself and its 400 worker threads, not the IDs.)
- **Filters.** A business is kept only if it has a website and more than zero reviews. No website means the next step
  has nothing to read. Zero reviews is a simple test we chose for "this business is real and open". It is our rule,
  not something Google promises, so test it: run once with `--keep-no-reviews` under a new name and open ten of the
  rows it lets through. You can switch each filter off (`--keep-no-website`, `--keep-no-reviews`). A run's filters are
  fixed by its first search: to change them, start a new run with a new `--name`.
- **Your rate limit.** Your Serper plan allows a number of requests a second. The script sends no more than that, and
  if Serper says "too many", it slows down by itself and says so.
- **Redirect links, and the pass that fixes them.** Sometimes Google gives a redirect link
  (`https://www.google.com/goto?url=...`) in `website` in place of the company's own address. It comes and goes. On
  1 December 2026 one search gave 21 of them in 25 websites at 02:30, and none on page 1 a minute later. In the example
  run it was 2,125 of the 2,570 rows kept. The next step needs the real address, so it cannot use a row that holds a
  link. Serper has an endpoint that turns the links back: `/resolve`. It cost nothing when we used it. So when the
  searches are done, the script reads the file a chunk of rows at a time, sends the links in that chunk to `/resolve`,
  and writes the real address into the row. It sends 25 links a call, because that is what a call takes. A fresh
  link can need a few seconds, and the answer says when to ask again, so the script asks again for the ones that are
  not ready, up to six times. Links that never come back stay as they are, and the script counts them. Run the same
  command later and it tries only those rows, for free. A link counts as "has a website" for the filter, because it
  stands for one. If a few links never come back, every later run waits through all six tries again for them, which can
  take a few minutes. The script never follows the links itself: Google throttles that from a home connection.

## How to use it with Claude Code

1. Open this folder in Claude Code.
2. Type something like:

   > Build me a list of HVAC companies in Houston, Texas.

3. Claude Code asks you a few questions, writes `searches.txt` and `places.txt` with you, asks for your key and your
   rate limit, shows you the cost, runs a small trial, and then the full run.

## Your Serper key and your rate limit

1. Make an account at serper.dev and copy your API key.
2. Copy `.env.example` to `.env` and paste the key after `SERPER_API_KEY=`. Do not share `.env`.
3. Find your plan's limit. It comes with the credits you bought. The plan table on the serper.dev home page (read on
   1 December 2026) lists 50, 100, 200 or 300 requests a second, from the smallest plan to the largest. Check your
   account if you are unsure. Put the number after `SERPER_QPS=`. Too high and Serper refuses requests. Too low and the
   run takes hours. If you leave it empty the script uses 5 a second and tells you so.

Free credits: the Serper home page said new accounts get 2,500 (on 1 December 2026). The example below used 3,746, which
is more than that: run a trial first, and use `--max-credits` to stop at the amount you want to spend. Prices change:
check the page before you spend.

## Or run it yourself

```
python3 make_queries.py --name hvac-houston
python3 run_queries.py --name hvac-houston --estimate     # counts and cost, spends nothing
python3 run_queries.py --name hvac-houston --limit 20     # a trial: the first 20 queries (about 13 credits each for a broad first search, 250 to 350 for 20)
python3 run_queries.py --name hvac-houston --max-credits 500   # start no new query after about 500 credits
python3 run_queries.py --name hvac-houston                # the whole run (it asks before spending)
python3 run_queries.py --name hvac-houston --resolve-only # no searches: only fix redirect links left in the file
```

Options for `run_queries.py`: `--pass 2` (ask every query again and add only the businesses the first pass missed), `--limit N` (the first N queries: the first N zip codes of your first search, so not a
fair sample), `--max-credits N` (it caps that command only, not the total over several commands), `--estimate`, `--yes` (do not ask), `--max-pages` (default 20), `--qps`,
`--keep-no-website`, `--keep-no-reviews`, `--no-resolve` (skip the link pass), `--resolve-only` (only the link pass).
Python 3.8 or newer. Nothing to install.

If a run stops, run the same command again. It reloads what it has, skips every finished search and carries on.
Three files in `out/` make this work: the rows, every ID seen, and every finished search.

## What you get

`out/<name>.csv`, one row per business, with these columns:

`title, category, website, phoneNumber, address, rating, ratingCount, cid, maps_url, latitude, longitude, position, page,
search, city, state, zip, query`

`cid` is the listing ID. It is a long number, and a spreadsheet program may round it. `maps_url` always has the right
one. `search`, `zip` and `query` say which search found the business first. `website` is usually the company's own address. A few rows (28 of 2,570 in the example) hold a Google Sites page or another Google page, which the checking step skips. If a redirect link could not be fixed it is still `https://www.google.com/goto?...`: the summary says how many.
`address` is blank when Google gave opening hours there instead of an address, and a title that starts with `=`, `+`,
`-` or `@` gets a quote in front so a spreadsheet does not read it as a formula. `out/<name>_summary.json` has the
totals and the table below.

## What it costs and how fast it is

Measured on the shipped example (3 searches, Houston TX, 97 zip codes, 291 queries), run to the end on 4 December 2026
with a limit of 250 requests a second:

- 3,746 Serper credits, which is 12.9 credits a query on average. That includes the pages asked a second time (see
  "An empty page is not always the end" below). Earlier runs of a three-search Houston example, before the script
  asked again, took 2,341 and 3,190 credits: Google's answers move, so a repeat run does not cost the same. The
  scripts print a range, and `--max-credits` caps a run.
- 29,496 businesses came back. 25,033 of them (85 percent) were repeats and were thrown away.
- 1,548 had no website and 345 had no reviews. 2,570 were kept. Since 5 December 2026 the listings with no website
  are written to `out/<name>_no_website.csv` instead of being thrown away (this run was before that, so it has no
  such file). Many of them have a website that is not on the listing; finding it is a separate step this folder
  does not do.
- 2,125 of the 2,570 kept rows came with a redirect link in `website`. The link pass fixed all 2,125 and `/resolve`
  charged 0 credits. The searches took 113 seconds and the link pass 177 seconds.
- 58 of the 291 queries ended on an empty page, and 3 stopped at `--max-pages` (20).
- Running the same command again searched nothing and spent nothing.

| search | queries | credits | new businesses kept | new per credit |
|---|---|---|---|---|
| hvac contractor | 97 | 1,288 | 1,618 | 1.26 |
| ac repair | 97 | 1,124 | 545 | 0.48 |
| air duct cleaning | 97 | 1,334 | 407 | 0.31 |

Each search only counts businesses the ones before it in `searches.txt` had not found. (The script sends the queries
in a mixed-up order, because many near-identical queries sent together make empty answers more likely. A business two
searches both returned is still credited to the earlier search. Run the table on your own example before you decide
which search to drop.)

**Speed.** How fast it goes depends on how many requests are in flight, and on how long Serper takes to answer each one.
The script starts every query of every search at once and keeps about twice as many requests in flight as your limit.
We tested that with a made-up Serper that answers in one second: it reached 225 requests a second at a limit of 250. The
real run above reached 33.2 requests a second. Its limit was not the plan: there were only 291 queries, and the pages
of one query go one after the other. A bigger list (more zip codes, or more searches) keeps more requests in flight.
It prints the requests a second after every run, so measure yours.

## What to expect

- **Some businesses have no address.** A plumber who comes to your house is a service-area business. Google shows
  no address for it. In the example file, 641 of 2,570 rows have no address.
- **The same business comes back many times.** That is why most of what you pay for is thrown away. It is also the
  price of small areas. In a small test of six searches, 61 of the 86 different businesses came back more than once,
  and one business came back six times. A business can even come back twice inside one search, on two pages.
- **Wrong kinds of business will be in the file.** Search "ac repair" and car shops come back (in the example,
  189 rows are "Auto repair shop", and there are apartment complexes and hotels too). That is fine. The next step
  reads every company's website and removes them: the `clean-maps-list` folder.
- **A few redirect links may be left.** The link pass tries six times. A link that Serper cannot turn back stays in
  the file as it was, and the summary counts it. Wait a few minutes and run the command with `--resolve-only`. In the
  example none were left. The checking step treats a google.com address as "not the company's own site" and skips it,
  so a row that still has one cannot be checked.
- **An empty page is not always the end.** Serper sometimes answers a search that has results with an empty or short
  page, charges the credit, and gives no warning. Serper support confirmed it (3 December 2026): it happens most when
  many near-identical queries are sent together. So the script asks a short or empty page again, a few seconds
  later, before it believes it (up to three more times for an empty first page, two for any other short page), and it
  sends the queries in a mixed-up order. Each of those tries costs a credit. One run still misses some businesses: in
  our Houston test, one pass of a search found about 80% of what three passes found.
- **The last page costs a credit.** A query that ends on an empty page paid for that page, and for the tries that
  checked it.
- **A stop can leave paid pages unsaved.** A query is saved whole or not at all. If a run is stopped while a query is
  half done, the pages already paid for are paid again next time.

## Make it better

1. **Add one search at a time.** Add a fourth search to `searches.txt` and run again with a new `--name`. Read the
   "new per credit" column. When a new search stops finding new companies, stop adding searches. Post what you tried
   and what it found in the community.
2. **Raise `--max-pages` on the searches that hit it.** The summary says how many queries stopped at `--max-pages`.
   Run those again with a higher number and measure how many new businesses you gain per credit. That tells you why
   the cap exists.
3. **Test the zero-reviews rule.** Run a small trial with `--keep-no-reviews` under a new name. Open ten of the rows
   that rule would have dropped. Are they real businesses? Post what you found.
4. **Try Serper's Maps endpoint.** Serper has a second endpoint for Google Maps, `/maps`. In our test it gave no redirect
   links, and it lists every category of a business. But it costs 3 credits for 20 listings, and it needs a centre
   point (latitude, longitude and zoom) to go past page one. On 1 December 2026 a comparison run of 291 searches found 3,163
   businesses for 4,281 credits, and this tool found 3,760 for 3,190 with the same searches on the same day. Google's answers move, so repeat the
   test before you trust either number. What would you change in `run_queries.py` to use it? The Census file the
   zip table was made from has a centre point for every zip code (our table keeps only four columns).
5. **Try another API.** Serper is what we use today. If you find a cheaper way to get Google Maps results, change the one
   place in `run_queries.py` that calls it, and tell us what you found. These tools are replaceable. The method is
   what you keep.

## Credits

Zip code table: US Census Bureau ZIP Code Tabulation Area gazetteer (cite the Census Bureau as the source), and postal
code data from GeoNames, https://www.geonames.org, CC BY 4.0. Keep these lines if you share the table. The whole story
is in `data/README.md`.

Serper is a third-party service that reads Google for you. Read its terms and Google's before you use the data. This is
not legal advice.

## Files

| File | What it is |
|---|---|
| `CLAUDE.md` | The steps Claude Code follows |
| `make_queries.py` | Step 1 |
| `run_queries.py` | Step 2 |
| `searches.txt`, `places.txt` | Your searches and your places, one per line |
| `data/us_zips.csv` | The zip code table (33,642 zip codes in the 50 states and DC) |
| `data/README.md` | Where the zip table came from and the credit it needs |
| `skills/serper-api.md` | What Claude Code reads about Serper |
| `.env.example` | The two settings: your key and your rate limit |
| `out/` | Everything it writes (not shared) |
