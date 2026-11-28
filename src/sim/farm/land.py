"""The land the player buys, plot by plot, from the town.

The land is a lattice of plots, each ``plot_tiles`` square, from ``origin_tile``
(map tiles); a plot is its (column, row) on it. The town sells it in sites
(``LandConfig.sites``), rectangles of plots apart from one another: the land
west of town (plots (0, 0) to (columns - 1, rows - 1)), the meadow by the wood
below it and the land across the river. The player owns none at first. In
each site the first plot may be any of its own; every later one there must
touch the land owned in that site along a side (not only a corner). Each plot
costs more than the last, wherever it lies: ``first_price * price_growth **
plots_owned``. Only owned land is built on. No pygame.
"""
from typing import Iterable, Iterator, List, Optional, Set, Tuple

from .config import LandConfig, SiteConfig

Plot = Tuple[int, int]       # (column, row) in the grid
Tile = Tuple[int, int]       # (x, y) map tile

NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Land:
    """The plots and which are the player's."""

    def __init__(self, config: LandConfig, owned: Iterable[Plot] = ()) -> None:
        self.config = config
        self.owned: Set[Plot] = set(owned)

    # -- geometry ---------------------------------------------------------------

    @property
    def sites(self) -> Tuple[SiteConfig, ...]:
        return self.config.sites or (SiteConfig("west", "", "", 0, 0, self.config.columns, self.config.rows),)

    def site(self, key: str) -> Optional[SiteConfig]:
        return next((s for s in self.sites if s.key == key), None)

    def site_of(self, plot: Plot) -> Optional[SiteConfig]:
        """The site a plot is sold in, or None if it is in none."""
        return next((s for s in self.sites if s.holds(plot)), None)

    def in_grid(self, plot: Plot) -> bool:
        """Whether the plot is for sale at all (in some site)."""
        return self.site_of(plot) is not None

    def plots(self, site: Optional[SiteConfig] = None) -> Iterator[Plot]:
        """Every plot of the land, site after site, or of one ``site``."""
        for each in ((site,) if site is not None else self.sites):
            for row in range(each.row, each.row + each.rows):
                for col in range(each.column, each.column + each.columns):
                    yield col, row

    def owned_in(self, site: SiteConfig) -> Set[Plot]:
        return {plot for plot in self.owned if site.holds(plot)}

    def plot_of_tile(self, tile: Tile) -> Optional[Plot]:
        """The plot a map tile lies in, or None outside every site."""
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        plot = ((tile[0] - ox) // size, (tile[1] - oy) // size)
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

    def grid_rect_tiles(self, site: Optional[SiteConfig] = None) -> Tuple[int, int, int, int]:
        """(x, y, width, height) of a site in map tiles (the first site's without one)."""
        site = site or self.sites[0]
        ox, oy = self.config.origin_tile
        size = self.config.plot_tiles
        return ox + site.column * size, oy + site.row * size, site.columns * size, site.rows * size

    # -- ownership --------------------------------------------------------------

    def owns_tile(self, tile: Tile) -> bool:
        plot = self.plot_of_tile(tile)
        return plot is not None and plot in self.owned

    def touches_owned(self, plot: Plot) -> bool:
        return _borders(plot, self.owned)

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
        if self.owned_in(self.site_of(plot)) and not self.touches_owned(plot):
            return "A new plot must border land you own here."
        return None

    # -- choosing several plots to buy at once ------------------------------------

    def why_not_choose(self, plot: Plot, chosen: Iterable[Plot]) -> Optional[str]:
        """Why this plot cannot be added to those chosen to buy together, or None if it can.

        Plots chosen count as owned already: each must border owned land or another
        chosen plot, so they can be bought one after another.
        """
        chosen = set(chosen)
        if plot in chosen:
            return "You have chosen this plot already."
        if not self.in_grid(plot):
            return "That land is not for sale."
        if plot in self.owned:
            return "You own this plot already."
        site = self.site_of(plot)
        held = {p for p in self.owned | chosen if site.holds(p)}
        if held and not _borders(plot, held):
            return "A new plot must border land you own or have chosen here."
        return None

    def buying_order(self, chosen: Iterable[Plot]) -> List[Plot]:
        """The chosen plots that can be bought, in an order where each borders land owned by then.

        Plots cut off from the rest (once a plot between them is dropped) are left out.
        In a site with no land owned, the first plot chosen there starts its chain.
        """
        wanted = [p for p in dict.fromkeys(chosen) if self.in_grid(p) and p not in self.owned]
        if not wanted:
            return []
        held = set(self.owned)
        order: List[Plot] = []
        for plot in wanted:
            site = self.site_of(plot)
            if not any(site.holds(p) for p in held):
                order.append(plot)
                held.add(plot)
        left = [p for p in wanted if p not in held]
        grew = True
        while left and grew:
            grew = False
            for plot in list(left):
                if _borders(plot, held):
                    order.append(plot)
                    held.add(plot)
                    left.remove(plot)
                    grew = True
        return order

    def price_of(self, count: int) -> float:
        """What the next ``count`` plots cost together, each dearer than the last."""
        owned = len(self.owned)
        return round(sum(self.price(owned + i) for i in range(count)), 2)

    def buyable(self) -> List[Plot]:
        """Every plot that could be bought now (money aside), in every site."""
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
            owned.add(plot)
        land = cls(config, owned)
        land.owned = {plot for plot in land.owned if land.in_grid(plot)}
        return land


def _borders(plot: Plot, held: Set[Plot]) -> bool:
    """Whether a plot shares a side with one of ``held``. Sites never touch, so a neighbour is in its own site."""
    return any((plot[0] + dx, plot[1] + dy) in held for dx, dy in NEIGHBOURS)
