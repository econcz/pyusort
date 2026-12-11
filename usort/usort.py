"""Stable, locale-aware sorting of a pandas DataFrame (port of Stata usort).

Rules shared by all ports (Stata, Python, R, Julia, MATLAB/Octave):

* the sort is stable: tied rows keep their original order;
* numbers are compared as numbers, strings by the collation rules of a
  locale (ICU through PyICU when installed, otherwise an approximation of
  the root collation: accents and case are compared after the letters);
* missing values (None, NaN, NaT, pd.NA and the empty string "") come last,
  or first with ``mfirst=True``; ``ignorem=True`` sorts them as ordinary
  values (strings first, numbers last);
* ``first`` and ``last`` list words whose rows come first (in the order of
  the words) or last (the first word very last); a word matches the text of
  a value exactly, as a substring (``pos``/``rpos``) or as a regular
  expression (``regex``); numbers are matched as text in ``fmt`` and as
  numbers, categories by their labels; missing values read ``"."``
  unless ``ignorem=True``;
* a descending key (``-name``) reverses the whole order of that key,
  missing values and words included;
* ``subset`` sorts only the selected rows, among their own positions; the
  other rows do not move; ``by`` sorts within groups.

The same command exists for Stata (usort), R (rusort), Julia (USort.jl)
and MATLAB/GNU Octave (musort); see https://github.com/econcz/pyusort.
"""

import re
import unicodedata
from fnmatch import fnmatchcase

import numpy as np
import pandas as pd

try:                                    # optional: ICU collation
    import icu
except ImportError:                     # pragma: no cover
    icu = None

__all__ = ["usort", "usort_index", "UsortError", "HAS_ICU"]

HAS_ICU = icu is not None

_MODES = {"exact": "exact", "pos": "pos", "rpos": "rpos", "regex": "regex",
          "strpos": "pos", "ustrpos": "pos", "strrpos": "rpos",
          "ustrrpos": "rpos", "regexm": "regex", "ustrregexm": "regex"}


class UsortError(ValueError):
    """Invalid arguments of usort (the data are never changed)."""


def _approx_key(s):
    """Root-collation approximation: letters, then accents, then case."""
    nfd = unicodedata.normalize("NFD", s)
    base = "".join(c for c in nfd if not unicodedata.combining(c))
    return (base.casefold(), nfd.casefold(), s.swapcase(), s)  # maß > mass


def _approx_rank(u):
    """Ranks 1, 2, ... of distinct texts u in the order of _approx_key."""
    ascii_ = np.fromiter((x.isascii() for x in u), bool, len(u))
    k1 = np.strings.lower(u.astype(str)).astype(object)
    k2, k3 = k1.copy(), np.strings.swapcase(u.astype(str)).astype(object)
    for i in np.flatnonzero(~ascii_):           # the rest in pure Python
        k1[i], k2[i], k3[i], _ = _approx_key(u[i])
    order = np.lexsort((u.astype(str), k3.astype(str), k2.astype(str),
                        k1.astype(str)))
    rank = np.empty(len(u))
    rank[order] = np.arange(1, len(u) + 1)
    return rank


def _collator(locale, opts):
    if icu is None:
        if locale is not None or any(v is not None for v in opts.values()):
            raise UsortError("locale and collation options need PyICU "
                             "(pip install PyICU), or pass collate=")
        return None
    c = icu.Collator.createInstance(icu.Locale(locale or "en_US"))
    A, V = icu.UCollAttribute, icu.UCollAttributeValue
    strength = {1: V.PRIMARY, 2: V.SECONDARY, 3: V.TERTIARY,
                4: V.QUATERNARY, 5: V.IDENTICAL}
    if opts["strength"] is not None:
        c.setAttribute(A.STRENGTH, strength[opts["strength"]])
    if opts["case_first"] is not None:
        c.setAttribute(A.CASE_FIRST, {"off": V.OFF, "upper": V.UPPER_FIRST,
                                      "lower": V.LOWER_FIRST}
                       [opts["case_first"]])
    for name, attr in (("case_level", A.CASE_LEVEL),
                       ("normalization", A.NORMALIZATION_MODE),
                       ("numeric", A.NUMERIC_COLLATION),
                       ("french", A.FRENCH_COLLATION)):
        if opts[name] is not None:
            c.setAttribute(attr, V.ON if opts[name] else V.OFF)
    if opts["alternate_shifted"] is not None:
        c.setAttribute(A.ALTERNATE_HANDLING, V.SHIFTED
                       if opts["alternate_shifted"] else V.NON_IGNORABLE)
    return c


