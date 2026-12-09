from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
import panel as pn
import pydeck as pdk
from matplotlib.colors import Normalize

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
CONFIG = json.loads((ASSETS / "map-data.json").read_text())
CITIES = CONFIG["cities"]
SUMMARY = CONFIG["summary"]
POPULATION_MAX = float(CONFIG["population_vmax"])
TIME_OPTIONS = [5, 15, 30, 45]

pn.extension("deckgl")


def rgba(value: float | None, maximum: float, palette: str) -> list[int]:
    if value is None:
        return [165, 176, 176, 210]
    norm = Normalize(vmin=0, vmax=max(maximum, 1), clip=True)
    color = matplotlib.colormaps[palette](norm(float(value)))
    return [round(channel * 255) for channel in color[:3]] + [225]


def coordinate_pairs(value):
    if isinstance(value, (list, tuple)):
        if len(value) >= 2 and all(isinstance(v, (int, float)) for v in value[:2]):
            yield value[0], value[1]
        else:
            for item in value:
                yield from coordinate_pairs(item)


def city_geojson(city: str) -> dict:
    path = ROOT / CITIES[city]["file"]
    return json.loads(path.read_text())


def make_deck(city: str, metric: str, threshold: int) -> pdk.Deck:
    geo = city_geojson(city)
    total_population = float(SUMMARY[city]["population"])

    for feature in geo["features"]:
        props = feature["properties"]
        if metric == "Population density":
            value = props.get("population")
            props["color"] = rgba(value, POPULATION_MAX, "inferno")
            props["map_value"] = f"{float(value):,.0f} estimated residents in this cell" if value is not None else "No data"
        else:
            value = props.get(f"access_{threshold}min")
            eligible = props.get("node") is not None and value is not None
            props["color"] = rgba((float(value) / total_population * 100) if eligible else None, 100, "viridis")
            props["map_value"] = (
                f"{float(value):,.0f} residents reachable ({float(value) / total_population * 100:.1f}% of city population)"
                if eligible else "No eligible network origin"
            )

    points = [xy for feature in geo["features"] for xy in coordinate_pairs(feature["geometry"]["coordinates"])]
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    west, east, south, north = min(lons), max(lons), min(lats), max(lats)
    longitude = (west + east) / 2
    latitude = (south + north) / 2
    lon_span = max(east - west, 0.001)
    lat_span = max(north - south, 0.001)
    zoom_lon = math.log2(360 * 760 / (512 * lon_span))
    zoom_lat = math.log2(
        360 * 480 * math.cos(math.radians(latitude)) / (512 * lat_span)
    )
    zoom = float(max(8, min(15, zoom_lon, zoom_lat)))
    layer = pdk.Layer(
        "GeoJsonLayer",
        data=geo,
        id="urban-accessibility",
        filled=True,
        stroked=False,
        get_fill_color="properties.color",
        opacity=0.86,
        pickable=True,
        auto_highlight=True,
    )
    view = pdk.ViewState(
        latitude=latitude,
        longitude=longitude,
        zoom=zoom,
        pitch=0,
        bearing=0,
    )
    return pdk.Deck(
        layers=[layer],
        initial_view_state=view,
        map_provider="carto",
        map_style="light",
        tooltip={
            "html": "<b>{city}</b><br/>{map_value}",
            "style": {"backgroundColor": "#123C40", "color": "white"},
        },
    )


city_select = pn.widgets.Select(
    name="City", options=list(CITIES), value="Bogotá", width=190
)
metric_select = pn.widgets.Select(
    name="Map layer",
    options=["Driving accessibility", "Population density"],
    value="Driving accessibility",
    width=230,
)
time_select = pn.widgets.RadioButtonGroup(
    name="Driving time (min)", options=TIME_OPTIONS, value=15,
    button_type="primary",
)
map_container = pn.Column(sizing_mode="stretch_width")
legend = pn.pane.Markdown(sizing_mode="stretch_width")
explanation = pn.pane.Markdown(sizing_mode="stretch_width")
population_card = pn.indicators.Number(name="Estimated urban population", value=0, format="{value:,.0f}", font_size="22pt", sizing_mode="stretch_width")
density_card = pn.indicators.Number(name="Residents per km²", value=0, format="{value:,.0f}", font_size="22pt", sizing_mode="stretch_width")
area_card = pn.indicators.Number(name="Urban footprint (km²)", value=0, format="{value:,.1f}", font_size="22pt", sizing_mode="stretch_width")
city_heading = pn.pane.Markdown("")


