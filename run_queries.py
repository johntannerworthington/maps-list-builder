#!/usr/bin/env python3
"""
run_queries.py: step 2. Post every query to Serper (Google Maps), page through the answers, and write one row per
business to out/<name>.csv with no repeats.

  python3 run_queries.py --name hvac-houston --estimate     # counts and cost, spends nothing, needs no key
  python3 run_queries.py --name hvac-houston --limit 20     # a trial: the first 20 queries
  python3 run_queries.py --name hvac-houston --max-credits 500   # stop spending after about 500 credits
  python3 run_queries.py --name hvac-houston                # the whole thing
  python3 run_queries.py --name hvac-houston --resolve-only # no searches: only fix redirect links in the saved file

How it works, in five ideas:

  PAGINATION. A search answers ten businesses at a time. We ask for page 1, then 2, then 3 ... and stop when a page
  has fewer than ten businesses (that was the last page) or when --max-pages is reached. One page is one credit.

  DEDUPLICATION. The same business comes back for many searches and many zip codes. Every Google Maps listing has
  a number, the cid. We keep a set of the cids we have seen. A listing whose cid is in the set is a duplicate:
  we count it and throw it away.

  LOW MEMORY. The only thing that grows with the size of the list is that set of numbers, one per business. We do
  not hold rows. (We also hold the list of queries to send, which is fixed before the run starts.) The moment a new
  listing passes the filters its row is written to the file, and then we forget it. So the file on disk is already
  free of repeats, and a crash loses nothing: the row is already on disk.

  FILTERS. A row is kept only if the listing has a website and more than zero reviews. No website means we have
  nothing to read in the next step, so those listings are set aside in their own file, <name>_no_website.csv, with
  the same columns. They are not worthless: many have a website that is just not on the listing. Zero reviews is a simple test we chose for "this business is real and open".
  It is our rule, not something Google promises. Run once with --keep-no-reviews and open a few of those rows.

  REDIRECT LINKS. Sometimes Google gives a redirect link (https://www.google.com/goto?url=...) in the website field
  in place of the company's own address. It comes and goes: on 1 December 2026 one search gave 21 of these in 25
  websites at 02:30, and none a minute later; in our first Houston run 1,606 of 2,248 kept rows had one. Serper has an
  endpoint that turns the links back into real addresses: POST https://google.serper.dev/resolve. In our tests it
  charged 0 credits. So when the searches are done we make a second pass over the saved file: we read it a chunk of
  rows at a time, send the redirect links of that chunk to /resolve, and write the real address into the row. We never
  follow the links ourselves: Google throttles that from a home connection. A link counts as "has a website" for the
  filter, because it stands for one. Measured on 1 December 2026: /resolve works on 25 links a call (the rest of a
  longer list comes back untouched), answers old links in under a second and fresh links in 1 to 25 seconds, and says
  "retryAfter" when some are not ready yet. So we send 25 at a time, 8 calls at once, and ask again for the ones that
  are not ready, up to RESOLVE_ROUNDS times, waiting as long as it says (at least 5 s, at most 30 s). Links that never
  resolve stay as they are and are counted. Run the same command later and it tries only those, for free.

  RATE LIMIT. Your Serper plan allows some number of requests a second. We send at most that many (--qps, or
  SERPER_QPS in .env). Too high and Serper refuses requests; too low and the run takes hours. Every query of every
  search goes into the pool at once, so the pool can keep as many requests in flight as the limit needs.

  MIXED ORDER. The queries are sent in a mixed-up order, not search by search. Serper support told us (3 December
  2026) that many near-identical queries sent together make empty answers more likely, even under the rate limit, so
  we do not send one search to every zip code back to back. The per-search table is not affected: a business that
  two searches both returned is credited to the one that comes first in searches.txt, whichever answer arrived first.
  (The "search" column of a row names the search whose answer arrived first, which can be a later one.)

  SECOND PASS. The same search does not return the same list twice. --pass 2 asks every query again and adds only the
  businesses that are not in the file yet (it costs about as much as the first pass; in our Houston test a second pass
  of five searches took the list from 82% to 88% of the real HVAC companies). --pass 3 does it once more.

Three files in out/ make a stopped run resumable. All three are only ever added to while searching:
  <name>.csv       the rows we kept
  <name>_no_website.csv  the listings set aside because Google Maps shows no website for them
  <name>_seen.txt  every cid seen, kept or dropped
  <name>_done.tsv  every finished query, with its counts
The filters are fixed by the first run: finished queries are not read again, so changing a filter needs a new --name.
Run the same command again and it picks up where it stopped, and never pays twice for a finished query.
The link pass keeps its own safe copy while it works (<name>.csv.fixing, plus a small progress file), so a stop in
the middle of it loses at most one chunk, and the real file is replaced only when the pass is whole.

Standard library only.
"""
import argparse, collections, concurrent.futures as cf, csv, http.client, json, os, pathlib, random, sys, threading, time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / 'out'
URL = 'https://google.serper.dev/places'
PAGE_SIZE = 10                    # a page with fewer places than this is the last page
RETRY_EMPTY_FIRST = 3             # ask an empty first page this many more times before believing it
RETRY_SHORT = 2                   # ask any other short page this many more times
RETRY_WAIT = 4                    # seconds between those tries (Serper support, 3 December 2026: "a few seconds")
DEFAULT_QPS = 5
LIKELY_PAGES = (8, 13)            # credits a query on average: 8.04 and 10.96 in the 1 Dec 2026 runs, 12.9 on 4 Dec 2026 (with pages asked again)
GOTO = 'https://www.google.com/goto?'
RESOLVE_URL = 'https://google.serper.dev/resolve'
# What we measured on 1 December 2026 (see the docstring): /resolve handles at most 25 links a call; 8 calls at once
# worked; a fresh set of 196 links was fully resolved in 2 rounds (71 s); a round can say "retryAfter" up to about 46 s.
RESOLVE_BATCH = 25                # links per call: a call with more resolves the first 25 and returns the rest unchanged
RESOLVE_PARALLEL = 8              # calls at once
RESOLVE_ROUNDS = 6                # asking again for links that were not ready: first try plus 5 more
RESOLVE_WAIT = (5, 30)            # seconds to wait between rounds: what retryAfter says, kept between these two
FIX_CHUNK_ROWS = 1000             # rows read at a time by the link pass: this, not the file size, is its memory
COLUMNS = ['title', 'category', 'website', 'phoneNumber', 'address', 'rating', 'ratingCount', 'cid', 'maps_url',
           'latitude', 'longitude', 'position', 'page', 'search', 'city', 'state', 'zip', 'query']
