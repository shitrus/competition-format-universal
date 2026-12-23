# Competition Format - Universal (CFU), version 0.2

Status: draft (0.x). Things may still change; section 14 says how. New here? Start with the [README](README.md).

CFU is one way to write down what happened in any sporting competition, for keeping. Every sport uses the
same twelve record types with the same columns. A football play, a cricket ball, a volleyball rally, a
biathlon shooting stage, a sumo bout, a chess move and an F1 lap are all rows in the same tables. What
differs between sports is only:

1. **Vocabulary**: the allowed values for segment kinds, action types, stat names, result kinds, positions
   and so on. Each sport's **profile** lists them.
2. **One `detail` field** on the records that need it, holding typed key/value pairs whose allowed keys the
   profile also lists.

A profile is vocabulary, validation rules and documentation. **A profile never adds a table or a column.**

Files in this repository:

| Path | What |
|---|---|
| `SPEC.md` | this document: the model, the rules, worked examples, queries |
| `profiles/*.yaml` | one file per profile: `core.yaml`, six family profiles, nineteen sport profiles |
| `schema/*.json` | JSON Schema (draft 2020-12) for each record type, the shared definitions, the bundle, the package manifest and the profile file format |
| `examples/*.json` | the worked examples in section 10 as JSON bundles, all invented; `tools/validate.py` checks them |
| `examples/packages/` | one small invented season as a package (section 12.3) |
| `tools/validate.py` | validates a bundle against the schemas and its profile's vocabulary |
| `tools/check_package.py` | checks a package, as a folder or a `.cfu` |
| `tools/make_package.py` | writes a package from a bundle that holds one whole season |
| `tools/make_schemas.py` | regenerates `schema/*.json` from the column tables (keep it in step with section 5) |

Words used below: a **source** is wherever a row came from (a league's site, a published dataset, a scorer's file). An
**archive** is any collection kept in this format. An **importer** is the program that turns a source's files into rows.

---

## 1. Principles

1. **Same shape for every sport.** Twelve record types, fixed columns. New sports add vocabulary, not tables.
2. **People are global.** One person record per human across every sport, source and role (athlete, coach,
   official, judge). A two-sport athlete, or a player who became a coach, is one person.
3. **Organizations are global too.** A school or club is one team record of kind `organization`; its
   per-sport, per-gender teams point to it.
4. **Source ids are never lost.** Every row says which source it came from and that source's own id. The
   crosswalk links every source id to one shared id.
5. **Every row can be traced.** An imported row names the raw file it came from by sha256, so an archive that keeps its
   raw files can always rebuild its data (section 13).
6. **Nothing is deleted.** Canceled games, duplicate people and merged teams become tombstones that point to
   their successor.
7. **Facts first, models labelled.** Scores, times, plays and counts are facts. Model outputs (expected
   points, win probability, expected goals) are allowed as stats or detail keys, but the stat dictionary marks
   them `derived` and names the model.
8. **Units are explicit.** Every numeric field has one unit, fixed by the spec or declared in the profile.
9. **Vocabulary is governed.** Values are added; from version 1.0 on they are never renamed or removed, and retired
   values are marked deprecated.
10. **You always know whose data it is.** Every row has a `source`. What that source allows is for you to check
    (section 13).

---

## 2. The model in one picture

```
competition (nfl, ibu-cup, ozumo, olympics-winter …)
  └─ event  (a tree: season → phase/group/round/day → game | match | race | bout | heat | session …)
       ├─ segment      ordered units inside one event: quarter, inning, over, set, game, lap, leg,
       │               shooting stage, drive, run …  (segments can nest: innings → over; set → game)
       ├─ participant  one row per side or entrant, and one per person on a side (lineups, relay legs,
       │               coaches, officials, judges).  Points at person and/or team.
       ├─ result       per participant per event, or per participant per segment
       │               (final score, rank, time; linescores, set scores, splits, lap times, misses)
       ├─ action       the play log: play, ball, pitch, rally touch, shot, move, pit stop …
       ├─ sample       measured streams: car telemetry, player and ball tracking, heart rate …
       └─ stat         long-format numbers: box scores, season totals, any counted thing

person   team (organization │ team │ nation │ pair │ crew │ selection)   venue
crosswalk: every source id ↔ one shared id, with method and confidence
```

### 2.1 Three rules that decide where things go

**Event or segment?** If a unit has its own set of participants (a heat, a bout, a match in a bracket, a
game in a season), it is a **child event**. If the same participants carry on through it (quarters, sets,
innings, laps, legs, shooting stages, golf rounds, alpine runs), it is a **segment**. Elimination inside a
continuing unit (a golf cut, a qualifying knockout) stays a segment; the eliminated participant gets result
status `cut` or `eliminated`.

**Result, stat or action?**
- A **result** is an outcome that ranks or decides: score, time, distance, points, win/loss, rank, medal.
  Results exist for the whole event (`segment_id` empty) and per segment (linescores, set scores, splits).
- A **stat** is a counted or measured number that does not by itself decide the outcome: rebounds, passing
  yards, aces, shots on target, time on ice.
- An **action** is something that happened at a moment, in order: a play, a ball, a pitch, a touch, a move.
- A **sample** is a reading from an instrument at a regular rate: a car's speed, a player's position. Nothing
  "happened"; the value was measured.

**Judge or official?** A **judge** gives scores, so a judge is part of how the result is made: a diving or
gymnastics judge, a boxing scorecard judge, a ski-jumping style judge. An **official** runs the competition and
rules on taking part in it: a referee, umpire, starter, line judge. Both are people and both are participants, with
different roles. A judge's marks are results that point at the judge (section 5.5).

**Every sport keeps its own units.** Yards in American football, metres in athletics, feet in baseball. The profile
says which. Nothing is converted on the way in, and no metric copy is stored.

**Season-level facts live on the season event.** A competition's season is itself an event (kind
`season`). Season rosters are participants of that event; standings are its results; season totals are its
stats. Conferences, divisions and pools are `group` events under the season. So standings, medal tables,
season stats and memberships need no extra record types.

---

## 3. Base columns

Every record type carries these columns. For the global entity types (person, team, venue) the sport and
season columns are usually empty, because the entity is not tied to one sport or season.

