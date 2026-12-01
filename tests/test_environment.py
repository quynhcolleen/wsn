from importlib import import_module
from io import BytesIO

import simpy
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def test_environment():
    for module in ("networkx", "numpy", "pandas", "yaml", "scipy.stats"):
        import_module(module)

    env = simpy.Environment()
    event = env.timeout(1, value="delivered")
    assert env.run(until=event) == "delivered"
    assert env.now == 1

    figure = Figure()
    figure.subplots().plot([0, env.now], [0, 1])
    with BytesIO() as output:
        FigureCanvasAgg(figure).print_png(output)
        assert output.getvalue().startswith(b"\x89PNG\r\n\x1a\n")
