# TikTok Following List

<p align="center">
  <a href="https://www.scrapingbee.com/">
    <img src="assets/banner.webp" alt="tiktok-following-list" />
  </a>
</p>

[![checks](https://github.com/ScrapingBee/tiktok-following-list/workflows/checks/badge.svg)](https://github.com/ScrapingBee/tiktok-following-list/actions)
[![license](https://img.shields.io/github/license/ScrapingBee/tiktok-following-list.svg)](LICENSE)

People who search for a [TikTok following list viewer](https://www.scrapingbee.com/scrapers/tiktok-follower/) usually want one of three things: the names an account follows, the size of that list, or a warning when the list changes. This repo tests each of the three against the page TikTok serves to a visitor who is not signed in, and ships code only for the parts that page really answers.

The short version, measured on 2026-12-22 through ScrapingBee:

| The search | What a signed out page gives | In this repo |
|---|---|---|
| a viewer for the names | nothing, the list did not open in our test | documented, not scraped |
| the size of the list | exact `followingCount` and `followerCount` | `tiktok_follow_client.py`, 1 credit |
| a checker for changes | the same numbers, read again later | `tiktok_following_checker.py` |

## One page, two places to read the numbers

`https://www.tiktok.com/@<username>` fetched with `render_js=false` came back as roughly 405 to 410 KB of HTML. The profile lives in a single script tag:

```html
<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">
```

Under `__DEFAULT_SCOPE__["webapp.user-detail"].userInfo` there are two stats objects. For @nasa:

```json
"stats":   {"followerCount": 2700000,   "followingCount": 23,   "heartCount": 13600000,   "videoCount": 76,   "friendCount": 17}
"statsV2": {"followerCount": "2741445", "followingCount": "23", "heartCount": "13619170", "videoCount": "76", "friendCount": "17"}
```

`stats` rounds large values and sends integers. `statsV2` keeps every digit and sends strings. The code reads `statsV2` first and falls back to `stats`.

The `user` object next to them carries the flags worth storing with each reading:

```json
{"uniqueId": "nasa", "nickname": "NASA", "verified": true, "privateAccount": false, "followingVisibility": 1}
```

TikTok does not document `followingVisibility` or `friendCount` on the page. Across ten brand accounts `followingVisibility` was 1 for seven and 2 for three (Duolingo, Netflix, ESPN), and `friendCount` was always at or below `followingCount`. The client saves both untouched and makes no claim about their meaning.

When the same page is rendered in a browser (`render_js=true`, 5 credits) the numbers appear in the DOM too, shortened for display:

```html
<h3 class="css-xbk53b-7937d88b--H3CountInfos eukmlj11">
  <div class="css-1roadr0-7937d88b--DivNumber eukmlj12">
    <strong title="Following" data-e2e="following-count">23</strong>
    <span data-e2e="following" class="css-1q0uajd-7937d88b--SpanUnit eukmlj13">Following</span>
  </div>
  <div class="css-1roadr0-7937d88b--DivNumber eukmlj12">
    <strong title="Followers" data-e2e="followers-count">2.7M</strong>
    <span data-e2e="followers" class="css-1q0uajd-7937d88b--SpanUnit eukmlj13">Followers</span>
  </div>
</h3>
```

The `data-e2e` attributes are stable hooks. The `css-...` class names are generated and will change. If you only have rendered HTML, these `extract_rules` return the display values:

```json
{
  "following": "[data-e2e='following-count']",
  "followers": "[data-e2e='followers-count']"
}
```

That gives `2.7M` where the JSON gives `2741445`, at five times the price, so every script here uses the raw page.

## Search 1: a viewer for the names

The Following number on a profile looks like a link to the list, so we clicked it as a visitor with no account, using a ScrapingBee `js_scenario` that waits for the counter, clicks it and waits three seconds:

```json
{
  "strict": false,
  "instructions": [
    {"wait_for": "[data-e2e=\"following-count\"]"},
    {"click": "[data-e2e=\"following-count\"]"},
    {"wait": 3000}
  ]
}
```

Two runs on @nasa, one returning HTML and one returning a screenshot. Neither produced a list. No dialog was added to the DOM, no new `data-e2e` hooks appeared, and the screenshot showed the same header with `23 Following`, a red Log in button in the sidebar and nothing else.

So the names are not part of the public page, and this repo stops there. It does not sign in, it does not call the endpoints the TikTok app uses for that list, and it does not try other routes to it. ScrapingBee's terms prohibit scraping behind a login. If your project needs the names for accounts you manage, check TikTok's own developer documentation for what it offers.

## Search 2: the TikTok following list as a number

[`examples/tiktok_follow_client.py`](examples/tiktok_follow_client.py) turns usernames into rows. The request is the plain HTML API call from the [documentation](https://www.scrapingbee.com/documentation/), with the key in the `Authorization` header:

```python
API = "https://app.scrapingbee.com/api/v1"

def get(self, url: str, premium: bool = False) -> tuple[int, str, int]:
    params = {"url": url, "render_js": "false"}
    if premium:
        params["premium_proxy"] = "true"
    req = urllib.request.Request(
        API + "?" + urllib.parse.urlencode(params),
        headers={"Authorization": "Bearer " + self.api_key},
    )
    ...
    cost = int(headers.get("spb-cost") or 0)
```

Parsing is a regex for the script tag and a `json.loads`:

```python
DATA_RE = re.compile(
    r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S
)

def user_detail(html: str) -> dict | None:
    match = DATA_RE.search(html)
    if not match:
        return None          # no data script: a challenge page, retry
    scope = json.loads(match.group(1))["__DEFAULT_SCOPE__"]
    return scope.get("webapp.user-detail")
```

The `None` branch matters. 6 of our 47 one credit requests answered HTTP 200 with a page that had no data script at all. ScrapingBee bills a 200, so the script decides from the content and asks again, up to three times. Every one of the six succeeded on a later try.

Run it:

```bash
export SCRAPINGBEE_API_KEY=...
python examples/tiktok_follow_client.py --file usernames.txt --csv follows.csv --json follows.json
```

Output from the run on ten organisation accounts plus one made up handle:

```
@thishandledoesnotexist20261222 unavailable  tries 1  credits 1
@tiktok           following      2  followers   98,157,695  ratio 49,078,847.5  tries 1  credits 1
@nasa             following     23  followers    2,741,456  ratio    119,193.7  tries 1  credits 1
@duolingo         following    318  followers   18,741,473  ratio     58,935.4  tries 1  credits 1
@natgeo           following     62  followers    9,742,507  ratio    157,137.2  tries 2  credits 2
@netflix          following    460  followers   54,621,178  ratio    118,741.7  tries 1  credits 1
@espn             following    742  followers   62,539,794  ratio     84,285.4  tries 1  credits 1
@nba              following    270  followers   27,629,630  ratio    102,332.0  tries 1  credits 1
@redbull          following    542  followers   24,535,494  ratio     45,268.4  tries 1  credits 1
@unicef           following     92  followers      626,648  ratio      6,811.4  tries 2  credits 2
@who              following     29  followers    4,582,045  ratio    158,001.6  tries 1  credits 1
11 usernames, 10 read, 13 credits
```

`ratio` is followers divided by following. The CSV keeps one row per username:

```
username,status,nickname,verified,private,following,followers,friends,following_visibility,videos,ratio,checked_at,attempts,credits
tiktok,ok,TikTok,True,False,2,98157695,2,1,1529,49078847.5,2026-12-22T13:23:15Z,1,1
nasa,ok,NASA,True,False,23,2741456,17,1,76,119193.7,2026-12-22T13:23:18Z,1,1
```

A handle with no profile still returns the script, minus `userInfo`. Ours came back three times as:

```json
{"statusCode": 10221, "statusMsg": "user banned", "needFix": false}
```

That message appeared for a handle we invented, so the client does not repeat it. It labels the row `unavailable` and moves on.

## Search 3: a TikTok following checker that keeps history

A single reading says little. [`examples/tiktok_following_checker.py`](examples/tiktok_following_checker.py) appends each reading to a CSV file and prints the difference from the previous row for that username:

```python
previous = last_rows(args.history)          # newest stored row per username
for name in names:
    stats = fetch_stats(bee, name)
    old = previous.get(stats.username, {})
    d_following = delta(stats.following, old.get("following"))
    d_followers = delta(stats.followers, old.get("followers"))
    ...
    if args.alert_following and d_following is not None and abs(d_following) >= args.alert_following:
        alerts.append(f"@{stats.username} following moved {d_following:+,}")
```

With `--alert-following 1` the process exits with code 2 when any following count moved, which is enough for cron, GitHub Actions or n8n to send a message.

```bash
python examples/tiktok_following_checker.py --file usernames.txt --history history.csv --alert-following 1
```

Second run, about two and a half minutes after the first:

```
@tiktok           following      2 (+0)  followers   98,170,634 (+11,002)  since 2026-12-22T13:28:10Z
@nasa             following     23 (+0)  followers    2,741,482 (+22)  since 2026-12-22T13:28:11Z
@duolingo         following    318 (+0)  followers   18,739,417 (-2,081)  since 2026-12-22T13:28:13Z
@natgeo           following     62 (+0)  followers    9,742,517 (+594)  since 2026-12-22T13:28:16Z
@netflix          following    460 (+0)  followers   54,623,842 (-185,567)  since 2026-12-22T13:28:17Z
@espn             following    742 (+0)  followers   62,544,336 (+4,470)  since 2026-12-22T13:28:18Z
@nba              following    270 (+0)  followers   27,629,680 (+293)  since 2026-12-22T13:28:21Z
@redbull          following    542 (+0)  followers   24,535,782 (+98)  since 2026-12-22T13:28:23Z
@unicef           following     92 (+0)  followers      626,651 (+4)  since 2026-12-22T13:28:24Z
@who              following     29 (+0)  followers    4,581,871 (-180)  since 2026-12-22T13:28:26Z
10 rows appended to history.csv, 10 credits
```

Two things to take from it.

**Follower totals are noisy.** Netflix did not lose 185,567 followers in 150 seconds. Three reads of that profile within ten minutes gave 54,621,178, then 54,809,409, then 54,623,842. Different requests appear to be answered from copies of the counter that are not in sync. Treat one follower reading as accurate to a fraction of a percent, and compare daily medians, not single pairs.

**Following totals held still.** All ten accounts returned the same `followingCount` on every read, three reads each. That is why the alert flag watches following only: a move of 1 there is a real event, while a move of 1 in followers is nothing.

What the checker cannot tell you is which account was added or dropped. A count that stays at 318 can also hide one follow and one unfollow between two runs. The numbers are all the public page has.

## Node.js version

[`examples/tiktok_following.js`](examples/tiktok_following.js) does the single reading in Node 18+ with the built in `fetch`, and prints one JSON line per username:

```bash
node examples/tiktok_following.js nasa duolingo
```

```
{"username":"nasa","status":"ok","attempts":1,"credits":1,"nickname":"NASA","verified":true,"following":23,"followers":2741448,"friends":17,"followingVisibility":1}
{"username":"duolingo","status":"ok","attempts":1,"credits":1,"nickname":"Duolingo","verified":true,"following":318,"followers":18741474,"friends":248,"followingVisibility":2}
```

## Which ScrapingBee tier is needed

Tested upward from the cheapest, on @nasa:

| Request | `spb-cost` | Result |
|---|---|---|
| classic proxy, `render_js=false` | 1 | full JSON, exact counts. 41 of 47 requests returned the profile |
| classic proxy, `render_js=true` | 5 | same profile, counts shortened in the DOM (`2.7M`) |
| `premium_proxy=true`, `render_js=false` | 10 | full JSON, one request, worked |
| `stealth_proxy=true` | 75 | not tested, nothing above needed it |

The whole test, including the click experiments and both checker runs, used about 72 credits. A daily check of 100 accounts is 100 credits a day plus retries. New accounts start with 1,000 free credits, and plan sizes are on the [pricing page](https://www.scrapingbee.com/pricing/).

`--premium-fallback` on the client adds one premium attempt after three classic tries fail. We never needed it in this run.

## What robots.txt says

Fetched from `https://www.tiktok.com/robots.txt` before anything else. The group for all user agents:

```
User-agent: *
Allow: /foryou
Allow: /discover
...
Disallow: /inapp
Disallow: /auth
Disallow: /embed/@
Disallow: /search/user?q=
Disallow: /search?
```

Profile paths (`/@username`) are not disallowed there. The scripts request only that path. They never touch `/search`, `/auth` or `/embed/@`. The same file blocks a list of named AI crawlers from the whole site, so check that your own use of the data is consistent with TikTok's terms before you build on it.

## Scope and privacy

- Public profile pages only, one request per username, no account and no cookies.
- Private accounts were not part of the test. The client stores the `privateAccount` flag from the page and does nothing more with such a profile.
- The examples use organisation accounts on purpose. Follow counts of an individual are personal data in the EU and UK even when the profile is public. Have a reason to keep them and delete what you do not need.
- This is not legal advice.

## Related ScrapingBee pages

[TikTok scraper API](https://www.scrapingbee.com/scrapers/tiktok-api/), [TikTok search API](https://www.scrapingbee.com/scrapers/tiktok-search-api/), [TikTok email scraper](https://www.scrapingbee.com/scrapers/tiktok-email-scraper-api/), [Snapchat scraper API](https://www.scrapingbee.com/scrapers/snapchat-scraper-api/), [Twitch API](https://www.scrapingbee.com/scrapers/twitch-api/), [social media API](https://www.scrapingbee.com/scrapers/social-media-api/).

Docs: [HTML API parameters](https://www.scrapingbee.com/documentation/), [JavaScript scenario](https://www.scrapingbee.com/documentation/js-scenario/), [data extraction rules](https://www.scrapingbee.com/documentation/data-extraction/).

## FAQ

**Is there a TikTok following list viewer that works without an account?**
Not for the names. In our test the public profile page showed how many accounts a profile follows and never opened the list itself. Tools that promise the names either need a signed in session or are guessing.

**How do I get the size of a TikTok following list by username?**
Fetch `tiktok.com/@username` with `render_js=false` and read `statsV2.followingCount` from the `__UNIVERSAL_DATA_FOR_REHYDRATION__` script. Through ScrapingBee that is 1 credit.

**How does a TikTok following checker know something changed?**
It stores the count with a timestamp and compares the next reading against it. It can report that the number moved. It cannot name the account behind the change.

**Why does the follower count differ between two requests a minute apart?**
The counter is served from copies that are not always in sync. We saw one profile swing by about 0.3 percent within ten minutes. The following count did not move in any of our reads.

**Why do some requests come back without any profile data?**
About one in eight of ours returned a 200 page with no data script. Check for the script and retry. Do not trust the status code.

## License

MIT. See [LICENSE](LICENSE).
