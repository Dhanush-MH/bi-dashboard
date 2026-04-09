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
    """Return a plain-text summary: shape, columns, dtypes, nulls."""
    if df is None:
        return "No data loaded."

    def short_dtype(dt):
        s = str(dt)
        if s.startswith('datetime'): return 'datetime'
        if s.startswith('float'):    return 'float'
        if s.startswith('int'):      return 'int'
        if s.startswith('object'):   return 'str'
        return s[:8]

    col_w = max(len(c) for c in df.columns) + 2
    lines = [
        f"Rows: {df.shape[0]:,}   Columns: {df.shape[1]}",
        "",
        f"{'Column':{col_w}} {'Dtype':<10} {'Non-Null':>10} {'Nulls':>7}",
        "-" * (col_w + 30),
    ]
    for col in df.columns:
        lines.append(
            f"{col:{col_w}} {short_dtype(df[col].dtype):<10}"
            f" {df[col].count():>10,} {df[col].isnull().sum():>7}"
        )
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
                start = pd.to_datetime(val[1])
                end   = pd.to_datetime(val[2])
                col_dt = pd.to_datetime(filtered[col])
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