import pandas as pd
import numpy as np

ANOMALY_STD_THRESHOLD = 2
TOP_N_DEFAULT = 5


def top_bottom_performers(df, col, n=TOP_N_DEFAULT):
    """
    Return top N and bottom N rows sorted by col.
    Returns two DataFrames: (top_df, bottom_df)
    """
    try:
        sorted_df = df.sort_values(col, ascending=False)
        top = sorted_df.head(n).reset_index(drop=True)
        bottom = sorted_df.tail(n).sort_values(col).reset_index(drop=True)
        return top, bottom
    except Exception as e:
        empty = pd.DataFrame({'error': [str(e)]})
        return empty, empty


def detect_anomalies(df, col):
    """
    Flag rows where col is more than ANOMALY_STD_THRESHOLD std devs from mean.
    Returns a DataFrame of anomalous rows with an extra 'z_score' column.
    """
    try:
        mean = df[col].mean()
        std = df[col].std()
        if std == 0:
            return pd.DataFrame(columns=df.columns.tolist() + ['z_score'])
        df = df.copy()
        df['z_score'] = ((df[col] - mean) / std).round(2)
        anomalies = df[df['z_score'].abs() > ANOMALY_STD_THRESHOLD]
        return anomalies.reset_index(drop=True)
    except Exception as e:
        return pd.DataFrame({'error': [str(e)]})


def trend_summary(df, date_col, value_col):
    """
    Compare first-half vs second-half average of value_col.
    Returns a plain-text summary string.
    """
    try:
        tmp = df[[date_col, value_col]].copy()
        tmp[date_col] = pd.to_datetime(tmp[date_col])
        tmp = tmp.sort_values(date_col)

        mid = len(tmp) // 2
        first_half_avg = tmp[value_col].iloc[:mid].mean()
        second_half_avg = tmp[value_col].iloc[mid:].mean()
        change = second_half_avg - first_half_avg
        pct = (change / first_half_avg * 100) if first_half_avg != 0 else 0

        direction = "up" if change > 0 else "down"
        lines = [
            f"Trend analysis: {value_col}",
            f"  First half average : {first_half_avg:.2f}",
            f"  Second half average: {second_half_avg:.2f}",
            f"  Change             : {change:+.2f} ({pct:+.1f}%) — trending {direction}",
        ]
        return "\n".join(lines)
    except Exception as e:
        return f"Trend error: {str(e)}"


def generate_all_insights(df, value_col, date_col=None, n=TOP_N_DEFAULT):
    """
    Master function called from app.py.
    Returns (top_df, bottom_df, anomaly_df, trend_text).
    """
    top, bottom = top_bottom_performers(df, value_col, n)
    anomalies = detect_anomalies(df, value_col)

    if date_col and date_col in df.columns:
        trend = trend_summary(df, date_col, value_col)
    else:
        trend = "Select a date column to see trend analysis."

    return top, bottom, anomalies, trend