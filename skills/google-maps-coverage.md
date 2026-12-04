# Google Maps coverage: skill file

How much of a niche each way of searching Google Maps actually finds, what it costs, and how to plan a list build
from that. Read this before you choose searches, estimate a cost, or tell the student how complete their list is.

Everything here was measured through Serper in Houston, Texas, in December 2026: 97 zip codes, seven niches, about
240,000 searches. It is one city and one run per search. Use the numbers to plan, and say "in our Houston test" when
you quote one. `skills/serper-api.md` covers keys, rate limits and status codes.

## The short version

1. Start with a **Places zip sweep**: one search per zip code, paged to the end.
2. Run **about five different ways of saying the search**. Count what each one adds.
3. In six of the seven niches we tested, that found 83% to 96% of the websites for a few thousand credits.
4. If the student wants more, run the **second Places form** (88% to 98% in those six niches) before any tiles.
5. **Doctors were the exception:** Places stopped near 80%. For a niche like that, tell the student before the run
   and offer a Maps tile pass. It costs about ten times more.
6. Count the list by **distinct website**, not by listing.

## Every source has a ceiling

No single search returns everything. Each source stops in a different place, which is why passes are stacked.

| Source | Where it stops |
|---|---|
| Serper `/places` | 10 listings a page. A search ran out after about 10 to 12 pages in our runs; none reached page 25. |
| Serper `/maps` | 20 listings a page, and about 200 listings per search, whatever you ask for. We paged 131 full searches to page 30: none returned a new listing after page 12. |
| A category export (a tool that sells Google Maps listings by category) | Only businesses filed under the category you picked. A practice filed as "medical clinic" is not in a "doctor" export. |

Two facts about the endpoints that are easy to get wrong:

- `/places` ignores `ll` (latitude, longitude, zoom). It is Google's local search results, with no map window. It does
  honor `location`, for example `"77062, Texas, United States"`.
- `/maps` needs `ll` in the form `@29.760000,-95.370000,15z`. Without it you cannot page past page 1.

## What each method found in Houston

Share of all the distinct websites that every pass together found for the niche. Credits are Serper credits.

**Places zip sweep, zip code written in the search ("hvac contractor in Houston, TX 77002")**

| Searches | Veterinarians | HVAC | Doctors |
|---|---|---|---|
| 1 | 91% for 502 credits | 71% for 1,004 | 52% for 1,118 |
| 2 | 93% for 943 | 72% for 1,216 | 68% for 2,291 |
| 3 | 94% for 1,312 | 72% for 1,331 | 74% for 3,182 |
| 5 | 96% for 2,205 | 85% for 2,873 | 76% for 4,702 |

**Maps tiles at zoom 15**

| Searches | Veterinarians | HVAC | Doctors |
|---|---|---|---|
| 1 | 97% for 11,487 credits | 82% for 19,167 | 71% for 42,381 |
| 2 | 97% for 22,707 | 93% for 47,373 | 82% for 76,974 |
| 3 | 97% for 34,491 | 94% for 65,679 | 94% for 113,322 |

Read the two tables together. One tile search costs 10 to 40 times what one Places search costs and finds a little
more. For veterinarians and HVAC, five Places searches came within a few points of three tile searches for about one
twentieth of the credits. For doctors, Places stopped at 76% and only tiles reached 90%.

**All seven niches, five Places searches**

| Niche | Zip in the search text | Both Places forms | One tile search added to both |
|---|---|---|---|
| Veterinarian | 96% | 98% | 99% |
| Chiropractor | 96% | 98% | 100% |
| Dentist | 91% | 94% | 100% |
| Attorney | 90% | 93% | 98% |
| HVAC | 85% | 90% | 96% |
| Insurance agency | 83% | 88% | 99% |
| Doctor | 76% | 81% | 90% |

"All the websites every pass found" is not the real market. We checked two results against lists built over weeks
with many more kinds of sources. For HVAC, five Places searches had found 72% of that list, three tile searches 71%,
both together 84%. For dentists, five Places searches in both forms had found 84% of that list's websites and two
tile searches 91%. Tell the student their list is "most of what Google Maps shows for these searches", not "all the
businesses that exist".

## What each extra business costs

This is the reason the zip sweep is the default. Each pass after it finds a few more businesses and costs far more
for each one.

| HVAC in Houston | Credits | Websites it added | Credits per added website |
|---|---|---|---|
| Five Places searches, zip in the search text | 2,873 | 1,145 | 2.5 |
| The same five in the second Places form | 6,218 more | 59 more | 105 |
| One Maps tile search at zoom 15 | 19,167 more | 87 more | 220 |

