# Changelog

Versions follow [semantic versioning](https://semver.org/). Before 1.0, a 0.x version may rename or remove things; each
such change says here what to do.

## 0.2.0 (not released yet)

First public version.

- Twelve record types: competition, event, segment, participant, result, action, stat, sample, person, team, venue, crosswalk.
- 26 profiles: the core, six families and nineteen sports.
- Forms: rows (JSON Lines), bundle (JSON), Parquet, and the season package (package form 0.1).
- JSON Schemas (draft 2020-12), a validator, a package checker, a small package builder and tests.
- Ten invented examples and one example package.

Changed from the unpublished 0.1 draft: `sample` is new; actions carry `class`; judges have their own role, and each of
their marks is a result row that names the judge.
