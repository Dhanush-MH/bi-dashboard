import os
import gradio as gr
import pandas as pd

from data_processor import (
    load_data, get_summary, profile_data,
    apply_filters, get_column_ranges,
)
from visualizations import (
    time_series_chart, distribution_chart,
    category_chart, scatter_chart, correlation_heatmap,
)
from insights import generate_all_insights
from utils import (
    export_csv, export_chart,
    get_numeric_cols, get_categorical_cols, get_date_cols,
)


# ── Tab 1 helpers ─────────────────────────────────────────────────────────────

def load_sample(filename):
    """Load a file from the data/ folder without browser upload."""
    if not filename:
        return None, "No file selected.", "", gr.update(), gr.update(), gr.update(), pd.DataFrame()
    import types
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    fake = types.SimpleNamespace(name=os.path.join(data_dir, filename))
    df, msg = load_data(fake)
    if df is None:
        return None, msg, "", gr.update(), gr.update(), gr.update(), pd.DataFrame()
    return (
        df, msg, get_summary(df),
        gr.update(choices=get_numeric_cols(df)),
        gr.update(choices=get_categorical_cols(df)),
        gr.update(choices=get_date_cols(df)),
        df.head(50),
    )


# ── Tab 2 helpers ─────────────────────────────────────────────────────────────

def handle_profile(df):
    """Generate statistics for all column types."""
    if df is None:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    p = profile_data(df)
    cat_sample = list(p['cat_stats'].values())[0] if p['cat_stats'] else pd.DataFrame()
    return p['numeric_stats'].reset_index(), cat_sample, p['missing'], p['correlation'].reset_index()


# ── Tab 3 helpers ─────────────────────────────────────────────────────────────

def update_filter_controls(df, num_col, cat_col):
    """Refresh min/max and category choices when column selection changes."""
    ranges, uniques = get_column_ranges(df) if df is not None else ({}, {})
    min_upd = gr.update()
    max_upd = gr.update()
    cat_upd = gr.update()
    if num_col and num_col in ranges:
        lo, hi = ranges[num_col]
        min_upd = gr.update(value=lo)
        max_upd = gr.update(value=hi)
    if cat_col and cat_col in uniques:
        cat_upd = gr.update(choices=uniques[cat_col], value=[])
    return min_upd, max_upd, cat_upd


def handle_filter(df, num_col, num_min, num_max, cat_col, cat_vals, date_col, date_start, date_end):
    """Apply numeric, categorical, and date filters to the DataFrame."""
    if df is None:
        return pd.DataFrame(), "No data loaded."
    filters = {}
    if num_col and num_min is not None and num_max is not None:
        filters[num_col] = (float(num_min), float(num_max))
    if cat_col and cat_vals:
        filters[cat_col] = cat_vals
    if date_col and date_start and date_end:
        filters[date_col] = ('date', date_start, date_end)
    filtered = apply_filters(df, filters)
    msg = f"Showing {len(filtered):,} of {len(df):,} rows"
    return filtered.head(500), msg


# ── Tab 4 helpers ─────────────────────────────────────────────────────────────

def handle_timeseries(df, date_col, val_col):
    """Plot time series chart."""
    if df is None or not date_col or not val_col:
        return None
    return time_series_chart(df, date_col, val_col)


def handle_distribution(df, col, chart_type):
    """Plot histogram or box plot."""
    if df is None or not col:
        return None
    return distribution_chart(df, col, chart_type)


def handle_category(df, cat_col, val_col, agg):
    """Plot category bar chart with aggregation."""
    if df is None or not cat_col or not val_col:
        return None
    return category_chart(df, cat_col, val_col, agg)


def handle_scatter(df, x_col, y_col):
    """Plot scatter chart."""
    if df is None or not x_col or not y_col:
        return None
    return scatter_chart(df, x_col, y_col)


def handle_heatmap(df):
    """Plot correlation heatmap."""
    if df is None:
        return None
    return correlation_heatmap(df)


# ── Tab 5 helpers ─────────────────────────────────────────────────────────────

def handle_insights(df, val_col, date_col, n):
    """Generate top/bottom performers, anomalies, and trend summary."""
    if df is None or not val_col:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), "Select a numeric column."
    top, bottom, anomalies, trend = generate_all_insights(df, val_col, date_col, int(n))
    return top, bottom, anomalies, trend


# ── Tab 6 helpers ─────────────────────────────────────────────────────────────

def handle_export_csv(df):
    """Export DataFrame to CSV."""
    if df is None:
        return None
    return export_csv(df)


def handle_export_chart(df, cat_col, val_col, agg):
    """Export category chart as PNG or HTML."""
    if df is None or not cat_col or not val_col:
        return None
    fig = category_chart(df, cat_col, val_col, agg)
    return export_chart(fig)


