from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import panel as pn
import pydeck as pdk
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
CONFIG = json.loads((ASSETS / "map-data.json").read_text(encoding="utf-8"))
CITIES = CONFIG["cities"]
SUMMARY = CONFIG["summary"]
POPULATION_MAX = float(CONFIG["population_vmax"])
CITY_ORDER = ["Bogotá", "Cali", "Cartagena", "Duitama", "Medellín"]
TIME_OPTIONS = [5, 15, 30, 45]
DISTANCE_BANDS = [1, 2, 3]
CITY_COLORS = {
    "Bogotá": "#126B70",
    "Cali": "#D17C32",
    "Cartagena": "#53689A",
    "Duitama": "#6D874C",
    "Medellín": "#B45585",
}

pn.extension("deckgl")

population_norm = Normalize(vmin=0, vmax=max(1, POPULATION_MAX), clip=True)
accessibility_pct_norm = Normalize(vmin=0, vmax=100, clip=True)

overlay_dir = ASSETS / "overlays"
required_overlays = [overlay_dir / f"{city}.json" for city in CITY_ORDER]
if not all(path.exists() for path in required_overlays):
    missing = [path.name for path in required_overlays if not path.exists()]
    raise FileNotFoundError(
        "Notebook map layers are missing: " + ", ".join(missing)
        + ". Run the export cell after notebook cell 33 and upload assets/overlays."
    )

OVERLAYS = {
    city: json.loads((overlay_dir / f"{city}.json").read_text(encoding="utf-8"))
    for city in CITY_ORDER
}
ROUTE_SUMMARY = json.loads(
    (ASSETS / "route-summary.json").read_text(encoding="utf-8")
)


def make_color(value, norm, cmap):
    if value is None:
        return [160, 160, 160]
    return [int(channel * 255) for channel in matplotlib.colormaps[cmap](norm(float(value)))[:3]]


def coordinate_pairs(value):
    if isinstance(value, (list, tuple)):
        if len(value) >= 2 and all(isinstance(v, (int, float)) for v in value[:2]):
            yield value[0], value[1]
        else:
            for item in value:
                yield from coordinate_pairs(item)


def city_geojson(city):
    path = ROOT / CITIES[city]["file"]
    return json.loads(path.read_text(encoding="utf-8"))


def route_stats(city, band):
    return next(
        row for row in ROUTE_SUMMARY
        if row["city"] == city and int(float(row["distance_band_km"])) == int(band)
    )


def make_deck(city, surface, threshold, band, show_roads, show_routes, three_d):
    geo = city_geojson(city)
    city_population = float(SUMMARY[city]["population"])
    layers = []

    if surface != "Street network":
        for feature in geo["features"]:
            props = feature["properties"]
            if surface == "Population density":
                value = props.get("population")
                props["color"] = make_color(value, population_norm, "inferno")
                props["residents"] = round(float(value)) if value is not None else None
                props["residents_per_km2"] = round(float(value) / 0.25) if value is not None else None
            else:
                reachable = props.get(f"access_{threshold}min")
                share = float(reachable) / city_population * 100 if reachable is not None else None
                eligible = props.get("node") is not None and share is not None
                props["color"] = make_color(share if eligible else None, accessibility_pct_norm, "viridis")
                props["reachable_share_pct"] = round(share, 2) if eligible else None
                props["reachable_residents"] = round(float(reachable)) if eligible else None

        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                data=geo,
                id="population-accessibility",
                filled=True,
                stroked=False,
                get_fill_color="properties.color",
                get_line_color=[255, 255, 255, 80],
                line_width_min_pixels=0.3,
                get_elevation="properties.population",
                elevation_scale=0.04,
                extruded=three_d and surface == "Population density",
                opacity=0.85,
                pickable=True,
                auto_highlight=True,
            )
        )

    layers.append(
        pdk.Layer(
            "GeoJsonLayer",
            data=OVERLAYS[city]["boundary"],
            id="boundary",
            filled=False,
            stroked=True,
            get_line_color=[49, 91, 112],
            line_width_min_pixels=2,
            pickable=False,
        )
    )

    if show_roads or surface == "Street network":
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                data=OVERLAYS[city]["roads"],
                id="roads",
                filled=False,
                stroked=True,
                get_line_color=[65, 105, 110, 200],
                line_width_min_pixels=1,
                pickable=False,
            )
        )

    if show_routes:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                data=OVERLAYS[city]["routes"][str(band)],
                id="routes",
                filled=False,
                stroked=True,
                get_line_color="properties.color",
                line_width_min_pixels=3,
                pickable=True,
                auto_highlight=True,
            )
        )

    points = [xy for feature in OVERLAYS[city]["boundary"]["features"]
              for xy in coordinate_pairs(feature["geometry"]["coordinates"])]
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    west, east, south, north = min(lons), max(lons), min(lats), max(lats)
    lon_span = max(east - west, 0.001)
    lat_span = max(north - south, 0.001)
    latitude = (south + north) / 2
    zoom = min(
        math.log2(360 * 760 / (512 * lon_span)),
        math.log2(360 * 480 * math.cos(math.radians(latitude)) / (512 * lat_span)),
    )
    use_3d = three_d and surface == "Population density"
    view = pdk.ViewState(
        latitude=latitude,
        longitude=(west + east) / 2,
        zoom=float(max(8, min(15, zoom))),
        pitch=50 if use_3d else 0,
        bearing=0,
    )
    return pdk.Deck(
        layers=layers,
        initial_view_state=view,
        map_provider="carto",
        map_style="light",
        tooltip=True,
    )