DONE_COLUMNS = ['query', 'search', 'pages', 'credits', 'places', 'kept', 'dup', 'no_website', 'no_reviews', 'no_id',
                'empty_last', 'hit_cap', 'google_links']
COUNTERS = ('credits', 'places', 'kept', 'dup', 'no_website', 'no_reviews', 'no_id',
            'empty_last', 'hit_cap', 'google_links')
csv.field_size_limit(10 ** 9)


class Stop(Exception):
    """The key was refused or the account is out of credit: stop instead of recording wrong answers."""


class Limiter:
    """Spaces request starts evenly at `per_second`, across every thread. Slows itself down when Serper says 429."""
    def __init__(self, per_second):
        self.gap, self.next, self.lock, self.slowed, self.cuts = 1.0 / per_second, 0.0, threading.Lock(), 0, 0
        self.base_gap, self.clean = self.gap, 0

    def wait(self):
        with self.lock:
            t = max(time.monotonic(), self.next)
            self.next = t + self.gap
        delay = t - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def slow_down(self):
        with self.lock:
            if time.monotonic() - self.slowed < 5:       # at most one cut every 5 seconds
                return
            self.slowed, self.gap, self.cuts, self.clean = time.monotonic(), self.gap * 1.5, self.cuts + 1, 0
            print(f'\n    Serper says slow down: now {1 / self.gap:.0f} requests a second', flush=True)

    def ok(self):
        """After every 50 good answers, win back 2 percent of a cut, so one burst does not slow the whole run."""
        with self.lock:
            self.clean += 1
            if self.clean >= 50:
                self.clean, self.gap = 0, max(self.base_gap, self.gap * 0.98)


class Budget:
    """Counts credits and requests as pages come back, so --max-credits can stop new queries from starting."""
    def __init__(self, cap):
        self.cap, self.used, self.requests, self.live, self.skipped, self.lock = cap, 0, 0, 0, False, threading.Lock()

    def add(self, n):
        with self.lock:
            self.used += n
            self.requests += 1

    def begin(self):
        """May another query start? Count the credits used so far, plus the least every running query will still need
        (LIKELY_PAGES[0] each), against the cap. Without a cap the answer is always yes."""
        with self.lock:
            if self.cap is not None and self.used + (self.live + 1) * LIKELY_PAGES[0] > self.cap:
                self.skipped = True
                return False
            self.live += 1
            return True

    def end(self):
        with self.lock:
            self.live -= 1


_local = threading.local()


def post(body, key, limiter, timeout=60, tries=5, url=URL):
    """-> (status, parsed json or text). Each thread keeps its connection open, so there is no new handshake per call.
    Retries when throttled or on a network error. For /resolve, a 429 that carries "retryAfter" means "these links are
    not ready yet", not "you are too fast": it is handed back as it is, so the link pass can wait and ask again."""
    u, data, status, text = urllib.parse.urlsplit(url), json.dumps(body).encode(), 0, ''
    for attempt in range(tries):
        limiter.wait()
        try:
            conn = getattr(_local, 'conn', None) or http.client.HTTPSConnection(u.netloc, timeout=timeout)
            _local.conn = conn
            conn.request('POST', u.path, body=data, headers={
                'X-API-KEY': key, 'Content-Type': 'application/json', 'User-Agent': 'maps-list-builder/1.0'})
            r = conn.getresponse()
            status, raw = r.status, r.read()
            if status == 200:
                limiter.ok()
                return 200, json.loads(raw)
            text = raw.decode('utf8', 'replace')[:300]
            if status == 429 and url == RESOLVE_URL:
                try:
                    pending = json.loads(raw)
                except ValueError:
                    pending = None
                if isinstance(pending, dict) and 'retryAfter' in pending:
                    return 429, pending
            if status == 429:
                limiter.slow_down()
            elif status not in (500, 502, 503, 504):
                return status, text                      # 400, 401, 403 ...: retrying will not help
        except Exception as e:
            _local.conn = None                           # the connection went stale: open a new one next time
            status, text = 0, f'{type(e).__name__}: {e}'
        time.sleep(min(30, 2 ** attempt + random.random()))
    return status, text


