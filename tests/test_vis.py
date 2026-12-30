import matplotlib

matplotlib.use("Agg")  # headless backend, avoids Tk dependency on CI

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd
import pytest
from mendeleev.fetch import fetch_table
from plotly.graph_objects import Figure as PlotlyFigure
from plotly.graph_objs.layout import Shape
from bokeh.plotting import figure as BokehFigure
from mendeleev.vis import create_vis_dataframe, add_tile_coordinates
from mendeleev.vis import (
    periodic_table_plotly,
    periodic_table_bokeh,
    heatmap,
    periodic_table,
)
from mendeleev.vis.plotly import create_tile


def test_add_tile_coordinates():
    table = fetch_table("elements")
    coords = add_tile_coordinates(table)

    assert "x" in coords.columns
    assert "y" in coords.columns


def test_periodic_table_plotly():
    elements = create_vis_dataframe()
    fig = periodic_table_plotly(elements)

    assert isinstance(fig, PlotlyFigure)


def test_periodic_table_bokeh():
    elements = create_vis_dataframe()
    fig = periodic_table_bokeh(elements)

    assert isinstance(fig, BokehFigure)


def test_periodic_table_seaborn():
    elements = create_vis_dataframe()
    heatmap(elements, "c6")


@pytest.mark.parametrize(
    "prop,groups",
    [
        ("atomic_number", list(range(1, 19))),
        # no group 12 element has a positive electron affinity
        ("electron_affinity", [*range(1, 12), *range(13, 19)]),
    ],
)
def test_heatmap_axes(prop, groups):
    elements = create_vis_dataframe()
    fig, ax = plt.subplots()
    heatmap(elements, prop, ax=ax)

    x = [label.get_text() for label in ax.get_xticklabels()]
    y = [label.get_text() for label in ax.get_yticklabels()]
    cells = ax.collections[0].get_array().reshape(len(y), len(x))
    plt.close(fig)

    assert x == [str(g) for g in groups]
    assert y == [str(p) for p in range(1, 8)]
    # iron is in period 4 and group 8
    iron = elements.loc[elements["atomic_number"] == 26, prop].item()
    assert cells[y.index("4"), x.index("8")] == iron


@pytest.mark.parametrize("attribute", ["atomic_weight", "atomic_radius"])
@pytest.mark.parametrize("colorby", ["color", "jmol_color", "attribute"])
@pytest.mark.parametrize("wide_layout", [False, True])
@pytest.mark.parametrize("backend", ["plotly", "bokeh"])
def test_periodic_table(attribute, colorby, wide_layout, backend):
    fig = periodic_table(
        attribute=attribute, colorby=colorby, wide_layout=wide_layout, backend=backend
    )
    if backend == "plotly":
        assert isinstance(fig, PlotlyFigure)
    elif backend == "bokeh":
        assert isinstance(fig, BokehFigure)


@pytest.mark.parametrize("attribute", ["symbol", "block", "name_origin"])
@pytest.mark.parametrize("backend", ["plotly", "bokeh"])
def test_periodic_table_string_attribute(attribute, backend):
    fig = periodic_table(attribute=attribute, backend=backend)
    assert isinstance(fig, PlotlyFigure if backend == "plotly" else BokehFigure)


def _make_element(color_value):
    return pd.Series({"x": 5, "y": 3, "color": color_value})


def test_create_tile_valid_hex_color():
    element = _make_element("#ff0000")
    tile = create_tile(element, color="color")
    assert isinstance(tile, Shape)
    assert tile.fillcolor == "#ff0000"
    assert tile.line["color"] == "#ff0000"


def test_create_tile_nan_color_uses_default():
    element = _make_element(float("nan"))
    tile = create_tile(element, color="color")
    assert tile.fillcolor == "#ffffff"
    assert tile.line["color"] == "#ffffff"


def test_create_tile_nan_color_uses_custom_default():
    element = _make_element(float("nan"))
    tile = create_tile(element, color="color", default_color="#cccccc")
    assert tile.fillcolor == "#cccccc"
    assert tile.line["color"] == "#cccccc"


def test_create_tile_none_color_uses_default():
    element = _make_element(None)
    tile = create_tile(element, color="color")
    assert tile.fillcolor == "#ffffff"


def test_create_tile_shape_bounds():
    element = _make_element("#000000")
    tile = create_tile(element, color="color", x_offset=0.5, y_offset=0.5)
    assert tile.x0 == 4.5
    assert tile.y0 == 2.5
    assert tile.x1 == 5.5
    assert tile.y1 == 3.5
