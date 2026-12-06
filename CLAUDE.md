# Build a list of companies from Google Maps

This folder builds a list of local businesses from Google Maps. The person you are working with is probably not a
programmer and will not use a terminal. You run everything for them and explain what happened in plain words.

Two scripts do the work. `make_queries.py` turns their searches and places into one search per zip code. `run_queries.py`
sends those searches to Serper (which asks Google Maps), pages through the answers, drops repeats, and writes one row
per business. `README.md` explains the output columns.

## When someone asks you for a list

Do these in order. Do not skip steps.

1. **Ask what and where,** if they did not say. What kind of business? Which city, state or country? Do not guess.

2. **Write the searches with them.** Open `searches.txt` and write about five searches, one per line, the way a
   customer would type them. Make each one a different way of saying it ("hvac contractor", "ac repair", "air duct
   cleaning"), not the same category twice ("hvac contractor", "heating contractor"). In our Houston test the wording
   mattered more than the number of searches: see `skills/google-maps-coverage.md`. Say why in one line: Google Maps shows a short list for every search, and different words bring up
   different businesses, so several searches find more. Then write `places.txt`, one place per line: `Houston, TX`
   (a city), `TX` (a state), `77002` (one zip code) or `all`. Show them both files. The two files ship holding the
   HVAC in Houston example. Read them first: if the student asked for something else, replace them; if they asked for
   HVAC in Houston, say the files already match and carry on.

3. **Key, and rate limit (ask for both in one message).** The scripts need `SERPER_API_KEY` in a file named `.env` in this folder. If `.env` is missing, copy
   `.env.example` to `.env`. If the key is empty, tell them to make an account at serper.dev (new accounts get free
   credits; the home page said 2,500 on 1 December 2026), sign in, and find their API key on their account page.
   Two ways to give it to you: paste it in the chat (then it is visible in this conversation, so say that), or open
   `.env` in the editor and paste it after `SERPER_API_KEY=` themselves. If they paste it to you, change only the value
   after `SERPER_API_KEY=` and say "saved". Never print a key back, never put one in any other file, and never show the
   contents of `.env`. If they cannot find the key, ask what they see on the page and help from that.

4. **Rate limit.** (Asked together with the key.) Serper gives each plan a limit in requests per second. Put it in `.env` as `SERPER_QPS`. Say why: too
   high and Serper refuses requests, too low and the run takes hours. Ask which plan they are on. The plan table on the
   serper.dev home page (read 1 December 2026) lists: Starter 50, Standard 100, Scale 200, Ultimate 300 requests a
   second. If they are on free credits only, or cannot tell, use 50 (Starter's), and say it is a starting point they can
   check on their account. The script stops cleanly and slows itself down if Serper answers "too many requests".

5. **Show the cost, and get a yes.** Run `python3 make_queries.py --name <short-name>` and then
   `python3 run_queries.py --name <short-name> --estimate`. Tell them in plain words: how many searches, how many zip
   codes, how many queries, and the credits as a range: the minimum is one credit per query, the likely figure is about
   8 to 13 credits per query (measured on the example, a different trade or place can differ), the maximum is on the
   screen. Turn the likely range into dollars at their plan's price (Starter was $1.00 per 1,000 credits, Standard
   $0.75, Scale $0.50, Ultimate $0.30 on 1 December 2026). Do not run anything that spends until they have said yes to
   that amount in the chat. For a whole state or `all`, say the amount is large and ask a second time. Also ask what
   their credit balance is (it is shown on their serper.dev account) and compare it with the likely range. This repo
   did not measure what each credit pack holds: do not guess it. If the full run could pass their balance, suggest
   `--max-credits` or fewer searches.

6. **Trial.** A trial of 20 queries costs about 250 to 350 credits, not 20 (266 to 286 in our runs: the first zip codes
   of a city are its busiest, and a broad first search such as "hvac contractor" ran about 13 pages a query, against
   about 9 to 10 for the others). Quote that figure first. Then run
   `python3 run_queries.py --name <short-name> --limit 20 --max-credits 400 --yes`. `--limit` takes the first 20 zip codes
   of the first search only, so the trial is not a fair sample of the place: say so. Open `out/<short-name>.csv` and
   show them ten rows as a small table (title, category, website, rating, ratingCount). Ask: do these look like the
   right businesses? If not, change the searches and start over with a new `--name`.

7. **The full run.** Only after the yes in step 5. Run `python3 run_queries.py --name <short-name> --yes`. It can take a
   while; say so. `--max-credits` caps one command, not the whole project: credits spent by the trial do not count
   toward it. If you use it, say so, and add up the total yourself. Then report in plain words, using only this run's numbers (never the README's example numbers):
   how many businesses are in the file, how many repeats it threw away, how many it set aside for having no website (they are in
   `out/<name>_no_website.csv`, not thrown away) and how many it dropped for having no reviews, what it cost, and the per-search table. If the summary says PARTIAL (a `--limit` run, a stop, or
   `--max-credits`), say how many queries and searches it covered and that the numbers are not for the whole place.
   The link pass at the end costs no credits.
   If only one search has run, the table cannot say which search adds the least: say that. Otherwise say which search
   added the fewest new businesses per credit. If any search ended at `--max-pages`, say so: that search may have had
   more to give.

