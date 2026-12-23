# Competition Format - Universal (CFU)

One way to write down what happened in any sporting competition.

A football play, a cricket ball, a volleyball rally, a biathlon shooting stage, a sumo bout, a chess move and a racing lap
all fit the same twelve kinds of record with the same columns. What differs from sport to sport is the vocabulary: which
action types exist, what the units are, what a stat is called. Each sport's vocabulary is in a short YAML file, its
**profile**. So one reader, one database and one set of queries work for every sport.

**Status: 0.2, a draft.** It works, and things may still change ([what may change](#status)). Comments are the point of
publishing it now.

This repository holds the format only: the spec, the profiles, JSON Schemas, small examples and the tools that check files.
It holds no sports data. Every team, person and number in the examples is invented.

> **Not the football union.** CFU is also the Caribbean Football Union. This format has nothing to do with it.

## Five minutes

You need Python 3.10 or newer.

```sh
git clone https://github.com/shitrus/competition-format-universal
cd competition-format-universal
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

Here is a football match, Harbour Town 2, Hill City 1, from
[`examples/first-match.json`](examples/first-match.json), cut down to the columns that matter:

```jsonc
{
 "cfu": "0.2",
 "profile": "association-football",          // which vocabulary applies
 "events":       [{"event_id": "EDEM0F1RST0", "kind": "game", "status": "final", "date": "2030-05-04"}],
 "teams":        [{"team_id": "TDEM0F101", "kind": "team", "name": "Harbour Town"},
                  {"team_id": "TDEM0F102", "kind": "team", "name": "Hill City"}],
 "participants": [{"participant_id": "EDEM0F1RST0/p1", "slot": 1, "side": "home", "role": "competitor", "team_id": "TDEM0F101"},
                  {"participant_id": "EDEM0F1RST0/p2", "slot": 2, "side": "away", "role": "competitor", "team_id": "TDEM0F102"}],
 "results":      [{"participant_id": "EDEM0F1RST0/p1", "slot": 1, "status": "win",  "score": 2},
                  {"participant_id": "EDEM0F1RST0/p2", "slot": 2, "status": "loss", "score": 1}]
}
```

This is a **bundle**: one JSON object with a list per record type. In the real file every row also says which `source` it came
from. Check it:

```sh
python3 tools/validate.py examples/first-match.json
```

```text
OK  profiles/*.yaml  (0 errors, 0 warnings)
OK  examples/first-match.json  (0 errors, 0 warnings)
```

Now change `"status": "win"` to `"status": "won"` in the file and run it again:

```text
FAIL  examples/first-match.json  (1 errors, 0 warnings)
   error: schema at /results/0/status: 'won' is not one of ['win', 'loss', 'draw', …]
```

To add half-time scores you would add two `segments` of kind `half` and a result per team on each. Goals would be `actions` of
type `shot` with the outcome `scored`. Players would be more `participants`. A swimming final has the same shape, with eight
participants and a `rank` and a time on each result.

A whole season can travel as one file, a **package**: a zip of Parquet tables and a manifest, named `.cfu`. There is a
small one here:

```sh
python3 tools/check_package.py examples/packages/demo-hockey-2030-31.cfu
```

```python
import zipfile
import pyarrow.parquet as pq

package = zipfile.ZipFile("examples/packages/demo-hockey-2030-31.cfu")
events = pq.read_table(package.open("demo-hockey-2030-31/tables/event.parquet"))
print(events.select(["date", "kind", "name", "status"]).to_pylist())
```

## The twelve records

| Record | One row is |
|---|---|
| `competition` | a league, cup or tour |
| `event` | a season, round, game, race or bout; events form a tree |
| `segment` | an ordered part of one event: quarter, set, over, lap, leg |
| `participant` | a side, entrant, player, coach, official or judge in one event |
| `result` | an outcome for one participant, in the whole event or in one segment |
| `action` | something that happened, in order: play, pitch, touch, shot, move |
| `stat` | one counted number for one person or team |
| `sample` | one reading of a measured stream: car telemetry, tracking |
| `person`, `team`, `venue` | who and where, once each across all sports |
| `crosswalk` | "this source calls that person X": source ids tied to shared ids |

A few rules do most of the work:

- **Same columns for every sport.** Anything truly sport-specific goes in one `detail` field with keys the profile lists.
- **Native units.** Yards in American football, metres in athletics. Nothing is converted.
- **Every row names its source**, and source ids are never thrown away, so several sources can describe one game side by side.
- **Partial is fine.** A bare result is level 1; full play-by-play is level 4. Each event says how far it got.

## Using it in your project

1. Read [SPEC.md](SPEC.md), sections 2 to 5. The rest is reference.
2. Pick the profile for your sport from [`profiles/`](profiles/). Something missing? Use a key that starts with
   `x_yoursource_`; the validator accepts it with a warning. Then tell us.
3. Make ids. An event id is `E` and ten random characters; `P` and nine for people, `T` and eight for teams, `V` and eight for
   venues:

   ```python
   import secrets
   event_id = "E" + "".join(secrets.choice("0123456789ABCDEFGHJKMNPQRSTVWXYZ") for _ in range(10))
   ```

4. Write bundles and run `tools/validate.py` on them. For JSON Lines or Parquet, use the same column names.
5. For a season as one file, start from [`tools/make_package.py`](tools/make_package.py).

There are 19 sport profiles. American and association football, basketball, baseball, cricket, volleyball, ice hockey, tennis
and motorsport are the most worked out. Others, such as judo and swimming, cover results and little more.

## Is this the right format for you?

Often something else is better. If you only work with football tracking and event data, use
[kloppy](https://kloppy.pysport.org/). If you want ball-by-ball cricket, [Cricsheet](https://cricsheet.org/) has a clear format
and the data too. If you publish sports news as linked data, look at [IPTC Sport Schema](https://sportschema.org/). CFU is for
keeping many sports, from many sources, in one place. [docs/comparison.md](docs/comparison.md) goes through the differences.

## Status

Version 0.2. The twelve record types and the ids have held up across the sports listed here, but nobody outside this project
has tried them yet.

- **Unlikely to change:** the twelve record types, the form of the ids, one `detail` field, native units.
- **May change before 1.0:** column names, vocabulary values, the thin profiles, the package manifest, the file ending `.cfu`,
  and possibly the short name, because of the clash above.
- **How you will know:** every change is in [CHANGELOG.md](CHANGELOG.md), with what to do about it. Files record the version
  they were written with. Pin a release tag.
- Known gaps are listed in [SPEC.md, section 15](SPEC.md#15-known-gaps).

## Comments

Open an issue. The most useful ones say "my sport does this, and I cannot write it down", with a real case.
[CONTRIBUTING.md](CONTRIBUTING.md) says what makes a change easy to accept.

## Licence

| What | Licence |
|---|---|
| Spec and documentation (`*.md`) | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| Schemas, profiles and tools (`schema/`, `profiles/`, `tools/`, everything else) | [Apache 2.0](LICENSE) |
| Examples (`examples/`) | [CC0 1.0](LICENSES/CC0-1.0.txt) |

Your own data is yours: writing it in this format puts none of these licences on it.
