"""The land west of town the player buys, plot by plot, from the town.

The land is a grid of ``columns`` x ``rows`` plots, each ``plot_tiles`` square,
its top-left tile at ``origin_tile`` (map tiles). The player owns none at first.
The first plot may be any of the grid's; every later one must touch owned land
along a side (not only a corner), and each costs more than the last:
``first_price * price_growth ** plots_owned``. Only owned land is built on. No
pygame.
"""
from typing import Iterable, Iterator, List, Optional, Set, Tuple

from .config import LandConfig

Plot = Tuple[int, int]       # (column, row) in the grid
Tile = Tuple[int, int]       # (x, y) map tile

NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Land:
    """The plots and which are the player's."""

    def __init__(self, config: LandConfig, owned: Iterable[Plot] = ()) -> None:
        self.config = config
        self.owned: Set[Plot] = set(owned)

    # -- geometry ---------------------------------------------------------------

    def in_grid(self, plot: Plot) -> bool:
        col, row = plot
        return 0 <= col < self.config.columns and 0 <= row < self.config.rows

    def plots(self) -> Iterator[Plot]:
        for row in range(self.config.rows):
            for col in range(self.config.columns):
                yield col, row

    def plot_of_tile(self, tile: Tile) -> Optional[Plot]:
        """The plot a map tile lies in, or None outside the grid."""
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        x, y = tile[0] - ox, tile[1] - oy
        if x < 0 or y < 0:
            return None
        plot = (x // size, y // size)
        return plot if self.in_grid(plot) else None

    def tiles_of(self, plot: Plot) -> List[Tile]:
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        x0, y0 = ox + plot[0] * size, oy + plot[1] * size
        return [(x, y) for y in range(y0, y0 + size) for x in range(x0, x0 + size)]

    def plot_rect_tiles(self, plot: Plot) -> Tuple[int, int, int, int]:
        """(x, y, width, height) of a plot in map tiles."""
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        return ox + plot[0] * size, oy + plot[1] * size, size, size

    def grid_rect_tiles(self) -> Tuple[int, int, int, int]:
        """(x, y, width, height) of the whole grid in map tiles."""
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        return ox, oy, self.config.columns * size, self.config.rows * size

    # -- ownership --------------------------------------------------------------

    def owns_tile(self, tile: Tile) -> bool:
        plot = self.plot_of_tile(tile)
        return plot is not None and plot in self.owned

    def touches_owned(self, plot: Plot) -> bool:
        return any((plot[0] + dx, plot[1] + dy) in self.owned for dx, dy in NEIGHBOURS)

    def price(self, plots_owned: Optional[int] = None) -> float:
        """What the next plot costs: dearer with every plot owned."""
        n = len(self.owned) if plots_owned is None else plots_owned
        return round(self.config.first_price * self.config.price_growth ** n, 2)

    def why_not_buy(self, plot: Plot) -> Optional[str]:
        """Why this plot cannot be bought, or None if it can (money aside)."""
        if not self.in_grid(plot):
            return "That land is not for sale."
        if plot in self.owned:
            return "You own this plot already."
        if self.owned and not self.touches_owned(plot):
            return "A new plot must border land you own."
        return None

    def buyable(self) -> List[Plot]:
        return [plot for plot in self.plots() if self.why_not_buy(plot) is None]

    def add(self, plot: Plot) -> None:
        """Make the plot the player's (the farm checks and charges for it)."""
        self.owned.add(plot)

    # -- the save -----------------------------------------------------------------

    def to_list(self) -> List[List[int]]:
        return [list(plot) for plot in sorted(self.owned)]

    @classmethod
    def from_list(cls, config: LandConfig, data) -> "Land":
        owned = set()
        for item in data or ():
            try:
                plot = (int(item[0]), int(item[1]))
            except (TypeError, ValueError, IndexError):
                continue
            if 0 <= plot[0] < config.columns and 0 <= plot[1] < config.rows:
                owned.add(plot)
        return cls(config, owned)
