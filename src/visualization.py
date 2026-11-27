
import html
import json

import folium
import geopandas as gpd
import numpy as np


FUNCTION_COLORS = {
    "education": "#377eb8",
    "healthcare": "#e41a1c",
    "transport": "#984ea3",
    "commerce": "#ff9f1c",
    "public_services": "#4daf4a",
    "culture_leisure": "#a65628",
    "mixed": "#777777",
}

FUNCTION_LABELS = {
    "education": "Education",
    "healthcare": "Healthcare",
    "transport": "Transport",
    "commerce": "Commerce",
    "public_services": "Public services",
    "culture_leisure": "Culture & leisure",
    "mixed": "Mixed",
}

DENSITY_COLORS = [
    "#fff7bc",
    "#fec44f",
    "#fe9929",
    "#ec7014",
    "#cc4c02",
]

SHANNON_COLORS = [
    "#f7fbff",
    "#c6dbef",
    "#6baed6",
    "#2171b5",
    "#08306b",
]

PRESENCE_COLORS = [
    "#ffffd4",
    "#fed98e",
    "#fe9929",
    "#cc4c02",
]


def get_numeric_max(data, column, percentile=None):
    values = (
        data[column]
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )

    if values.empty:
        return 1.0

    if percentile is not None:
        positive = values[values > 0]

        if not positive.empty:
            maximum = float(
                np.percentile(positive, percentile)
            )
        else:
            maximum = float(values.max())
    else:
        maximum = float(values.max())

    return maximum if maximum > 0 else 1.0


def add_continuous_layer(
    map_object,
    data,
    column,
    layer_name,
    colors,
    show=False,
    percentile_max=None,
):
    values = (
        data[column]
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )

    if values.empty:
        return None

    minimum = float(values.min())

    maximum = get_numeric_max(
        data,
        column,
        percentile=percentile_max,
    )

    if maximum <= minimum:
        maximum = minimum + 1

    from branca.colormap import LinearColormap

    colormap = LinearColormap(
        colors=colors,
        vmin=minimum,
        vmax=maximum,
    )

    def style_function(feature):
        value = feature["properties"].get(column)

        if value is None:
            return {
                "fillColor": "#e5e5e5",
                "color": "#999999",
                "weight": 0.25,
                "fillOpacity": 0.15,
            }

        try:
            value = float(value)
        except (TypeError, ValueError):
            value = np.nan

        if not np.isfinite(value):
            return {
                "fillColor": "#e5e5e5",
                "color": "#999999",
                "weight": 0.25,
                "fillOpacity": 0.15,
            }

        if value == 0:
            color = "#d9d9d9"
            opacity = 0.45
        else:
            color = colormap(value)
            opacity = 0.8

        return {
            "fillColor": color,
            "color": "#777777",
            "weight": 0.25,
            "fillOpacity": opacity,
        }

    layer = folium.GeoJson(
        data.to_json(),
        name=layer_name,
        show=show,
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "grid_id",
                "object_count",
                column,
            ],
            aliases=[
                "Grid cell:",
                "Classified places:",
                layer_name + ":",
            ],
            localize=True,
            sticky=False,
        ),
    )

    layer.add_to(map_object)

    return layer


def add_dominant_layer(map_object, data):
    layer = folium.FeatureGroup(
        name="Dominant urban function",
        show=False,
    )

    def style_function(feature):
        function = feature["properties"].get(
            "dominant_function"
        )

        color = FUNCTION_COLORS.get(
            function,
            "#d9d9d9",
        )

        return {
            "fillColor": color,
            "color": "#555555",
            "weight": 0.5,
            "fillOpacity": 0.65 if function else 0.15,
        }

    geojson = folium.GeoJson(
        data.to_json(),
        name="Dominant urban function",
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "grid_id",
                "object_count",
                "dominant_function",
            ],
            aliases=[
                "Grid cell:",
                "Classified places:",
                "Dominant function:",
            ],
            localize=True,
            sticky=False,
        ),
    )

    geojson.add_to(layer)
    layer.add_to(map_object)

    return layer


