# Connecting PROTEUS to the leaderboard aggregator

[`kaggle-leaderboard-aggregator`](https://github.com/yassermessahli/kaggle-leaderboard-aggregator) builds a global
ranking from several competitions. PROTEUS exposes its ranking in the same shape the aggregator already reads from
Kaggle, behind an API key, so PROTEUS can be one more "competition" in it.

## 1. The endpoint

```
GET {PROTEUS_URL}/api/external/leaderboard
Header: X-API-Key: <key>            (or  Authorization: Bearer <key>)
Query:  format=kaggle               (optional; default is a JSON object)
```

`format=kaggle` returns a bare list, rows sorted by rank, every value a string except `rank`:

```json
[
  {"rank": 1, "teamId": "9e2040c2…", "teamName": "Outliers", "submissionDate": "2026-12-04T10:21:33+00:00", "score": "400"},
  {"rank": 2, "teamId": "…", "teamName": "Relax", "submissionDate": "…", "score": "300"}
]
```

The default format adds `flags`, `flagsTotal`, `messagesUsed` and `status`:

```json
{"competition": "PROTEUS", "entries": [{"rank": 1, "teamId": "…", "teamName": "Outliers", "submissionDate": "…",
  "score": 400, "flags": 4, "flagsTotal": 6, "messagesUsed": 17, "status": "active"}]}
```

- `score` is 100 per finding minus hint costs. Ties are broken by fewer messages used, then by who finished first.
- `submissionDate` is the time of the team's last flag (or the team's creation if it has none yet).
- Wrong or missing key: `401`. Too many wrong keys from one address: `429`. Limit: 120 requests a minute per key.

## 2. The API key

Organizers create keys on `/admin`, panel **API keys for outside dashboards**. The key is shown once; only a hash is
stored. A key can be revoked there and stops working immediately. Keys can read the ranking and nothing else.

## 3. Using it in the aggregator

The aggregator's `app/leaderboard.py` asks the Kaggle API for each competition. Add PROTEUS as a source (needs
`requests` in `requirements.txt`):

```python
import os
import requests

PROTEUS_URL = os.environ["PROTEUS_URL"]        # for example http://173.249.63.176:3010
PROTEUS_KEY = os.environ["PROTEUS_API_KEY"]    # the key from /admin

def fetch_proteus() -> list[dict]:
    r = requests.get(f"{PROTEUS_URL}/api/external/leaderboard", params={"format": "kaggle"},
                     headers={"X-API-Key": PROTEUS_KEY}, timeout=10)
    r.raise_for_status()
    return r.json()
```

and in `LeaderboardManager.fetch_competition_leaderboard`, before the Kaggle call:

```python
if competition == "proteus":
    return fetch_proteus()
```

Then add `"proteus"` to `competitions` in `config.py` with its weight, and list the PROTEUS team names in `teams`.
Team names must match exactly (the aggregator matches on `teamName`).

Two things to know about the aggregator itself:
- `fetch_competition_leaderboard` is wrapped in `lru_cache` and also stores results in `_competition_cache`, so a
  result is fetched once per process and never refreshed. For a live ranking, expire the cache (for example drop the
  cached value after 15 to 30 seconds, or call `fetch_competition_leaderboard.cache_clear()` on a timer).
- A team missing from a competition gets rank `len(results) + 1`, so a PROTEUS team that has not played yet ranks last
  there. A team's PROTEUS rank counts as soon as the team exists, so create all teams before the event.

## 4. Safety

- Use HTTPS if the dashboard runs anywhere other than the same machine: the key travels in a header.
- Keep the key out of the aggregator's repository (an environment variable, not `config.py`).
- If a key leaks, revoke it on `/admin` and create a new one.