def _check_opts(opts):
    if opts["strength"] not in (None, 1, 2, 3, 4, 5):
        raise UsortError("strength must be 1 to 5")
    if opts["case_first"] not in (None, "off", "upper", "lower"):
        raise UsortError("case_first must be 'off', 'upper' or 'lower'")


def _parse_keys(keys, columns, by):
    tokens = keys.split() if isinstance(keys, str) else list(keys)
    out, seen = [], set(by)
    for tok in tokens:
        tok = str(tok)
        m = re.fullmatch(r"([+-]?)(\S.*)", tok.strip())
        if not m or m.group(2)[0] in "+-":
            raise UsortError(f"a sign must be attached to a name: {tok!r}")
        sign, name = m.groups()
        if any(ch in name for ch in "*?["):
            names = [c for c in columns if fnmatchcase(str(c), name)]
        else:
            names = [c for c in columns if str(c) == name]
        if not names:
            raise UsortError(f"variable {name} not found")
        for c in names:
            if c not in seen:
                seen.add(c)
                out.append((c, sign == "-"))
    return out


def _parse_words(spec, mode, option):
    if spec is None:
        return [], "exact"
    if isinstance(spec, str):
        m = re.fullmatch(r"(.*?),\s*([A-Za-z]+)\s*", spec, re.S)
        if m and m.group(2).lower() in _MODES:
            spec, mode = m.group(1), m.group(2)
        words = [a if b == "" else b         # blanks and double quotes
                 for a, b in re.findall(r'"([^"]*)"|(\S+)', spec)]
    else:
        words = [str(w) for w in spec]
    mode = _MODES.get(str(mode).lower())
    if mode is None:
        raise UsortError(f"{option}: mode must be exact, pos, rpos or regex")
    if mode == "regex":
        for w in words:
            try:
                re.compile(w)
            except re.error as e:
                raise UsortError(f"{option}: invalid regular expression "
                                 f"{w!r} ({e})") from None
    return words, mode


def _column(s, fmt, collator, collate, need_text=True):
    """Value key k, missing mask, text for matching, numbers (or None)."""
    n = len(s)
    if isinstance(s.dtype, pd.CategoricalDtype):
        codes = s.cat.codes.to_numpy()
        miss = codes < 0
        labels = np.array([str(c) for c in s.cat.categories], dtype=object)
        text = np.where(miss, None, labels[np.where(miss, 0, codes)])
        return codes.astype(float), miss, text, None, False
    if pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s):
        x = pd.to_numeric(s, errors="coerce").to_numpy(dtype=float,
                                                       na_value=np.nan)
        miss = np.isnan(x)
        text = np.array([None if m else fmt % v for v, m in zip(x, miss)],
                        dtype=object) if need_text else None
        return np.where(miss, np.inf, x), miss, text, x, False  # . largest
    if pd.api.types.is_datetime64_any_dtype(s) or \
            pd.api.types.is_timedelta64_dtype(s):
        miss = s.isna().to_numpy()
        x = s.to_numpy().view("int64").astype(float)
        text = np.array([None if m else str(v) for v, m in zip(s, miss)],
                        dtype=object)
        return np.where(miss, 0.0, x), miss, text, None, False
    v = pd.Series(s.to_numpy(dtype=object), dtype=object)
    miss = v.isna().to_numpy(dtype=bool, copy=True)
    t = v[~miss].map(str).to_numpy(dtype=object)
    miss[np.flatnonzero(~miss)[t == ""]] = True  # "" is missing
    t = t[t != ""]
    text = np.full(n, None, dtype=object)
    text[~miss] = t
    codes, uniq = pd.factorize(t)               # keys for unique texts
    if collate is not None:
        keyf = collate
    elif collator is not None:
        keyf = collator.getSortKey
    else:                                       # vectorized _approx_key
        k = np.zeros(n)
        k[~miss] = _approx_rank(np.asarray(uniq, dtype=object))[codes]
        return k, miss, text, None, True
    rank, prev, r = np.zeros(len(uniq)), object(), 0
    keys = [keyf(u) for u in uniq]
    for i in sorted(range(len(uniq)), key=keys.__getitem__):
        if keys[i] != prev:
            r, prev = r + 1, keys[i]
        rank[i] = r
    k = np.zeros(n)
    k[~miss] = rank[codes]
    return k, miss, text, None, True


