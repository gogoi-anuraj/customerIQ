"""Page 3: choose which customers to contact."""

import altair as alt
import pandas as pd
import streamlit as st

from api_client import post
from labels import BLUE, GREY, SEGMENTS

st.title("Retention planner")
st.write("Choose who to contact, by combining each customer's churn risk with how much they spend.")

# --- Settings ---
columns = st.columns(5)
contacts = columns[0].number_input("Customers to contact", 1, 3000, 200, step=10)
segment = columns[1].selectbox("Segment", ["All", *SEGMENTS])
cost = columns[2].number_input("Cost per contact (£)", 0.0, 1000.0, 5.0, step=1.0)
success = columns[3].slider("Success rate", 0, 100, 10, format="%d%%",
                            help="Share of churning customers who would stay because you contacted them.")
margin = columns[4].slider("Gross margin", 0, 100, 40, format="%d%%",
                           help="Profit as a share of sales.")
st.caption("Cost, success rate and margin are **assumptions**, not facts from the data. "
           "Replace them with your own figures.")

plan = post("/retention/plan", {
    "max_contacts": int(contacts),
    "segment": None if segment == "All" else segment,
    "contact_cost": cost,
    "success_rate": success / 100,
    "gross_margin": margin / 100,
})

if plan["contacts"] == 0:
    st.warning("With these assumptions, no customer is worth the cost of contacting.")
    st.stop()
if plan["contacts"] < contacts:
    st.info(f"Customers worth contacting with these assumptions: {plan['contacts']:,}.")

columns = st.columns(3)
columns[0].metric("Customers to contact", f"{plan['contacts']:,}")
columns[1].metric("Total cost", f"£{plan['total_cost']:,.0f}")
columns[2].metric("Expected gain after costs", f"£{plan['expected_value']:,.0f}",
                  help="Depends entirely on the assumptions above.")

# --- The list ---
st.subheader("Who to contact")
customers = pd.DataFrame(plan["customers"])
shown = customers.assign(
    risk_level=customers["risk_level"].str.capitalize(),
    churn_probability=customers["churn_probability"] * 100,
    net_spend_180d=customers["net_spend_180d"].round(),
)
st.dataframe(
    shown, hide_index=True, width="stretch", height=390,
    column_config={
        "customer_id": st.column_config.NumberColumn("Customer", format="%d"),
        "country": "Country", "segment_name": "Segment", "risk_level": "Risk level",
        "churn_probability": st.column_config.ProgressColumn(
            "Churn probability", format="%.0f%%", min_value=0, max_value=100),
        "net_spend_180d": st.column_config.NumberColumn("Spend, 180 days (£)", format="localized"),
        "expected_value": st.column_config.NumberColumn("Expected gain", format="£%.2f"),
    },
)
st.download_button("Download the list (CSV)", customers.to_csv(index=False),
                   "retention_plan.csv", "text/csv", icon=":material/download:")

# --- Backtest ---
st.subheader("Would this list have been a good choice?")
backtest = plan["backtest"]
spend = backtest["at_risk_spend"]
st.write(
    f"We know what happened after 31 August 2011. Of these {plan['contacts']:,} customers, "
    f"**{backtest['churners_in_plan']:,}** did stop ordering. The chart compares this list with "
    f"two other ways of choosing {plan['contacts']:,} customers."
)
comparison = pd.DataFrame({
    "method": ["This plan", "Highest spenders", "Random choice"],
    "spend": [spend["plan"], spend["highest_spend"], spend["random"]],
})
bars = alt.Chart(comparison).encode(
    y=alt.Y("method:N", sort=None, title=None, axis=alt.Axis(labelLimit=200)),
    x=alt.X("spend:Q", title="Previous 180-day spend of customers who then churned (£)",
            axis=alt.Axis(format=",.0f", tickCount=6)),
    tooltip=[alt.Tooltip("method:N", title="Choose by"),
             alt.Tooltip("spend:Q", title="At-risk spend (£)", format=",.0f")],
)
st.altair_chart(
    (bars.mark_bar(cornerRadiusEnd=3, height=30).encode(
        color=alt.condition("datum.method == 'This plan'", alt.value(BLUE), alt.value(GREY)))
     + bars.mark_text(align="left", dx=6, fontSize=13).encode(
         text=alt.Text("spend:Q", format=",.0f"))
     ).properties(height=190),
    width="stretch",
)
st.caption("This is spend **at risk**, not money saved. The data has no record of contacting customers, "
           "so it cannot show how many would have stayed.")