Dentists gave the same shape: 3 credits per website for the sweep, then 190, then 336. Show the student this table
when they ask for "all of them".

## What each extra search added (the numbers to trust)

"Real HVAC companies" means companies whose website says they do heating or air conditioning: we read all 4,698 websites that any of our Houston HVAC runs returned, and 1,517 were. The search figures are the average of three runs made with the retry for empty pages. These are the only figures in this file measured with the retry and counted on websites that were read. The
other tables were measured before the retry existed and are counted by Google category, so they understate what a
Places sweep finds: use them to compare niches, not as coverage figures.

| Search | Credits | New HVAC companies | Share so far | Credits per new company |
|---|---|---|---|---|
| 1. hvac contractor | about 1,040 | 885 | 58% | 1.2 |
| 2. ac repair | about 1,020 | 127 | 67% | 7 to 10 |
| 3. air duct cleaning | about 1,120 | 113 | 74% | 9 to 11 |
| 4. air conditioning repair | about 940 | 51 | 78% | 16 to 21 |
| 5. heating contractor | about 1,050 | 66 | 82% | 14 to 18 |

| Pass | Credits so far | Share of the real HVAC companies |
|---|---|---|
| Five searches, one per zip code, run once (what this folder runs) | about 5,100 | 82% |
| The same five searches run a second time | about 10,300 | 88% |
| Run a third time | about 15,500 | 91% |
| Plus the same searches sent a second way | about 21,700 | 92% |
| Plus one Google Maps tile search over the whole city | about 40,900 | 98% |

One Maps tile search at zoom 15 over the city found 893 of the 1,517 (59%) for 19,167 credits, about what one
Places zip search found for about 1,040.

## The same search does not return the same list twice

- Places by zip code: one run of a search found 79% to 90% of what three runs of it found. Five searches run once
  found 82% of the real HVAC companies, twice 88%, three times 91%.
- Maps tiles: 40 zoom 15 tiles, one search, three passes. Only 1 tile returned the same listings all three times,
  but because tiles overlap, one pass held 96% of what the three found.
- Serper also returns empty or short pages for searches that have results, most of all when many near-identical
  queries are sent together (confirmed by Serper support, 3 December 2026). `run_queries.py` asks such a page again.
- So never call one run "the whole list". If the student wants more after five searches, a second run of the same
  searches is the next step: say what it will cost (about the same again) and what it added in our test (6 points).

It differs by niche. Veterinarians: the first search found 180 websites (91%) and the next four added 10 between
them. Doctors: the first found 1,070 (52%), the second added 328 at about 4 credits each, the third 137 at about 7,
and the fourth 17 at about 52.

So the student decides where to stop, and you give them the number to decide with: credits a search used, divided
by the new businesses it added. When they ask "how much am I paying for each extra company?", answer with that
figure for every search so far.

## Rules that came out of the test

**Which words you search matters more than how many searches you run.** For HVAC, "heating contractor" found 4% on
its own and "ac repair" found 64%. The second and third searches added 1 point; the fourth and fifth added 13.
Write searches that say the service differently ("ac repair", "air duct cleaning"), not the same category twice
("hvac contractor", "heating contractor"). Count what each search added and show the student.

**Page every Places search to the end.** The first three pages held 85% of what Places found for veterinarians, 49%
for HVAC and 30% for doctors. Stop a search only when a page comes back short or holds nothing new.

**"The last search added nothing" does not mean the list is complete.** For doctors, the fourth and fifth Places
searches added 1 point, which looks finished, and the sweep was at 76%. In a dense niche the searches agree with
each other and all miss the same businesses. The run cannot tell you this by itself: say what kind of niche it is
(see "Which niches stall?" below) and what the next pass would cost.

**A second Places form adds a little.** The same search with the zip in the `location` field in place of the search
text (`"q": "hvac contractor", "location": "77002, Texas, United States"`) found some businesses the first form
missed: HVAC went from 85% to 90%, doctors from 76% to 81%. It roughly triples the Places cost. Offer it when the
student wants more and does not want tiles.

**More searches means more cleaning.** For HVAC, 35% of what five Places searches returned was not an HVAC business,
and 65% of what three tile searches returned. Keep every listing a search returns, then filter on the Google category
or on the website. Tell the student the raw count and the count after filtering.