| Column | Type | Required | Meaning |
|---|---|---|---|
| `sport` | string | yes on competition-scoped rows | profile sport id: `american-football`, `cricket`, `biathlon` … Empty on organization, person and venue rows, and on multi-sport competitions |
| `competition` | string | yes on competition-scoped rows | competition id (a readable slug, section 4) |
| `season` | string | yes on competition-scoped rows | the competition's own season label, normalized to `YYYY` or `YYYY-YY` (`2024`, `2025-26`) |
| `date` | date | yes on events and their children | local calendar date of the event's start at its venue |
| `gender` | string | yes on competition-scoped rows | `men`, `women`, `mixed`, `open` |
| `source` | string | yes | short id of the source, chosen by whoever keeps the archive (`cricsheet`, `lichess`, `my-league-site`). `cfu` is reserved for rows an archive creates itself, such as merged people |
| `source_id` | string | when the source has one | the source's own id for the thing this row describes (game id, play id, athlete id) |
| `data_version` | integer | yes | starts at 1; goes up by one each time a rebuild changes this row's content |
| `raw_sha256` | string | yes for imported rows | sha256 of the raw file the row was built from. Empty only for rows made by hand or derived from other curated rows |
| `importer` | string | yes | name and version of the program that wrote the row, e.g. `my-importer@0.3.1` |

---

## 4. Identifiers

| Thing | Id form | Example | Notes |
|---|---|---|---|
| competition | readable slug, `[a-z0-9-]` | `nfl`, `ncaaf-fbs`, `ibu-cup`, `ozumo`, `olympics-winter` | chosen by hand once, never changed |
| event | `E` + 10 Crockford base-32 characters | `E7Q2M9K4XDA` | minted the first time any source mentions the event |
| person | `P` + 9 characters | `P3KX9M2QDA` | minted at first sight, merged later (section 4.2) |
| team (any kind) | `T` + 8 characters | `T5RZ0B7WC` | |
| venue | `V` + 8 characters | `V8N4H1TQE` | |
| segment | event id + path | `E7Q2M9K4XDA/innings1/over1` | derived, never minted: `/<kind><number>` per level |
| participant | event id + slot | `E7Q2M9K4XDA/p2`, `E7Q2M9K4XDA/p2.14` | `p<slot>` for a side or entrant; `p<slot>.<n>` for a person on that side |
| action | event id + source + seq | (`E7Q2M9K4XDA`, `my-league-site`, 812) | no minted id; the source keeps its own in `source_id` |

Rules:
- Minted ids are random, checked for uniqueness, and never reused. Crockford base-32 avoids I, L, O and U, so
  ids survive being read aloud or typed.
- **Source-qualified references** (`my-league-site:12345`, `another-source:p-678`) are used only in the crosswalk and
  in `source_id`. Every reference column in the data (`person_id`, `team_id`, `venue_id`, `event_id`) holds a
  shared id. Because a shared id is minted the first time a source entity is seen, every reference has one.

### 4.1 The crosswalk and matching

Each crosswalk row says: source `S` calls this entity `X`; we believe it is shared id `Y`; how we decided;
how sure we are.

Matching runs in tiers. A higher tier always wins; nothing below tier 3 is merged without review.

| Tier | Method value | Typical evidence | Confidence | Merged automatically? |
|---|---|---|---|---|
| 1 | `source-bridge` | a source that publishes another source's id: a public player register, a dataset that carries a league's own ids, Wikidata external ids | 0.99–1.0 | yes |
| 1 | `same-id-space` | one source's id reused across its own sports (a site that gives a university one team id in every sport). Check this per source: some sites reuse a number for different people in different leagues | 1.0 | yes |
| 2 | `event-context` | inside an already-matched event: same team, same jersey number, same or compatible name | 0.95 | yes |
| 3 | `name-dob` | same folded name and birth date (and nationality when both sources have it), exactly one candidate | 0.90 | yes, logged |
| 4 | `name-team-season` | same folded name, same team and season, no birth date | 0.70 | no: candidate |
| 5 | `name-only` | same folded name | 0.30 | no: candidate |
| — | `manual` | a person decided | 1.0 | yes, with `decided_by` |

Events match on: an exact bridged id (tier 1); otherwise competition, date ±1 day and the same two sides
(doubleheaders told apart by start time, then order); otherwise far-future schedule entries within ±7 days;
otherwise the review list. Nothing is guessed.

Cross-sport merges of people (a college football player who also played baseball; a biathlete who also
raced cross-country) almost always need tier 1 (a Wikidata item or governing-body record that lists both
ids) or tier 3. Name-only coincidences across sports are common and are never merged automatically.

### 4.2 Merges, splits and tombstones

- **Merge**: when two shared ids turn out to be one entity, the younger id gets `superseded_by` set to the
  older one and keeps its row forever. Data rows are rewritten to the surviving id at the next rebuild;
  readers that meet a superseded id follow `superseded_by`.
- **Split**: when one shared id turns out to be two entities, a new id is minted for one of them and the
  crosswalk rows move. The old id stays with the entity that had it first.
- **Canceled and replaced events** follow the same idea: status `canceled` or `superseded`, with
  `successor_event_id` when a makeup game replaces it; postponements keep the same event and list earlier
  start times in `previous_start_times`.

---

## 5. Record types

Column tables list only the type-specific columns; every type also has the base columns of section 3.
Types: `string`, `int` (64-bit), `float` (double), `bool`, `date`, `timestamp` (UTC, millisecond),
`list<…>`, `detail` (section 6). "Req" = required.

### 5.1 competition

| Column | Type | Req | Meaning |
|---|---|---|---|
| `competition` | string | yes | the id (slug); also the base column |
| `name` | string | yes | "National Football League", "IBU Cup", "Grand Sumo" |
| `short_name` | string | | "NFL" |
| `kind` | string | yes | `league`, `cup`, `tour`, `championship`, `multi-sport`, `series`, `circuit`, `friendly` |
| `level` | string | | `professional`, `college`, `international`, `olympic`, `amateur` |
| `governing_body_id` | string | | team id of the governing organization, when known |
| `nation` | string | | IOC code for national competitions |
| `parent_competition` | string | | e.g. `ncaaf-fbs` under `ncaaf` |
| `season_format` | string | yes | `calendar-year` (`2024`) or `split-year` (`2025-26`) |
| `profile` | string | yes | profile id that governs it; empty for multi-sport competitions (their events carry the profile) |
| `superseded_by` | string | | |
| `detail` | detail | | |

### 5.2 event

| Column | Type | Req | Meaning |
|---|---|---|---|
| `event_id` | string | yes | shared id |
| `parent_event_id` | string | yes except seasons/editions | the event above it in the tree |
| `kind` | string | yes | core vocabulary (section 7.1) |
| `name` | string | | "Super Bowl LIX", "Day 15", "Single Mixed Relay", "Qualifying" |
| `discipline` | string | | profile vocabulary: `sprint-10km`, `single-mixed-relay`, `test`, `t20`, `singles`, `blitz` |
| `phase` | string | | `preseason`, `regular`, `postseason`, `qualifying`, `group`, `knockout`, `classification`, `final`, `exhibition`, `all-star` |
| `round_label` | string | | "Week 7", "Round of 16", "Semi-Finals" |
| `round_number` | int | | |
| `start_time` | timestamp | | UTC start; empty when only the date is known |
| `start_time_tbd` | bool | | |
| `end_time` | timestamp | | |
| `timezone` | string | | IANA zone of the venue |
| `venue_id` | string | | |
| `neutral_site` | bool | | |
| `status` | string | yes | section 7.2 |
| `status_detail` | string | | the source's own words ("Final/OT", "Abandoned – rain") |
| `successor_event_id` | string | | for `superseded` and replaced `canceled` events |
| `previous_start_times` | list<timestamp> | | earlier scheduled starts, oldest first |
| `medal_event` | bool | | true when the event awards medals |
| `attendance` | int | | |
| `level` | int | yes | conformance level this source reached for this event (section 9) |
| `coverage` | list<string> | | extra coverage flags: `loc`, `text`, `lineups`, `children` |
| `detail` | detail | | format facts: `balls_per_over`, `best_of`, `distance_m`, `laps_scheduled`, `penalty_kind` … |