8. **Websites that are Google links.** Sometimes Google gives a redirect link (`https://www.google.com/goto?url=...`) in
   place of a company's own website. It comes and goes: on 1 December 2026 one search gave 21 in 25 websites and a
   minute later none. Serper has an endpoint, `/resolve`, that turns each link back into the real address. In our
   tests it charged nothing, and `run_queries.py` calls it for you at the end of the run (the "link pass"). The last
   summary lines say how many links it found, fixed and left, and what `/resolve` charged. Tell the student those
   numbers in plain words: use the "Redirect links:" line of the latest command, and say that it covers the whole
   file (the file is read from the top each time). The summary's totals over all commands are in
   `out/<short-name>_summary.json`. If some are left, wait a few minutes and run
   `python3 run_queries.py --name <short-name> --resolve-only`: it tries only the rows that still hold a link, and
   it can be repeated. Rows that still hold a link after that cannot be checked in the next step (`clean-maps-list`
   treats a google.com address as "not the company's own site"): say so. Never follow the links yourself or ask
   Google for them: Google throttles that from a home connection. `--no-resolve` skips the pass. A few resolved rows
   hold a `sites.google.com` page (a real company page that Google hosts) or another google.com address. `clean-maps-list`
   skips any google.com address, so tell the student those rows will not be checked in the next step.

9. **What each extra company costs.** After a run, give the student one number per search: the credits that search
   used, divided by the new businesses it kept (both are in the per-search table). Say it in plain words: "the third
   search cost about 10 credits for each new company". Turn it into dollars at their plan's price. Answer the same
   way whenever they ask "how much am I paying for every additional company?" or "is another search worth it?".
   They decide where to stop: if they give you a limit ("stop when a company costs more than 20 credits"), keep to it.
   To find out before paying for everything, run one search at a time: the queries file is ordered search by search
   (the script mixes the order only when it sends them), so `--limit <zip codes>` runs the first search, `--limit <2 x zip codes>` adds the second (finished queries are
   not paid for again), and so on. Report the cost per new company after each one and ask whether to go on. A search
   that adds little does not prove the list is complete: see the coverage skill.
   **A second pass.** The same search does not return the same list twice. If the student wants more after their
   searches are done, `python3 run_queries.py --name <short-name> --pass 2 --estimate` shows the cost (about the
   same again), and without `--estimate` it asks every query again and adds only businesses that are not in the
   file yet. In our Houston test a second pass of five searches took the list from 82% to 88% of the real HVAC
   companies and doubled the credits, so offer it after more searches, not before. Get a yes for the amount first.

10. **Say how complete the list is, honestly.** Read `skills/google-maps-coverage.md` first. Tell the student the list
   is "most of what Google Maps shows for these searches", not "every business that exists". In our Houston test,
   five differently worded searches, run once, found 82% of the real HVAC companies, and a second run of the same
   searches took that to 88%. The same search does not return the same list twice. Quote those as Houston numbers, not as a promise for their niche. If they ask for more, explain the two
   paid upgrades in that file (the second Places form, then Maps tiles), what each cost per extra business in our
   test, and that the scripts in this folder do not run them: you would have to write that pass, with an estimate
   and a yes first. Do not offer the upgrades unasked for a small niche.

11. **Next step.** Tell them where the file is (`out/<short-name>.csv`). It will contain the wrong kinds of business too
   (a search for "ac repair" finds car shops, and big national brands show up too). That is fine. The file keeps every
   business with at least one review, so one-person shops are in it: if they want bigger companies, a review filter in a
   spreadsheet or the next step can raise the bar. The next step reads every company's website and removes
   them: the `clean-maps-list` folder.

## Rules

- Never delete `out/` without asking. It holds what they paid for. Running the same command again costs nothing for
  queries that are finished.
- Filters are fixed by the first run. If they want `--keep-no-website` or `--keep-no-reviews` after a run has finished
  queries, the script refuses: start again under a new `--name` (it costs credits again) and tell them that first.
- If the script stops with "STOPPED", the key was refused or the credit ran out. Say which, and run the same command
  again once it is fixed. Nothing already paid for is lost.
- Standard library only: do not add packages.
- Read `skills/serper-api.md` before you change how Serper is called.
- Read `skills/google-maps-coverage.md` before you choose searches, estimate a cost, or say how complete a list is.
- `data/us_google_maps_categories.csv` counts the US businesses in each Google Maps category.
  Use it to tell the student roughly how big their niche is. It does not predict how much of it a sweep will find.
- If they want a different API, `make_queries.py` and `run_queries.py` are the only places to change.
- The lists and the table in `data/` are read as they are. Do not edit the files in `data/`.