def add_map_controls(
    map_object,
    density_max,
    density_layer,
    shannon_layer,
    presence_layer,
    dominant_layer,
):
    legend_html = """
    <div id="civitas-legend" style="
        position: fixed;
        bottom: 32px;
        left: 12px;
        z-index: 9999;
        background: rgba(255,255,255,0.96);
        padding: 9px 12px;
        border: 1px solid #cccccc;
        border-radius: 4px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.12);
        font-family: Arial, sans-serif;
        font-size: 11px;
        line-height: 1.4;
        color: #333333;
        min-width: 165px;
        max-width: 205px;
        pointer-events: none;
    ">
        <div id="civitas-legend-content"></div>
    </div>

    <div id="civitas-opacity-control" style="
        position: fixed;
        top: 75px;
        left: 12px;
        z-index: 9999;
        width: 160px;
        background: rgba(255,255,255,0.96);
        padding: 9px 11px;
        border: 1px solid #cccccc;
        border-radius: 4px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.12);
        font-family: Arial, sans-serif;
        font-size: 11px;
        color: #333333;
    ">
        <div style="
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
        ">
            <span>Cell fill</span>
            <span id="civitas-opacity-value">80%</span>
        </div>

        <input
            id="civitas-opacity-slider"
            type="range"
            min="20"
            max="100"
            step="5"
            value="80"
            aria-label="Cell fill intensity"
            style="width: 100%; margin: 0; cursor: pointer;"
        >
    </div>
    """

    map_object.get_root().html.add_child(
        folium.Element(legend_html)
    )

    function_items = "".join(
        (
            '<div style="display:flex;align-items:center;margin:4px 0;">'
            f'<span style="display:inline-block;width:11px;height:11px;'
            f'flex:0 0 11px;background:{color};'
            'border:1px solid #777;margin-right:7px;"></span>'
            f'<span>{html.escape(FUNCTION_LABELS[function])}</span>'
            '</div>'
        )
        for function, color in FUNCTION_COLORS.items()
    )

    function_items += (
        '<div style="display:flex;align-items:center;margin-top:6px;">'
        '<span style="display:inline-block;width:11px;height:11px;'
        'background:#d9d9d9;border:1px solid #999;margin-right:7px;"></span>'
        '<span>No classified places</span>'
        '</div>'
    )

    density_colors_js = json.dumps(DENSITY_COLORS)
    shannon_colors_js = json.dumps(SHANNON_COLORS)
    presence_colors_js = json.dumps(PRESENCE_COLORS)
    function_items_js = json.dumps(function_items)

    density_max_js = json.dumps(
        round(float(density_max), 2)
    )

    density_layer_js = (
        density_layer.get_name()
        if density_layer is not None
        else "null"
    )

    shannon_layer_js = (
        shannon_layer.get_name()
        if shannon_layer is not None
        else "null"
    )

    presence_layer_js = (
        presence_layer.get_name()
        if presence_layer is not None
        else "null"
    )

    dominant_layer_js = (
        dominant_layer.get_name()
        if dominant_layer is not None
        else "null"
    )

    script = f"""
    window.addEventListener("load", function() {{
        (function() {{

            var mapObject = {map_object.get_name()};

            var densityLayer = {density_layer_js};
            var shannonLayer = {shannon_layer_js};
            var presenceLayer = {presence_layer_js};
            var dominantLayer = {dominant_layer_js};

            var legend = document.getElementById(
                "civitas-legend-content"
            );

            var slider = document.getElementById(
                "civitas-opacity-slider"
            );

            var sliderValue = document.getElementById(
                "civitas-opacity-value"
            );

            if (!mapObject || !legend || !slider || !sliderValue) {{
                return;
            }}

            var densityColors = {density_colors_js};
            var shannonColors = {shannon_colors_js};
            var presenceColors = {presence_colors_js};

            var densityMax = {density_max_js};

            var functionLegend = {function_items_js};

            var activeLegendLayer = "Functional density";


            // --------------------------------
            // legend
            // --------------------------------

            function gradient(colors) {{

                var stops = colors.map(function(color, index) {{

                    var position =
                        index / (colors.length - 1) * 100;

                    return color + " " + position + "%";

                }});

                return "linear-gradient(to right, " +
                    stops.join(", ") + ")";
            }}


            function continuousLegend(colors, left, right) {{

                legend.innerHTML =
                    '<div style="height:10px;border-radius:2px;' +
                    'background:' + gradient(colors) + ';"></div>' +

                    '<div style="display:flex;justify-content:space-between;' +
                    'gap:12px;margin-top:5px;color:#555;">' +

                    '<span>' + left + '</span>' +

                    '<span style="text-align:right;">' +
                    right + '</span>' +

                    '</div>' +

                    '<div style="display:flex;align-items:center;' +
                    'margin-top:6px;color:#666;">' +

                    '<span style="width:10px;height:10px;' +
                    'background:#d9d9d9;border:1px solid #999;' +
                    'margin-right:6px;flex:0 0 10px;"></span>' +

                    '<span>Zero / no data</span>' +

                    '</div>';
            }}


            function showLegend(layerName) {{

                if (layerName === "Functional density") {{

                    continuousLegend(
                        densityColors,
                        "0",
                        densityMax.toLocaleString() + " objects/km²"
                    );

                }} else if (
                    layerName === "Functional diversity (Shannon)"
                ) {{

                    continuousLegend(
                        shannonColors,
                        "0",
                        "1"
                    );

                }} else if (
                    layerName === "Functional presence"
                ) {{

                    continuousLegend(
                        presenceColors,
                        "0",
                        "6 functions"
                    );

                }} else if (
                    layerName === "Dominant urban function"
                ) {{

                    legend.innerHTML = functionLegend;

                }}
            }}


            function getLayerName(layer) {{

                if (layer === densityLayer) {{
                    return "Functional density";
                }}

                if (layer === shannonLayer) {{
                    return "Functional diversity (Shannon)";
                }}

                if (layer === presenceLayer) {{
                    return "Functional presence";
                }}

                if (layer === dominantLayer) {{
                    return "Dominant urban function";
                }}

                return null;
            }}


            function selectRemainingLegend() {{

                if (
                    dominantLayer &&
                    mapObject.hasLayer(dominantLayer)
                ) {{
                    return "Dominant urban function";
                }}

                if (
                    presenceLayer &&
                    mapObject.hasLayer(presenceLayer)
                ) {{
                    return "Functional presence";
                }}

                if (
                    shannonLayer &&
                    mapObject.hasLayer(shannonLayer)
                ) {{
                    return "Functional diversity (Shannon)";
                }}

                return "Functional density";
            }}


            mapObject.on("overlayadd", function(event) {{

                var name = getLayerName(event.layer);

                if (name) {{
                    activeLegendLayer = name;
                    showLegend(name);
                }}

            }});


            mapObject.on("overlayremove", function(event) {{

                var removedName = getLayerName(event.layer);

                if (removedName === activeLegendLayer) {{
                    activeLegendLayer = selectRemainingLegend();
                    showLegend(activeLegendLayer);
                }}

            }});


            // --------------------------------
            // slider
            // --------------------------------

            function applyLayerOpacity(layer, column) {{

                if (!layer) {{
                    return;
                }}

                var intensity = Number(slider.value) / 80;

                layer.eachLayer(function(featureLayer) {{

                    if (!featureLayer.setStyle) {{
                        return;
                    }}

                    var properties = featureLayer.feature
                        ? featureLayer.feature.properties
                        : {{}};

                    var value = properties[column];

                    var baseOpacity;

                    if (
                        value === null ||
                        value === undefined ||
                        !isFinite(Number(value))
                    ) {{

                        baseOpacity = 0.15;

                    }} else if (Number(value) === 0) {{

                        baseOpacity = 0.45;

                    }} else {{

                        baseOpacity = 0.8;

                    }}

                    featureLayer.setStyle({{
                        fillOpacity: Math.min(
                            1,
                            baseOpacity * intensity
                        )
                    }});

                }});
            }}


            function applyDominantOpacity() {{

                if (!dominantLayer) {{
                    return;
                }}

                var intensity = Number(slider.value) / 80;

                dominantLayer.eachLayer(function(child) {{

                    if (child.eachLayer) {{

                        child.eachLayer(function(featureLayer) {{

                            if (!featureLayer.setStyle) {{
                                return;
                            }}

                            var properties = featureLayer.feature
                                ? featureLayer.feature.properties
                                : {{}};

                            var functionName =
                                properties.dominant_function;

                            var baseOpacity = functionName
                                ? 0.65
                                : 0.15;

                            featureLayer.setStyle({{
                                fillOpacity: Math.min(
                                    1,
                                    baseOpacity * intensity
                                )
                            }});

                        }});
                    }}

                }});
            }}


            function applyFillIntensity() {{

                sliderValue.textContent = slider.value + "%";

                applyLayerOpacity(
                    densityLayer,
                    "functional_density"
                );

                applyLayerOpacity(
                    shannonLayer,
                    "shannon_normalized"
                );

                applyLayerOpacity(
                    presenceLayer,
                    "functional_presence"
                );

                applyDominantOpacity();
            }}


        
            showLegend(activeLegendLayer);

            applyFillIntensity();

            slider.addEventListener(
                "input",
                applyFillIntensity
            );

            // Prevent map dragging when using the slider.
            if (window.L && L.DomEvent) {{

                L.DomEvent.disableClickPropagation(
                    document.getElementById(
                        "civitas-opacity-control"
                    )
                );

            }}

        }})();
    }});
    """

    map_object.get_root().script.add_child(
        folium.Element(script)
    )


