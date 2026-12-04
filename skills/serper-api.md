# Serper.dev API: skill file

What to know before you change how this folder calls Serper. Google Search, Google Maps listings and page scraping,
all through one API key.

## Key

The key is `SERPER_API_KEY`. Put it in `.env` in this folder (copy `.env.example` first). Read it from the
environment. Never print it, never put it in any other file.

Every call is a `POST` with a JSON body and two headers:

```
X-API-KEY: <your key>
Content-Type: application/json
```

## Rate limit and cost

- Your plan has a limit in requests per second, shared by every endpoint. It is set here as `SERPER_QPS` in `.env`.
  The limit comes with the credits bought. The plan table on the serper.dev home page (read 1 December 2026) lists
  Starter 50, Standard 100, Scale 200 and Ultimate 300 requests a second. Check the account if unsure; if the student
  cannot tell, use 50.
- Run a little under the limit to leave room. Too high and Serper answers 429.
- A request takes about one to a few seconds (Serper's home page says 1 to 2 s, sometimes 2 to 4 s), so you need
  roughly twice as many requests in flight as your requests-per-second target. `run_queries.py` does this with a
  thread pool, and puts every query of every search into the pool at once. If you only give the pool one group of
  queries at a time, its size cannot be reached.
- Keep connections open between requests. A new connection for every call is slow.

Credits per call is not on Serper's public pages (only "1 credit = 1 query" for search). What we measured on
1 December 2026, from the `credits` field of the response:

| Endpoint | URL | Measured |
|---|---|---|
| Search | `https://google.serper.dev/search` | not measured here; 1 per page on the home page |
| Places | `https://google.serper.dev/places` | 1 credit per page of 10 |
| Maps | `https://google.serper.dev/maps` | 3 credits per call, 20 listings |
| Resolve | `https://google.serper.dev/resolve` | 0 credits in every answer we got (thousands of links, 1 December 2026) |
| Scrape | `https://scrape.serper.dev` | not measured here; not measured here |

Check your balance before and after a small test before you trust any figure.

New accounts get free credits (the home page said 2,500 on 1 December 2026). Check the amount on the Serper site.

## Status codes

| Code | Meaning | What to do |
|---|---|---|
| 200 | OK | Use it |
| 400 | Bad query | Treat as empty, do not retry |
| 401 / 403 | Bad key or out of credit | **Stop the run.** Do not retry. Do not record the queries as done |
| 429, 5xx, network error | Throttled or a temporary problem | Wait `min(30, 2**attempt + random)` seconds, try again, up to 5 times |

An empty page still costs a credit. A 200 with an empty `places` list usually means "no more results", but not
always: Serper support confirmed (3 December 2026) that under load, and most of all when many near-identical queries
are sent together, a search that has results can come back empty, with nothing in the response to mark it. A short
page is not always the last page either. Their rule: ask an empty page again after a few seconds, and treat a query as
finished only after two empty answers in a row. Spread similar queries out over time. `run_queries.py` does both
(`RETRY_EMPTY_FIRST`, `RETRY_SHORT`, `RETRY_WAIT`, and a mixed-up send order). Do not remove them.

## Google Maps listings: `/places`

Body:

```json
{"q": "hvac contractor in Houston, TX 77002", "gl": "us", "hl": "en", "page": 2}
```

- `page` is 1-based. Leave it out for page 1.
- A page holds at most 10 places. A page with fewer than 10 is the last page. (This repo's reference run saw this
  hold; see the README for the numbers.)
- Results are in `places[]`. Fields: `title, address, latitude, longitude, rating, ratingCount, category, phoneNumber,
  website, cid, position`. A field can be missing: handle that, do not crash.
- `cid` is the listing's ID. It comes back as a string of digits. Use it as the unique ID and dedupe on it. The
  link to the listing is `https://www.google.com/maps?cid=<cid>`.
- `position` starts again at 1 on every page. It is not the rank across pages.
- The same search run twice can return a different mix of listings. Several different searches find more than
  repeating one.
- Keep every listing a search returns, not only the one you were looking for.
- Service-area businesses (a plumber who comes to you) have no address on Google. Nothing fixes that.
- `website` is sometimes a Google redirect link (`https://www.google.com/goto?url=...`) in place of the company's own
  address. It comes and goes. On 1 December 2026 one search gave 21 of them in 25 websites at 02:30 and none on page 1
  a minute later; in our first Houston run 1,606 of 2,248 kept rows had one. Dentist and restaurant searches gave none
  in our tests; HVAC, plumbing, roofing and manufacturer searches did. `/maps` gave 0 of several hundred. Serper's
  playground says: if links come back as `google.com/goto?url=...`, send the response to `/resolve`. See below.
  Never follow the links yourself: Google throttles that from a home connection.
- `/maps` takes a `page` number only together with an `ll` value (`@latitude,longitude,zoom`): `page: 2` without it
  was refused with HTTP 400 in a test. It returns 20 listings a call at 3 credits. `PAGE_SIZE` in this repo is 10, so
  switching endpoint means changing the request and the page size together. Test it on a few queries first.

## Turning redirect links back into websites: `/resolve`

`POST https://google.serper.dev/resolve`, same key header. Two bodies work. Send the whole `/places` answer and it
comes back in the same shape with the websites replaced; or send `{"urls": ["https://www.google.com/goto?url=..."]}`
and it comes back as `{"urls": [...], "credits": 0}`, same order. This folder uses the second form.

What we measured on 1 December 2026:

- It handles 25 links a call. Send more and the first 25 are resolved; the rest come back untouched, with no error.
  So `run_queries.py` sends 25 at a time.
- Links from a search a few minutes old can take 1 to 25 seconds a call. Some links in a call may not be ready: they
  come back unchanged, and the answer carries `"retryAfter": <seconds>`. Ask again for those after that many seconds.
  A set of 196 fresh links was fully resolved in 2 rounds (71 seconds in all) with 8 calls at once.
- A link that is not ready, or never will be (a made-up link, for example), sometimes gets HTTP 429 with
  `"These links are still pending: retry after N s."` That is not a rate limit: wait and ask again, do not slow down.
- A link Google issued long ago (hours) was resolved in under a second.
- Anything that is not a Google redirect link comes back as it was.
- `credits` was 0 every time. The tool prints what `/resolve` charged, so check it on your own account.
- Not known: whether some real links never resolve, and how long a fresh link needs at most.

`run_queries.py` calls it for you after the searches (the link pass), and `--resolve-only` runs just that pass.

## Google Search: `/search`

```json
{"q": "hvac contractor houston", "gl": "us", "hl": "en", "page": 2, "autocorrect": false}
```

- `num` above 10 is ignored. Every page is 10 results for 1 credit.
- An empty `organic` means Google has no more results.
- `autocorrect: false` keeps the exact query.

## Scrape a page: `scrape.serper.dev`

```json
{"url": "https://example.com/contact", "includeMarkdown": true}
```

Returns `text`, `markdown` (only with `includeMarkdown`), `metadata`, `jsonld` and `credits`.

## Before any big run

1. Run a trial of 20 queries and read the rows by hand.
2. Print the cost before spending (`--estimate`).
3. Stop on 401/403 and say why in plain words.
4. Run one big job at a time: the limit is shared by everything on your key.
