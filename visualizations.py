import pandas as pd
import plotly.express as px
import plotly.figure_factory as ff
from abc import ABC, abstractmethod

# ── Strategy Pattern (required for demo video) ────────────────────────────────

class VisualizationStrategy(ABC):
    """Abstract base class for all chart strategies."""

    @abstractmethod
    def plot(self, df: pd.DataFrame, **kwargs):
        """Return a plotly Figure."""
        pass


class TimeSeriesStrategy(VisualizationStrategy):
    def plot(self, df, date_col=None, value_col=None, **kwargs):
        return time_series_chart(df, date_col, value_col)


class DistributionStrategy(VisualizationStrategy):
    def plot(self, df, col=None, chart_type='histogram', **kwargs):
        return distribution_chart(df, col, chart_type)


class CategoryStrategy(VisualizationStrategy):
    def plot(self, df, cat_col=None, val_col=None, agg='sum', **kwargs):
        return category_chart(df, cat_col, val_col, agg)


class ScatterStrategy(VisualizationStrategy):
    def plot(self, df, x_col=None, y_col=None, **kwargs):
        return scatter_chart(df, x_col, y_col)


# ── Chart 1: Time Series ──────────────────────────────────────────────────────

def time_series_chart(df, date_col, value_col):
    """Line chart of value_col over date_col, aggregated by day."""
    try:
        tmp = df[[date_col, value_col]].copy()
        tmp[date_col] = pd.to_datetime(tmp[date_col])
        # aggregate duplicate timestamps by summing per day
        tmp[date_col] = tmp[date_col].dt.date
        tmp = tmp.groupby(date_col)[value_col].sum().reset_index()
        tmp = tmp.sort_values(date_col)
        fig = px.line(
            tmp, x=date_col, y=value_col,
            title=f"{value_col} over time (daily total)",
            labels={date_col: date_col, value_col: value_col},
        )
        fig.update_layout(template='plotly_white')
        return fig
    except Exception as e:
        return _error_fig(str(e))


# ── Chart 2: Distribution ─────────────────────────────────────────────────────

def distribution_chart(df, col, chart_type='histogram'):
    """Histogram or box plot for a numeric column."""
    try:
        if chart_type == 'histogram':
            fig = px.histogram(df, x=col, title=f"Distribution of {col}", nbins=30)
        else:
            fig = px.box(df, y=col, title=f"Box plot of {col}")
        fig.update_layout(template='plotly_white')
        return fig
    except Exception as e:
        return _error_fig(str(e))


# ── Chart 3: Category Analysis ────────────────────────────────────────────────

def category_chart(df, cat_col, val_col, agg='sum'):
    """Bar chart of val_col grouped by cat_col with chosen aggregation."""
    try:
        agg_map = {'sum': 'sum', 'mean': 'mean', 'count': 'count', 'median': 'median'}
        method = agg_map.get(agg, 'sum')

        grouped = df.groupby(cat_col)[val_col].agg(method).reset_index()
        grouped.columns = [cat_col, val_col]
        grouped = grouped.sort_values(val_col, ascending=False)

        fig = px.bar(
            grouped, x=cat_col, y=val_col,
            title=f"{agg.capitalize()} of {val_col} by {cat_col}",
        )
        fig.update_layout(template='plotly_white')
        return fig
    except Exception as e:
        return _error_fig(str(e))


# ── Chart 4: Scatter / Correlation Heatmap ────────────────────────────────────

def scatter_chart(df, x_col, y_col):
    """Scatter plot between two numeric columns."""
    try:
        fig = px.scatter(
            df, x=x_col, y=y_col,
            title=f"{x_col} vs {y_col}",
        )
        fig.update_layout(template='plotly_white')
        return fig
    except Exception as e:
        return _error_fig(str(e))


def correlation_heatmap(df):
    """Heatmap of the numeric correlation matrix."""
    try:
        num_df = df.select_dtypes(include='number')
        corr = num_df.corr().round(2)
        fig = px.imshow(
            corr, text_auto=True,
            title="Correlation heatmap",
            color_continuous_scale='RdBu_r',
            zmin=-1, zmax=1,
        )
        fig.update_layout(template='plotly_white')
        return fig
    except Exception as e:
        return _error_fig(str(e))


# ── Helper ────────────────────────────────────────────────────────────────────

def _error_fig(msg):
    """Return a blank figure with an error annotation."""
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_annotation(text=f"Chart error: {msg}", showarrow=False, font_size=14)
    return fig