### 5.3 segment

A segment is a definition (kind, number, place in the tree). Anything that differs per participant is a
result row on the segment, not a column here.

| Column | Type | Req | Meaning |
|---|---|---|---|
| `segment_id` | string | yes | derived path, section 4 |
| `event_id` | string | yes | |
| `kind` | string | yes | profile vocabulary from the core list (section 7.4) |
| `number` | int | yes | 1-based order among siblings of the same kind |
| `label` | string | | "2nd Quarter", "OT", "Set 5", "Over 14", "Prone 1" |
| `parent_segment_id` | string | | innings → over, set → game, leg → shooting |
| `slot` | int | | participant slot that owns the segment: batting side of an innings or half-inning, offense of a drive, serving player of a tennis game |
| `extra` | bool | | overtime, extra innings, super over, tiebreak set |
| `start_clock_ms`, `end_clock_ms` | int | | game clock at start and end, in the profile's clock direction |
| `start_time`, `end_time` | timestamp | | wall clock, when the segment is shared by everyone |
| `detail` | detail | | `drive_result`, `position` (prone/standing) … |

### 5.4 participant

One row per side or entrant (`role` = `competitor`), and one row per person attached to a side (players,
relay legs, doubles partners, coaches) or to the event (officials, judges).

| Column | Type | Req | Meaning |
|---|---|---|---|
| `participant_id` | string | yes | `<event_id>/p<slot>` or `<event_id>/p<slot>.<n>`; officials and judges use slot 0 |
| `event_id` | string | yes | |
| `slot` | int | yes | order of the side or entrant. Two-sided events: 1 = home (or first listed when neutral), 2 = away. Fields: start order |
| `side` | string | | `home`, `away`, `east`, `west`, `white`, `black`, `red`, `blue` |
| `role` | string | yes | `competitor`, `player`, `coach`, `official`, `judge` |
| `parent_participant_id` | string | | the side a person belongs to |
| `team_id` | string | | the team (any kind) on this row |
| `person_id` | string | | the person on this row |
| `nation` | string | | IOC code the participant represents |
| `lineup` | string | | `starter`, `substitute`, `bench`, `dnp`, `inactive` |
| `position` | string | | profile vocabulary: `QB`, `G`, `libero`, `bowler`, `driver`. For a judge, the seat on the panel as the source names it: `J1`, `E3`, `S2` |
| `jersey` | string | | |
| `bib` | string | | |
| `lane` | int | | lane, start gate or grid slot |
| `seed` | int | | draw seed or banzuke rank value |
| `start_order` | int | | |
| `leg` | int | | relay leg order or batting order |
| `detail` | detail | | `captain`, `rating`, `rank_label` ("Yokozuna 1 East"), `weight_kg`, `official_position` |

### 5.5 result

| Column | Type | Req | Meaning |
|---|---|---|---|
| `event_id` | string | yes | |
| `segment_id` | string | | empty = the whole event |
| `participant_id` | string | yes | |
| `judge_participant_id` | string | | the judge who gave this mark; empty on a competitor's own result |
| `slot` | int | yes | copied from the participant, for easy joins |
| `team_id`, `person_id` | string | | copied from the participant |
| `rank` | int | | 1 = best. Ties share a rank |
| `rank_tied` | bool | | |
| `status` | string | yes | section 7.3 |
| `score` | int | | goals, points, runs, sets or games won in this unit |
| `value` | float | | the measured result in the canonical unit of `value_kind` |
| `value_kind` | string | | `score`, `time` (ms), `distance` (m), `points`, `mass` (kg), `count`, `none` |
| `better` | string | | `higher` or `lower` |
| `display` | string | | the result as the source shows it: "1:37.420", "245/10", "6–4", "0+1" |
| `behind` | float | | gap to the leader in the same unit |
| `method` | string | | how a decision was reached: `oshidashi`, `ippon`, `ko`, `runs`, `wickets`, `resignation`, `time-forfeit` |
| `award` | string | | `gold`, `silver`, `bronze`, `winner`, `runner-up` |
| `qualified` | string | | `Q`, `q`, `LL` (as the profile allows) |
| `points_awarded` | float | | league, cup or championship points from this result |
| `record_marks` | list<string> | | `WR`, `OR`, `NR`, `PB`, `CR` |
| `detail` | detail | | `margin`, `margin_unit`, `wickets`, `overs`, `spares_used`, `sector1_ms` … |

**Judges' marks.** Each mark a judge gives is its own result row: `participant_id` is the competitor being
scored, `judge_participant_id` is the judge, `value` is the mark, `value_kind` is `points`, and `segment_id` is the
dive, routine, jump or round it was given for. `detail.panel` says what was judged and `detail.counted` is false for
a mark the rules drop. The competitor's own result (the score all those marks add up to) is the row with
`judge_participant_id` empty. **Readers that want results must filter on `judge_participant_id` being empty.** When the source does not name its judges, the judge's participant row has a
`position` and no `person_id`; the person is filled in when any source names them.

### 5.6 action