def update(event=None):
    city = city_select.value
    metric = metric_select.value
    threshold = int(time_select.value)
    summary = SUMMARY[city]
    time_select.disabled = metric != "Driving accessibility"
    map_container.objects = [pn.pane.DeckGL(make_deck(city, metric, threshold), height=610, sizing_mode="stretch_width")]
    population_card.value = summary["population"]
    density_card.value = summary["population_density"]
    area_card.value = summary["area_km2"]
    if metric == "Driving accessibility":
        legend.object = (
            f"**Map legend · share of city population reachable within {threshold} minutes**\n\n"
            "<div style='height:12px;border-radius:6px;background:linear-gradient(90deg,#440154,#3b528b,#21918c,#5ec962,#fde725)'></div>"
            "<div style='display:flex;justify-content:space-between;font-size:12px'><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>"
        )
        explanation.object = (
            "Each 500 m cell is a modeled starting point. Its color shows the share of the city’s estimated population reachable within the selected driving time. Gray cells have no eligible network origin. "
            "Travel times are modeled from OpenStreetMap road speeds; they are not live traffic estimates."
        )
    else:
        legend.object = (
            f"**Map legend · estimated residents per 500 m cell**\n\n"
            f"0 to {POPULATION_MAX:,.0f}+ residents, using one color scale across all cities."
        )
        explanation.object = "Population values show the estimated number of residents in each 500 m grid cell."
    city_heading.object = f"## {city}"


for widget in (city_select, metric_select, time_select):
    widget.param.watch(update, "value")
update()

image_specs = [
    ("colombia-context.png", "Study area", "Five Colombian cities selected for comparison."),
    ("urban-study-areas.png", "Urban boundaries", "Urban footprints define each city’s analysis area."),
    ("population-raster.png", "Estimated population", "WorldPop 2025 population estimates, displayed on a common scale."),
    ("population-density.png", "Population density", "Estimated residents per square kilometer in each urban area."),
    ("street-networks.png", "Street networks", "Mapped road networks used to model driving accessibility."),
    ("three-kilometer-journeys.png", "Sampled journeys", "Road distance and modeled drive time for journeys about 3 km apart in a straight line."),
]
figure_cards = []
for filename, title, caption in image_specs:
    figure_cards.append(
        pn.Column(
            pn.pane.PNG(
                str(ASSETS / "images" / filename),
                width=560,
                height=300,
                sizing_mode="scale_both",
                link_url=f"/images/{filename}",
                target="_blank",
            ),
            pn.pane.Markdown(f"**{title}**  \n{caption}"),
            sizing_mode="stretch_width",
            styles={"background": "white", "border": "1px solid #dce5e4", "border-radius": "10px", "padding": "12px"},
        )
    )

gallery = pn.GridBox(*figure_cards, ncols=2, sizing_mode="stretch_width")

app = pn.template.FastListTemplate(
    title="Colombian Cities | Population, Access & Travel",
    header_background="#123C40",
    accent_base_color="#126B70",
    main_max_width="1260px",
    theme_toggle=False,
    main=[
        pn.pane.Markdown(
            "Explore **population density, free-flow driving accessibility, and randomly sampled journeys** across five Colombian cities.  \n"
            "Data sources: DANE MGN 2025, WorldPop 2025, and OpenStreetMap."
        ),
        pn.Column(
            pn.Row(city_select, metric_select, sizing_mode="stretch_width"),
            pn.Row(pn.Column("**Accessibility (min)**", time_select), sizing_mode="stretch_width"),
            city_heading,
            pn.Row(population_card, density_card, area_card, sizing_mode="stretch_width", styles={"background":"#F3F7F7","padding":"12px","border-radius":"8px"}),
            map_container,
            legend,
            explanation,
            sizing_mode="stretch_width",
        ),
        pn.layout.Divider(),
        pn.pane.Markdown("## Analysis maps"),
        gallery,
        pn.pane.Markdown("Sources: DANE MGN 2025 · WorldPop 2025 · OpenStreetMap. Accessibility is modeled and does not represent observed traffic."),
        pn.pane.Markdown("Yogi Patnaik · University of Pennsylvania"),
    ],
)

app.servable()
