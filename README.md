# pyusort 2.0.0

The Python version of the Stata command `usort` 2.0.0. It sorts a pandas DataFrame stably, with words that come first or last, placement of missing values, and in-place sorting of a subset of rows. Ports with the same rules: `rusort` (R), `USort.jl` (Julia), `musort` (MATLAB/Octave).

```python
import pandas as pd
from usort import usort, usort_index

d = pd.DataFrame({"make": ["VW Golf", "Audi", "AMC", None, "VW Polo"],
                  "mpg": [30, 25, 18, 22, 30]})
usort(d, "-mpg make")                    # mpg descending, then make
usort(d, "make", first="VW, pos")        # makes containing VW first
usort(d, "make", subset=d.mpg > 20)       # only these rows move
usort(d, "make", locale="cs_CZ")         # needs PyICU
```

The rules are the same in every version:

- **Stable:** tied rows keep their original order.
- **Values:** numbers are compared as numbers, and text by the collation rules of a locale.
- **Missing values** (and empty strings) come last. `mfirst` puts them first, and `ignorem` sorts them as ordinary values.
- **`first` / `last`:** words whose rows come first (in the order of the words) or last (the first word very last). A word matches exactly, as a substring (`pos`/`rpos`) or as a regular expression (`regex`), optionally regardless of case. Numbers are matched as text and as numbers; categories/factors are matched by their labels.
- **Descending keys** (`-name`) reverse the whole order of that key, missing values and words included.
- **`subset`:** only the selected rows are sorted, among their own positions; the other rows do not move.
- **`by`:** the rows are sorted within groups.
- **Invalid calls** (`mfirst` with `mlast`, a detached sign, an unknown column, a bad regular expression) raise an error, and the data are not changed.

Text is collated by ICU through PyICU (`pip install pyusort[icu]`) when it is installed. Without it, an approximation of the root collation is used (letters first, then accents, then case), and `locale` needs PyICU or a `collate=` key function.

Options: `by`, `subset` (mask, slice or positions), `first`, `last`, `first_mode`, `last_mode`, `ignorecase`, `mfirst`, `mlast`, `ignorem`, `locale`, `strength`, `case_first`, `case_level`, `normalization`, `numeric`, `alternate_shifted`, `french`, `fmt` (default `%.15g`) and `collate`.

Tests: `python -m unittest tests.test_usort`.