| Column | Type | Req | Meaning |
|---|---|---|---|
| `event_id` | string | yes | |
| `seq` | int | yes | order within the event for this source, strictly increasing |
| `parent_seq` | int | | the action this one belongs to: pitch → plate appearance, touch → rally, shot → point |
| `segment_id` | string | | the innermost segment: drive, over, game, half-inning |
| `period` | int | | number of the top-level scoring segment (quarter, half, inning, set), so linescore-level grouping never needs a join |
| `clock_ms` | int | | game clock as displayed, in the profile's direction (down or up) |
| `elapsed_ms` | int | | event time since the start, monotonic; empty when unknown |
| `wallclock` | timestamp | | |
| `type` | string | yes | profile action type (section 7.5) |
| `class` | string | yes | the class of `type` (section 7.5), written by the archive from the profile, never by hand. Files written before 0.2 have none: look it up from the profile |
| `subtype` | string | | profile subtype |
| `slot` | int | | slot of the acting side |
| `team_id` | string | | acting team |
| `person_id` | string | | primary actor (passer, striker, shooter, mover, server) |
| `person2_id` | string | | main counterpart (receiver, bowler, pitcher, assister, goalkeeper) as the profile defines per type |
| `actors` | list<struct<role,person_id,team_id>> | | everyone else involved, with profile roles (tackler, fielder, runner_on_1b, non_striker) |
| `outcome` | string | | profile vocabulary: `made`, `missed`, `complete`, `scored`, `dot`, `wicket`, `kill`, `error`, `hit`, `miss` |
| `points` | int | | score added by this action |
| `score1`, `score2` | int | | running score of slots 1 and 2 after the action (two-sided events) |
| `x`, `y`, `z` | float | | location in the profile's coordinate frame |
| `distance` | float | | in the profile's distance unit (yards in American football, feet in basketball, metres in association football) |
| `duration_ms` | int | | how long the action took |
| `speed` | float | | in the profile's speed unit (km/h unless the profile says mph) |
| `value` | float | | the main number for this action type, as the profile defines (yards gained, runs off the bat, expected goals) |
| `attempt` | int | | attempt number (free throw 1 of 2, jump 3, shot 4 of 5) |
| `target` | string | | target or zone (biathlon target 1–5, volleyball zone, serve direction) |
| `text` | string | | the description as the source wrote it |
| `detail` | detail | | everything else the profile allows |

### 5.7 stat

| Column | Type | Req | Meaning |
|---|---|---|---|
| `event_id` | string | yes | the game, or the season/group event for totals |
| `segment_id` | string | | per-period or per-set stats |
| `participant_id` | string | | |
| `scope` | string | yes | `person` or `team` |
| `person_id`, `team_id` | string | | |
| `stat` | string | yes | name from the profile's stat dictionary |
| `value` | float | yes | in the dictionary's unit. Compound displays ("7-12") are always split into two stats |
| `detail` | detail | | rare: qualifiers the dictionary allows |

### 5.8 sample

One reading from one stream at one moment. Streams are kept whole at the rate the source recorded them.

| Column | Type | Req | Meaning |
|---|---|---|---|
| `event_id` | string | yes | |
| `segment_id` | string | | when the source ties readings to a segment. Usually empty: join on time instead |
| `participant_id` | string | | whose reading it is. Empty for the ball, puck or the venue |
| `slot`, `team_id`, `person_id` | | | copied from the participant |
| `stream` | string | yes | profile stream name: `car`, `position`, `ball` |
| `wallclock` | timestamp | | when it was measured |
| `elapsed_ms` | int | | time since the event's start, when there is no wallclock (or as well) |
| `x`, `y`, `z` | float | | location in the stream's own frame, which the profile describes |
| `speed` | float | | in the profile's speed unit |
| `channels` | map<string, float> | | every other number in the reading, by profile channel name: `rpm`, `gear`, `throttle` |

A row needs `wallclock` or `elapsed_ms`. Empty readings (a parked car sending zeros) are kept as the source sent
them. Samples never carry `source_id`, and `data_version` stays 1: a stream is replaced whole, not row by row.

### 5.9 person

One row per human, `source` = `cfu`. What each source said about the person is in that source's crosswalk row.

| Column | Type | Req | Meaning |
|---|---|---|---|
| `person_id` | string | yes | |
| `name` | string | yes | display name in Latin script, as most commonly published |
| `given_name`, `family_name` | string | | |
| `name_local` | string | | native-script name (山田 太郎) |
| `name_order` | string | | `given-first` or `family-first` |
| `sex` | string | | `F`, `M`, only as a governing body publishes it |
| `birth_date` | date | | only when it is already published (section 13) |
| `birth_year` | int | | |
| `nationality` | list<string> | | IOC codes |
| `height_cm` | float | | |
| `superseded_by` | string | | |
| `aliases` | list<struct<name,kind,valid_from,valid_to>> | | ring names, maiden names, transliterations; `kind` = `ring-name`, `birth-name`, `transliteration`, `nickname`, `handle` |
| `detail` | detail | | `bats`, `throws`, `plays` (hand) … |

### 5.10 team

| Column | Type | Req | Meaning |
|---|---|---|---|
| `team_id` | string | yes | |
| `kind` | string | yes | `organization` (a school, club or national federation), `team` (one sport and gender of an organization, or a franchise), `nation` (a national side or NOC), `pair` (doubles, beach volleyball), `crew` (rowing), `selection` (all-star or ad hoc) |
| `parent_team_id` | string | | team → organization; per-sport national team → nation |
| `sport` | string | | empty for organizations and nations |
| `gender` | string | | |
| `name` | string | yes | "Ohio State Buckeyes", "Ohio State University", "Norway" |
| `short_name`, `abbreviation` | string | | |
| `nation` | string | | IOC code |
| `home_venue_id` | string | | |
| `founded_year`, `dissolved_year` | int | | |
| `colors` | list<string> | | hex, primary first |
| `superseded_by` | string | | |
| `aliases` | list<struct<name,abbreviation,valid_from,valid_to>> | | names by season (relocations, renames) |
| `detail` | detail | | |

### 5.11 venue

| Column | Type | Req | Meaning |
|---|---|---|---|
| `venue_id` | string | yes | |
| `name` | string | yes | |
| `city`, `region`, `country` | string | | country as IOC code |
| `latitude`, `longitude` | float | | |
| `timezone` | string | | |
| `surface` | string | | `grass`, `turf`, `hardwood`, `clay`, `ice`, `snow`, `water` … |
| `indoor` | bool | | |
| `capacity` | int | | |
| `superseded_by` | string | | |
| `aliases` | list<struct<name,valid_from,valid_to>> | | sponsor names over time |
| `detail` | detail | | `track_length_m`, `pool_length_m`, `altitude_m` |

### 5.12 crosswalk

| Column | Type | Req | Meaning |
|---|---|---|---|
| `entity` | string | yes | `person`, `team`, `venue`, `competition`, `event` |
| `shared_id` | string | yes | |
| `source`, `source_id` | string | yes | base columns: the source and its id for the entity |
| `name` | string | | the name exactly as this source writes it |
| `method` | string | yes | section 4.1 |
| `confidence` | float | yes | 0–1 |
| `status` | string | yes | `accepted`, `candidate`, `rejected` |
| `first_seen`, `last_seen` | date | | |
| `decided_by` | string | | for `manual` |
| `detail` | detail | | what the source said: `birth_date`, `jersey`, `team_at_time`, `headshot_url` |

---

## 6. The `detail` field

`detail` exists on competition, event, segment, participant, result, action, stat, person, team, venue and
crosswalk rows. It is the only place sport differences live outside vocabulary.