def load_env():
    f = HERE / '.env'
    if f.exists():
        for line in f.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_qps(arg):
    """-> requests per second from --qps or SERPER_QPS, or None if neither is set. Stops on a value that is not a number."""
    raw = str(arg) if arg is not None else os.environ.get('SERPER_QPS', '').strip()
    if not raw:
        return None
    try:
        v = float(raw)
    except ValueError:
        v = 0
    if not (0 < v < float('inf')):
        sys.exit('The rate limit must be a number of requests per second, for example 50. '
                 f'I was given "{raw}". Fix SERPER_QPS in .env (or --qps).')
    return v


def num(x):
    """A count from Serper as a whole number, whatever shape it arrives in (12, '12', '1,200', missing)."""
    try:
        return int(float(str(x).replace(',', '')))
    except (TypeError, ValueError):
        return 0


def text(x):
    return x.strip() if isinstance(x, str) else ''


def safe(x):
    """A spreadsheet reads a cell that starts with = + - @ as a formula. Put a quote in front of it."""
    x = text(x)
    return "'" + x if x[:1] in ('=', '+', '-', '@') else x


def end_with_newline(path):
    """A run killed in the middle of a write can leave a last line without its newline. Close it so the next write
    does not glue onto it."""
    if path.exists() and path.stat().st_size:
        with open(path, 'rb+') as f:
            f.seek(-1, 2)
            if f.read(1) != b'\n':
                f.write(b'\n')


def count_links(path):
    """How many rows of the saved file hold a Google redirect link as their website. Reads one row at a time."""
    if not path.exists() or not path.stat().st_size:
        return 0
    n = 0
    with open(path, newline='', encoding='utf8') as f:
        rd = csv.reader(f)
        head = next(rd, [])
        if 'website' not in head:
            return 0
        wi = head.index('website')
        for r in rd:
            if len(r) > wi and r[wi].startswith(GOTO):
                n += 1
    return n


def resolve_batch(links, key, limiter):
    """One call to /resolve with up to RESOLVE_BATCH links. -> (answers or None, retryAfter seconds or 0, credits).
    answers is a list in the same order as links: a real address where Serper had one, the same link where not yet."""
    status, d = post({'urls': links}, key, limiter, timeout=120, url=RESOLVE_URL)
    if status in (401, 403):
        raise Stop(f'Serper refused the request (HTTP {status}). The key is wrong or the credit has run out. '
                   f'Fix that and run the same command again: nothing already paid for is lost.')
    if isinstance(d, dict):
        answers = d.get('urls') if status in (200, 429) else None
        retry = num(d.get('retryAfter'))
        credits = num(d.get('credits'))
        if isinstance(answers, list) and len(answers) == len(links):
            return answers, retry, credits
        return None, retry, credits
    return None, 0, 0                                           # an error page or a network failure: ask again next round


def resolve_links(links, key, limiter):
    """links: a list of different redirect links. -> (dict link -> real address for the ones that resolved, credits).
    Sends RESOLVE_BATCH at a time, RESOLVE_PARALLEL calls at once, and asks again for the ones that were not ready."""
    done, credits, pending = {}, 0, list(links)
    for rnd in range(RESOLVE_ROUNDS):
        batches = [pending[i:i + RESOLVE_BATCH] for i in range(0, len(pending), RESOLVE_BATCH)]
        retry = 0
        with cf.ThreadPoolExecutor(min(RESOLVE_PARALLEL, len(batches))) as ex:
            for batch, (answers, r, c) in zip(batches, ex.map(lambda b: resolve_batch(b, key, limiter), batches)):
                credits += c
                retry = max(retry, r)
                for link, ans in zip(batch, answers or []):
                    if isinstance(ans, str) and ans.startswith(('http://', 'https://')) and not ans.startswith(GOTO):
                        done[link] = ans
        pending = [l for l in pending if l not in done]
        if not pending:
            break
        if rnd < RESOLVE_ROUNDS - 1:
            time.sleep(min(RESOLVE_WAIT[1], max(RESOLVE_WAIT[0], retry)))
    return done, credits