**Count by website.** One hospital or franchise website can sit behind hundreds of listings. In Houston, 78 websites
held more than half of the doctor listings that had a website. A list for email outreach has one row per website.
Keep chains and franchises; label them if the student asks.

**Places often gives only the street.** A `/places` address can be "10911 East Fwy" with no city, state or zip, or
just "Katy, TX" for a business that hides its address. `/maps` gives the full address. Do not filter a list to a city
by matching the city name in the address: use the latitude and longitude, or keep the fullest address when the same
`cid` comes back more than once. We lost a third of one niche to this before we caught it.

**Check the website column for Google redirect links.** On some days `/places` returns
`https://www.google.com/goto?url=...` in place of the real address; most of our Houston results had them. Send those
links to Serper's `/resolve` (it answered 0 credits every time) and try again later for any it does not return. When
the same business comes back twice, keep the copy that has a real website.

## When to use Maps tiles, and how

Use tiles only when the niche is dense and the student wants more than Places gives.

- **Zoom 15.** For doctors, one search found 25% at zoom 13, 46% at zoom 14 and 71% at zoom 15.
- **For a sparse niche, tiles add little.** Veterinarians: zoom 13 and zoom 15 found the same 97% to 98%, and one
  Places search had already found 91%.
- **Split a tile once when it returns 200.** That search hit the ceiling and there are more listings behind it. Cut
  the tile into four zoom 16 tiles and run those. Going deeper than zoom 16 added almost no new websites.
- **Size the tiles to the people.** Open country does not need zoom 15. In a rural test, bigger tiles where few
  people live found 320 of the 360 doctors that zoom 15 found, for 6% of the credits.
- A tile is one cell of the web map grid. For zoom `z` and tile `x`, `y`: `n = 2 ** z`, centre longitude
  `(x + 0.5) / n * 360 - 180`, centre latitude `atan(sinh(pi * (1 - 2 * (y + 0.5) / n)))` in degrees. Search each
  tile at its centre with that zoom.
- A tile costs at least 3 credits even when it is empty. Print the tile count and the minimum credits before you run.

## Which niches stall? We could not find a size rule

We looked for a size above which Places stops working, using the number of US businesses that carry the Google
category (`data/us_google_maps_categories.csv`). It did not give a clean line.

| Niche | US businesses in the category | Five Places searches |
|---|---|---|
| Veterinarian | about 66,000 | 96% |
| HVAC contractor | about 98,000 | 85% |
| Chiropractor | about 161,000 | 96% |
| Attorney | about 249,000 | 90% |
| Insurance agency | about 263,000 | 83% |
| Dentist | about 404,000 | 91% |
| Doctor | about 1,320,000 | 76% |

How to use it:

- Only the very largest niche stalled badly. Doctors are also unusual in another way: thousands of individual
  doctors have their own listing inside a few hospital buildings.
- Smaller niches still varied from 83% to 96%, and size did not predict which. HVAC and insurance were the low ones,
  and both are niches where the business goes by many names (HVAC: "ac repair", "air duct cleaning"; insurance:
  "auto insurance", "insurance broker"). Spend the effort on varied searches there.
- So plan every niche the same way: Places first, count what each search adds, then tell the student what was found
  and what the next pass (second Places form, then one zoom 15 tile search) would cost. One tile search on top of
  both Places forms took every niche except doctors to 96% or more.
- For doctors, restaurants, salons, real estate agents and other "one on every block" businesses, say before the run
  that Places alone will probably leave a fifth or more behind.

## Running it without wasting the student's credits

- **Save every answer as it arrives,** keyed on the endpoint and the request body. A rerun then costs nothing, and a
  crash loses almost nothing.
- **Estimate first and get a yes.** Minimum credits are 1 per Places search and 3 per tile; real runs cost several
  times the minimum because of paging. Say both numbers.
- **One Python process makes about 45 requests a second,** however many threads or tasks it has. To use a higher
  plan limit, split the searches across several worker processes, give each its own cache file, and merge the files
  at the end. Share the rate limit between the workers.
- **Stop on 401 or 403.** Do not mark those searches as done.
- **Remove repeats on the `cid`.** It is the business's ID on Google Maps and is the same on both endpoints.

## What we have not tested

- Any city other than Houston, and Places zip sweeps in rural areas.
- Very dense consumer niches such as restaurants.
- Combining several categories in a category export.

If the student's niche or area is far from these, run a small pilot (a handful of zip codes, two searches), show
them what came back, and plan from that.