**Type.** In Parquet: `MAP<STRING, STRUCT<num: DOUBLE, str: STRING>>`. In JSON: an object whose values are a
number, a string or a boolean. One key, one value; no nested objects, no lists. Booleans are stored as
`num` 1 or 0 in Parquet; the profile says the key is boolean so readers convert it back. Repeating things
(per-stage misses, per-lap times, per-set scores) are never lists in `detail`; they are segment results.

**Allowed keys.** Each profile lists the keys it allows on each record type, with type, unit and meaning.
Keys are `snake_case`, with a unit suffix whenever the unit is not obvious (`_ms`, `_m`, `_kmh`, `_yd`,
`_cp`). A source-specific key that no profile governs yet is allowed only with the prefix
`x_<source>_` (`x_mysource_type_id`); validators accept it with a warning, so nothing has to be thrown away while
vocabulary catches up.

**Promotion rule.** When three or more profiles define a detail key with the same meaning and unit, the key
becomes a real column in the next minor version of this spec, and the old key stays accepted as an alias
until the next major version. Version 0.1 already promoted these, because three or more sports use them:

| Promoted column | On | Sports already using it |
|---|---|---|
| `x`, `y`, `z` | action | basketball, ice hockey, association football, tennis, volleyball (zones), American football (yard line) |
| `distance` | action | American football (yards gained), ice hockey and basketball (shot distance), golf, athletics |
| `duration_ms` | action | volleyball and tennis (rally length), motorsport (pit stops), chess (time spent) |
| `speed` | action | baseball (pitch), tennis and volleyball (serve), cricket (ball), motorsport (speed trap) |
| `attempt` | action | basketball (free throws), athletics (jumps, throws), weightlifting, biathlon (shot in stage) |
| `target`, `outcome`, `points`, `value` | action | nearly every profile |
| `method`, `award`, `qualified`, `points_awarded`, `behind`, `record_marks` | result | combat sports, field-of-entrants sports, cricket, leagues |
| `bib`, `lane`, `seed`, `jersey`, `position`, `leg`, `lineup`, `start_order` | participant | most profiles |

**Querying it.** In DuckDB: `detail['air_yards'].num` (DuckDB 1.1 and older need `detail['air_yards'][1].num`).

---

## 7. Core vocabularies

Profiles may add values to the profile-level lists. Core lists marked **closed** can only grow through a new
spec version.

### 7.1 event.kind (closed)

`season`, `edition` (one Olympic Games or World Championships), `tournament`, `stage` (cycling stage,
competition stage), `phase` (regular season, playoffs), `group` (conference, division, pool), `series`
(best-of playoff series), `round`, `day`, `meeting` (Grand Prix weekend, athletics meet), `session`
(practice, qualifying, race), `game`, `match`, `race`, `bout`, `heat`.

### 7.2 event.status (closed)

| Value | Meaning |
|---|---|
| `scheduled` | announced, not started |
| `delayed` | past its start time, not started |
| `live` | in progress (including intermissions) |
| `suspended` | stopped, to be resumed |
| `final` | finished, result stands |
| `postponed` | moved to a later date, same event |
| `canceled` | will not be played (tombstone) |
| `abandoned` | started, stopped, not resumed |
| `forfeited` | decided without play or by forfeit |
| `superseded` | replaced by `successor_event_id` (tombstone) |
| `unknown` | the source does not say |

### 7.3 result.status (closed)

Two-sided: `win`, `loss`, `draw`, `no-result`. Fields: `finished`, `dnf`, `dns`, `dsq`, `dnq`, `lapped`,
`cut`, `eliminated`, `retired`, `withdrawn`, `walkover`, `absent` (sumo kyujo), `void`.

### 7.4 segment.kind (core list; profiles choose from it and may add)

`quarter`, `half`, `period`, `overtime`, `shootout`, `inning`, `half-inning`, `innings` (cricket), `over`,
`super-over`, `set`, `game`, `tiebreak`, `end`, `frame`, `round`, `lap`, `leg`, `run`, `shooting`, `split`,
`drive`, `possession`, `qualifying-round`, `stint`.

### 7.5 action types and classes

`action.type` values belong to profiles, but every type is assigned exactly one **class** from this closed
list, so cross-sport questions ("all scoring attempts", "all substitutions") work without knowing each sport:

| Class | Meaning | Example types |
|---|---|---|
| `boundary` | the start or end of an event or segment | `period_start`, `period_end`, `event_end` |
| `attempt` | a try at scoring or a measured attempt | `shot`, `kick`, `throw`, `jump`, `lift`, `stroke` |
| `play` | a unit of play that is not mainly an attempt | `pass`, `rush`, `plate_appearance`, `faceoff` |
| `delivery` | a ball or pitch delivered to an opponent | `delivery`, `pitch`, `serve` |
| `touch` | a contact inside a rally or possession | `reception`, `set`, `attack`, `dig`, `block`, `rebound` |
| `rally` | a rally or point that groups touches or shots | `rally`, `point` |
| `move` | a turn in a board or mind game | `move` |
| `discipline` | fouls, cards, penalties | `foul`, `card`, `penalty`, `penalty_loop` |
| `personnel` | lineup and substitution changes | `substitution`, `lineup` |
| `stoppage` | timeouts, injuries, weather | `timeout`, `stoppage` |
| `review` | video review, challenges | `review`, `challenge` |
| `race` | race events | `pit_stop`, `overtake`, `retirement`, `flag` |
| `other` | anything else | |

**Reserved shared type names.** When a sport has the thing, its profile must use these names with these
meanings: `period_start`, `period_end`, `event_end`, `substitution`, `timeout`, `stoppage`, `review`, `foul`,
`card`, `shot` (any attempt at a goal, basket or target), `pass`, `serve`, `rally`, `point`, `move`,
`pit_stop`.

### 7.6 Other core lists

- `gender` (closed): `men`, `women`, `mixed`, `open`.
- `team.kind` (closed): `organization`, `team`, `nation`, `pair`, `crew`, `selection`.
- `participant.role` (closed): `competitor`, `player`, `coach`, `official`, `judge`.
- `participant.lineup` (closed): `starter`, `substitute`, `bench`, `dnp`, `inactive`.
- `result.value_kind` (closed): `score`, `time`, `distance`, `points`, `mass`, `count`, `none`.
- `result.award` (core list): `gold`, `silver`, `bronze`, `winner`, `runner-up`.
- `crosswalk.method` and `crosswalk.status`: section 4.1 and 5.12.

---

## 8. Profiles

A profile is a YAML file in `profiles/` with these parts (the format is fixed by `schema/profile.json`):

