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
from utils import export_csv, export_chart, get_numeric_cols, get_categorical_cols, get_date_cols

# ── CSS ───────────────────────────────────────────────────────────────────────

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

* { font-family: 'Inter', sans-serif !important; }

h3 { font-size: 1.05rem !important; font-weight: 700 !important;
     color: #4f46e5 !important; margin: 20px 0 8px !important;
     padding-left: 10px !important;
     border-left: 4px solid #6366f1 !important; }

h4 { font-size: 0.95rem !important; font-weight: 600 !important;
     color: #6366f1 !important; margin: 14px 0 6px !important; }

.tab-nav button { font-weight: 600 !important; font-size: 0.9rem !important;
                  padding: 10px 18px !important; }
.tab-nav button.selected { border-bottom: 3px solid #6366f1 !important;
                            color: #6366f1 !important; }

.primary-btn button { background: linear-gradient(135deg,#6366f1,#8b5cf6) !important;
                      color:#fff !important; font-weight:700 !important;
                      border-radius:10px !important; border:none !important;
                      box-shadow:0 4px 15px rgba(99,102,241,0.4) !important; }
.secondary-btn button { background: linear-gradient(135deg,#0ea5e9,#38bdf8) !important;
                        color:#fff !important; font-weight:700 !important;
                        border-radius:10px !important; border:none !important;
                        box-shadow:0 4px 15px rgba(14,165,233,0.35) !important; }
.danger-btn button { background: linear-gradient(135deg,#f43f5e,#fb7185) !important;
                     color:#fff !important; font-weight:700 !important;
                     border-radius:10px !important; border:none !important;
                     box-shadow:0 4px 15px rgba(244,63,94,0.35) !important; }
.success-btn button { background: linear-gradient(135deg,#10b981,#34d399) !important;
                      color:#fff !important; font-weight:700 !important;
                      border-radius:10px !important; border:none !important;
                      box-shadow:0 4px 15px rgba(16,185,129,0.35) !important; }

label { font-weight:600 !important; color:#374151 !important; font-size:0.88rem !important; }
.gradio-container { max-width:1200px !important; margin:0 auto !important; }

textarea, input[type=text], input[type=number] {
    border-radius:8px !important; border:1.5px solid #e5e7eb !important; }
textarea:focus, input:focus {
    border-color:#6366f1 !important;
    box-shadow:0 0 0 3px rgba(99,102,241,0.15) !important; }

.summary-box textarea {
    font-family:'Courier New',monospace !important;
    font-size:12.5px !important; line-height:1.85 !important;
    background:#0f172a !important; color:#e2e8f0 !important;
    border-radius:10px !important; padding:18px !important; }

.upload-box { border:2px dashed #6366f1 !important;
              border-radius:12px !important; background:#f5f3ff !important; }

#status-box textarea {
    font-size: 1rem !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
    border: 2px solid #e5e7eb !important;
    padding: 12px 16px !important;
    min-height: 52px !important;
    background: #f8fafc !important;
}
#status-box textarea:not(:placeholder-shown) {
    border-color: #6366f1 !important;
    background: #f5f3ff !important;
}

footer { display:none !important; }
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def numbered(df):
    """Add a # serial number column as the first column."""
    out = df.reset_index(drop=True).copy()
    out.insert(0, '#', range(1, len(out) + 1))
    return out


def load_uploaded_file(file):
    if file is None:
        return None, "⚠️ No file selected. Please upload a CSV or Excel file.", "", pd.DataFrame()
    name = file.name.lower()
    if not (name.endswith('.csv') or name.endswith('.xlsx') or name.endswith('.xls')):
        return None, f"❌ Unsupported file type: '{os.path.basename(file.name)}'. Please upload a .csv, .xlsx, or .xls file.", "", pd.DataFrame()
    df, msg = load_data(file)
    if df is None:
        return None, f"❌ Failed to load file: {msg}", "", pd.DataFrame()
    if df.empty:
        return None, "❌ The file appears to be empty. Please upload a file with data.", "", pd.DataFrame()
    if len(df.columns) < 2:
        return None, "❌ File has fewer than 2 columns. Please upload a proper dataset.", "", pd.DataFrame()
    return df, f"✅ {msg}", get_summary(df), numbered(df.head(50))


def refresh_dropdowns(df):
    if df is None:
        return (gr.update(choices=[]),) * 14
    nc = get_numeric_cols(df)
    cc = get_categorical_cols(df)
    dc = get_date_cols(df)
    return (
        gr.update(choices=nc), gr.update(choices=cc), gr.update(choices=dc),
        gr.update(choices=dc), gr.update(choices=nc),
        gr.update(choices=nc),
        gr.update(choices=cc), gr.update(choices=nc),
        gr.update(choices=nc), gr.update(choices=nc),
        gr.update(choices=nc), gr.update(choices=dc),
        gr.update(choices=cc), gr.update(choices=nc),
    )


def handle_stats(df):
    if df is None:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    p = profile_data(df)
    cat_sample = list(p['cat_stats'].values())[0] if p['cat_stats'] else pd.DataFrame()
    return p['numeric_stats'].reset_index(), cat_sample, p['missing'], p['correlation'].reset_index()


def update_num_range(df, num_col, cat_col):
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
    if df is None:
        return pd.DataFrame(), "⚠️ Load a dataset first."
    filters = {}
    if num_col and num_min is not None and num_max is not None:
        filters[num_col] = (float(num_min), float(num_max))
    if cat_col and cat_vals:
        filters[cat_col] = cat_vals
    if date_col and date_start and date_end:
        filters[date_col] = ('date', date_start, date_end)
    filtered = apply_filters(df, filters)
    return numbered(filtered.head(500)), f"✅ Showing {len(filtered):,} of {len(df):,} rows"


# ── UI ────────────────────────────────────────────────────────────────────────

def create_dashboard():
    with gr.Blocks(css=CSS, title="BI Dashboard") as demo:

        gr.HTML("""
        <div style="
            background: linear-gradient(135deg, #1e1b4b 0%, #312e81 40%, #4f46e5 70%, #7c3aed 100%);
            padding: 28px 36px; border-radius: 16px; margin-bottom: 8px;
            display: flex; align-items: center; gap: 24px;
            box-shadow: 0 8px 32px rgba(79,70,229,0.4);
        ">
            <div style="flex-shrink:0;">
                <svg width="64" height="64" viewBox="0 0 64 64" fill="none">
                    <circle cx="32" cy="32" r="30" stroke="rgba(255,255,255,0.15)" stroke-width="2"/>
                    <rect x="10" y="38" width="8" height="14" rx="2" fill="#a5b4fc"/>
                    <rect x="22" y="28" width="8" height="24" rx="2" fill="#818cf8"/>
                    <rect x="34" y="20" width="8" height="32" rx="2" fill="#6366f1"/>
                    <rect x="46" y="30" width="8" height="22" rx="2" fill="#4f46e5"/>
                    <polyline points="14,36 26,26 38,18 50,28"
                        stroke="#f0abfc" stroke-width="2.5"
                        stroke-linecap="round" stroke-linejoin="round" fill="none"/>
                    <circle cx="14" cy="36" r="3" fill="#f0abfc"/>
                    <circle cx="26" cy="26" r="3" fill="#f0abfc"/>
                    <circle cx="38" cy="18" r="3" fill="#f0abfc"/>
                    <circle cx="50" cy="28" r="3" fill="#f0abfc"/>
                </svg>
            </div>
            <div>
                <div style="font-family:'Inter',sans-serif;font-size:1.9rem;font-weight:800;
                            color:#ffffff;letter-spacing:-0.5px;line-height:1.1;">
                    Business Intelligence Dashboard</div>
                <div style="font-family:'Inter',sans-serif;font-size:0.95rem;color:#c7d2fe;
                            margin-top:6px;font-weight:400;letter-spacing:0.3px;">
                    Upload · Explore · Visualize · Export</div>
                <div style="display:flex;gap:10px;margin-top:12px;">
                    <span style="background:rgba(255,255,255,0.15);color:#e0e7ff;
                                 padding:3px 10px;border-radius:20px;font-size:0.75rem;
                                 font-weight:600;letter-spacing:0.5px;">ANALYTICS</span>
                    <span style="background:rgba(255,255,255,0.15);color:#e0e7ff;
                                 padding:3px 10px;border-radius:20px;font-size:0.75rem;
                                 font-weight:600;letter-spacing:0.5px;">DATA SCIENCE</span>
                    <span style="background:rgba(255,255,255,0.15);color:#e0e7ff;
                                 padding:3px 10px;border-radius:20px;font-size:0.75rem;
                                 font-weight:600;letter-spacing:0.5px;">INSIGHTS</span>
                </div>
            </div>
        </div>
        """)

        df_state = gr.State(value=None)

        # ── Tab 1: Upload ─────────────────────────────────────────────────
        with gr.Tab("📁  Upload Data"):
            gr.Markdown("### Upload Your Dataset")
            file_upload = gr.File(
                label="📂  Drag & drop or click to upload a CSV / Excel file",
                file_types=[".csv", ".xlsx", ".xls"],
                elem_classes=["upload-box"],
            )
            with gr.Row():
                upload_btn  = gr.Button("🚀  Load My File", variant="primary",
                                        size="lg", elem_classes=["primary-btn"], scale=4)
                cancel_btn  = gr.Button("✕  Cancel", variant="stop",
                                        size="lg", elem_classes=["danger-btn"], scale=1)

            def cancel_upload():
                return None, "⚠️ Upload cancelled.", "", pd.DataFrame(), None

            cancel_btn.click(
                fn=cancel_upload,
                inputs=[],
                outputs=[df_state, status_box, summary_box, preview_table, file_upload],
                cancels=[upload_btn.click],
            )

            gr.Markdown("### Status")
            status_box = gr.Textbox(
                interactive=False,
                show_label=False,
                placeholder="Upload a file to see status here...",
                lines=2,
                elem_id="status-box",
            )

            gr.Markdown("### Dataset Overview")
            summary_box = gr.Textbox(
                lines=13, interactive=False, show_label=False,
                elem_classes=["summary-box"],
                placeholder="Dataset summary will appear here...",
            )

            gr.Markdown("### Data Preview")
            with gr.Row():
                preview_n   = gr.Slider(label="Number of rows", minimum=5,
                                        maximum=100, value=50, step=5)
                preview_pos = gr.Radio(["First N rows", "Last N rows"],
                                       value="First N rows", label="Show")
            preview_table = gr.Dataframe(wrap=True, show_label=False)
            preview_btn   = gr.Button("🔄  Refresh Preview",
                                      elem_classes=["secondary-btn"])

            def refresh_preview(df, n, pos):
                if df is None:
                    return pd.DataFrame()
                subset = df.head(int(n)) if pos == "First N rows" else df.tail(int(n))
                return numbered(subset)

            preview_btn.click(refresh_preview,
                              [df_state, preview_n, preview_pos], preview_table)

        # ── Tab 2: Statistics ─────────────────────────────────────────────
        with gr.Tab("📈  Statistics"):
            gr.Markdown("### Statistical Profile")
            gr.Markdown("Click below to generate a full statistical analysis of your loaded dataset.")
            stats_btn = gr.Button("📊  Generate Full Statistics", variant="primary",
                                  size="lg", elem_classes=["primary-btn"])
            gr.Markdown("### Numeric Columns")
            numeric_table = gr.Dataframe(show_label=False)
            gr.Markdown("### Top Category Values")
            cat_table     = gr.Dataframe(show_label=False)
            gr.Markdown("### Missing Value Report")
            missing_table = gr.Dataframe(show_label=False)
            gr.Markdown("### Correlation Matrix")
            corr_table    = gr.Dataframe(show_label=False)

        # ── Tab 3: Filter ─────────────────────────────────────────────────
        with gr.Tab("🔍  Filter & Explore"):
            gr.Markdown("### Filter Your Data")
            gr.Markdown("Set filters below and click **Apply** to narrow down the dataset.")

            gr.Markdown("#### Numeric Range Filter")
            with gr.Row():
                filter_num_col = gr.Dropdown(label="Column", choices=[], scale=2)
                num_min        = gr.Number(label="Min value", value=0, scale=1)
                num_max        = gr.Number(label="Max value", value=100, scale=1)

            gr.Markdown("#### Category Filter")
            with gr.Row():
                filter_cat_col = gr.Dropdown(label="Column", choices=[], scale=2)
                cat_vals       = gr.Dropdown(label="Include values",
                                             choices=[], multiselect=True, scale=2)

            gr.Markdown("#### Date Range Filter")
            with gr.Row():
                filter_date_col = gr.Dropdown(label="Date column", choices=[], scale=2)
                date_start      = gr.Textbox(label="From (YYYY-MM-DD)",
                                             placeholder="2009-12-01", scale=1)
                date_end        = gr.Textbox(label="To (YYYY-MM-DD)",
                                             placeholder="2010-12-31", scale=1)

            filter_btn     = gr.Button("🔍  Apply Filters", variant="primary",
                                       size="lg", elem_classes=["primary-btn"])
            filter_status  = gr.Textbox(interactive=False, show_label=False)
            filtered_table = gr.Dataframe(label="Filtered Results", wrap=True)

            filter_num_col.change(update_num_range,
                [df_state, filter_num_col, filter_cat_col], [num_min, num_max, cat_vals])
            filter_cat_col.change(update_num_range,
                [df_state, filter_num_col, filter_cat_col], [num_min, num_max, cat_vals])
            filter_btn.click(handle_filter,
                [df_state, filter_num_col, num_min, num_max,
                 filter_cat_col, cat_vals, filter_date_col, date_start, date_end],
                [filtered_table, filter_status])

        # ── Tab 4: Visualizations ─────────────────────────────────────────
        with gr.Tab("📊  Visualizations"):
            gr.Markdown("### Charts & Graphs")
            gr.Markdown("Select a chart type, choose your columns, and click **Plot**.")

            with gr.Tab("📈  Time Series"):
                gr.Markdown("*Show how a value changes over time*")
                with gr.Row():
                    ts_date = gr.Dropdown(label="Date column",  choices=[])
                    ts_val  = gr.Dropdown(label="Value column", choices=[])
                ts_btn  = gr.Button("📈  Plot Time Series", elem_classes=["primary-btn"])
                ts_plot = gr.Plot(show_label=False)
                ts_btn.click(lambda df, d, v: time_series_chart(df, d, v),
                             [df_state, ts_date, ts_val], ts_plot)

            with gr.Tab("📉  Distribution"):
                gr.Markdown("*See how values are spread across a column*")
                with gr.Row():
                    dist_col  = gr.Dropdown(label="Numeric column", choices=[])
                    dist_type = gr.Radio(["histogram", "box"], value="histogram", label="Chart type")
                dist_btn  = gr.Button("📉  Plot Distribution", elem_classes=["secondary-btn"])
                dist_plot = gr.Plot(show_label=False)
                dist_btn.click(lambda df, c, t: distribution_chart(df, c, t),
                               [df_state, dist_col, dist_type], dist_plot)

            with gr.Tab("🏷️  Category"):
                gr.Markdown("*Compare values across categories with your chosen aggregation*")
                with gr.Row():
                    cat_col_v = gr.Dropdown(label="Category column", choices=[])
                    cat_val_v = gr.Dropdown(label="Value column",    choices=[])
                    cat_agg   = gr.Radio(["sum", "mean", "count", "median"],
                                         value="sum", label="Aggregation")
                cat_btn  = gr.Button("🏷️  Plot Category Chart", elem_classes=["success-btn"])
                cat_plot = gr.Plot(show_label=False)
                cat_btn.click(lambda df, c, v, a: category_chart(df, c, v, a),
                              [df_state, cat_col_v, cat_val_v, cat_agg], cat_plot)

            with gr.Tab("🔵  Scatter & Heatmap"):
                gr.Markdown("*Find correlations between two numeric columns*")
                with gr.Row():
                    sc_x = gr.Dropdown(label="X column", choices=[])
                    sc_y = gr.Dropdown(label="Y column", choices=[])
                sc_plot = gr.Plot(show_label=False)
                with gr.Row():
                    sc_btn   = gr.Button("🔵  Plot Scatter",  elem_classes=["primary-btn"])
                    heat_btn = gr.Button("🌡️  Plot Heatmap", elem_classes=["danger-btn"])
                sc_btn.click(lambda df, x, y: scatter_chart(df, x, y),
                             [df_state, sc_x, sc_y], sc_plot)
                heat_btn.click(lambda df: correlation_heatmap(df), [df_state], sc_plot)

        # ── Tab 5: Insights ───────────────────────────────────────────────
        with gr.Tab("💡  Insights"):
            gr.Markdown("### Automated Insights")
            gr.Markdown("Automatically discover top/bottom performers, anomalies, and trends.")
            with gr.Row():
                ins_val  = gr.Dropdown(label="Numeric column to analyse", choices=[])
                ins_date = gr.Dropdown(label="Date column (optional)",    choices=[])
                ins_n    = gr.Slider(label="Top / Bottom N",
                                     minimum=3, maximum=20, value=5, step=1)
            ins_btn    = gr.Button("💡  Generate Insights", variant="primary",
                                   size="lg", elem_classes=["primary-btn"])
            top_table  = gr.Dataframe(label="🏆 Top Performers")
            bot_table  = gr.Dataframe(label="⬇️ Bottom Performers")
            anom_table = gr.Dataframe(label="⚠️ Anomalies Detected")
            trend_text = gr.Textbox(label="📊 Trend Summary", lines=5, interactive=False)
            ins_btn.click(
                lambda df, v, d, n: generate_all_insights(df, v, d, int(n)),
                [df_state, ins_val, ins_date, ins_n],
                [top_table, bot_table, anom_table, trend_text],
            )

        # ── Tab 6: Export ─────────────────────────────────────────────────
        with gr.Tab("💾  Export"):
            gr.Markdown("### Export Your Data & Charts")

            gr.Markdown("#### Download Data as CSV")
            gr.Markdown("Downloads the currently loaded dataset as a CSV file.")
            csv_file = gr.File(show_label=False)
            gr.Button("📥  Download CSV", variant="primary",
                      elem_classes=["primary-btn"]).click(
                lambda df: export_csv(df), [df_state], csv_file)

            gr.Markdown("#### Download Chart as PNG")
            gr.Markdown("Builds a category chart and downloads it as an image.")
            with gr.Row():
                exp_cat_col = gr.Dropdown(label="Category column", choices=[])
                exp_val_col = gr.Dropdown(label="Value column",    choices=[])
                exp_agg     = gr.Radio(["sum", "mean", "count", "median"],
                                       value="sum", label="Aggregation")
            chart_file = gr.File(show_label=False)
            gr.Button("🖼️  Download Chart PNG", variant="primary",
                      elem_classes=["success-btn"]).click(
                lambda df, c, v, a: export_chart(category_chart(df, c, v, a)),
                [df_state, exp_cat_col, exp_val_col, exp_agg], chart_file)

        # ── Wire everything ───────────────────────────────────────────────
        _dd = [
            filter_num_col, filter_cat_col, filter_date_col,
            ts_date, ts_val, dist_col,
            cat_col_v, cat_val_v, sc_x, sc_y,
            ins_val, ins_date, exp_cat_col, exp_val_col,
        ]
        _out = [df_state, status_box, summary_box, preview_table]

        upload_btn.click(load_uploaded_file, [file_upload], _out).then(
            refresh_dropdowns, [df_state], _dd)
        stats_btn.click(handle_stats, [df_state],
                        [numeric_table, cat_table, missing_table, corr_table])

    return demo


if __name__ == "__main__":
    demo = create_dashboard()
    demo.launch(theme=gr.themes.Soft())