# Changelog

## 2.0.0 (10 December 2026)

- First version: a port of the Stata command usort 2.0.0.
- Words keep apostrophes and backslashes (e.g. `O'Brien`, `a\b`).
- A missing value reads `"."` for the words unless `ignorem` is given, as in
  Stata; a numeric missing value sorts after all numbers within a word.
- An empty subset sorts nothing; subset positions outside the data are
  ignored.
- Text `by` groups are ordered by code point (byte order), as Stata's `sort`.
- Numbers are formatted as text only when words are given (faster).
- A nullable boolean subset (`pd.NA`) selects only the `True` rows.
