
import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from io import StringIO

st.set_page_config(page_title="GDP by Country", layout="wide")

st.title("GDP by Region and Country")
st.write("Explore GDP estimates from the IMF, World Bank, and United Nations.")


# Load GDP data from Wikipedia
@st.cache_data(ttl=3600)
def load_gdp_data():
    url = "https://en.wikipedia.org/wiki/List_of_countries_by_GDP_(nominal)"
    headers = {"User-Agent": "Mozilla/5.0 (Educational Python Project)"}

    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()

    tables = pd.read_html(StringIO(response.text))

    # Find the table containing all three GDP sources
    table = next(
        table for table in tables
        if any("IMF" in str(col) for col in table.columns)
        and any("World Bank" in str(col) for col in table.columns)
        and any("United Nations" in str(col) for col in table.columns)
    )

    df = table.iloc[:, :4].copy()
    df.columns = ["Country", "IMF", "World Bank", "United Nations"]

    # Clean country names
    df["Country"] = (
        df["Country"]
        .astype(str)
        .str.replace(r"\[.*?\]", "", regex=True)
        .str.strip()
    )

    df = df[df["Country"] != "World"].copy()

    # Convert GDP values to numeric
    for source in ["IMF", "World Bank", "United Nations"]:
        df[source] = pd.to_numeric(
            df[source].astype(str).str.replace(",", "", regex=False),
            errors="coerce"
        )

    # Match countries to regions using the saved mapping
    region_map = (
        pd.read_csv("gdp_data.csv")[["Country", "Region"]]
        .drop_duplicates(subset="Country")
    )

    df = df.merge(region_map, on="Country", how="left")
    df = df.dropna(subset=["Region"]).copy()

    return df


# Load live data or use the saved dataset
try:
    gdp_df = load_gdp_data()
except (requests.RequestException, ValueError, StopIteration) as e:
    st.warning("Live Wikipedia data is unavailable. Using saved GDP data.")
    gdp_df = pd.read_csv("gdp_data.csv")

# Select GDP data source
source = st.selectbox(
    "Select GDP Data Source",
    ["IMF", "World Bank", "United Nations"]
)

# Filter valid GDP values
plot_df = gdp_df.dropna(subset=[source]).copy()

# Create interactive stacked bar chart
fig = px.bar(
    plot_df,
    x="Region",
    y=source,
    color="Country",
    custom_data=["Country"],
    title=f"GDP by Region and Country ({source})",
    labels={
        "Region": "Region",
        source: "GDP (Million US Dollars)"
    }
)

fig.update_layout(
    barmode="stack",
    xaxis_title="Region",
    yaxis_title="GDP (Million US Dollars)",
    height=650,
    showlegend=False
)

fig.update_traces(
    hovertemplate=(
        "<b>%{customdata[0]}</b>"
        "<br>GDP: %{y:,.0f} million USD"
        "<extra></extra>"
    )
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    f"Source: Wikipedia GDP by country table ({source}). "
    f"Countries with missing {source} values are excluded."
)