| Key | What it holds |
|---|---|
| `id`, `version`, `extends` | profile id, its own version, and the profile it inherits from |
| `sports` | sport ids it governs |
| `shape` | one line saying which segment and action vocabularies the sport uses (a note, not a table) |
| `event_kinds`, `disciplines`, `phases` | which core event kinds it uses and its discipline vocabulary |
| `segment_kinds` | kinds from the core list (or added), with labels and nesting |
| `clock` | `direction` (`down` or `up`) and the regulation length of each timed segment |
| `units` | units for the promoted columns that vary (`distance`, `speed`) and the coordinate frame for `x`/`y`/`z` |
| `result` | default `value_kind` and `better`, statuses used, `method` vocabulary, award and qualification marks |
| `participant` | positions, roles, detail keys |
| `action_types` | each type: class, subtypes, outcomes, what `person_id`/`person2_id`/`value` mean, actor roles, detail keys |
| `detail_keys` | allowed keys for other record types (event, segment, result, person …) |
| `stats` | the stat dictionary: name, scope, unit, better, `derived` and `model` for model outputs, description |
| `checks` | validation rules by id from `core.yaml`, with parameters |
| `sources` | optional: an archive's own note of which sources fill this profile, with the conformance level they reach. The profiles here leave it out |

**Inheritance.** A child profile starts from its parent's values: maps merge key by key, lists are unioned,
and single values (defaults such as `clock.direction`) can be overridden. Because lists only grow down the
chain, `core.yaml` leaves the lists empty where each family must pick its own subset of a closed core list
(event kinds, result statuses). A child may not change the meaning of an inherited value. `tools/validate.py`
resolves the chain the same way.

**What the validator runs.** `core.yaml` defines fifteen checks by id; today a check id is mostly documentation.
`tools/validate.py` always tests references, action order, parent actions, two competitors, running scores, medals, stat
names and detail keys, and tests `linescore-sums-to-final` where the profile lists it. It does **not** yet test
`one-status`, `segment-numbers-contiguous`, `rank-order`, `winner-and-loser`, `last-action-score-equals-final` or
`box-sums-to-team`.

### 8.1 Profiles in version 0.2

```
core
├─ team-timed            two sides, a running clock, periods
│   ├─ american-football
│   ├─ basketball
│   ├─ ice-hockey
│   ├─ association-football
│   └─ australian-football      (rugby, handball, lacrosse, field hockey: future children)
├─ bat-and-ball          innings, a bowler/pitcher against a batter
│   ├─ baseball                 (softball: future child)
│   └─ cricket
├─ net-and-rally         sets/games, rallies or points; no clock
│   ├─ volleyball               (beach volleyball: discipline of volleyball)
│   └─ tennis                   (table tennis, badminton, padel: future children)
├─ ranked-field          many entrants ranked by time, distance or points
│   ├─ biathlon
│   ├─ alpine-skiing
│   ├─ winter-field             cross-country, ski jumping, nordic combined, freestyle, snowboard
│   ├─ aquatics-judged          diving, artistic swimming, high diving
│   ├─ swimming
│   ├─ motorsport
│   └─ golf                     (athletics, rowing, cycling, gymnastics: future children)
├─ combat                two entrants, a bout, a method of victory, brackets above
│   ├─ sumo
│   └─ judo                     (wrestling, boxing, MMA, fencing: future children)
└─ board                 two players, alternating moves
    └─ chess
```

The families only say which segment and action vocabularies a sport uses. They add no tables.

---

## 9. Conformance levels

A source does not need play-by-play to fit. Each event row records the level its source reached.

| Level | Name | Required records | Typical sources |
|---|---|---|---|
| **L1** | Results | competition, event (kind, status, date), competitor participants, whole-event results (status, and score/rank/value), crosswalk for every team and person referenced | schedules, results lists, historical honours tables |
| **L2** | Structure | L1 + segments with per-participant segment results (linescores, set scores, innings totals, splits, lap times, shooting stages), venue | scoreboards with linescores, race results with splits, lap times |
| **L3** | Box | L2 + stats for participants (team and person) + player/coach participants with lineup status | box scores |
| **L4** | Log | L3 + actions with `seq`, `period`, `type`, actors, and running scores on scoring actions | play-by-play feeds, ball-by-ball files, PGN |

Coverage flags in `event.coverage` add detail without new levels: `loc` (actions have x/y), `text`
(descriptions present), `lineups` (on-court or on-ice players per action in `actors`), `children` (child
actions such as pitches inside plate appearances).

A level is earned only if every rule for it passes the profile's checks. A source that has L4 actions but
no linescores is recorded as L1 with coverage flags until the linescores are derived.

---

## 10. Worked examples

Ten small bundles in `examples/`, one idea each. Teams, people, dates and numbers are all invented. Base columns are left
out of the tables below. Read them next to the files; `python3 tools/validate.py` checks all of them.

| File | Shows |
|---|---|
| `first-match.json` | the least a result needs (level 1) |
| `american-football-play.json` | a drive as a segment, a play as an action, two stats |
| `cricket-ball.json` | nested segments (innings, over), a ball, two innings totals |
| `volleyball-rally.json` | child actions |
| `biathlon-shooting-stage.json` | relay legs, shooting stages as results, single shots as actions |
| `sumo-bout.json` | a tree of events, a method of victory, ring names |
| `chess-move.json` | moves, clocks, and an unproven link to a person |
| `motorsport-lap.json` | laps as results, telemetry as samples |
| `diving-judges.json` | judges and their marks |
| `hockey-season.json` | a whole season with standings, goals and a box score; also built as a package |

### 10.1 A football play

A drive is a `segment` that sits beside the quarters, not inside them, because a drive can run from one quarter into the
next. `period` on the action says which quarter the play was in.

| segment_id | kind | number | slot | detail |
|---|---|---|---|---|
| `EDEM0AF0001/quarter2` | quarter | 2 | | |
| `EDEM0AF0001/drive5` | drive | 5 | 1 | `drive_result`=Touchdown, `plays`=4, `start_yardline_100`=62 … |

The play is one `action`:

| col | value |
|---|---|
| seq / segment_id / period | 812 / `EDEM0AF0001/drive5` / 2 |
| clock_ms | 134000 (2:14, counting down) |
| type / class / subtype / outcome | `pass` / `play` / `deep-left` / `touchdown` |
| person_id / person2_id | the passer / the receiver, as the profile defines for `pass` |
| y / distance | 30 yards from the goal line / 30 yards gained |
| points / score1 / score2 | 6 / 13 / 3 |
| value | 3.1 expected points added; the event's `epa_model` names the model |
| detail | `down`=2, `ydstogo`=8, `air_yards`=24, `yac`=6 … |

The final score and the score of each quarter are both `result` rows. The second kind has a `segment_id`.

### 10.2 A cricket ball

`EDEM0CR0001/innings1/over6` is an over inside an innings. The ball is an action of type `delivery`, outcome `four`:
`person_id` is the striker, `person2_id` the bowler, and `actors` holds the non-striker. `points` is runs including extras,
`value` is runs off the bat. An innings total is a result on the innings segment, with `wickets` and `overs` in `detail`. The
match result has `method` `wickets` and `detail` `margin`=4.