def make_map_legend(surface, threshold, show_routes):
    if surface == "Street network":
        return pn.pane.Markdown(
            "**Map legend:** Blue outline = urban boundary · Teal-gray lines = major roads"
        )
    if surface == "Population density":
        norm, cmap = population_norm, "inferno"
        title = "Estimated residents per 500 m grid cell"
    else:
        norm, cmap = accessibility_pct_norm, "viridis"
        title = f"Population reachable within {threshold} minutes (%)"

    fig, ax = plt.subplots(figsize=(8, 1.25), dpi=140)
    fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=ax, orientation="horizontal")
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", pad=10)
    ax.tick_params(labelsize=9)
    if surface == "Driving accessibility":
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    fig.subplots_adjust(left=0.06, right=0.94, top=0.65, bottom=0.35)
    plt.close(fig)
    return pn.pane.Matplotlib(fig, height=125, sizing_mode="stretch_width")


def compare_cities(selected_city, band):
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=130)
    for city in CITY_ORDER:
        stats = SUMMARY[city]
        trip = route_stats(city, band)
        selected = city == selected_city
        ax.scatter(
            stats["population_density"], trip["avg_circuity"],
            color=CITY_COLORS[city] if selected else "#A8B8BD",
            s=160 if selected else 90,
            zorder=3,
        )
        ax.annotate(
            city,
            (stats["population_density"], trip["avg_circuity"]),
            xytext=(0, 10),
            textcoords="offset points",
            ha="center",
            fontsize=10,
        )
    ax.axhline(1, linestyle="--", color="#888888", linewidth=1)
    ax.set_title(f"Population density and circuity: {band} km journeys", loc="left", fontsize=15, fontweight="bold")
    ax.set_xlabel("Residents per km²")
    ax.set_ylabel("Mean route circuity")
    max_circuity = max(route_stats(city, band)["avg_circuity"] for city in CITY_ORDER)
    ax.set_ylim(0.95, max_circuity + 0.25)
    ax.grid(alpha=0.12)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.close(fig)
    return pn.pane.Matplotlib(fig, height=390, sizing_mode="stretch_width")


