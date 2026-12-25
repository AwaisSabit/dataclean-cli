# DataClean

An advanced CSV profiler and cleaner for the command line, written in pure
Python. It uses only the standard library at runtime, so there is nothing
to install beyond Python itself.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## What it does

**Profile** a CSV before you trust it:

- Encoding and delimiter sniffing (comma, semicolon, tab, pipe;
  UTF-8/BOM, Windows-1252, latin-1 fallback), ragged-row count
- Per column: inferred type (`int`, `float`, `date`, `bool`, `text`,
  `empty`), missing count and percentage, unique count, duplicate values,
  top values and examples
- Numeric columns: min, max, mean, median, standard deviation, quartiles,
  and IQR (Tukey fence) outliers
- Date columns: earliest/latest; text columns: length range
- Whole file: duplicate rows, empty rows, overall missing percentage

**Clean** it with composable rules, each counted in a before/after report:

- Trim whitespace, remove empty rows/columns, remove duplicate rows
- Fill missing values by mean, median, mode, a constant, or drop the rows
- Normalise dates to ISO `YYYY-MM-DD` (day-first where ambiguous)
- Normalise phone numbers: Pakistani mobiles (`0321-1234567`,
  `923451234567`, `+92 333 ...`) become `+92 321 1234567`; other explicit
  international numbers are kept compact; anything ambiguous is left
  unchanged and **flagged** in the report, never guessed
- Normalise text case (lower/upper/title), rename headers to `snake_case`
- Repeatable JSON clean recipes, a dry-run mode, verbose/quiet output,
  and proper exit codes (0 ok, 1 file/config error, 2 usage error)

**Report** as terminal text, JSON, or a standalone HTML page (inline CSS,
no scripts, all values escaped).

## Install and run

```bash
git clone <this-repo>
cd dataclean-cli
pip install .            # provides the `dataclean` command
# or, without installing:
python -m dataclean --help
```

Profile the included messy sample:

```bash
dataclean profile examples/messy_students.csv
```

Clean it with the example recipe (median-fill Age/Score, snake_case
headers, normalised dates and phones), writing all three outputs:

```bash
dataclean clean examples/messy_students.csv \
  --config examples/recipe.json \
  -o cleaned.csv --report report.json --html report.html
```

Preview changes without writing anything:

```bash
dataclean clean examples/messy_students.csv --fill median --snake-case --dry-run
```

Export a profile report:

```bash
dataclean report examples/messy_students.csv --json profile.json --html profile.html
```

Useful `clean` flags: `--fill mean|median|mode|constant|drop`,
`--fill-value TEXT`, `--case lower|upper|title`, `--snake-case`,
`--remove-empty-columns`, `--no-trim`, `--no-dedupe`, `--no-dates`,
`--no-phones`, `-v/--verbose`, `-q/--quiet`. Run `dataclean clean --help`
for the full list. See [docs/usage.md](docs/usage.md) for the recipe format.

## Tests

```bash
pip install pytest
python -m pytest
```

88 tests cover type inference, profiling statistics, IQR outliers, every
cleaning rule, phone/date normalisation (including ambiguous numbers that
must be flagged, not guessed), fill strategies, JSON/HTML reports, the CLI
subcommands, dry-run, config loading, and error handling.

## Honest limits

- Whole file is loaded into memory; it is not a streaming tool for
  multi-gigabyte CSVs.
- Type inference needs about 90% of a column's values to agree; a heavily
  mixed column is reported as `text`.
- Dates are read day-first when ambiguous (`12/01/2026` is 12 January).
  US-style month-first dates will be misread unless the day is over 12.
- Phone normalisation is deliberately conservative: landlines and short
  or unclear numbers are flagged and left as-is.
- Mean/median fills skip non-numeric columns rather than inventing values,
  and a median fill can produce a decimal (for example `21.5`) in an
  integer column.
- Missing-value tokens are a fixed list (`""`, `NA`, `N/A`, `null`,
  `none`, `nan`, `-`, `--`, `?`); other placeholders count as real values.
- No Excel/Parquet/JSON input; CSV (and delimited text) only.

## Licence

MIT. See [LICENSE](LICENSE).
