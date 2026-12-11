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
- An empty word with `pos`, `rpos` or `regex` matches nothing, as in Stata.
- `maß` and `mass` no longer tie in the approximation of the root collation.
- Text keys are about a third faster (unique texts are ranked once, with
  NumPy).
