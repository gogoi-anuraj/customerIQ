"""Page 2: look up one customer and see why they are at risk."""

import altair as alt
import pandas as pd
import streamlit as st

from api_client import get, get_table
from labels import BLUE, GREY, ORANGE, RED, RISK_LEVELS, SEGMENTS, describe

st.title("Customer risk")

# --- Filters ---
columns = st.columns([1, 1, 2])
risk = columns[0].selectbox("Risk level", ["All", *RISK_LEVELS], format_func=str.capitalize)
segment = columns[1].selectbox("Segment", ["All", *SEGMENTS])

params = {"limit": 3000}
if risk != "All":
    params["risk_level"] = risk
if segment != "All":
    params["segment"] = segment
customers = get_table("/customers", params)

if customers.empty:
    st.info("No customers match these filters.")
    st.stop()

chance = customers.set_index("customer_id")["churn_probability"]
customer_id = columns[2].selectbox(
    f"Customer ({len(customers):,} found, highest risk first)",
    customers["customer_id"],
    format_func=lambda number: f"{number}  ({chance[number]:.0%} risk)",
    help="Click and type a customer ID to search.",
)

profile = get(f"/customers/{customer_id}")
prediction = get(f"/customers/{customer_id}/prediction")

# --- Summary ---
st.subheader(f"Customer {customer_id}, {profile['country']}")
columns = st.columns(4)
columns[0].metric("Churn probability", f"{prediction['churn_probability']:.0%}",
                  help="Predicted chance of placing no order in the next 90 days.")
columns[1].metric("Risk level", prediction["risk_level"].capitalize(),
                  help="High is the riskiest 20% of customers, and medium is the next 30%.")
columns[2].metric("Net spend, last 180 days", f"£{prediction['net_spend_180d']:,.0f}")
columns[3].metric("Last order", f"{pd.Timestamp(profile['last_order']):%d %b %Y}")
st.caption(f"Segment: **{prediction['segment_name']}**")

left, right = st.columns(2, gap="large")

# --- Why this score ---
with left:
    st.markdown("#### Why this score?")
    reasons = pd.DataFrame(prediction["explanation"]).head(8)
    reasons["reason"] = [describe(name, value) for name, value
                         in zip(reasons["feature_name"], reasons["feature_value"])]
    reasons["effect"] = reasons["shap_value"].gt(0).map({True: "Raises risk", False: "Lowers risk"})
    st.altair_chart(
        alt.Chart(reasons).mark_bar(cornerRadiusEnd=3, height=18).encode(
            x=alt.X("shap_value:Q", title="Effect on the score", axis=alt.Axis(labels=False, ticks=False)),
            y=alt.Y("reason:N", sort=list(reasons["reason"]), title=None, axis=alt.Axis(labelLimit=330)),
            color=alt.Color("effect:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["Raises risk", "Lowers risk"], range=[RED, BLUE])),
            tooltip=[alt.Tooltip("reason:N", title="Reason"),
                     alt.Tooltip("effect:N", title="Effect"),
                     alt.Tooltip("shap_value:Q", title="SHAP value", format="+.2f")],
        ).properties(height=330),
        width="stretch",
    )
    st.caption("These SHAP values show how the model reached its score. They do not prove what causes churn.")

# --- Order history ---
with right:
    st.markdown("#### Order history")
    orders = pd.DataFrame(profile["orders"])
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["type"] = orders["invoice_type"].map(
        {"sale": "Order", "cancellation": "Cancellation", "manual": "Manual correction"})
    st.altair_chart(
        alt.Chart(orders).mark_bar(width=5).encode(
            x=alt.X("order_date:T", title=None, axis=alt.Axis(format="%b %Y", labelOverlap=True),
                    scale=alt.Scale(domain=["2009-12-01", "2011-08-31"])),
            y=alt.Y("amount:Q", title="Amount (£)"),
            color=alt.Color("type:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=["Order", "Cancellation", "Manual correction"],
                                            range=[BLUE, ORANGE, GREY])),
            tooltip=[alt.Tooltip("order_date:T", title="Date", format="%d %B %Y"),
                     alt.Tooltip("type:N", title="Type"),
                     alt.Tooltip("amount:Q", title="Amount (£)", format=",.2f"),
                     alt.Tooltip("n_products:Q", title="Products")],
        ).properties(height=330),
        width="stretch",
    )
    with st.expander(f"All {len(orders)} invoices"):
        st.dataframe(
            orders[["order_date", "invoice_no", "type", "amount", "n_products"]],
            hide_index=True, width="stretch",
            column_config={
                "order_date": st.column_config.DateColumn("Date", format="D MMM YYYY"),
                "invoice_no": "Invoice", "type": "Type",
                "amount": st.column_config.NumberColumn("Amount", format="£%.2f"),
                "n_products": "Products",
            },
        )

st.download_button(
    f"Download these {len(customers):,} customers (CSV)",
    customers.to_csv(index=False), "customer_risk.csv", "text/csv",
    icon=":material/download:",
)