def create_dashboard():
    city_selector = pn.widgets.Select(
        name="Select city", options=CITY_ORDER, value="Bogotá", width=190
    )
    surface_selector = pn.widgets.Select(
        name="Map visualization",
        options=["Population density", "Driving accessibility", "Street network"],
        value="Population density",
        width=230,
    )
    threshold_selector = pn.widgets.RadioButtonGroup(
        name="Accessibility (min)", options=TIME_OPTIONS, value=15, button_type="primary"
    )
    band_selector = pn.widgets.RadioButtonGroup(
        name="Direct journey distance (km)", options=DISTANCE_BANDS, value=3
    )
    roads_selector = pn.widgets.Checkbox(name="Show major roads", value=False)
    routes_selector = pn.widgets.Checkbox(name="Show sampled journeys", value=False)
    dimension_selector = pn.widgets.Checkbox(name="3D population density", value=False)

    heading = pn.pane.Markdown("")
    explanation = pn.pane.Markdown("")
    population_number = pn.indicators.Number(
        name="Estimated urban population", value=0, format="{value:,.0f}",
        font_size="22pt", sizing_mode="stretch_width",
    )
    density_number = pn.indicators.Number(
        name="Residents per km²", value=0, format="{value:,.0f}",
        font_size="22pt", sizing_mode="stretch_width",
    )
    area_number = pn.indicators.Number(
        name="Urban footprint (km²)", value=0, format="{value:,.1f}",
        font_size="22pt", sizing_mode="stretch_width",
    )
    map_container = pn.Column(sizing_mode="stretch_width")
    legend_container = pn.Column(sizing_mode="stretch_width")
    chart = pn.Column(sizing_mode="stretch_width")

    def update(event=None):
        city = city_selector.value
        surface = surface_selector.value
        threshold = int(threshold_selector.value)
        band = int(band_selector.value)
        stats = SUMMARY[city]
        threshold_selector.disabled = False
        dimension_selector.disabled = surface != "Population density"
        deck = make_deck(
            city, surface, threshold, band,
            roads_selector.value, routes_selector.value, dimension_selector.value,
        )
        map_container.objects = [pn.pane.DeckGL(deck, height=600, sizing_mode="stretch_width")]
        legend_container.objects = [make_map_legend(surface, threshold, routes_selector.value)]
        heading.object = f"## {city}"
        population_number.value = stats["population"]
        density_number.value = stats["population_density"]
        area_number.value = stats["area_km2"]

        trip = route_stats(city, band)
        access = stats
        if surface == "Population density":
            legend_text = f"Dark purple → yellow: 0 to {POPULATION_MAX:,.0f}+ residents per 500 m grid cell."
        elif surface == "Driving accessibility":
            legend_text = (
                "Share of the city's estimated population reachable within the selected driving time. "
                "Gray indicates no eligible origin."
            )
        else:
            legend_text = "Teal-gray lines represent major mapped roads."

        if surface == "Driving accessibility":
            reachable = access[f"access_{threshold}min"]
            percentage = reachable / stats["population"] * 100
            detail = (
                f"**{threshold}-minute accessibility:** {reachable:,.0f} reachable residents on average "
                f"({percentage:.1f}% of urban population). Origin population coverage: "
                f"{access['origin_coverage']:.1f}%."
            )
        elif routes_selector.value:
            detail = (
                f"**Approximately {band} km direct journeys:** "
                f"{trip['avg_network_distance']:.2f} km by road · "
                f"{trip['avg_drive_time']:.2f} min modeled drive time · "
                f"{trip['avg_circuity']:.2f}× circuity."
            )
        else:
            detail = f"**{band} km sampled journeys:** mean circuity {trip['avg_circuity']:.2f}×."

        if routes_selector.value:
            legend_text += " Route colors: blue (more direct) to red (more indirect)."
        if dimension_selector.value and surface == "Population density":
            legend_text += " Height represents estimated population, not buildings."
        explanation.object = (
            f"**Map legend:** {legend_text}\n\n{detail}\n\n"
            "*The 5/15/30/45-minute accessibility surfaces use modeled OSMnx travel times.*"
        )

        if event is None or event.obj in (city_selector, band_selector):
            chart.objects = [compare_cities(city, band)]

    for widget in (
        city_selector, surface_selector, threshold_selector,
        band_selector, roads_selector, routes_selector, dimension_selector,
    ):
        widget.param.watch(update, "value")
    update()

    return pn.Column(
        pn.Row(city_selector, surface_selector, sizing_mode="stretch_width"),
        pn.FlexBox(
            pn.Column("**Accessibility (min)**", threshold_selector),
            pn.Column("**Journey distance (km)**", band_selector),
            pn.Column(roads_selector, routes_selector, dimension_selector),
            sizing_mode="stretch_width",
        ),
        heading,
        pn.Row(
            population_number, density_number, area_number,
            sizing_mode="stretch_width",
            styles={"background": "#F3F7F7", "padding": "12px", "border-radius": "8px"},
        ),
        map_container,
        legend_container,
        explanation,
        pn.layout.Divider(),
        chart,
        pn.pane.Markdown("**Data:** DANE MGN 2025 · WorldPop 2025 · OpenStreetMap"),
        sizing_mode="stretch_width",
    )


def create_final_dashboard():
    dashboard = create_dashboard()
    image_specs = [
        ("colombia-context.png", "Study area", "Five Colombian cities selected for comparison."),
        ("urban-study-areas.png", "Urban boundaries", "Urban footprints define each city’s analysis area."),
        ("population-raster.png", "Estimated population", "WorldPop 2025 estimates shown on a shared scale."),
        ("population-density.png", "Population density", "Estimated residents per square kilometer."),
        ("street-networks.png", "Street networks", "Mapped roads used to estimate driving times."),
        ("three-kilometer-journeys.png", "Sampled journeys", "Road distance and modeled drive time for journeys about 3 km apart in a straight line."),
    ]
    figure_cards = []
    for filename, title, caption in image_specs:
        image_path = ASSETS / "images" / filename
        if not image_path.exists():
            raise FileNotFoundError(f"Missing {image_path}")
        figure_cards.append(
            pn.Column(
                pn.pane.PNG(
                    str(image_path), width=560, height=300,
                    sizing_mode="scale_both", link_url=f"/images/{filename}", target="_blank",
                ),
                pn.pane.Markdown(f"**{title}**  \n{caption}"),
                sizing_mode="stretch_width",
                styles={"background": "white", "border": "1px solid #dce5e4", "border-radius": "10px", "padding": "12px"},
            )
        )
    gallery = pn.GridBox(*figure_cards, ncols=2, sizing_mode="stretch_width")
    return pn.template.FastListTemplate(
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
            dashboard,
            pn.layout.Divider(),
            pn.pane.Markdown("## Analysis maps"),
            gallery,
            pn.pane.Markdown(
                "Sources: DANE MGN 2025 · WorldPop 2025 · OpenStreetMap. "
                "Accessibility is modeled and does not represent live traffic."
            ),
            pn.pane.Markdown("Yogi Patnaik · University of Pennsylvania"),
        ],
    )


app = create_final_dashboard()
app.servable()
