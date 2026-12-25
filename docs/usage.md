# DataClean usage notes

## Clean recipes

A recipe is a JSON object passed with `dataclean clean --config recipe.json`.
Unknown keys are rejected with an error, so a typo cannot silently skip a
rule. Explicit command-line flags override the recipe.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `trim` | bool | `true` | Trim and collapse whitespace in every cell |
| `remove_empty_rows` | bool | `true` | Drop rows that are entirely missing |
| `remove_empty_columns` | bool | `false` | Drop columns that are entirely missing |
| `dedupe` | bool | `true` | Drop exact duplicate rows (runs after normalising) |
| `snake_case_headers` | bool | `false` | Rename headers to unique snake_case |
| `normalise_dates` | bool | `true` | Rewrite dates in date-like columns to ISO |
| `normalise_phones` | bool | `true` | Normalise phone-like columns, flag ambiguous numbers |
| `normalise_case` | `"lower"`/`"upper"`/`"title"` | off | Case-normalise text columns |
| `case_columns` | list of names | all text columns | Restrict case normalisation |
| `fill_strategy` | `"mean"`/`"median"`/`"mode"`/`"constant"`/`"drop"` | off | How to fill missing values |
| `fill_value` | string | `""` | Constant used with the `constant` strategy |
| `fill_columns` | list of names | all columns | Restrict filling |

Nested spellings are also accepted:

```json
{
  "snake_case_headers": true,
  "fill_missing": {"strategy": "median", "columns": ["Age", "Score"]},
  "case": {"mode": "title", "columns": ["City"]}
}
```

Column names in `fill_columns`/`case_columns` refer to the headers as they
appear in the input file (filling and casing run before header renaming).

## Rule order

Rules always run in this order, whatever the recipe order:
trim, empty rows, empty columns, dates, phones, case, fill missing,
dedupe, snake_case headers. Dedupe runs late on purpose, so rows that only
become identical after trimming/normalising are still caught.

## Exit codes

- `0` success
- `1` a file or config problem (missing file, empty CSV, invalid recipe,
  output path equal to the input)
- `2` command-line usage error (unknown flag, missing argument, no command)
