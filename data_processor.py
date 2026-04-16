import pandas as pd
import numpy as np

SUPPORTED_FORMATS = ['.csv', '.xlsx', '.xls']
ANOMALY_STD_THRESHOLD = 2
MAX_ROWS = 50_000


def load_data(file):
    """Load a CSV or Excel file, clean it, and return a DataFrame."""
    try:
        if file.name.endswith('.csv'):
            df = pd.read_csv(file.name, encoding='unicode_escape', nrows=MAX_ROWS)
        elif file.name.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(file.name, nrows=MAX_ROWS)
        else:
            raise ValueError(f"Unsupported format. Use: {SUPPORTED_FORMATS}")
        df = basic_clean(df)
        rows = len(df)
        msg = f"File loaded successfully! ({rows:,} rows"
        msg += " — sampled from larger file)" if rows == MAX_ROWS else ")"
        return df, msg
    except Exception as e:
        return None, f"Error loading file: {str(e)}"


def basic_clean(df):
    """Drop fully empty rows/cols, forward-fill missing values, parse date cols."""
    df = df.dropna(how='all').dropna(axis=1, how='all')
    df = df.ffill().bfill()
    df.columns = df.columns.str.strip()
    for col in df.columns:
        if any(k in col.lower() for k in ['date', 'time']):
            try:
                df[col] = pd.to_datetime(df[col])
            except Exception:
                pass
    return df


def get_summary(df):
    """Return a rich plain-text summary report of the DataFrame."""
    if df is None:
        return "No data loaded."

    def short_dtype(dt):
        s = str(dt)
        if s.startswith('datetime'): return 'datetime'
        if s.startswith('float'):    return 'float'
        if s.startswith('int'):      return 'int'
        if s.startswith('object'):   return 'text'
        return s[:8]

    num_cols = df.select_dtypes(include='number').columns.tolist()
    cat_cols = df.select_dtypes(include=['object','category']).columns.tolist()
    date_cols = [c for c in df.columns if 'date' in c.lower() or 'time' in c.lower()]
    total_missing = df.isnull().sum().sum()
    dup_rows = df.duplicated().sum()

    lines = []

    # ── Header ──────────────────────────────────────────────────────────
    lines += [
        "=" * 55,
        "           DATASET SUMMARY REPORT",
        "=" * 55,
        "",
        f"  Total Rows       : {df.shape[0]:,}",
        f"  Total Columns    : {df.shape[1]}",
        f"  Numeric Columns  : {len(num_cols)}",
        f"  Text Columns     : {len(cat_cols)}",
        f"  Date Columns     : {len(date_cols)}",
        f"  Missing Values   : {total_missing} {'✓ Clean!' if total_missing == 0 else '⚠ Needs attention'}",
        f"  Duplicate Rows   : {dup_rows} {'✓ None' if dup_rows == 0 else '⚠ Found'}",
        "",
    ]

    # ── Column details ───────────────────────────────────────────────────
    col_w = max(len(c) for c in df.columns) + 2
    lines += [
        "-" * 55,
        f"  {'COLUMN':{col_w}} {'TYPE':<10} {'NULLS':>6}  SAMPLE VALUES",
        "-" * 55,
    ]
    for col in df.columns:
        nulls = df[col].isnull().sum()
        dtype = short_dtype(df[col].dtype)
        # get 2 sample values
        samples = df[col].dropna().unique()[:2]
        sample_str = ', '.join(str(s)[:15] for s in samples)
        null_str = str(nulls) if nulls > 0 else '-'
        lines.append(f"  {col:{col_w}} {dtype:<10} {null_str:>6}  {sample_str}")

    # ── Quick stats for numeric cols ─────────────────────────────────────
    if num_cols:
        lines += [
            "",
            "-" * 55,
            "  NUMERIC COLUMN QUICK STATS",
            "-" * 55,
            f"  {'COLUMN':{col_w}} {'MIN':>10} {'MAX':>12} {'MEAN':>12}",
            "-" * 55,
        ]
        for col in num_cols:
            mn  = df[col].min()
            mx  = df[col].max()
            avg = df[col].mean()
            lines.append(f"  {col:{col_w}} {mn:>10.1f} {mx:>12.1f} {avg:>12.1f}")

    lines += ["", "=" * 55]
    return "\n".join(lines)


def profile_data(df):
    """
    Return a dict with numeric_stats, cat_stats, missing, correlation.
    cat_stats includes mode for each categorical column.
    """
    if df is None:
        return {}

    num_cols = df.select_dtypes(include='number').columns.tolist()
    cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

    numeric_stats = df[num_cols].describe().T if num_cols else pd.DataFrame()

    cat_stats = {}
    for col in cat_cols:
        vc = df[col].value_counts().reset_index()
        vc.columns = [col, 'count']
        mode_val = df[col].mode()[0] if not df[col].mode().empty else 'N/A'
        vc['mode'] = mode_val
        cat_stats[col] = vc

    missing = df.isnull().sum().reset_index()
    missing.columns = ['column', 'missing_count']
    missing = missing[missing['missing_count'] > 0]

    correlation = df[num_cols].corr() if len(num_cols) > 1 else pd.DataFrame()

    return {
        'numeric_stats': numeric_stats,
        'cat_stats':     cat_stats,
        'missing':       missing,
        'correlation':   correlation,
    }


def apply_filters(df, filters: dict):
    """
    Apply a dict of filters to the DataFrame.

    filters format:
      { 'col': (min_val, max_val) }              <- numeric
      { 'col': ['val1', 'val2'] }                <- categorical
      { 'col': ('date', 'YYYY-MM-DD', 'YYYY-MM-DD') }  <- date range
    """
    if df is None or not filters:
        return df
    filtered = df
    for col, val in filters.items():
        if col not in filtered.columns:
            continue
        if isinstance(val, tuple) and len(val) == 3 and val[0] == 'date':
            try:
                s, e = str(val[1]).strip(), str(val[2]).strip()
                # accept year only e.g. "2014" → "2014-01-01" / "2014-12-31"
                if len(s) == 4 and s.isdigit():
                    s = f"{s}-01-01"
                if len(e) == 4 and e.isdigit():
                    e = f"{e}-12-31"
                start  = pd.to_datetime(s, dayfirst=False)
                end    = pd.to_datetime(e, dayfirst=False) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
                col_dt = pd.to_datetime(filtered[col], errors='coerce')
                filtered = filtered[(col_dt >= start) & (col_dt <= end)]
            except Exception:
                pass
        elif isinstance(val, tuple) and len(val) == 2:
            lo, hi = val
            filtered = filtered[(filtered[col] >= lo) & (filtered[col] <= hi)]
        elif isinstance(val, list) and len(val) > 0:
            filtered = filtered[filtered[col].isin(val)]
    return filtered.reset_index(drop=True)


def get_column_ranges(df):
    """Return min/max for numeric cols and unique values for categorical cols."""
    if df is None:
        return {}, {}
    num_cols = df.select_dtypes(include='number').columns.tolist()
    cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
    ranges  = {col: (float(df[col].min()), float(df[col].max())) for col in num_cols}
    uniques = {col: df[col].dropna().unique().tolist() for col in cat_cols}
    return ranges, uniques