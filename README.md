# F1 BoxBox

How often does the undercut work in F1? This downloads lap times for every Grand Prix since 2023, finds each time a team tried it, and puts the results on a [web page](site/index.html).

## What I found

I ended up with 300 attempts from 86 races. 37% of them worked.

It mostly comes down to the gap. From less than a second back it worked 72% of the time, and from more than three seconds back, 11%. It also matters how quickly the other car reacts. If they pitted on the very next lap it worked 23% of the time, and if they stayed out three laps or more, 57%.

| Gap before the stop | Attempts | Worked | 95% interval |
|---|---|---|---|
| 0–1 s | 60 | 72% | 59–81% |
| 1–2 s | 77 | 49% | 38–60% |
| 2–3 s | 67 | 28% | 19–40% |
| 3–4 s | 51 | 14% | 7–26% |
| 4–5 s | 45 | 9% | 4–21% |

## How it works

```
OpenF1 API  ->  data/raw (JSON)  ->  DuckDB  ->  SQL models  ->  data checks  ->  JSON  ->  web page
            extract                 load       sql/staging      sql/checks       export
                                               sql/marts
```

- [`client.py`](src/boxbox/client.py) talks to the API. The free tier allows 30 requests a minute, so it paces itself and retries when a request fails.
- [`extract.py`](src/boxbox/extract.py) saves each finished race to disk, so nothing gets downloaded twice.
- [`30_fct_undercuts.sql`](sql/marts/30_fct_undercuts.sql) is where the attempts are found. The other models work out the running order and the safety car periods it needs.
- [`sql/checks`](sql/checks) has queries that should return nothing. If one does return something, the run stops and the page keeps the old data.
- [`flow.py`](src/boxbox/flow.py) ties it together with Prefect and can run it every week.

## What counts

It's an attempt if a car less than 5 seconds behind another pits first, and the one in front comes in within the next five laps. If the first car is ahead after both have done their out-laps, it worked.

I don't count attempts spoiled by a safety car, a red flag, wet tyres, a repair or an incident, or ones between team-mates. They're still in the table with the reason next to them.

The gap between two cars is the time between them crossing the line on the same lap. Some of OpenF1's timestamps are out by many seconds, so [`12_stg_laps.sql`](sql/staging/12_stg_laps.sql) works out each crossing three ways and takes the median.

## Things to know

- Teams go for the undercut when they think it'll work, and the car in front often pits early to cover it. These numbers say what happened. They aren't the odds for any given car.
- Split by track, some of the samples are tiny. Tracks with fewer than 5 attempts aren't shown, and the 95% ranges are under "How I counted" on the page.
- Slow stops and short penalties are included. Without the attempts where one car lost more than 3 seconds to the other in the pits, the overall figure is 36.4%.
- If a car gets past on track while the stops are happening, that counts as working too.
- Seven of the 93 races are missing. OpenF1 has no pit stops for the first six of 2023, and nearly half the laps from Miami 2025 aren't there.

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"

python -m http.server -d site     # the page, at http://localhost:8000
boxbox run                        # fetch new races and rebuild
boxbox run --offline              # rebuild from data/raw without the API
pytest
```

To refresh every Monday at 06:00 UTC, start a Prefect server and the schedule in two terminals:

```bash
prefect server start

prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api    # once
boxbox schedule
```

The first full `boxbox run` takes about 20 minutes because of the API's rate limit. Later runs only fetch new races.

## Data

The timing data comes from [OpenF1](https://openf1.org). This is a personal project and has nothing to do with Formula 1 or OpenF1.

The page uses the [Geist](https://github.com/vercel/geist-font) typeface, included under the [SIL Open Font License](site/Geist-OFL.txt).