def create_dashboard(
    grid,
    city_name="City",
    output_path="civitas_dashboard.html",
):
    """
    Create an interactive civitas dashboard.

    Displays:
    - Functional density
    - Normalized Shannon entropy
    - Functional presence
    - Dominant urban function

    Includes one dynamic legend and a cell-fill slider.
    """

    if grid.empty:
        raise ValueError("Grid is empty.")

    required_columns = [
        "grid_id",
        "object_count",
        "functional_density",
        "functional_presence",
        "dominant_function",
        "shannon_normalized",
    ]

    missing = [
        column
        for column in required_columns
        if column not in grid.columns
    ]

    if missing:
        raise ValueError(
            "Grid is missing required columns: "
            + ", ".join(missing)
        )

    data = grid.copy().to_crs(epsg=4326)

    center = data.geometry.union_all().centroid

    map_object = folium.Map(
        location=[center.y, center.x],
        zoom_start=11,
        tiles="OpenStreetMap",
        control_scale=True,
    )


    density_layer = add_continuous_layer(
        map_object=map_object,
        data=data,
        column="functional_density",
        layer_name="Functional density",
        colors=DENSITY_COLORS,
        show=True,
        percentile_max=98,
    )


    shannon_layer = add_continuous_layer(
        map_object=map_object,
        data=data,
        column="shannon_normalized",
        layer_name="Functional diversity (Shannon)",
        colors=SHANNON_COLORS,
        show=False,
    )


    presence_layer = add_continuous_layer(
        map_object=map_object,
        data=data,
        column="functional_presence",
        layer_name="Functional presence",
        colors=PRESENCE_COLORS,
        show=False,
    )


    dominant_layer = add_dominant_layer(
        map_object,
        data,
    )


    folium.LayerControl(
        collapsed=True,
        position="topright",
    ).add_to(map_object)


    density_max = get_numeric_max(
        data,
        "functional_density",
        percentile=98,
    )

    add_map_controls(
        map_object=map_object,
        density_max=density_max,
        density_layer=density_layer,
        shannon_layer=shannon_layer,
        presence_layer=presence_layer,
        dominant_layer=dominant_layer,
    )


    bounds = data.total_bounds

    map_object.fit_bounds([
        [bounds[1], bounds[0]],
        [bounds[3], bounds[2]],
    ])

    map_object.save(output_path)

    return output_path