def fix_links(rows_path, key, limiter):
    """The link pass. Reads the saved file a chunk of rows at a time, turns the redirect links of the chunk into real
    addresses, and writes the chunk to a new file. The new file replaces the old one only at the very end. Memory stays
    flat: one chunk, however big the file. A stop in the middle loses nothing: the old file is untouched, and the
    chunks already finished are kept in <name>.csv.fixing with a small progress file, so the next run carries on there.
    -> Counter(found, resolved, left, credits), where found counts the rows that held a link when this pass began."""
    tmp = rows_path.with_name(rows_path.name + '.fixing')
    prog = rows_path.with_name(rows_path.name + '.fixing.json')
    size = rows_path.stat().st_size
    stat = collections.Counter()
    skip, offset = 0, 0                                          # rows already finished, and where they end in tmp
    if tmp.exists() and prog.exists():
        try:
            p = json.loads(prog.read_text())
            if p.get('source_bytes') == size and tmp.stat().st_size >= p['bytes']:
                skip, offset = p['rows'], p['bytes']
                stat.update({k: p[k] for k in ('found', 'resolved', 'credits')})
        except (ValueError, KeyError, OSError):
            skip, offset = 0, 0
    with open(rows_path, newline='', encoding='utf8') as fin, \
            open(tmp, 'r+' if skip else 'w', newline='', encoding='utf8') as fout:
        if skip:
            fout.truncate(offset)                                # drop anything half-written after the last chunk
            fout.seek(offset)
        rd, w = csv.reader(fin), csv.writer(fout)
        head = next(rd)
        wi = head.index('website')
        if not skip:
            w.writerow(head)
        for _ in range(skip):
            next(rd)
        total = skip
        while True:
            chunk = []
            for r in rd:
                chunk.append(r)
                if len(chunk) >= FIX_CHUNK_ROWS:
                    break
            if not chunk:
                break
            links = list(dict.fromkeys(r[wi] for r in chunk if len(r) > wi and r[wi].startswith(GOTO)))
            if links:
                real, credits = resolve_links(links, key, limiter)
                stat['credits'] += credits
                for r in chunk:
                    if len(r) > wi and r[wi].startswith(GOTO):
                        stat['found'] += 1
                        if r[wi] in real:
                            r[wi] = real[r[wi]]
                            stat['resolved'] += 1
            w.writerows(chunk)
            fout.flush(); os.fsync(fout.fileno())
            total += len(chunk)
            prog.write_text(json.dumps({'source_bytes': size, 'rows': total, 'bytes': fout.tell(),
                                        'found': stat['found'], 'resolved': stat['resolved'],
                                        'credits': stat['credits']}))
            print(f'    fixing links: {total:,} rows read, {stat["found"]:,} links found, {stat["resolved"]:,} fixed',
                  end='\r', flush=True)
        fout.flush(); os.fsync(fout.fileno())
    os.replace(tmp, rows_path)                                   # swap the new file in
    prog.unlink()
    print()
    stat['left'] = stat['found'] - stat['resolved']
    return stat


def pick_name(arg):
    if arg:
        return arg
    found = sorted(p.name[:-len('_queries.csv')] for p in OUT.glob('*_queries.csv')) if OUT.exists() else []
    if len(found) == 1:
        return found[0]
    sys.exit('Which run? Use --name. ' + (f'Found: {", ".join(found)}' if found else 'Run make_queries.py first.'))


def one_query(q, key, limiter, max_pages, stopped, budget):
    """Run every page of one query, in order. Returns a dict, or None if the run was stopped before it started.
    Nothing is written here: the caller writes the rows, so a query is saved whole or not at all."""
    places, credits, page, empty_last, hit_cap, retries = [], 0, 0, 0, 0, 0
    while page < max_pages:
        if stopped.is_set():
            return {'aborted': True, 'credits': credits} if credits else None
        page += 1
        status, d = post({'q': q['query'], 'gl': 'us', 'hl': 'en', 'page': page}, key, limiter)
        if status in (401, 403):
            raise Stop(f'Serper refused the request (HTTP {status}). The key is wrong or the credit has run out. '
                       f'Fix that and run the same command again: nothing already paid for is lost.')
        if status == 200:
            c = d.get('credits', 1)
            c = c if isinstance(c, int) else 1
            credits += c
            budget.add(c)
            got = d.get('places') or []
            # A short or empty page is not proof that the list ended. In our tests the same page came back empty
            # one time and full the next (3 December 2026: "heating contractor" in 97 Houston zip codes was empty
            # for 56 of them on one pass and 66 on the next, and only 40 were empty both times). So ask again
            # before believing it: up to 3 more times for an empty first page, 2 more for any other short page.
            tries = RETRY_EMPTY_FIRST if (page == 1 and not got) else RETRY_SHORT
            while len(got) < PAGE_SIZE and tries > 0 and not stopped.is_set():
                tries -= 1
                time.sleep(RETRY_WAIT)
                status2, d2 = post({'q': q['query'], 'gl': 'us', 'hl': 'en', 'page': page}, key, limiter)
                if status2 != 200:
                    break
                c2 = d2.get('credits', 1)
                c2 = c2 if isinstance(c2, int) else 1
                credits += c2
                budget.add(c2)
                retries += 1
                again = d2.get('places') or []
                if len(again) > len(got):
                    got = again
            places.extend((p, page) for p in got)
            if len(got) < PAGE_SIZE:
                empty_last = 0 if got else 1
                break                                    # short every time we asked: the last page
            if page == max_pages:
                hit_cap = 1                              # we stopped because of --max-pages, not because Maps ran out
        elif status == 400:
            break                                        # Serper says this query is bad: treat it as empty
        else:
            return {'failed': True, 'credits': credits, 'pages': page, 'query': q['query'], 'why': f'HTTP {status} {d}'[:120]}
    return {'places': places, 'credits': credits, 'pages': page, 'empty_last': empty_last, 'hit_cap': hit_cap, 'retries': retries}