### 10.3 A volleyball rally

| seq | parent_seq | type | class | slot | outcome | score1–score2 |
|---|---|---|---|---|---|---|
| 131 | | `rally` | rally | 2 | `won` | 14–12 |
| 132 | 131 | `serve` | delivery | 1 | `positive` | |
| 133 | 131 | `reception` | touch | 2 | `poor` | |
| 134 | 131 | `freeball` | touch | 2 | | |
| 135 | 131 | `dig` | touch | 1 | `perfect` | |
| 136 | 131 | `set` | touch | 1 | `ok` | |
| 137 | 131 | `attack` | touch | 1 | `blocked` | |
| 138 | 131 | `block` | touch | 2 | `kill` | |

A reader that only wants points takes the actions of class `rally`; one that wants touches follows `parent_seq`.

### 10.4 A biathlon shooting stage

The team is participant `p8`; its athletes are `p8.1` and `p8.2` with `leg` 1 and 2. Each shooting stage is a segment under
the leg, and what an athlete shot there is a result:

| participant | segment | value_kind | value | display | detail |
|---|---|---|---|---|---|
| `p8.1` | `…/leg1/shooting1` | count | 0 | `0+2` | `spares_used`=2 |
| `p8.1` | `…/leg1/shooting2` | count | 1 | `1+3` | `spares_used`=3 |

When a source has single shots, they are actions too: `attempt` 1–5, `target` "1"–"5", outcome `hit` or `miss`.

### 10.5 A sumo bout

Tournament → division (`group`) → day → bout. The bout's two results carry `method` `uwatenage`. Winning the division is a
result on the division event with `award` `winner`; the wins and losses behind it are stats there. A changed ring name is an
alias of the same person.

### 10.6 Chess moves

Each half-move is an action with `san`, `uci` and `ply` in `detail` and the mover's clock in `clock_ms`. The players are known
only by online handles, so the crosswalk row that links a handle to a person has method `name-only` and status `candidate`.

### 10.7 A lap and its telemetry

A lap is one shared segment, `…/lap6`; each driver's time on it is a result (`value` 97420 ms, `display` `1:37.420`, sector
times in `detail`). Speed, engine speed, gear and throttle are `sample` rows in the stream `car`, and the car's position is
in the stream `position`. A pit stop is an action with `duration_ms`.

### 10.8 A judged dive

One result for the dive and seven for the judges' marks, told apart by `judge_participant_id`:

| judge's seat | mark | counted |
|---|---|---|
| J1 | 8.0 | yes |
| J2 | 7.0 | no |
| J3 | 7.5 | yes |
| J4 | 8.0 | no |
| J5 | 7.5 | yes |
| J6 | 8.5 | no |
| J7 | 7.0 | no |

The two highest and two lowest marks drop, and only one of the two 8.0s counts: (7.5 + 7.5 + 8.0) × 2.7 (the difficulty) = 62.1.

### 10.9 A season

`hockey-season.json` holds the league, a `season` event, three games below it, and the standings as results on the season
event. The first game reaches level 4 (goals as actions, player stats); the other two stop at level 2. The same season as a
package is `examples/packages/demo-hockey-2030-31.cfu`.

---

## 11. Query patterns

Any engine that reads Parquet works. These are DuckDB queries with `cfu.<table>` as views over the files; a package's
`load.sql` (section 12.3) creates them. When several sources describe one event, each has its own rows; the `*_primary`
views keep one source per event, the one with the best `priority` in `cfu.source`, so nothing is counted twice.

**Every event a school played in, in any sport:**
```sql
SELECT e.sport, e.competition, e.season, e.date, e.name, r.status, r.score
FROM cfu.team t                              -- per-sport teams of the organization
JOIN cfu.result_primary r ON r.team_id = t.team_id AND r.segment_id IS NULL AND r.judge_participant_id IS NULL
JOIN cfu.event_primary e  ON e.event_id = r.event_id
WHERE t.parent_team_id = 'TDEM00RG1'         -- the organization
  AND e.kind IN ('game','match','race','bout')
ORDER BY e.date;
```

**One person's results across sports:**
```sql
SELECT e.sport, e.competition, e.season, e.date, e.name AS event, r.status, r.rank, r.display, r.source
FROM cfu.result_primary r
JOIN cfu.event_primary e ON e.event_id = r.event_id
WHERE r.person_id = 'PDEM0HK011' AND r.segment_id IS NULL AND r.judge_participant_id IS NULL
ORDER BY e.date;
```
For team-sport athletes (who have no individual result row), the same question is answered from
`participant` (games played, role) and `stat` (what they did):
```sql
SELECT e.sport, e.season, count(DISTINCT p.event_id) AS games,
       sum(s.value) FILTER (WHERE s.stat = 'goals') AS goals
FROM cfu.participant_primary p
JOIN cfu.event_primary e USING (event_id)
LEFT JOIN cfu.stat_primary s ON s.event_id = p.event_id AND s.person_id = p.person_id
WHERE p.person_id = 'PDEM0HK011' AND p.role = 'player'
GROUP BY ALL ORDER BY e.season;
```

**Every sport a person has a record in, any role:**
```sql
SELECT DISTINCT sport, role FROM cfu.participant WHERE person_id = 'PDEM0HK011';
```

**All scoring attempts in every sport, by class:**
```sql
SELECT a.sport, a.type, count(*) FROM cfu.action_primary a
WHERE a.class = 'attempt' GROUP BY ALL;
```

**A linescore, any sport:**
```sql
SELECT s.label, r.slot, r.score FROM cfu.result_primary r JOIN cfu.segment_primary s USING (segment_id)
WHERE r.event_id = 'EDEM0HK0001' AND s.parent_segment_id IS NULL
ORDER BY s.kind, s.number, r.slot;
```

**Head-to-head between two teams:**
```sql
SELECT e.date, e.season, a.score AS team_a, b.score AS team_b
FROM cfu.result_primary a JOIN cfu.result_primary b ON b.event_id = a.event_id AND b.slot <> a.slot
JOIN cfu.event_primary e ON e.event_id = a.event_id
WHERE a.team_id = 'TDEM0HK01' AND b.team_id = 'TDEM0HK02' AND a.segment_id IS NULL AND b.segment_id IS NULL
  AND e.kind IN ('game', 'match');
```

---

## 12. Serializations

### 12.1 Parquet (archive form)

- One logical table per record type. Column names and meanings exactly as section 5.
- Types: string → `STRING` (dictionary-encoded), int → `INT64` (writers may narrow to `INT32`/`INT16`
  where the profile guarantees the range), float → `DOUBLE` (`FLOAT` allowed for `x`/`y`/`z`/`speed`),
  timestamp → `TIMESTAMP(MILLIS, UTC)`, date → `DATE`, lists → `LIST`, `detail` →
  `MAP<STRING, STRUCT<num: DOUBLE, str: STRING>>`.
