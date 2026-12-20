"""Page 1: how the business is doing."""

import altair as alt
import pandas as pd
import streamlit as st

from api_client import get, get_table
from labels import BLUE, ORANGE, SEGMENTS

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

st.title("Business overview")

overview = get("/analytics/overview")
sales = get_table("/analytics/sales")
churn = get_table("/analytics/churn")
segments = get_table("/analytics/segments")

sales["month_start"] = pd.to_datetime(sales["month_start"])
churn["cutoff_date"] = pd.to_datetime(churn["cutoff_date"])

# --- Headline numbers, each compared with the same time last year ---
active = overview["active_customers"]
summer = sales[sales["month_start"].dt.month.isin([6, 7, 8])]
summer = summer.groupby(summer["month_start"].dt.year)["net_sales"].sum()
may = churn[churn["cutoff_date"].dt.month == 5]
may = may.groupby(may["cutoff_date"].dt.year)["churn_rate"].first()

churn_change = (may[2011] - may[2010]) * 100
unchanged = abs(churn_change) < 0.5

columns = st.columns(4)
columns[0].metric(
    "Active customers", f"{active['now']:,}",
    f"{active['now'] / active['last_year'] - 1:+.1%} vs last year",
    help="Customers who ordered in the last 180 days.",
)
columns[1].metric(
    "Net sales, Jun to Aug", f"£{summer[2011] / 1e6:.2f}M",
    f"{summer[2011] / summer[2010] - 1:+.1%} vs last year",
    help="After cancellations and refunds. Includes sales with no customer ID.",
)
columns[2].metric(
    "Churn rate, latest known", f"{may[2011]:.1%}",
    "Same as last year" if unchanged else f"{churn_change:+.1f} points vs last year",
    delta_color="off" if unchanged else "inverse",
    delta_arrow="off" if unchanged else "auto",
    help="Customers active on 31 May 2011 who placed no order in the next 90 days.",
)
columns[3].metric(
    "High-risk customers", f"{overview['high_risk_customers']:,}",
    help="The 20% of active customers with the highest predicted risk.",
)

# --- Sales and churn over time ---
left, right = st.columns(2, gap="large")

with left:
    st.subheader("Monthly net sales")
    chart = sales[sales["month_start"].dt.year >= 2010].assign(
        year=lambda t: t["month_start"].dt.year.astype(str),
        month=lambda t: t["month_start"].dt.month.map(lambda m: MONTHS[m - 1]),
        thousands=lambda t: t["net_sales"] / 1000,
    )
    st.altair_chart(
        alt.Chart(chart).mark_line(point=alt.OverlayMarkDef(size=55), strokeWidth=2).encode(
            x=alt.X("month:N", sort=MONTHS, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("thousands:Q", title="£ thousand", scale=alt.Scale(zero=True)),
            color=alt.Color("year:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["2010", "2011"], range=[ORANGE, BLUE])),
            tooltip=[alt.Tooltip("month_start:T", title="Month", format="%B %Y"),
                     alt.Tooltip("net_sales:Q", title="Net sales (£)", format=",.0f")],
        ).properties(height=320),
        width="stretch",
    )
    st.caption("Sales peaked in November 2010, when shops stocked up for Christmas.")

with right:
    st.subheader("Churn rate")
    churn["month"] = churn["cutoff_date"].dt.strftime("%b %Y")
    st.altair_chart(
        alt.Chart(churn).mark_line(point=alt.OverlayMarkDef(size=55), strokeWidth=2, color=BLUE).encode(
            x=alt.X("month:O", sort=None, title="Customers active at the end of this month",
                    axis=alt.Axis(labelAngle=0, labelOverlap=True)),
            y=alt.Y("churn_rate:Q", title="No order in the next 90 days",
                    axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 0.8])),
            tooltip=[alt.Tooltip("cutoff_date:T", title="Date", format="%d %B %Y"),
                     alt.Tooltip("churn_rate:Q", title="Churn rate", format=".1%"),
                     alt.Tooltip("active_customers:Q", title="Active customers", format=",")],
        ).properties(height=320),
        width="stretch",
    )
    st.caption("Churn is seasonal. Only compare a month with the same month a year earlier.")

# --- Segments ---
st.subheader("Customer segments")
segments["Share of customers"] = segments["customers"] / segments["customers"].sum()
segments["Share of spend"] = segments["net_spend_180d"] / segments["net_spend_180d"].sum()
left, right = st.columns(2, gap="large")

with left:
    shares = segments.melt("segment_name", ["Share of customers", "Share of spend"],
                           var_name="measure", value_name="share")
    st.altair_chart(
        alt.Chart(shares).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("segment_name:N", sort=SEGMENTS, title=None, axis=alt.Axis(labelAngle=0, labelLimit=150)),
            xOffset=alt.XOffset("measure:N"),
            y=alt.Y("share:Q", title=None, axis=alt.Axis(format="%")),
            color=alt.Color("measure:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["Share of customers", "Share of spend"],
                                            range=[BLUE, ORANGE])),
            tooltip=[alt.Tooltip("segment_name:N", title="Segment"),
                     alt.Tooltip("measure:N", title="Measure"),
                     alt.Tooltip("share:Q", title="Share", format=".1%")],
        ).properties(height=300),
        width="stretch",
    )

with right:
    table = segments.assign(
        spend_per_customer=(segments["net_spend_180d"] / segments["customers"]).round(),
        average_churn_probability=segments["average_churn_probability"] * 100,
    )
    st.dataframe(
        table[["segment_name", "customers", "spend_per_customer",
               "average_churn_probability", "high_risk_customers"]],
        hide_index=True, width="stretch",
        column_config={
            "segment_name": "Segment",
            "customers": st.column_config.NumberColumn("Customers", format="localized"),
            "spend_per_customer": st.column_config.NumberColumn(
                "Avg spend (£)", format="localized", help="Net spend per customer in the last 180 days"),
            "average_churn_probability": st.column_config.NumberColumn(
                "Avg risk", format="%.0f%%"),
            "high_risk_customers": st.column_config.NumberColumn("High risk", format="%d",
                help="Customers in the high-risk group"),
        },
    )
    st.caption("“Good but cooling” customers are worth watching: they spend well but are ordering less often.")