# ── Shared dropdown refresh ───────────────────────────────────────────────────

def refresh_all_dropdowns(df):
    """Update all tab dropdowns after a dataset is loaded."""
    if df is None:
        return (gr.update(choices=[]),) * 14
    nc = get_numeric_cols(df)
    cc = get_categorical_cols(df)
    dc = get_date_cols(df)
    return (
        gr.update(choices=nc),
        gr.update(choices=cc),
        gr.update(choices=dc),
        gr.update(choices=dc),
        gr.update(choices=nc),
        gr.update(choices=nc),
        gr.update(choices=cc),
        gr.update(choices=nc),
        gr.update(choices=nc),
        gr.update(choices=nc),
        gr.update(choices=nc),
        gr.update(choices=dc),
        gr.update(choices=cc),
        gr.update(choices=nc),
    )


# ── Build UI ──────────────────────────────────────────────────────────────────

def create_dashboard():
    """Create and return the Gradio Blocks dashboard."""
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    sample_files = sorted([
        f for f in os.listdir(data_dir)
        if f.endswith(('.csv', '.xlsx', '.xls'))
    ]) if os.path.exists(data_dir) else []

    with gr.Blocks(title="BI Dashboard") as demo:
        gr.Markdown("# Business Intelligence Dashboard")
        df_state = gr.State(value=None)

        # ── Tab 1: Data Upload ────────────────────────────────────────────
        with gr.Tab("Data Upload"):
            sample_picker = gr.Dropdown(
                label="Choose a dataset from the data/ folder",
                choices=sample_files,
                value=sample_files[0] if sample_files else None,
            )
            load_btn     = gr.Button("Load Dataset", variant="primary")
            upload_status = gr.Textbox(label="Status", interactive=False)
            summary_box   = gr.Textbox(label="Dataset summary", lines=14, interactive=False)
            preview_table = gr.Dataframe(label="Data preview (first 50 rows)", wrap=True)

        # ── Tab 2: Statistics ─────────────────────────────────────────────
        with gr.Tab("Statistics"):
            stats_btn = gr.Button("Generate statistics", variant="primary")
            gr.Markdown("### Numeric statistics")
            numeric_table = gr.Dataframe(label="Numeric columns")
            gr.Markdown("### Categorical sample")
            cat_table     = gr.Dataframe(label="Categorical")
            gr.Markdown("### Missing values")
            missing_table = gr.Dataframe(label="Missing value report")
            gr.Markdown("### Correlation matrix")
            corr_table    = gr.Dataframe(label="Correlation matrix")

        # ── Tab 3: Filter & Explore ───────────────────────────────────────
        with gr.Tab("Filter & Explore"):
            gr.Markdown("### Numeric filter")
            with gr.Row():
                filter_num_col = gr.Dropdown(label="Numeric column", choices=[])
                num_min        = gr.Number(label="Min value", value=0)
                num_max        = gr.Number(label="Max value", value=100)

            gr.Markdown("### Categorical filter")
            with gr.Row():
                filter_cat_col = gr.Dropdown(label="Categorical column", choices=[])
                cat_vals       = gr.Dropdown(label="Select values", choices=[], multiselect=True)

            gr.Markdown("### Date filter")
            with gr.Row():
                filter_date_col = gr.Dropdown(label="Date column", choices=[])
                date_start      = gr.Textbox(label="From (YYYY-MM-DD)", placeholder="2009-12-01")
                date_end        = gr.Textbox(label="To   (YYYY-MM-DD)", placeholder="2010-12-31")

            filter_btn     = gr.Button("Apply filters", variant="primary")
            filter_status  = gr.Textbox(label="Row count", interactive=False)
            filtered_table = gr.Dataframe(label="Filtered data (first 500 rows)", wrap=True)

            filter_num_col.change(
                fn=update_filter_controls,
                inputs=[df_state, filter_num_col, filter_cat_col],
                outputs=[num_min, num_max, cat_vals],
            )
            filter_cat_col.change(
                fn=update_filter_controls,
                inputs=[df_state, filter_num_col, filter_cat_col],
                outputs=[num_min, num_max, cat_vals],
            )
            filter_btn.click(
                fn=handle_filter,
                inputs=[df_state, filter_num_col, num_min, num_max,
                        filter_cat_col, cat_vals,
                        filter_date_col, date_start, date_end],
                outputs=[filtered_table, filter_status],
            )

        # ── Tab 4: Visualizations ─────────────────────────────────────────
        with gr.Tab("Visualizations"):
            gr.Markdown("### Time series")
            with gr.Row():
                ts_date = gr.Dropdown(label="Date column", choices=[])
                ts_val  = gr.Dropdown(label="Value column", choices=[])
            ts_btn  = gr.Button("Plot time series")
            ts_plot = gr.Plot()
            ts_btn.click(handle_timeseries, [df_state, ts_date, ts_val], ts_plot)

            gr.Markdown("### Distribution")
            with gr.Row():
                dist_col  = gr.Dropdown(label="Numeric column", choices=[])
                dist_type = gr.Radio(["histogram", "box"], value="histogram", label="Chart type")
            dist_btn  = gr.Button("Plot distribution")
            dist_plot = gr.Plot()
            dist_btn.click(handle_distribution, [df_state, dist_col, dist_type], dist_plot)

            gr.Markdown("### Category analysis")
            with gr.Row():
                cat_col_v = gr.Dropdown(label="Category column", choices=[])
                cat_val_v = gr.Dropdown(label="Value column",    choices=[])
                cat_agg   = gr.Radio(["sum", "mean", "count", "median"], value="sum", label="Aggregation")
            cat_btn  = gr.Button("Plot category chart")
            cat_plot = gr.Plot()
            cat_btn.click(handle_category, [df_state, cat_col_v, cat_val_v, cat_agg], cat_plot)

            gr.Markdown("### Scatter / Correlation heatmap")
            with gr.Row():
                sc_x = gr.Dropdown(label="X column", choices=[])
                sc_y = gr.Dropdown(label="Y column", choices=[])
            with gr.Row():
                sc_btn   = gr.Button("Plot scatter")
                heat_btn = gr.Button("Plot correlation heatmap")
            sc_plot = gr.Plot()
            sc_btn.click(handle_scatter,   [df_state, sc_x, sc_y], sc_plot)
            heat_btn.click(handle_heatmap, [df_state],              sc_plot)

        # ── Tab 5: Insights ───────────────────────────────────────────────
        with gr.Tab("Insights"):
            with gr.Row():
                ins_val  = gr.Dropdown(label="Numeric column", choices=[])
                ins_date = gr.Dropdown(label="Date column (optional)", choices=[])
                ins_n    = gr.Slider(label="Top / Bottom N", minimum=3, maximum=20, value=5, step=1)
            ins_btn = gr.Button("Generate insights", variant="primary")
            gr.Markdown("### Top performers")
            top_table  = gr.Dataframe()
            gr.Markdown("### Bottom performers")
            bot_table  = gr.Dataframe()
            gr.Markdown("### Anomalies detected")
            anom_table = gr.Dataframe()
            gr.Markdown("### Trend summary")
            trend_text = gr.Textbox(interactive=False, lines=6)
            ins_btn.click(
                handle_insights,
                [df_state, ins_val, ins_date, ins_n],
                [top_table, bot_table, anom_table, trend_text],
            )

        # ── Tab 6: Export ─────────────────────────────────────────────────
        with gr.Tab("Export"):
            gr.Markdown("### Export filtered data")
            exp_csv_btn = gr.Button("Download filtered data as CSV")
            csv_file    = gr.File(label="CSV download")
            exp_csv_btn.click(handle_export_csv, [df_state], csv_file)

            gr.Markdown("### Export chart as PNG")
            with gr.Row():
                exp_cat_col = gr.Dropdown(label="Category column", choices=[])
                exp_val_col = gr.Dropdown(label="Value column",    choices=[])
                exp_agg     = gr.Radio(["sum", "mean", "count", "median"], value="sum", label="Aggregation")
            exp_chart_btn = gr.Button("Download chart as PNG")
            chart_file    = gr.File(label="PNG / HTML download")
            exp_chart_btn.click(
                handle_export_chart,
                [df_state, exp_cat_col, exp_val_col, exp_agg],
                chart_file,
            )

        # ── Wire load button ──────────────────────────────────────────────
        _dd_outputs = [
            filter_num_col, filter_cat_col, filter_date_col,
            ts_date, ts_val,
            dist_col,
            cat_col_v, cat_val_v,
            sc_x, sc_y,
            ins_val, ins_date,
            exp_cat_col, exp_val_col,
        ]

        load_btn.click(
            fn=load_sample,
            inputs=[sample_picker],
            outputs=[df_state, upload_status, summary_box,
                     gr.State(), gr.State(), gr.State(), preview_table],
        )
        load_btn.click(
            fn=refresh_all_dropdowns,
            inputs=[df_state],
            outputs=_dd_outputs,
        )
        stats_btn.click(
            fn=handle_profile,
            inputs=[df_state],
            outputs=[numeric_table, cat_table, missing_table, corr_table],
        )

    return demo


if __name__ == "__main__":
    demo = create_dashboard()
    demo.launch(theme=gr.themes.Soft())