import pandas as pd
import plotly.graph_objects as go
import os
import tempfile

EXPORT_DIR = tempfile.gettempdir()


def export_csv(df, filename='filtered_data.csv'):
    """Save DataFrame to a temp CSV and return the file path."""
    try:
        path = os.path.join(EXPORT_DIR, filename)
        df.to_csv(path, index=False)
        return path
    except Exception as e:
        return f"Export error: {str(e)}"


def export_chart(fig, filename='chart.png'):
    """Save a plotly figure as PNG (requires kaleido) or fall back to HTML."""
    try:
        path = os.path.join(EXPORT_DIR, filename)
        fig.write_image(path, scale=2)
        return path
    except Exception:
        # fallback: export as interactive HTML if kaleido not installed
        html_path = os.path.join(EXPORT_DIR, filename.replace('.png', '.html'))
        fig.write_html(html_path)
        return html_path


def get_numeric_cols(df):
    """Return list of numeric column names."""
    return df.select_dtypes(include='number').columns.tolist() if df is not None else []


def get_categorical_cols(df):
    """Return list of categorical/object column names."""
    return df.select_dtypes(include=['object', 'category']).columns.tolist() if df is not None else []


def get_date_cols(df):
    """Return list of columns that can be parsed as dates."""
    if df is None:
        return []
    candidates = []
    for col in df.columns:
        if 'date' in col.lower() or 'time' in col.lower():
            candidates.append(col)
        else:
            try:
                pd.to_datetime(df[col].dropna().head(10))
                candidates.append(col)
            except Exception:
                pass
    return candidates


def df_info_text(df):
    """Return a one-line summary string for display."""
    if df is None:
        return "No data loaded."
    return f"{df.shape[0]:,} rows × {df.shape[1]} columns"