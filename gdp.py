
import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from io import StringIO
from country_converter.country_converter import (
    COUNTRY_DATA_FILE,
    CountryConverter
)

st.set_page_config(page_title="GDP by Country", layout="wide")

st.title("GDP by Region and Country")
st.write("Explore GDP estimates from the IMF, World Bank, and United Nations.")


# Prepare country-to-region mapping using built-in package data
@st.cache_resource
def get_country_converter():
    country_data = pd.read_csv(
        COUNTRY_DATA_FILE,
        sep="\t",
        dtype=str,
        keep_default_na=False
    )

    # Preserve country codes and avoid invalid regex values
    country_data["obsolete"] = pd.to_numeric(
        country_data["obsolete"],
        errors="coerce"
    )
    country_data["ISO2"] = country_data["ISO2"].replace("", "(?!)")
    country_data["regex"] = country_data["regex"].replace("", "(?!)")

    return CountryConverter(country_data=country_data)


# Scrape and clean GDP data from Wikipedia
@st.cache_data(ttl=3600)
def load_gdp_data():
    url = "https://en.wikipedia.org/wiki/List_of_countries_by_GDP_(nominal)"

    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    tables = pd.read_html(StringIO(response.text))

    # Find the country GDP table
    table = next(
        table for table in tables
        if any("IMF" in str(c) for c in table.columns)
        and any("World Bank" in str(c) for c in table.columns)
        and any("United Nations" in str(c) for c in table.columns)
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

    # Assign countries to continents
    converter = get_country_converter()

    df["Region"] = converter.convert(
        names=df["Country"].tolist(),
        to="continent",
        not_found="Not found"
    )

    df = df[df["Region"] != "Not found"].copy()

    return df


# Load live Wikipedia data
try:
    gdp_df = load_gdp_data()
except Exception as e:
    st.error("Unable to load GDP data from Wikipedia.")
    st.error(str(e))
    st.stop()


# Select GDP data source
source = st.selectbox(
    "Select GDP Data Source",
    ["IMF", "World Bank", "United Nations"]
)

# Keep countries with available data
plot_df = gdp_df.dropna(subset=[source]).copy()

st.caption(f"Displaying {len(plot_df)} countries and territories.")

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
