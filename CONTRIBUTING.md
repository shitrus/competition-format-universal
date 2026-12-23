# Contributing

Comments matter more than code at this stage. Open an issue for any of these:

- **Something does not fit.** Describe the real case (a sport, a rule, a file you have) and what you tried.
- **A word is missing**: an action type, stat, position or detail key. Say what it means, its unit, and where it is used.
- **The text is unclear.** Quote the sentence.
- **A mistake** in a profile. Knowing the sport well counts for more than knowing the format.

## Changes

| Change | Where | Notes |
|---|---|---|
| Vocabulary for a sport | `profiles/<sport>.yaml` | Raise the profile's minor version. Add values; do not change the meaning of an old one |
| A new sport | a new profile that extends a family, and one example | It must work without new columns. If it cannot, open an issue first |
| A column or a core list | `SPEC.md` and `tools/make_schemas.py` together | Open an issue first. A new column should be useful to three or more sports |
| Tools | `tools/` | Keep them small |

Before a pull request:

```sh
pip install -r requirements.txt
python3 tools/make_schemas.py       # only if you changed the column tables
python3 tools/validate.py           # all profiles and examples
python3 -m unittest discover tests  # the rules below, and SPEC.md in step with the examples
python3 tools/check_package.py examples/packages/demo-hockey-2030-31.cfu
```

If you changed `examples/hockey-season.json` or a profile it uses, build the package again:

```sh
python3 tools/make_package.py examples/hockey-season.json examples/packages
```

Add a line to `CHANGELOG.md`, and say what users have to do if something was renamed or removed.

## Rules for examples

- **No real data.** Invent teams, people and numbers. That keeps licences and privacy out of the repository. Start from an
  empty file: a real game with the names changed is still real data, and no test can spot it.
- Names should look invented (`Quinn Sample`, `Hill City`), dates are in 2030, and the source is `demo`.
- One idea per file.

## Licence of what you contribute

You contribute under the licence of the files you change: CC BY 4.0 for the spec and documentation, Apache 2.0 for schemas,
profiles and tools, CC0 1.0 for examples. Only send work you have the right to give, and do not copy text or lists
from a vendor's documentation.