def main():
    ap = argparse.ArgumentParser(description='Post every query to Serper, page through, dedupe on the listing ID.')
    ap.add_argument('--name', help='the run name (the part before _queries.csv)')
    ap.add_argument('--limit', type=int, help='only the first N queries, for a trial (the first N zip codes of search 1)')
    ap.add_argument('--max-credits', type=int, help='start no new query once this many credits (counting what running queries need) would be passed; it can go a little over. It caps THIS command only, not the total over several commands')
    ap.add_argument('--estimate', action='store_true', help='print the counts and the cost, then stop (needs no key)')
    ap.add_argument('--yes', action='store_true', help='do not ask before spending')
    ap.add_argument('--max-pages', type=int, default=20, help='most pages per query (default 20)')
    ap.add_argument('--qps', type=float, help='requests per second your Serper plan allows (else SERPER_QPS in .env)')
    ap.add_argument('--keep-no-website', action='store_true', help='also keep listings with no website')
    ap.add_argument('--keep-no-reviews', action='store_true', help='also keep listings with zero reviews')
    ap.add_argument('--pass', dest='pass_no', type=int, default=1, metavar='N',
                    help='run every query again as pass N (2, 3, ...) and add only the businesses earlier passes missed')
    ap.add_argument('--no-resolve', action='store_true', help='skip the pass that turns Google redirect links into real websites')
    ap.add_argument('--resolve-only', action='store_true', help='no searches: only run that pass on the saved file of this run')
    args = ap.parse_args()
    load_env()
    if args.no_resolve and args.resolve_only:
        sys.exit('--no-resolve and --resolve-only cannot be used together.')
    if args.pass_no < 1:
        sys.exit('--pass must be 1 or more.')
    if args.limit is not None and args.limit < 1:
        sys.exit('--limit must be 1 or more. (To run everything, leave it out.)')
    if args.max_credits is not None and args.max_credits < 1:
        sys.exit('--max-credits must be 1 or more. (To run with no cap, leave it out.)')
    if args.max_pages < 1:
        sys.exit('--max-pages must be 1 or more.')

    name = pick_name(args.name)
    qfile = OUT / f'{name}_queries.csv'
    if not qfile.exists():
        sys.exit(f'{qfile.name} is not in out/. Run make_queries.py first.')
    with open(qfile, newline='', encoding='utf8') as f:
        queries = list(csv.DictReader(f))
    queries_in_file = len(queries)
    searches_in_file = len(set(q['search'] for q in queries))
    order = {s: i for i, s in enumerate(dict.fromkeys(q['search'] for q in queries))}   # place in searches.txt
    if args.limit is not None:
        queries = queries[:args.limit]
    searches = list(dict.fromkeys(q['search'] for q in queries))

    rows_path, seen_path, done_path = OUT / f'{name}.csv', OUT / f'{name}_seen.txt', OUT / f'{name}_done.tsv'
    summary_path = OUT / f'{name}_summary.json'
    if args.resolve_only and (not rows_path.exists() or rows_path.stat().st_size == 0):
        sys.exit(f'Nothing to fix: out/{rows_path.name} does not exist yet. Run the searches first.')

    # ---- resume: reload what is on disk -------------------------------------------------------------------------
    done, totals = {}, collections.Counter()                 # done: query -> its counts
    per_search = collections.OrderedDict((s, collections.Counter()) for s in searches)
    if done_path.exists():
        with open(done_path, newline='', encoding='utf8') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if r.get('query'):
                    extra = r.get(None) or []            # a file started before passes existed has no 'pass' header
                    p = num(r.get('pass') or (extra[0] if extra else 0)) or 1
                    done[(r['query'], p)] = r
    prior = {}
    if summary_path.exists():
        try:
            prior = json.loads(summary_path.read_text())
        except ValueError:
            prior = {}
    if done and prior and not args.resolve_only and (prior.get('keep_no_website', False) != args.keep_no_website
                           or prior.get('keep_no_reviews', False) != args.keep_no_reviews):
        sys.exit('This run was started with different filters (--keep-no-website / --keep-no-reviews). Finished '
                 'searches are not read again, so a changed filter would not apply to them. Use a new --name '
                 '(run make_queries.py with it) to start again. That costs credits again.')
    todo = [] if args.resolve_only else [q for q in queries if (q['query'], args.pass_no) not in done]
    todo_credits = (len(todo) * LIKELY_PAGES[0], len(todo) * LIKELY_PAGES[1])

    # ---- the estimate ---------------------------------------------------------------------------------------------
    if args.resolve_only:
        print('Link pass only: no searches will be sent.')
    else:
        already = sum(1 for q in queries if (q['query'], args.pass_no) in done)
        print(f'{len(queries):,} queries in {len(searches)} searches; {already:,} already done; {len(todo):,} to run.'
              + (f'  (pass {args.pass_no}: every query is asked again, and only businesses not yet in the file are added)' if args.pass_no > 1 else ''))
        print(f'Cost: at least {len(todo):,} Serper credits (one per page, and every query is at least one page); '
              f'at most {len(todo) * args.max_pages:,} at {args.max_pages} pages a query.')
        print(f'      Likely about {todo_credits[0]:,} to {todo_credits[1]:,} credits: the example runs took '
              f'{LIKELY_PAGES[0]} to {LIKELY_PAGES[1]} credits a query on average. Yours can differ.')
        print('      The link pass at the end (Serper /resolve) has cost 0 credits in our tests.')
        if args.limit is not None and queries_in_file > len(queries):
            print(f'      --limit {args.limit}: only the first {args.limit} of {queries_in_file:,} queries, so this is a '
                  f'partial list. The first zip codes of a city are its busiest, so a trial costs more per query than '
                  f'the figure above: the first 20 queries cost 266 to 286 credits in our runs.')
        if args.max_credits:
            print(f'      --max-credits {args.max_credits:,} caps this command only. Credits spent by earlier commands '
                  f'on this run do not count toward it.')
    if args.estimate:
        return

    qps = get_qps(args.qps)
    if not qps:
        qps = DEFAULT_QPS
        print(f'Note: no rate limit set, so I am using {DEFAULT_QPS} requests a second. Put your plan\'s limit in .env '
              f'as SERPER_QPS (or use --qps) so the run is not slower than it has to be.')
    if not todo:
        if not args.resolve_only:
            print('Nothing to search: every query is finished. (No credits spent.)')
    else:
        key = os.environ.get('SERPER_API_KEY', '').strip()
        if not key:
            sys.exit('No SERPER_API_KEY. Put your key in .env (copy .env.example to .env first).')
        if not args.yes:
            try:
                ok = input('Go ahead? [y/N] ').strip().lower() in ('y', 'yes')
            except EOFError:
                ok = False
            if not ok:
                sys.exit('Stopped. Nothing was spent.')
    key = os.environ.get('SERPER_API_KEY', '').strip()

    OUT.mkdir(exist_ok=True)
    for p in (rows_path, seen_path, done_path):
        end_with_newline(p)
    # ---- the one thing that grows with the list: the set of listing IDs ------------------------------------------
    seen = set()
    credit_lines = []                                        # "cid<TAB>search number": an earlier search also found it
    if seen_path.exists():
        with open(seen_path, encoding='utf8') as f:
            for l in f:
                l = l.strip()
                if l.isdigit():
                    seen.add(int(l))
                elif '\t' in l:
                    a, b = l.split('\t', 1)
                    if a.isdigit() and b.isdigit():
                        credit_lines.append((int(a), int(b)))
    owner = {}                                               # kept cid -> the earliest search (by number) that found it
    n_rows = 0
    if rows_path.exists():
        with open(rows_path, newline='', encoding='utf8') as f:
            for r in csv.DictReader(f):                      # rows are read one at a time and not kept
                n_rows += 1
                if (r.get('cid') or '').isdigit():
                    seen.add(int(r['cid']))                  # a row is always seen, even if a stop hit between files
                    owner[int(r['cid'])] = order.get(r.get('search'), len(order))
    for cid, si in credit_lines:
        if cid in owner and si < owner[cid]:
            owner[cid] = si
    for r in done.values():
        c = per_search.setdefault(r['search'], collections.Counter())
        for k in COUNTERS:
            c[k] += num(r.get(k)); totals[k] += num(r.get(k))
        c['queries'] += 1
        totals['pages'] += num(r.get('pages'))
    totals['kept'] = n_rows                                  # the file is the truth for how many rows were kept

    new_file = not rows_path.exists() or rows_path.stat().st_size == 0
    f_rows = open(rows_path, 'a', newline='', encoding='utf8')
    w_rows = csv.writer(f_rows)
    if new_file:
        w_rows.writerow(COLUMNS)
    nw_path = OUT / f'{name}_no_website.csv'                  # listings with no website: set aside, not thrown away
    new_nw = not nw_path.exists() or nw_path.stat().st_size == 0
    f_nw = open(nw_path, 'a', newline='', encoding='utf8')
    w_nw = csv.writer(f_nw)
    if new_nw:
        w_nw.writerow(COLUMNS)
    f_seen = open(seen_path, 'a', encoding='utf8')
    new_done = not done_path.exists() or done_path.stat().st_size == 0
    f_done = open(done_path, 'a', newline='', encoding='utf8')
    w_done = csv.writer(f_done, delimiter='\t', lineterminator='\n')
    if new_done:
        w_done.writerow(DONE_COLUMNS + ['pass'])

    finished_names = {k[0] for k in done}
    passes_done = max([k[1] for k in done] + [args.pass_no if todo else 1])
    lock, limiter, stopped = threading.Lock(), Limiter(qps), threading.Event()
    budget = Budget(args.max_credits)
    run = collections.Counter()                              # what this run did
    failed = []

    def save(q, res):
        """Take one finished query: dedupe, filter, write. Called with the lock held, one query at a time."""
        c = collections.Counter(places=len(res['places']), credits=res['credits'], pages=res['pages'],
                                empty_last=res['empty_last'], hit_cap=res['hit_cap'])
        new_ids, moved = [], []
        si = order.get(q['search'], len(order))
        for p, page in res['places']:
            try:
                cid = int(p.get('cid'))
            except (TypeError, ValueError):
                c['no_id'] += 1                              # no listing ID: we cannot tell if it is a repeat
                continue
            if cid in seen:
                c['dup'] += 1                                # seen before: count it and drop it
                if si < owner.get(cid, -1):                  # but an earlier search in searches.txt gets the credit
                    owner[cid] = si
                    moved.append(cid)
                continue
            seen.add(cid)
            new_ids.append(cid)
            website = text(p.get('website'))
            if not website and not args.keep_no_website:
                c['no_website'] += 1
                address = text(p.get('address'))
                if address.startswith(('Opens', 'Closes', 'Open ', 'Closed')):
                    address = ''
                w_nw.writerow([
                    safe(p.get('title')), safe(p.get('category') or p.get('type')), '',
                    text(p.get('phoneNumber')), safe(address), p.get('rating', ''), num(p.get('ratingCount')) or '',
                    cid, f'https://www.google.com/maps?cid={cid}', p.get('latitude', ''), p.get('longitude', ''),
                    p.get('position', ''), page, q['search'], q['city'], q['state'], q['zip'], q['query']])
            elif not num(p.get('ratingCount')) > 0 and not args.keep_no_reviews:
                c['no_reviews'] += 1
            else:                                            # a new business that passes: write it and forget it
                address = text(p.get('address'))
                if address.startswith(('Opens', 'Closes', 'Open ', 'Closed')):
                    address = ''                             # Google sometimes puts opening hours where the address goes
                w_rows.writerow([
                    safe(p.get('title')), safe(p.get('category') or p.get('type')), website,
                    text(p.get('phoneNumber')), safe(address), p.get('rating', ''), num(p.get('ratingCount')) or '',
                    cid, f'https://www.google.com/maps?cid={cid}', p.get('latitude', ''), p.get('longitude', ''),
                    p.get('position', ''), page, q['search'], q['city'], q['state'], q['zip'], q['query']])
                c['kept'] += 1
                owner[cid] = si
                if website.startswith(GOTO):
                    c['google_links'] += 1
        f_rows.flush()                                       # rows first, then ids, then the "done" line
        f_nw.flush()
        f_seen.write(''.join(f'{cid}\n' for cid in new_ids) + ''.join(f'{cid}\t{si}\n' for cid in moved))
        f_seen.flush()
        w_done.writerow([q['query'], q['search'], c['pages']] + [c[k] for k in COUNTERS] + [args.pass_no])
        finished_names.add(q['query'])
        f_done.flush()
        for k in COUNTERS + ('pages',):
            totals[k] += c[k]; run[k] += c[k]
        s = per_search[q['search']]
        for k in COUNTERS:
            s[k] += c[k]
        s['queries'] += 1
        totals['queries'] += 1; run['queries'] += 1

    t0 = time.time()
    finished = 0

    def work(q):
        nonlocal finished
        if stopped.is_set() or not budget.begin():
            return                                           # a query that has started is always finished and saved
        try:
            res = one_query(q, key, limiter, args.max_pages, stopped, budget)
        except Stop as e:
            stopped.set()
            return str(e)
        finally:
            budget.end()
        if res is None:
            return
        with lock:
            if res.get('aborted'):                           # stopped part way: its pages were paid for but not saved
                run['failed_credits'] += res['credits']
                return
            if res.get('failed'):
                run['failed_credits'] += res['credits']
                failed.append(res)
            else:
                save(q, res)
            finished += 1
            if finished % 50 == 0:
                print(f'    {finished}/{len(todo)} queries  {totals["kept"]:,} rows kept  '
                      f'({time.time() - t0:.0f}s)', end='\r', flush=True)

    # every query of every search goes in at once, in a mixed-up order, so near-identical queries (one search, zip
    # after zip) are not sent back to back: that made empty answers more likely. The pool sets how many are in flight.
    random.shuffle(todo)
    workers = int(min(400, max(4, qps * 2)))                 # about two requests are in flight for every one a second
    stop_msg = None
    try:
        with cf.ThreadPoolExecutor(workers) as ex:
            for msg in ex.map(work, todo):
                stop_msg = stop_msg or msg
    except KeyboardInterrupt:
        stopped.set()
        stop_msg = 'Stopped by you. Everything finished so far is saved; run the same command to carry on.'
    f_rows.close(); f_nw.close(); f_seen.close(); f_done.close()
    hard_stop = bool(stop_msg)                               # the key was refused, or you pressed Ctrl-C
    if not stop_msg and budget.skipped:
        stop_msg = (f'Reached the --max-credits limit of {args.max_credits:,}. Queries that would not fit under it '
                    f'were not started; the ones already running were finished and saved, so the credits used can be a '
                    f'little over the limit. '
                    f'Run the same command again (with a higher --max-credits, or none) to carry on.')
    print()
    secs = time.time() - t0

    # ---- the link pass: Google redirect links become real websites (free: /resolve charged 0 credits in our tests) ----
    link = collections.Counter()
    link_secs, link_note = 0.0, ''
    if args.no_resolve:
        link['left'] = count_links(rows_path)
        link_note = 'Link pass skipped (--no-resolve).'
    elif hard_stop:
        link['left'] = count_links(rows_path)
        link_note = 'Link pass not run because the run was stopped.'
    else:
        waiting = count_links(rows_path)
        if waiting and not key:
            if args.resolve_only:
                sys.exit('No SERPER_API_KEY. The link pass calls Serper /resolve (it costs no credits, but it needs your key). '
                         'Put your key in .env (copy .env.example to .env first).')
            link['left'] = waiting
            link_note = 'Link pass skipped: no SERPER_API_KEY.'
        elif waiting:
            print(f'Link pass: {waiting:,} rows have a Google redirect link instead of a website. Asking Serper /resolve '
                  f'for the real addresses ({RESOLVE_BATCH} links a call).')
            t1 = time.time()
            try:
                link = fix_links(rows_path, key, limiter)
            except Stop as e:
                hard_stop, stop_msg = True, str(e)
                link['left'] = count_links(rows_path)
                link_note = 'Link pass stopped.'
            except KeyboardInterrupt:
                hard_stop, stop_msg = True, 'Stopped by you in the link pass. Run the same command to carry on.'
                link['left'] = count_links(rows_path)
                link_note = 'Link pass stopped.'
            link_secs = time.time() - t1

    # rows written with a redirect link over the whole run (the done file counts them); a file from before that
    # column existed is counted by the pass itself
    links_found = max(totals['google_links'], link['found'])
    seconds_total = prior.get('seconds', 0) + secs
    failed_credits = prior.get('credits_on_failed_queries', 0) + run['failed_credits']
    queries_run = len(finished_names)                        # different queries finished at least once
    searches_started = sum(1 for c in per_search.values() if c['queries'])
    by_number = {i: s for s, i in order.items()}
    credited = collections.Counter(by_number.get(i) for i in owner.values())
    for s, c in per_search.items():                          # a business counts for the earliest search that found it
        c['kept'] = credited.get(s, 0)
    summary = {
        'name': name, 'queries_run': queries_run, 'queries_in_file': queries_in_file,
        'searches_started': searches_started, 'searches_in_file': searches_in_file,
        'partial': queries_run < queries_in_file,
        'keep_no_website': args.keep_no_website, 'keep_no_reviews': args.keep_no_reviews,
        'credits_used': totals['credits'] + failed_credits, 'places_returned': totals['places'],
        'duplicates_dropped': totals['dup'], 'dropped_no_website': totals['no_website'],
        'dropped_no_reviews': totals['no_reviews'], 'dropped_no_listing_id': totals['no_id'],
        'rows_kept': totals['kept'],
        'redirect_links_found': links_found,
        'redirect_links_resolved': max(0, links_found - link['left']),   # every one that is not still a link
        'redirect_links_left': link['left'],
        'resolve_credits': prior.get('resolve_credits', 0) + link['credits'],
        'resolve_seconds': round(prior.get('resolve_seconds', 0) + link_secs, 1),
        'searches_ended_on_empty_page': totals['empty_last'], 'searches_that_hit_max_pages': totals['hit_cap'],
        'max_pages': args.max_pages, 'passes': passes_done,
        'file_size_bytes': rows_path.stat().st_size, 'seconds': round(seconds_total, 1),
        'credits_this_run': run['credits'] + run['failed_credits'], 'seconds_this_run': round(secs, 1),
        'requests_per_second_this_run': round(budget.requests / secs, 1) if secs > 0 and budget.requests else 0,
        'credits_on_failed_queries': failed_credits, 'queries_failed_this_run': len(failed),
        'average_pages_per_query': round(totals['pages'] / max(1, queries_run), 2),
        'cids_held_in_memory': len(seen),
        'per_search': [{'search': s, 'queries': c['queries'], 'credits': c['credits'], 'new_kept': c['kept'],
                        'new_per_credit': round(c['kept'] / c['credits'], 3) if c['credits'] else 0}
                       for s, c in per_search.items()],
    }
    if args.resolve_only and prior:                              # keep the search run's own figures, not zeros
        for k in ('credits_this_run', 'seconds_this_run', 'requests_per_second_this_run'):
            if k in prior:
                summary[k] = prior[k]
    if run['queries'] or link['found'] or not summary_path.exists():   # a run that did nothing must not overwrite the real one
        summary_path.write_text(json.dumps(summary, indent=2))

    print(f'In total:  queries finished {queries_run:,} of {queries_in_file:,}   credits {summary["credits_used"]:,}   '
          f'time {seconds_total:.0f}s')
    if budget.requests:
        print(f'This run:  credits {summary["credits_this_run"]:,}   time {secs:.0f}s   '
              f'requests a second {summary["requests_per_second_this_run"]}')
    if summary['partial']:
        print(f'PARTIAL: {queries_run:,} of {queries_in_file:,} queries finished, and {searches_started} of '
              f'{searches_in_file} searches started. The numbers below are not for the whole place.')
    print(f'Places returned: {totals["places"]:,}')
    print(f'  duplicates dropped:   {totals["dup"]:,}')
    print(f'  set aside, no website: {totals["no_website"]:,}  (in out/{name}_no_website.csv)')
    print(f'  dropped, no reviews:  {totals["no_reviews"]:,}')
    if totals['no_id']:
        print(f'  dropped, no listing ID: {totals["no_id"]:,}')
    print(f'Rows kept: {totals["kept"]:,}  in out/{rows_path.name} ({rows_path.stat().st_size / 1e6:.1f} MB)')
    if link_note:
        print(f'{link_note} Rows whose website is still a Google redirect link: {link["left"]:,} of {totals["kept"]:,}. '
              f'The next step cannot check those rows.')
    elif link['found']:
        print(f'Redirect links: {link["found"]:,} found, {link["resolved"]:,} turned into real websites, '
              f'{link["left"]:,} still redirect links. /resolve charged {link["credits"]:,} credits. '
              f'The link pass took {link_secs:.0f} s.')
    else:
        print('Redirect links: none left in the file.')
    print(f'Searches that ended on an empty page: {totals["empty_last"]:,}   '
          f'that stopped at --max-pages ({args.max_pages}): {totals["hit_cap"]:,}')
    print(f'Listing IDs held in memory (every business seen, kept or dropped): {len(seen):,}')
    if failed:
        print(f'{len(failed)} queries failed (for example {failed[0]["why"]}). They are not marked done: run the '
              f'same command again to retry them.')
    print()
    print(f'{"search":<28}{"queries":>9}{"credits":>9}{"new kept":>10}{"new per credit":>16}')
    for r in summary['per_search']:
        print(f'{r["search"][:27]:<28}{r["queries"]:>9,}{r["credits"]:>9,}{r["new_kept"]:>10,}{r["new_per_credit"]:>16.3f}')
    if stop_msg:
        sys.exit('\nSTOPPED: ' + stop_msg)


if __name__ == '__main__':
    main()