def _match(text, nums, words, mode, ignorecase):
    """Index (1, 2, ...) of the first matching word, 0 if none."""
    out = np.zeros(len(text), dtype=int)
    ser = pd.Series(text, dtype=object)
    low = ser.str.lower() if ignorecase else ser
    for j, w in enumerate(words, 1):
        if w == "":                         # an empty word matches nothing
            continue
        if mode == "exact":
            hit = (low == (w.lower() if ignorecase else w)).to_numpy()
            if nums is not None:
                try:
                    hit = hit | (nums == float(w))
                except ValueError:
                    pass
        elif mode == "regex":
            rx = re.compile(w, re.I if ignorecase else 0)
            hit = np.array([isinstance(v, str) and rx.search(v) is not None
                            for v in text], dtype=bool)
        else:
            hit = ser.str.contains(w, regex=False, na=False,
                                   case=not ignorecase).to_numpy(dtype=bool)
        hit = np.asarray(hit, dtype=bool) & ser.notna().to_numpy()
        out[(out == 0) & hit] = j
    return out


def usort_index(df, keys, *, by=None, subset=None, first=None, last=None,
                first_mode="exact", last_mode="exact", ignorecase=False,
                mfirst=False, mlast=False, ignorem=False, locale=None,
                strength=None, case_first=None, case_level=None,
                normalization=None, numeric=None, alternate_shifted=None,
                french=None, fmt="%.15g", collate=None):
    """Positions p such that ``df.iloc[p]`` is sorted (see :func:`usort`)."""
    if not isinstance(df, pd.DataFrame):
        raise UsortError("df must be a pandas DataFrame")
    if mfirst and mlast:
        raise UsortError("mfirst and mlast may not be combined")
    by = [] if by is None else ([by] if isinstance(by, str) else list(by))
    for b in by:
        if b not in df.columns:
            raise UsortError(f"variable {b} not found")
    opts = dict(strength=strength, case_first=case_first,
                case_level=case_level, normalization=normalization,
                numeric=numeric, alternate_shifted=alternate_shifted,
                french=french)
    _check_opts(opts)
    try:
        fmt % 1.5
    except (TypeError, ValueError):
        raise UsortError(f"invalid format {fmt!r}") from None
    spec = _parse_keys(keys, list(df.columns), by)
    fw, fm = _parse_words(first, first_mode, "first")
    lw, lm = _parse_words(last, last_mode, "last")
    collator = _collator(locale, opts) if collate is None else None
    n = len(df)
    sel = np.ones(n, dtype=bool)
    if subset is not None:
        sel[:] = False
        if isinstance(subset, slice):
            sel[subset] = True
        else:
            a = pd.Series(subset).to_numpy(dtype=object)
            if len(a) and all(isinstance(v, (bool, np.bool_)) or
                              v is None or v is pd.NA or
                              (isinstance(v, float) and np.isnan(v))
                              for v in a) and any(
                    isinstance(v, (bool, np.bool_)) for v in a):
                if len(a) != n:             # a mask: missing = not selected
                    raise UsortError("subset must have one value per row")
                sel = np.array([isinstance(v, (bool, np.bool_))
                                and bool(v) for v in a])
            else:                           # positions; others are ignored
                pos = [int(v) for v in a if v is not None and v is not pd.NA
                       and not (isinstance(v, float) and np.isnan(v))]
                pos = [v + n if v < 0 else v for v in pos]
                sel[[v for v in pos if 0 <= v < n]] = True

    def bykeys(rows):                       # as Stata's sort: "" first,
        cols = []                           # numeric missing last, text
        for name in by:                     # in code-point (byte) order
            k, miss, _, _, is_str = _column(
                df[name].iloc[rows].reset_index(drop=True), fmt, None,
                str, need_text=False)
            c = np.full(len(rows), 4.0)
            c[miss] = 3.0 if is_str else 5.0
            cols += [c, k]
        return cols

    base = np.arange(n)                     # all rows sorted by `by`
    if by and n > 1:
        base = np.lexsort([base] + bykeys(base)[::-1])
    idx = np.flatnonzero(sel[base])         # selected, in that order
    if len(idx) < 2:
        return base
    rows = base[idx]
    cols = bykeys(rows)                     # primary key first
    for name, desc in spec:
        k, miss, text, nums, is_str = _column(
            df[name].iloc[rows].reset_index(drop=True), fmt, collator,
            collate, need_text=bool(fw or lw))
        c = np.full(len(idx), 4.0)
        if mfirst and not ignorem:
            c[miss] = 0.0
        elif ignorem:
            c[miss] = 3.0 if is_str else 5.0
        else:
            c[miss] = 8.0
        r = np.zeros(len(idx))
        if fw or lw:
            if not ignorem:                 # as Stata: missing reads "."
                text = np.where(miss, ".", text)
            m1 = _match(text, nums, fw, fm, ignorecase) if fw else 0 * r
            m2 = _match(text, nums, lw, lm, ignorecase) if lw else 0 * r
            m2 = np.where(m1 > 0, 0, m2)
            c[m1 > 0], r[m1 > 0] = 2.0, m1[m1 > 0]
            c[m2 > 0], r[m2 > 0] = 6.0, len(lw) - m2[m2 > 0] + 1
        if desc:
            c, r, k = -c, -r, -k
        cols += [c, r, k]
    order = np.lexsort([np.arange(len(idx))] + cols[::-1])
    p = base.copy()
    p[idx] = rows[order]
    return p


