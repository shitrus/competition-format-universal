# CFU and other open formats

Checked in December 2026. If something here is wrong or unfair, please open an issue.

| | Covers | Form | Depth | Its licence |
|---|---|---|---|---|
| **CFU** (this) | any sport, many sources together | JSON, JSON Lines, Parquet | results to play-by-play and telemetry | CC BY 4.0, Apache 2.0, CC0 |
| [kloppy](https://kloppy.pysport.org/) | football (soccer) | a Python library with its own model | event and tracking data | BSD 3-Clause |
| [SPADL](https://socceraction.readthedocs.io/en/latest/documentation/spadl/spadl.html) | football (soccer) | a table of actions, in the `socceraction` library | on-the-ball actions | MIT (library) |
| [Common Data Format](https://arxiv.org/abs/2505.15820) | football (soccer) | JSON, JSON Lines | match sheet, events, tracking, video, match metadata | none found for the schema; the paper is CC BY 4.0 |
| [Cricsheet JSON](https://cricsheet.org/format/json/) | cricket | one JSON file per match | ball by ball | data under ODC-BY; see its [licensing page](https://cricsheet.org/licensing/) |
| [IPTC Sport Schema](https://sportschema.org/) | any sport | RDF (Turtle, JSON-LD) with an ontology | schedules, results, statistics, some play-by-play | CC BY 4.0 |
| [TODS](https://github.com/CourtHive/competition-factory) | tennis first, other draw-based sports | JSON documents | entries, draws, schedules, results | MIT (library) |

## kloppy and SPADL

kloppy reads the files of many football data vendors and gives you one model in Python, with coordinate systems converted for
you. SPADL describes each on-the-ball action with a small fixed set of attributes, made for valuing actions. Both are mature
and widely used, and both do football far better than CFU does: CFU does not read vendor files, does not convert
coordinates and has no models. CFU adds other sports, the season around the match, and ids for people and teams across
sources. A converter from either into CFU's `action` rows would be welcome; none exists yet.

## Common Data Format (football)

Written by a group of football researchers and analysts. It says exactly what a football
data provider should deliver, in which units and which coordinates, and it has its own
[validator](https://github.com/unravelsports/common-data-format-validator). For exchanging football match data, prefer it. It
converts everything to metric units and one pitch frame; CFU keeps each source's native units and says in the profile what
they are.

## Cricsheet JSON

Cricsheet has published ball-by-ball cricket for years in a format that is documented, stable and easy to read. A match is one
file with nested innings, overs and deliveries, and a register gives each person an id. CFU flattens the same facts
into rows so that they can sit next to other sports. For cricket alone, that is extra work for nothing.

## IPTC Sport Schema

The closest in purpose: any sport, by the body behind the news industry's standards, and the successor to SportsML. It is an
ontology, meant for linked data and SPARQL, with extra vocabulary for about ten sports. It is backed by an organization and it
fits publishing and exchange between media companies. CFU is plain tables, meant for SQL and data frames, and goes deeper
into single actions, segments and where each row came from. Turning CFU results into Sport Schema looks possible; nobody has
written it.

## TODS

Made for running tournaments: entries, draws, formats, scheduling. CFU only records what happened, so it has no notion of how a
draw is made.

## What CFU does not try to do

- fetch or supply data
- say whether you may use a source's data
- replace a sport's own notation (PGN, scouting codes): keep the original file and point to it
- describe live updates: rows say what is known now, not how it changed during the game