- Files carry key/value metadata: `cfu.version`, `cfu.table`, `cfu.profile`, `cfu.importer`,
  `cfu.raw_sha256_count`.
- Layout, compression, partitioning and sort order are archive choices, not part of the format.

### 12.2 JSON (exchange form)

Two shapes, both validated by `schema/`:
- **Rows**: JSON Lines, one file per record type, one object per row, same keys as Parquet. `detail` is an
  object of string → number | string | boolean.
- **Bundle**: one JSON object holding everything about one event (or one season): `{"cfu": "0.2",
  "profile": …, "competitions": [], "events": [], "segments": [], "participants": [], "results": [],
  "actions": [], "stats": [], "samples": [], "persons": [], "teams": [], "venues": [], "crosswalk": []}`. This is the form
  for fixtures, tests, examples and anything sent to another program. `schema/bundle.json` defines it.
  Every list is optional.

The schemas are looser than the column tables: they require only what a row cannot do without, so a small hand-written
bundle can leave out base columns such as `sport` or `raw_sha256`. An archive must fill every column marked required.

Schemas: `schema/common.json` (base columns, ids, detail, vocabularies), one file per record type,
`schema/bundle.json`, and `schema/profile.json` for the profile files. Vocabulary that depends on the
profile (action types, stat names, detail keys) is checked by `tools/validate.py` from the profile YAML,
because JSON Schema alone cannot follow profile inheritance.

### 12.3 Package (shareable form)

One competition season in one file that opens without the archive. Package format 0.1. The file is
`<competition>-<season>.cfu`: a plain zip (nothing in it compressed twice, so tools can read a table in place) holding one
folder, `<competition>-<season>/`:

| Path | What |
|---|---|
| `manifest.json` | what the package is, every file with its size and sha256, the source ids, and what was left out (`schema/package.json`) |
| `tables/<table>.parquet` | one Parquet file per record type (12.1). Every table is present, even when empty, except `sample` |
| `profile/*.yaml` | the season's profile and every profile it inherits from |
| `load.sql` | DuckDB views over the tables, with the `*_primary` views (one source per event) |
| `README.md` | the contents and how to open it |
| `CREDITS.md` | optional: attributions, together with a `credits` list in the manifest |

Rules:
1. **Complete.** Every person, team, venue, competition and parent event a row refers to is in the package. A parent event may
   belong to another competition (one ski meeting holds races of several); no other row may.
   `successor_event_id` may point to another season. Segments and participants a source names but never describes are
   allowed, and the checker reports them.
2. **No merged ids.** Every superseded id (4.2) is replaced by its survivor, so `superseded_by` is always empty. A merge that
   joins two finished games of one source is not followed.
3. **All sources, told apart.** Rows of every source are kept. A season table's key is its usual key plus `source`.
   `sources[].priority` in the manifest ranks them, 1 first.
4. **Just data.** A package carries no attributions. The `source` column stays, as a short id that tells rows of different
   sources apart. Attributions are optional: `CREDITS.md` and `credits` in the manifest, both or neither.
5. **Omissions are stated.** Anything the archive holds for the season and the package does not is in `omitted`, with the
   reason and the row count: play text that may not be redistributed, `sample` streams, duplicate records.
6. **Only accepted links.** Crosswalk rows are the accepted ones; a decision made by a person reads `reviewer`.
7. **Versions.** `version` starts at 1 and goes up by one when the content changes. `content_sha256` is the sha256 of
   the lines `<path> <sha256>` of the tables, in manifest order, joined by newlines. The same archive gives the same content hash.

`python3 tools/check_package.py <folder or .cfu>` checks the files, columns, keys, references, merged ids, sources and
credits. It cannot know whether `omitted` is complete, or judge the rows against the profile's vocabulary.

**The file name.** Other programs may use `.cfu` for something else. A CFU package starts with the zip signature (`PK`), and its
first entry should be `<id>/manifest.json`; go by that, not by the extension.

---

## 13. Provenance, retention and corrections

Advice for anyone keeping an archive in this format. Points 2, 5 and 7 are how the columns are meant to be used; the rest is
good practice, not a condition of using the format.

1. **Keep raw files**, byte for byte as received, with their sha256, URL and fetch time in an index.
2. **Every imported row names its raw file** in `raw_sha256` and its program in `importer`.
3. **Make rebuilds deterministic.** The same raw files and the same importer version produce the same rows.
   A row whose content changes on rebuild gets `data_version` + 1; unchanged rows keep theirs.
4. **Corrections from the source** (a new fetch with different content) arrive as a new raw file. Keep the old one, so
   both versions stay provable.
5. **Manual corrections** go in an overrides list (record type, key, column, value, reason, who, when) applied after
   every import, so they survive rebuilds. Such rows have `source` = `cfu` and no `raw_sha256`.
6. **Licences.** The format says nothing about whether you may use or share a source's data. Check each source, credit it
   where its data shows, and use `omitted` in a package for what may not be passed on. If a source withdraws permission,
   drop its rows.
7. **Tombstones**: canceled, superseded and merged things stay as rows (section 4.2).
8. **Privacy**: record what is already public about taking part in sport (rosters, results, play logs, published birth
   dates), and nothing else: no contact details, and no health information beyond what the result itself records
   (`dnf`, `retired`). Local law, above all on minors, comes first.

---

## 14. Versioning

- The spec follows semantic versioning. From 1.0 on, **minor** versions add optional columns, promoted detail keys and core
  vocabulary values, and only **major** versions may rename or remove.
- **Before 1.0**, a 0.x minor version (0.2 to 0.3) may also rename or remove. When it does, `CHANGELOG.md` says what to change.
- Profiles have their own versions; a profile's minor version adds vocabulary. The package form has its own version too.
- Bundles and packages record the spec version they were written with; packages also record the profile version.
- A schema's `$id` holds the release tag it belongs to. It is a name first: validate against your local copy.

What changed: [CHANGELOG.md](CHANGELOG.md).

## 15. Known gaps

Things we know are not right or not finished. Opinions welcome ([CONTRIBUTING.md](CONTRIBUTING.md)).

- Six of the profile checks are described but not run (section 8).
- `class` is required on actions, and the validator says so, but `schema/action.json` alone does not.
- Golf declares `distance` in metres while its hole lengths are in yards; that does not fit "every sport keeps its own units".
- Several sports have a thin profile (judo, swimming, Australian football, the snow sports): enough for results, untested
  with a play log.
- `other` as a value of `method` or `subtype` loses the source's word. Sumo lists only some winning techniques.
- Nations are IOC codes. There is no agreed way yet to write home nations or neutral athletes.