def usort(df, keys, **options):
    """Sort a DataFrame like Stata's usort; returns a sorted copy.

    Parameters
    ----------
    df : pandas.DataFrame
    keys : str or list of str
        Column names, each with an optional attached ``+`` (ascending,
        default) or ``-`` (descending), e.g. ``"-mpg price"``; ``*`` and
        ``?`` wildcards are expanded; duplicates and ``by`` columns are
        skipped.
    by : str or list of str, optional
        Group columns, sorted ascending before the keys.
    subset : boolean mask, slice or integer positions, optional
        Only these rows are sorted, among their own positions.
    first, last : str or list of str, optional
        Words whose rows come first or last; a string may end in
        ``", pos"``, ``", rpos"`` or ``", regex"`` as in Stata.
    first_mode, last_mode : {"exact", "pos", "rpos", "regex"}
    ignorecase : bool
        Match the words regardless of case.
    mfirst, mlast, ignorem : bool
        Missing values first, last (default) or as ordinary values.
    locale : str, optional
        ICU locale such as ``"cs_CZ"`` (needs PyICU).
    strength, case_first, case_level, normalization, numeric,
    alternate_shifted, french : ICU collator settings (need PyICU).
    fmt : str
        printf format of numbers matched as text, default ``"%.15g"``.
    collate : callable, optional
        A sort-key function for strings, used instead of ICU.
    """
    return df.iloc[usort_index(df, keys, **options)]
