# USORT — Stable, Locale-Aware Sorting of pandas DataFrames

**pyusort** is the Python version of the Stata command `usort` 2.0.0. It
sorts a pandas DataFrame **stably** (tied rows keep their original order),
compares **numbers as numbers** and **text by the collation rules of a
locale**, places **missing values** first, last or among the ordinary values,
moves rows that match **words** (exactly, as a substring or as a regular
expression) to the **top** or the **bottom** of a key, and sorts a
**subset of rows in place** while the other rows stay where they are. It
reproduces the results of Stata's `usort` row for row.

The command is described in the help file of Stata's `usort` (Bolotov,
2024). Changes between versions are listed in
[CHANGELOG.md](https://github.com/econcz/pyusort/blob/main/CHANGELOG.md).

## Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [How usort Works](#how-usort-works)
  - [Order of the values](#order-of-the-values)
  - [Words that come first or last](#words-that-come-first-or-last)
  - [Selected rows and groups](#selected-rows-and-groups)
  - [Keys](#keys)
- [Examples](#examples)
  - [1. Missing values first](#1-missing-values-first)
  - [2. Several descending keys](#2-several-descending-keys)
  - [3. Sorting a subset of rows](#3-sorting-a-subset-of-rows)
  - [4. Groups and a substring that comes first](#4-groups-and-a-substring-that-comes-first)
  - [5. Numbers that come first and last](#5-numbers-that-come-first-and-last)
  - [6. Categories](#6-categories)
  - [7. A regular expression regardless of case](#7-a-regular-expression-regardless-of-case)
  - [8. Sorting a range of rows](#8-sorting-a-range-of-rows)
  - [9. Locales](#9-locales)
  - [10. Missing values and descending order](#10-missing-values-and-descending-order)
- [User Reference](#user-reference)
- [Warnings and Troubleshooting](#warnings-and-troubleshooting)
- [Limitations](#limitations)
- [Speed](#speed)
- [Python-Specific Differences](#python-specific-differences)
- [Other Versions](#other-versions)
- [Citing](#citing)
- [Acknowledgements](#acknowledgements)
- [Bibliography](#bibliography)
- [License](#license)

## Installation

```bash
pip install pyusort            # numpy and pandas
pip install "pyusort[icu]"     # with PyICU, for locales and ICU options
```

pyusort requires Python 3.10 or later, numpy and pandas 1.5 or later.
**PyICU** is optional. With it, text is collated by ICU, the library that
Stata's `ustrsortkey()` and `ustrsortkeyex()` use, so the order of text is
the same as in Stata. Without it, an approximation of the Unicode root
collation is used (see [Limitations](#limitations)), and `locale=` and the
ICU options need PyICU or a `collate=` key function.

The tests run with `python -m unittest tests.test_usort`.

## Quick Start

```python
import pandas as pd
from usort import usort, usort_index

d = pd.DataFrame({"make": ["VW Golf", "Audi", "AMC", None, "VW Polo"],
                  "mpg": [30, 25, 18, 22, 30]})

usort(d, "-mpg make")                   # mpg descending, then make
usort(d, "make", first="VW, pos")       # makes that contain VW first
usort(d, "make", subset=d.mpg > 20)     # only these rows move
usort_index(d, "-mpg make")             # the positions, for d.iloc[]
```

`usort()` returns a sorted copy of the DataFrame, with its index. `usort_index()`
returns the integer positions `p` such that `d.iloc[p]` is sorted.

## How usort Works

### Order of the values

- The sort is **stable**: rows with equal keys keep their original order.
- **Numbers** are compared as numbers, so that `-10 < -5 < -0.5 < 2`.
- **Text** is compared by the collation rules of a locale: letters first,
  then accents, then case, so that `čaj` comes before `Cesta` in English and
  after it in Czech.
- **Missing values** (`None`, `NaN`, `NaT`, `pd.NA` and the empty string
  `""`) come **last** by default, or **first** with `mfirst=True`. With
  `ignorem=True` they are sorted as ordinary values: `""` before all other
  text, `NaN` after all numbers.
- A **descending key** (`-name`) reverses the whole order of that key,
  missing values and words included: `"-x"` puts the missing values first,
  like Stata's `gsort -x, mfirst`.

### Words that come first or last

- `first=` lists words whose rows come **first**, in the order of the
  words; `last=` lists words whose rows come **last**, the first word very
  last. Within the rows of one word, and among the other rows, the values
  are sorted as usual.
- A word matches the **text** of a value: **exactly** (default), as a
  **substring** (`pos`, searched from the left, or `rpos`, from the right)
  or as a **regular expression** (`regex`). The mode is given with
  `first_mode=`/`last_mode=` or, as in Stata, at the end of the string:
  `first="VW, pos"`.
- `ignorecase=True` matches the words regardless of case.
- Words are separated by blanks; a word with blanks is written in double
  quotes (`first='"VW Golf" Audi'`). Apostrophes and backslashes are kept
  (`O'Brien`, `\d+`). An empty word (`""`) matches nothing.
- **Numbers** are matched as text, formatted with `fmt=` (default
  `"%.15g"`), and, with an exact word, as numbers too (`first="3"` matches
  `3.0`). **Categories** are matched by their labels.
- A **missing value** reads `"."` for the words, as in Stata
  (`first=". , pos"` moves the missing values first), unless
  `ignorem=True`.

### Selected rows and groups

- `subset=` (a boolean mask, a slice or integer positions) sorts **only the
  selected rows, among their own positions**; the other rows do not move.
  An empty subset sorts nothing.
- `by=` sorts the rows **within groups**. The groups themselves are put in
  ascending order first, text by code point (byte order) as Stata's `sort`
  does. With both `by=` and `subset=`, all rows are put in group order and
  the selected rows are sorted within their groups.

### Keys

- `keys` is a string or a list of column names, each with an optional
  attached `+` (ascending, default) or `-` (descending): `"-mpg price"`.
- `*` and `?` wildcards are expanded (`"p*"`), repeated columns and the
  `by=` columns are skipped.
- A sign followed by a blank (`"- mpg"`) is an error, as in Stata.

The order is computed from one numeric key per column: a class (missing
first, words that come first, ordinary values, words that come last,
missing last), the rank of the word, and the value itself (numbers) or its
rank in the collation order (text). The keys and the original position are
then sorted together with `numpy.lexsort`, which makes the sort stable.

## Examples

Each example below uses the 14 cars from Stata's `auto` data set and is
self-contained; the output shown was produced by running it with pyusort
2.0.0. The same examples are in the help file of Stata's `usort`.

```python
import numpy as np
import pandas as pd
from usort import usort, usort_index

cars = pd.DataFrame({
    "make": ["AMC Concord", "Buick Opel", "Cad. Deville", "Linc. Mark V",
             "Linc. Versailles", "Merc. Bobcat", "Merc. Zephyr",
             "Olds Starfire", "Pont. Sunbird", "Audi 5000", "Datsun 210",
             "Subaru", "VW Diesel", "VW Rabbit"],
    "mpg": [22, 26, 14, 12, 14, 22, 20, 24, 24, 17, 35, 35, 41, 25],
    "price": [4099, 4453, 11385, 13594, 13466, 3829, 3291, 4195, 4172,
              9690, 4589, 3798, 5397, 4697],
    "rep78": [3, np.nan, 3, 3, 3, 4, 3, 1, 2, 5, 5, 5, 5, 4],
    "foreign": pd.Categorical(["Domestic"] * 9 + ["Foreign"] * 5,
                              categories=["Domestic", "Foreign"])})
```

### 1. Missing values first

```python
usort(cars, "rep78", mfirst=True)[["make", "rep78"]].head(4)
```

```
            make  rep78
1     Buick Opel    NaN
7  Olds Starfire    1.0
8  Pont. Sunbird    2.0
0    AMC Concord    3.0
```

### 2. Several descending keys

```python
usort(cars, "-mpg -price")[["make", "mpg", "price"]].head(4)
```

```
          make  mpg  price
12   VW Diesel   41   5397
10  Datsun 210   35   4589
11      Subaru   35   3798
1   Buick Opel   26   4453
```

`usort_index(cars, "-mpg -price")[:4]` returns `[12, 10, 11, 1]`.

### 3. Sorting a subset of rows

Only the domestic cars are sorted; the foreign cars stay in rows 9–13.

```python
usort(cars, "-mpg -price", subset=cars.foreign == "Domestic")[
    ["make", "mpg", "foreign"]]
```

```
                make  mpg   foreign
1         Buick Opel   26  Domestic
7      Olds Starfire   24  Domestic
8      Pont. Sunbird   24  Domestic
0        AMC Concord   22  Domestic
5       Merc. Bobcat   22  Domestic
6       Merc. Zephyr   20  Domestic
4   Linc. Versailles   14  Domestic
2       Cad. Deville   14  Domestic
3       Linc. Mark V   12  Domestic
9          Audi 5000   17   Foreign
10        Datsun 210   35   Foreign
11            Subaru   35   Foreign
12         VW Diesel   41   Foreign
13         VW Rabbit   25   Foreign
```

### 4. Groups and a substring that comes first

Within each group, the makes that contain `VW` come first.

```python
usort(cars, "make", by="foreign", first="VW, pos")[["make", "foreign"]]
```

```
                make   foreign
0        AMC Concord  Domestic
1         Buick Opel  Domestic
2       Cad. Deville  Domestic
3       Linc. Mark V  Domestic
4   Linc. Versailles  Domestic
5       Merc. Bobcat  Domestic
6       Merc. Zephyr  Domestic
7      Olds Starfire  Domestic
8      Pont. Sunbird  Domestic
12         VW Diesel   Foreign
13         VW Rabbit   Foreign
9          Audi 5000   Foreign
10        Datsun 210   Foreign
11            Subaru   Foreign
```

### 5. Numbers that come first and last

Repair record 3 comes first and 1 last; the missing value stays last.

```python
usort(cars, "rep78", first="3", last="1")[["make", "rep78"]]
```

```
                make  rep78
0        AMC Concord    3.0
2       Cad. Deville    3.0
3       Linc. Mark V    3.0
4   Linc. Versailles    3.0
6       Merc. Zephyr    3.0
8      Pont. Sunbird    2.0
5       Merc. Bobcat    4.0
13         VW Rabbit    4.0
9          Audi 5000    5.0
10        Datsun 210    5.0
11            Subaru    5.0
12         VW Diesel    5.0
7      Olds Starfire    1.0
1         Buick Opel    NaN
```

### 6. Categories

A category is matched by its label (Stata: by its value label).

```python
usort(cars, "foreign", first="Foreign")[["make", "foreign"]].head(3)
```

```
          make  foreign
9    Audi 5000  Foreign
10  Datsun 210  Foreign
11      Subaru  Foreign
```

### 7. A regular expression regardless of case

```python
usort(cars, "make", first="^(linc|merc), regex",
      ignorecase=True)[["make"]].head(5)
```

```
               make
3      Linc. Mark V
4  Linc. Versailles
5      Merc. Bobcat
6      Merc. Zephyr
0       AMC Concord
```

### 8. Sorting a range of rows

The first ten rows are sorted by price (Stata: `usort price in 1/10`); rows
10–13 do not move.

```python
usort(cars, "price", subset=slice(0, 10))[["make", "price"]]
```

```
                make  price
6       Merc. Zephyr   3291
5       Merc. Bobcat   3829
0        AMC Concord   4099
8      Pont. Sunbird   4172
7      Olds Starfire   4195
1         Buick Opel   4453
9          Audi 5000   9690
2       Cad. Deville  11385
4   Linc. Versailles  13466
3       Linc. Mark V  13594
10        Datsun 210   4589
11            Subaru   3798
12         VW Diesel   5397
13         VW Rabbit   4697
```

### 9. Locales

The same words in three locales (needs PyICU):

```python
w = pd.DataFrame({"w": ["Zebra", "Ångström", "čaj", "Chata", "Cesta",
                        "Hrad"]})
for loc in ("en_US", "cs_CZ", "sv_SE"):
    print(loc, list(usort(w, "w", locale=loc).w))
```

```
en_US ['Ångström', 'čaj', 'Cesta', 'Chata', 'Hrad', 'Zebra']
cs_CZ ['Ångström', 'Cesta', 'čaj', 'Hrad', 'Chata', 'Zebra']
sv_SE ['čaj', 'Cesta', 'Chata', 'Hrad', 'Zebra', 'Ångström']
```

In Czech, `č` follows `c` and `ch` follows `h`; in Swedish, `Å` follows
`z`. Without PyICU, `usort(w, "w")` gives the English order.

### 10. Missing values and descending order

```python
x = pd.DataFrame({"x": [3, np.nan, -1, 2]})
list(usort(x, "x").x)                 # [-1.0, 2.0, 3.0, nan]
list(usort(x, "x", mfirst=True).x)    # [nan, -1.0, 2.0, 3.0]
list(usort(x, "-x").x)                # [nan, 3.0, 2.0, -1.0]
```

## User Reference

```python
usort(df, keys, **options)              # a sorted copy of df
usort_index(df, keys, *, by=None, subset=None, first=None, last=None,
            first_mode="exact", last_mode="exact", ignorecase=False,
            mfirst=False, mlast=False, ignorem=False, locale=None,
            strength=None, case_first=None, case_level=None,
            normalization=None, numeric=None, alternate_shifted=None,
            french=None, fmt="%.15g", collate=None)
```

**Arguments**

- `df` : *pandas.DataFrame*<br>
  The data. Columns may be numeric, boolean, text, categorical, datetime or
  timedelta.
- `keys` : *str or list of str*<br>
  Column names with an optional attached `+` or `-`; wildcards `*` and `?`.

**Options**

- `by` : *str or list of str*<br>
  Group columns; the rows are sorted within the groups.
- `subset` : *boolean mask, slice or integer positions*<br>
  Only these rows are sorted, among their own positions. A mask must have
  one value per row; `pd.NA` counts as `False`. Positions outside the data
  are ignored; negative positions count from the end, as in Python.
- `first`, `last` : *str or list of str*<br>
  Words whose rows come first or last; a string may end in `", pos"`,
  `", rpos"` or `", regex"`.
- `first_mode`, `last_mode` : *{"exact", "pos", "rpos", "regex"}*<br>
  How the words are matched (Stata's names `strpos`, `ustrpos`, `strrpos`,
  `ustrrpos`, `regexm` and `ustrregexm` are accepted too).
- `ignorecase` : *bool*<br>
  Match the words regardless of case.
- `mfirst`, `mlast`, `ignorem` : *bool*<br>
  Missing values first, last (default) or sorted as ordinary values (they
  are then not matched by the words).
- `locale` : *str*<br>
  An ICU locale such as `"cs_CZ"`; needs PyICU. Default: `"en_US"`.
- `strength` (1–5), `case_first` (`"off"`, `"upper"`, `"lower"`),
  `case_level`, `normalization`, `numeric`, `alternate_shifted`, `french`
  (bool)<br>
  ICU collator settings, as in Stata's `ustrsortkeyex()`; need PyICU.
- `fmt` : *str*<br>
  The printf format of numbers matched as text; default `"%.15g"`.
- `collate` : *callable*<br>
  A sort-key function for text, used instead of ICU (e.g.
  `locale.strxfrm`).

**Returns**

`usort()` returns a new DataFrame; `usort_index()` returns a numpy array of
integer positions. The module attributes tell whether PyICU was found and
give the version (the name `usort` alone is the function after
`from usort import usort`):

```python
import usort as us
us.HAS_ICU                              # False without PyICU
us.__version__                          # '2.0.0'
```

## Warnings and Troubleshooting

### Errors (*UsortError*)

`UsortError` is a subclass of `ValueError`. It is raised before anything is
sorted, so the data are never changed:

- `mfirst and mlast may not be combined`;
- a detached sign (`"- mpg"`) or a column that does not exist;
- an unknown mode, an invalid regular expression in `first=`/`last=`;
- `locale=` or an ICU option without PyICU (install `pyusort[icu]` or pass
  `collate=`);
- a mask whose length differs from the number of rows.

| Symptom | Cause | What to do |
|---|---|---|
| Text order differs from Stata | PyICU is not installed | `pip install "pyusort[icu]"` |
| `first="0.5, pos"` matches other rows than in Stata | Stata formats numbers with `%21.0g` (`.5`), pyusort with `%.15g` (`0.5`) | pass `fmt=` or match exactly |
| A word with blanks does not match | words are split at blanks | put it in double quotes: `'"VW Golf"'` |

## Limitations

- **Without PyICU**, text is ordered by an approximation of the Unicode
  root collation: letters without accents and case first, then accents,
  then case (lowercase first). It agrees with ICU for ordinary letters and
  accented Latin letters, but the relative order of ASCII punctuation
  (`\`, `'`, `-`, `.`, `_`) and of some letters (`Ø`, `Æ`, `ł`) may differ.
- There is one kind of missing value; Stata's `.a`–`.z` have no
  equivalent.
- Stata's value labels correspond to categories; other mapped labels are
  not read.
- The sort is done in memory; pyusort returns a copy and does not set a
  "sorted by" flag.

## Speed

Seconds for one million rows (best of three; Apple M5 Max). `x` is a
number with 1% missing values, `s` a random eight-letter string, `g` a
group number 0–99.

| Case | pandas `sort_values` | pyusort 2.0.0 | Stata `sort`/`gsort` | Stata `usort` 2.0.0 |
|---|---:|---:|---:|---:|
| `x` ascending | 0.090 | 0.076 | 0.180 | 0.186 |
| `x` descending | | 0.076 | 0.379 | 0.275 |
| `s` ascending | 0.176 | 1.093 | 0.168 | 0.517 |
| `s` descending | | 1.080 | 0.306 | 0.656 |
| `g` ascending, `x` descending | | 0.131 | 0.442 | 0.317 |
| `x` by `g` | | 0.159 | | 0.338 |
| `x` for half of the rows | | 0.137 | | 0.528 |
| `s` with `first="a, pos"` | | 1.164 | | 0.720 |

Numbers are sorted as fast as by `sort_values`. Text is slower because each
distinct string gets a collation key in Python (by PyICU or by the
approximation).

## Python-Specific Differences

- Negative subset positions count from the end of the data, as Python's
  indexing does; R, Julia and MATLAB ignore positions outside `1:n`.
- `fmt=` defaults to `"%.15g"` (Stata: `%21.0g`), so `0.5` reads `0.5`
  rather than `.5`.
- Datetime and timedelta columns are compared as numbers.

## Other Versions

The same command, with the same rules and the same examples, exists for:

- **Stata**: [usort](https://github.com/econcz/stata-usort) 2.0.0 (SSC: `ssc install usort`);
- **R**: [rusort](https://github.com/econcz/rusort) (data frames, ICU through stringi);
- **Julia**: [USort.jl](https://github.com/econcz/USort.jl) (NamedTuples, Dicts and DataFrames);
- **MATLAB and GNU Octave**: [musort](https://github.com/econcz/musort) (tables and structures).

## Citing

If you use usort in your work, please cite

> Bolotov, I. (2024). USORT: Stata module to perform locale-based ascending
> and descending sort that supports conditional statements, observation
> ranges, and user-defined handling of substrings and missing values.
> Statistical Software Components S459385, Boston College Department of
> Economics. https://ideas.repec.org/c/boc/bocode/s459385.html

and the version of the package you used (`us.__version__` after `import usort as us`):

pyusort, version 2.0.0: Stable, locale-aware sorting of pandas DataFrames
[Python package].
[https://github.com/econcz/pyusort](https://github.com/econcz/pyusort)

```bibtex
@software{pyusort,
  author  = {Bolotov, Ilya},
  title   = {pyusort: Stable, Locale-Aware Sorting of pandas DataFrames},
  version = {2.0.0},
  url     = {https://github.com/econcz/pyusort}
}
```

## Acknowledgements

The preparation of version 2.0.0 — code, tests and documentation — was
assisted by Claude (Anthropic), an AI assistant.

## Bibliography

- Bolotov, I. (2024). USORT: Stata module to perform locale-based ascending
  and descending sort. Statistical Software Components S459385, Boston
  College Department of Economics.
- Unicode Consortium. *Unicode Technical Standard #10: Unicode Collation
  Algorithm*. https://www.unicode.org/reports/tr10/

## License

MIT License — see the
[LICENSE](https://github.com/econcz/pyusort/blob/main/LICENSE) file.
