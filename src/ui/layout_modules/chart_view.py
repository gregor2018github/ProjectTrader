import pygame
import datetime
from typing import Any, Dict, List, Optional, Sequence, TYPE_CHECKING, Tuple
from ...config.colors import *
from ...config.constants import SCREEN_WIDTH, SCREEN_HEIGHT, MODULE_WIDTH, CHART_TIME_MARKER_UNIT, PRICE_TICK_MINUTES, PRICE_TICKS_PER_DAY, UNLICENSED_SURCHARGE_RATE
from ..paper import CHART_PAPER_EDGE, draw_paper
from ..pin_marker import draw_pin_corner
from ..market_flows import daily_flows, draw_flows_tooltip
from ...sim.calendar import DAYS_PER_SEASON, DAYS_PER_YEAR, day_number, format_date, price_tick_number
from . import trade_desk

if TYPE_CHECKING:
    from ...models.good import Good
    from ...models.depot import Depot

def draw_chart(screen: pygame.Surface, main_font: pygame.font.Font, chart_border_orig: Tuple[int, int], goods: List['Good'], goods_images_30: Dict[str, pygame.Surface], current_date: datetime.datetime, view_rect: pygame.Rect, depot: 'Depot' = None, suppress_hover: bool = False, scroll_offset: int = 0, pinned: Sequence[str] = (), game_state: Any = None) -> List[Tuple[pygame.Rect, Any]]:
    """Draw the primary price history chart, the trade desk beside it and the selection UI.

    The chart's right is the trade desk (``trade_desk``): a card for every
    charted good, in the order they were chosen, joined to the end of its
    line. The chart shows what the player holds against it: a dashed line at
    what the stock was bought at, and a mark wherever they bought or sold.

    Args:
        screen: Target surface for rendering.
        main_font: Primary font used for price levels.
        chart_border_orig: Coordinates (x, y) defining the chart's top-left corner relative to screen.
        goods: List of all tradeable goods with history data.
        goods_images_30: mapping of good names to 30x30 icons.
        current_date: Current game simulation date and time.
        view_rect: The rectangle defining the module viewport area on screen.

        scroll_offset: First good shown in the selection bar, when not all fit.
        pinned: Goods pinned to the top bar (right-click on a box), marked in their box.
        game_state: The game state the trade desk reads and files its hitboxes in; without it there is no desk.

    Returns:
        List[Tuple[pygame.Rect, Any]]: Hitboxes of the selection bar, each with the
        Good it toggles or, for a scroll arrow, the scroll offset it leads to.
    """
    # Adjust chart border based on view_rect position
    # The original chart_border[0] is the left margin within the first module.
    chart_border = (view_rect.x + chart_border_orig[0], chart_border_orig[1])

    # The chart's width: the trade desk has the view's right
    with_desk = game_state is not None and depot is not None
    chart_content_width = view_rect.width - (trade_desk.DESK_WIDTH if with_desk else 42)

    # Draw the module background
    pygame.draw.rect(screen, BEIGE, view_rect)
    pygame.draw.rect(screen, DARK_BROWN, view_rect, 2)

    # One sheet under the chart and the desk
    chart_area = pygame.Rect(view_rect.x, view_rect.y, view_rect.width if with_desk else chart_content_width, view_rect.height)
    draw_paper(screen, chart_area, chart_area.topleft, base=SANDY_BROWN, edge_depth=CHART_PAPER_EDGE)
    pygame.draw.rect(screen, DARK_BROWN, chart_area, 2)

    # determine max chart size based on chart content width
    # We use chart_border_orig[0] as margin for consistent padding on both sides
    max_chart_size = round((chart_content_width - (chart_border_orig[0] * 2)), 0)
    max_chart_height = screen.get_height() - (chart_border[1] * 2) - 70

    # Draw basic chart structure
    chart_left_bottom = (chart_border[0], chart_border[1])
    select_bar = pygame.Rect(view_rect.x, chart_left_bottom[1] + 15, chart_area.width, 75)
    pygame.draw.rect(screen, PALE_BROWN, select_bar)
    pygame.draw.rect(screen, DARK_BROWN, select_bar, 2)
    pygame.draw.line(screen, CHART_BROWN, (chart_border[0], chart_border[1]), (chart_border[0] + max_chart_size, chart_border[1]), 1)
    pygame.draw.line(screen, CHART_BROWN, (chart_border[0], chart_border[1]), (chart_border[0], chart_border[1] + max_chart_height), 1)

    # Calculate max price using chart history instead of bookkeeping history
    visible_goods = [good for good in goods if good.show_in_charts]
    cards = []
    if with_desk:
        by_name = {good.name: good for good in visible_goods}
        desk_rect = pygame.Rect(view_rect.x + chart_content_width, view_rect.y, trade_desk.DESK_WIDTH, select_bar.top - view_rect.y)
        cards = trade_desk.layout_cards(desk_rect, [by_name[name] for name in game_state.trade_goods() if name in by_name])
    if not visible_goods:
        if with_desk:
            trade_desk.draw_desk(screen, cards, depot, game_state, main_font, goods_images_30, {}, suppress_hover)
        return _draw_selection_boxes(screen, goods, select_bar, goods_images_30, main_font, depot, current_date, view_rect.right, scroll_offset=scroll_offset, pinned=pinned, game_state=game_state)

    max_price = max(max(good.price_history_hourly[-int(max_chart_size):]) for good in visible_goods)
    _draw_price_levels(screen, main_font, chart_border, max_chart_size, max_chart_height, max_price)

    # Draw time markers (vertical lines for day changes)
    history_len = len(visible_goods[0].price_history_hourly[-int(max_chart_size):])
    _draw_time_markers(screen, chart_border, max_chart_size, max_chart_height, current_date, history_len)

    # Store selection boxes for later use with hover effects
    # Its hovered good's panel waits for the end, so the chart's lines are not drawn over it
    box_tooltips: List[Tuple['Good', Tuple[int, int], Optional[str]]] = []
    image_boxes = _draw_selection_boxes(screen, goods, select_bar, goods_images_30, main_font, depot, current_date, view_rect.right, suppress_hover, scroll_offset, pinned, game_state, tooltips_out=box_tooltips)

    # Check for proximity hover on the chart itself (suppressed when mouse is over a dropdown)
    closest_good, hover_idx = None, None
    if not suppress_hover:
        closest_good, hover_idx = _get_closest_good_at_mouse(pygame.mouse.get_pos(), chart_border, max_chart_size, max_chart_height, goods, max_price)
        if closest_good:
            closest_good.hovered = True
        on_card = trade_desk.hovered_good(cards, pygame.mouse.get_pos())
        if on_card:
            on_card.hovered = True

    # What the player holds, against the prices: what it was bought at, and where they traded
    if depot is not None:
        _draw_cost_lines(screen, main_font, visible_goods, depot, chart_border, max_chart_size, max_chart_height, max_price)

    # Draw charts for each good with hover effects
    line_ends = _draw_good_charts(screen, goods, chart_border, max_chart_size, max_chart_height, max_price, main_font, goods_images_30, labels=not with_desk)
    if depot is not None:
        _draw_trade_marks(screen, visible_goods, depot, chart_border, max_chart_size, max_chart_height, max_price, current_date)

    # The trade desk, and where the order under the pointer would leave the price
    if with_desk:
        preview = trade_desk.draw_desk(screen, cards, depot, game_state, main_font, goods_images_30, line_ends, suppress_hover)
        if preview is not None and preview.good.name in line_ends:
            _draw_price_preview(screen, preview, line_ends[preview.good.name], chart_border, max_chart_height, max_price)

    # Draw chart hover effects (vertical line and tooltip)
    if not suppress_hover:
        _draw_chart_hover(screen, chart_border, max_chart_size, max_chart_height, goods, max_price, main_font, current_date, closest_good, hover_idx, depot, view_rect.right)

    _draw_box_tooltips(screen, main_font, box_tooltips, view_rect.right)
    return image_boxes

def _get_closest_good_at_mouse(mouse_pos: Tuple[int, int], chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, goods: List['Good'], max_price: float) -> Tuple[Optional['Good'], Optional[int]]:
    """Determine which good is closest to the mouse within the chart area.

    Args:
        mouse_pos: Current mouse coordinates.
        chart_border: Base chart coordinates.
        max_chart_size: Chart width.
        max_chart_height: Chart height.
        goods: List of all goods.
        max_price: Price scaling factor.

    Returns:
        Tuple containing the closest Good object and the history index, or (None, None).
    """
    # Boundary check for chart area
    top_y = min(chart_border[1], chart_border[1] + int(max_chart_height))
    bottom_y = max(chart_border[1], chart_border[1] + int(max_chart_height))
    left_x = chart_border[0]
    right_x = chart_border[0] + int(max_chart_size)

    if not (left_x <= mouse_pos[0] <= right_x and top_y <= mouse_pos[1] <= bottom_y):
        return None, None

    idx = int(mouse_pos[0] - left_x)
    visible_goods = [good for good in goods if good.show_in_charts]
    if not visible_goods:
        return None, None

    closest_good = None
    min_dist = float('inf')

    for good in visible_goods:
        price_history = good.price_history_hourly[-int(max_chart_size):]
        if idx < len(price_history):
            # Calculate screen y-coordinate for this good at this index
            price_y = chart_border[1] + ((price_history[idx] / max_price) * max_chart_height)
            dist = abs(mouse_pos[1] - price_y)

            if dist < min_dist:
                min_dist = dist
                closest_good = good

    return closest_good, idx

def _draw_chart_hover(screen: pygame.Surface, chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, goods: List['Good'], max_price: float, main_font: pygame.font.Font, current_date: datetime.datetime, closest_good: Optional['Good'] = None, idx: Optional[int] = None, depot: 'Depot' = None, safe_right: int = SCREEN_WIDTH) -> None:
    """Draw a vertical hover line and price tooltip when hovering over the chart area.

    Args:
        screen: Target surface.
        chart_border: Base coordinates.
        max_chart_size: Chart width.
        max_chart_height: Chart height.
        goods: List of all goods.
        max_price: Price scaling factor.
        main_font: Font for tooltip.
        current_date: Current game simulation date.
        closest_good: Pre-calculated closest good (optional).
        idx: Pre-calculated history index (optional).
    """
    mouse_pos = pygame.mouse.get_pos()

    # If not pre-calculated, determine it here (fallback)
    if closest_good is None or idx is None:
        closest_good, idx = _get_closest_good_at_mouse(mouse_pos, chart_border, max_chart_size, max_chart_height, goods, max_price)

    if idx is not None:
        # Draw vertical hover line spanning the full height of the chart
        top_y = min(chart_border[1], chart_border[1] + int(max_chart_height))
        bottom_y = max(chart_border[1], chart_border[1] + int(max_chart_height))
        pygame.draw.line(screen, DARK_GRAY, (mouse_pos[0], top_y), (mouse_pos[0], bottom_y), 1)

        if closest_good:
            # Get data from the closest good
            price_history = closest_good.price_history_hourly[-int(max_chart_size):]
            price = price_history[idx]
            tooltip_text = f"{closest_good.name}: {price:.2f}"

            # Calculate date for the hovered data point
            # Use any visible good to get history length (assuming they all have it)
            visible_goods = [g for g in goods if g.show_in_charts]
            price_history_len = len(visible_goods[0].price_history_hourly[-int(max_chart_size):])
            ticks_ago = price_history_len - 1 - idx
            hover_date = current_date - datetime.timedelta(minutes=ticks_ago * PRICE_TICK_MINUTES)
            date_text = format_date(hover_date)

            no_license = depot is not None and not depot.has_license(closest_good.name, current_date)
            license_text = f"No Licence: fee +{UNLICENSED_SURCHARGE_RATE:.0%}" if no_license else None

            # Avg buy price / unrealized P/L (only when holding stock)
            avg_buy_text = None
            unrealized_text = None
            unrealized_color = DARK_BROWN
            if depot is not None:
                stock_qty = depot.good_stock.get(closest_good.name, 0)
                if stock_qty > 0:
                    avg = depot.avg_buy_price(closest_good.name)
                    if avg is not None:
                        current_price = closest_good.get_price()
                        unrealized = (current_price - avg) * stock_qty
                        avg_buy_text = f"Avg: {avg:.2f}"
                        sign = "+" if unrealized >= 0 else ""
                        unrealized_text = f"P/L: {sign}{unrealized:.2f}"
                        unrealized_color = DARK_GREEN if unrealized >= 0 else DARK_RED

            # Create a stable width by calculating as if all digits were the widest digit (9)
            # This prevents the tooltip box from "jumping" as prices update.
            stable_text_price = "".join(['9' if c.isdigit() else c for c in tooltip_text])
            stable_text_date = "".join(['9' if c.isdigit() else c for c in date_text])

            sw_price, sh_price = main_font.size(stable_text_price)
            sw_date, sh_date = main_font.size(stable_text_date)

            total_stable_width = max(sw_price, sw_date)
            row_spacing = 2
            total_stable_height = sh_price + sh_date + row_spacing

            if license_text:
                sw_license, sh_license = main_font.size(license_text)
                total_stable_width = max(total_stable_width, sw_license)
                total_stable_height += sh_license + row_spacing

            if avg_buy_text:
                stable_avg = "".join(['9' if c.isdigit() else c for c in avg_buy_text])
                stable_unr = "".join(['9' if c.isdigit() else c for c in unrealized_text])
                sw_avg, sh_avg = main_font.size(stable_avg)
                sw_unr, sh_unr = main_font.size(stable_unr)
                total_stable_width = max(total_stable_width, sw_avg, sw_unr)
                total_stable_height += sh_avg + sh_unr + row_spacing * 2

            # Render the actual text using a fixed color for readability
            price_surface = main_font.render(tooltip_text, True, DARK_BROWN)
            date_surface = main_font.render(date_text, True, DARK_BROWN)

            # Create a stable-size rect for the background based on "all 9s" dimensions
            tooltip_base_x = mouse_pos[0] + 35
            tooltip_base_y = mouse_pos[1] - 10
            stable_rect = pygame.Rect(tooltip_base_x, tooltip_base_y, total_stable_width, total_stable_height)

            # Flip to left of cursor if it would overlap the right boundary
            if stable_rect.right > safe_right:
                stable_rect.topright = (mouse_pos[0] - 15, tooltip_base_y)

            # Ensure it doesn't go off the top or bottom of the screen
            if stable_rect.top < 0:
                stable_rect.top = 0
            if stable_rect.bottom > screen.get_height() - 60:
                stable_rect.bottom = screen.get_height() - 60

            # Draw background box with padding using the stable dimensions
            bg_rect = stable_rect.inflate(10, 8)
            pygame.draw.rect(screen, WHITE, bg_rect)
            pygame.draw.rect(screen, DARK_BROWN, bg_rect, 1)

            # Draw the text rows centered within the stable rect
            row_y = stable_rect.top
            price_rect = price_surface.get_rect(midtop=(stable_rect.centerx, row_y))
            screen.blit(price_surface, price_rect)
            row_y += sh_price + row_spacing

            date_rect = date_surface.get_rect(midtop=(stable_rect.centerx, row_y))
            screen.blit(date_surface, date_rect)
            row_y += sh_date + row_spacing

            if license_text:
                license_surface = main_font.render(license_text, True, DARK_RED)
                license_rect = license_surface.get_rect(midtop=(stable_rect.centerx, row_y))
                screen.blit(license_surface, license_rect)
                row_y += sh_license + row_spacing

            if avg_buy_text:
                avg_surface = main_font.render(avg_buy_text, True, DARK_BROWN)
                avg_rect = avg_surface.get_rect(midtop=(stable_rect.centerx, row_y))
                screen.blit(avg_surface, avg_rect)
                row_y += sh_avg + row_spacing

                unr_surface = main_font.render(unrealized_text, True, unrealized_color)
                unr_rect = unr_surface.get_rect(midtop=(stable_rect.centerx, row_y))
                screen.blit(unr_surface, unr_rect)

def _draw_time_markers(screen: pygame.Surface, chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, current_date: datetime.datetime, history_len: int) -> None:
    """Draw vertical lines where a day, season or year of the game calendar begins.

    Args:
        screen: Target surface.
        chart_border: Base coordinates.
        max_chart_size: Chart width.
        max_chart_height: Chart height.
        current_date: Current game time.
        history_len: Length of the displayed history (one point per price tick).
    """
    period_days = {"Day": 1, "Season": DAYS_PER_SEASON, "Year": DAYS_PER_YEAR}.get(CHART_TIME_MARKER_UNIT)
    if not period_days:
        return
    current_idx = history_len - 1
    # Price ticks since the current period began; a marker every period before that
    minutes_today = current_date.hour * 60 + current_date.minute
    first_marker_offset = (day_number(current_date) % period_days) * PRICE_TICKS_PER_DAY + minutes_today // PRICE_TICK_MINUTES
    step = PRICE_TICKS_PER_DAY * period_days
    for i in range(current_idx - first_marker_offset, -1, -step):
        if i < max_chart_size:
            x = chart_border[0] + i
            pygame.draw.line(screen, CHART_BROWN, (x, chart_border[1]), (x, chart_border[1] + max_chart_height), 1)

def _draw_price_levels(screen: pygame.Surface, main_font: pygame.font.Font, chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, max_price: float) -> None:
    """Draw grid lines and price level labels.

    Args:
        screen: Target surface.
        main_font: Font for labels.
        chart_border: Base screen coordinates.
        max_chart_size: Width of the chart drawing area.
        max_chart_height: Height of the chart drawing area.
        max_price: Scaling factor based on highest historical price shown.
    """
    # Start with small increments for lower values (1-5)
    price_levels = [1, 2, 3, 4, 5]

    # If max_price is small, don't add higher levels
    if max_price <= 6:
        price_levels = [level for level in price_levels if level <= max_price]
    else:
        # Calculate medium tier steps (increments of 5)
        current_level = 10
        while current_level <= min(max_price, 50):
            price_levels.append(current_level)
            current_level += 5

        # For higher values, use larger steps (increments of 10)
        if max_price > 50:
            current_level = 60
            while current_level <= max_price and len(price_levels) < 15:
                price_levels.append(current_level)
                current_level += 10

    # Draw each price level within chart boundaries
    for price_level in price_levels:
        y_ratio = price_level / max_price
        if 0 <= y_ratio <= 1:  # Only draw if within chart boundaries
            y = chart_border[1] + (y_ratio * max_chart_height)
            pygame.draw.line(screen, CHART_BROWN, (chart_border[0], y),
                            (chart_border[0] + max_chart_size, y), 1)
            price_text = main_font.render(str(price_level), True, CHART_BROWN)
            screen.blit(price_text, (chart_border[0] - 30, y - 10))

def _draw_good_charts(screen: pygame.Surface, goods: List['Good'], chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, max_price: float, main_font: pygame.font.Font, goods_images_30: Dict[str, pygame.Surface], labels: bool = True) -> Dict[str, Tuple[float, float]]:
    """Render all price lines, prioritizing hovered items on top.

    Returns where each line ends, by the good's name. With *labels* off the
    price, volume and icon beside that end are left out (the trade desk's
    cards show them).

    Args:
        screen: Target surface.
        goods: List of goods to draw lines for.
        chart_border: Base coordinates.
        max_chart_size: Area width.
        max_chart_height: Area height.
        max_price: Price scaling factor.
        main_font: Label font.
        goods_images_30: mapping of icons.
    """
    # First, separate goods into regular and hovered
    regular_goods = [good for good in goods if good.show_in_charts and not good.hovered]
    hovered_goods = [good for good in goods if good.show_in_charts and good.hovered]

    # Draw non-hovered goods first, then the hovered ones on top
    return {good.name: _draw_good_line(screen, good, chart_border, max_chart_size, max_chart_height, max_price, main_font, goods_images_30, labels)
            for good in regular_goods + hovered_goods}

def _draw_good_line(screen: pygame.Surface, good: 'Good', chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, max_price: float, main_font: pygame.font.Font, goods_images_30: Dict[str, pygame.Surface], labels: bool = True) -> Tuple[float, float]:
    """Render a single good's price history line; returns where it ends.

    Args:
        screen: Target surface.
        good: The good instance being drawn.
        chart_border: Base coordinates.
        max_chart_size: Max pixels to draw.
        max_chart_height: Pixel height corresponding to max_price.
        max_price: Vertical price limit.
        main_font: Price label font.
        goods_images_30: Dictionary of icons.
    """
    # Use chart price history instead of bookkeeping price history
    price_history = good.price_history_hourly[-int(max_chart_size):]

    # Draw price line: anti-aliased so its hourly 1px scroll does not shimmer;
    # a hovered good gets a thicker line, which aalines cannot draw
    points = [(chart_border[0] + i, chart_border[1] + ((price / max_price) * max_chart_height))
              for i, price in enumerate(price_history)]
    if len(points) > 1:
        if good.hovered:
            pygame.draw.lines(screen, good.color, False, points, 3)
        else:
            pygame.draw.aalines(screen, good.color, False, points)

    text_y = chart_border[1] + ((price_history[-1] / max_price) * max_chart_height)
    line_end = (chart_border[0] + len(price_history) - 1, text_y)
    if not labels:
        return line_end

    # Draw current price and quantities with different fonts
    price_text = main_font.render(str(round(price_history[-1], 2)), True, good.color)
    quantity = good.market_quantity

    # Use smaller font for quantities
    quantity_font = pygame.font.SysFont("RomanAntique.ttf", 19)
    quantity_text = quantity_font.render(f"V.{str(quantity if quantity < 999 else int(round(quantity/1000, 0)))}" +
                                  ("" if quantity < 999 else "k"), True, good.color)

    screen.blit(price_text, (chart_border[0] + len(price_history) - 1, text_y))
    screen.blit(quantity_text, (chart_border[0] + len(price_history) - 1, text_y + 20))

    if good.name in goods_images_30:
        # Make icons larger when hovered
        if good.hovered:
            # Create a larger version of the icon (1.5x size)
            original_image = goods_images_30[good.name]
            enlarged_size = (int(original_image.get_width() * 1.4),
                           int(original_image.get_height() * 1.4))
            enlarged_image = pygame.transform.scale(original_image, enlarged_size)

            # Calculate position adjustments to keep icon centered
            x_offset = (enlarged_size[0] - original_image.get_width()) // 2
            y_offset = (enlarged_size[1] - original_image.get_height()) // 2

            # Positioned to stay centered relative to the original position
            screen.blit(enlarged_image, (
                chart_border[0] + len(price_history) + 55 - x_offset,
                text_y + 10 - y_offset
            ))
        else:
            # Normal sized icon for non-hovered goods
            screen.blit(goods_images_30[good.name],
                      (chart_border[0] + len(price_history) + 55, text_y + 10))
    return line_end


def _draw_dashed_line(screen: pygame.Surface, color: Tuple[int, int, int], start_x: float, end_x: float, y: float, dash: int = 8, gap: int = 6, width: int = 1) -> None:
    """A dashed horizontal line."""
    x = start_x
    while x < end_x:
        pygame.draw.line(screen, color, (x, y), (min(x + dash, end_x), y), width)
        x += dash + gap


def _draw_cost_lines(screen: pygame.Surface, main_font: pygame.font.Font, goods: List['Good'], depot: 'Depot', chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, max_price: float) -> None:
    """A dashed line across the chart at what the player's stock of each charted good was bought at.

    The price above it is a profit, below it a loss. It is named while the
    good is hovered, and left out where it lies above the chart.
    """
    for good in goods:
        if depot.good_stock.get(good.name, 0) <= 0:
            continue
        average = depot.avg_buy_price(good.name)
        if average is None or not 0 < average <= max_price:
            continue
        y = chart_border[1] + (average / max_price) * max_chart_height
        _draw_dashed_line(screen, good.color, chart_border[0], chart_border[0] + max_chart_size, y, width=2 if good.hovered else 1)
        if good.hovered:
            label = main_font.render(f"Bought at {average:.2f}", True, DARK_BROWN)
            plaque = label.get_rect(bottomleft=(chart_border[0] + 12, y - 4)).inflate(10, 4)
            pygame.draw.rect(screen, PARCHMENT, plaque, border_radius=4)
            pygame.draw.rect(screen, good.color, plaque, 1, border_radius=4)
            screen.blit(label, label.get_rect(center=plaque.center))


def _draw_trade_marks(screen: pygame.Surface, goods: List['Good'], depot: 'Depot', chart_border: Tuple[int, int], max_chart_size: float, max_chart_height: float, max_price: float, current_date: datetime.datetime) -> None:
    """A small arrow on a charted good's line wherever the player traded it: up from below for a purchase, down from above for a sale."""
    histories = {good.name: (good, good.price_history_hourly[-int(max_chart_size):]) for good in goods}
    tick_now = price_tick_number(current_date)
    for trade in reversed(depot.trades):
        ticks_ago = tick_now - price_tick_number(trade["timestamp"])
        if ticks_ago >= max_chart_size:
            break       # the rest are older still
        if trade["good"] not in histories:
            continue
        good, history = histories[trade["good"]]
        idx = len(history) - 1 - ticks_ago
        if not 0 <= idx < len(history):
            continue
        x = chart_border[0] + idx
        y = chart_border[1] + (history[idx] / max_price) * max_chart_height
        away = 1 if trade["type"] == "purchase" else -1       # a purchase's arrow is under the line
        points = [(x, y + away * 4), (x - 5, y + away * 13), (x + 5, y + away * 13)]
        pygame.draw.polygon(screen, good.color, points)
        pygame.draw.polygon(screen, DARK_BROWN, points, 1)


def _draw_price_preview(screen: pygame.Surface, preview: 'trade_desk.Preview', line_end: Tuple[float, float], chart_border: Tuple[int, int], max_chart_height: float, max_price: float) -> None:
    """Where the order under the pointer would leave the price: an arrow up or down from the line's end."""
    x, y = line_end
    ratio = min(max(preview.price_after / max_price, 0.0), 1.0)
    after_y = chart_border[1] + ratio * max_chart_height
    color = DARK_RED if preview.buying else DARK_GREEN
    pygame.draw.line(screen, color, (x + 20, y), (x + 20, after_y), 3)
    tip = after_y - 7 if after_y < y else after_y + 7
    pygame.draw.polygon(screen, color, [(x + 20, tip), (x + 14, after_y), (x + 26, after_y)])

def _draw_selection_boxes(screen: pygame.Surface, goods: List['Good'], select_bar: pygame.Rect, goods_images_30: Dict[str, pygame.Surface], main_font: pygame.font.Font, depot: 'Depot' = None, current_date: datetime.datetime = None, safe_right: int = SCREEN_WIDTH, suppress_hover: bool = False, scroll_offset: int = 0, pinned: Sequence[str] = (), game_state: Any = None, tooltips_out: Optional[list] = None) -> List[Tuple[pygame.Rect, Any]]:
    """Draw interactive toggles for individual goods (a left click shows it in the chart, a right click pins it to the top bar).

    Hovering one shows its name and yesterday's demand and supply in the town's
    market (``market_flows``).

    When not all goods fit into the bar, arrows either side scroll through
    them one good at a time.

    Args:
        screen: Target surface.
        goods: List of all goods.
        select_bar: Background area dimensions.
        goods_images_30: mapping of icons.
        main_font: Font for tooltips.
        scroll_offset: First good shown when not all of them fit.
        tooltips_out: If given, the hovered good's panel is added to it for the
            caller to draw last (``_draw_box_tooltips``) instead of drawn here.

    Returns:
        List[Tuple[pygame.Rect, Any]]: Hitboxes, each with the Good it toggles
        or, for a scroll arrow, the scroll offset it leads to.
    """
    image_box_size = 50
    image_box_spacing = 10
    slot_width = image_box_size + image_box_spacing
    arrow_width = 24
    mouse_pos = pygame.mouse.get_pos()

    visible_count = len(goods)
    if slot_width * len(goods) > select_bar.width - image_box_spacing:
        visible_count = max(1, (select_bar.width - 2 * (arrow_width + image_box_spacing)) // slot_width)
    max_offset = len(goods) - visible_count
    scroll_offset = min(max(scroll_offset, 0), max_offset)
    shown_goods = goods[scroll_offset:scroll_offset + visible_count]

    total_width = slot_width * len(shown_goods)
    start_x = (select_bar.width - total_width) // 2
    image_boxes: List[Tuple[pygame.Rect, Any]] = []
    tooltips: List[Tuple['Good', Tuple[int, int], Optional[str]]] = []  # Collect tooltip info for later rendering

    if max_offset > 0:
        image_boxes += _draw_selection_arrows(screen, select_bar, arrow_width, scroll_offset, max_offset, mouse_pos, suppress_hover)

    for i, good in enumerate(shown_goods):
        box_x = select_bar.left + start_x + (i * slot_width)
        box_y = select_bar.top + 10
        image_box = pygame.Rect(box_x, box_y, image_box_size, image_box_size)
        image_boxes.append((image_box, good))

        # Check if the mouse is hovering over this good's box
        is_hovered = (not suppress_hover) and image_box.collidepoint(mouse_pos)
        if is_hovered:
            good.hovered = True

        # Determine box color based on state and hover
        if good.show_in_charts:
            color = LIGHT_BROWN if is_hovered else PALE_YELLOW
        else:
            color = DARK_GRAY if is_hovered else GRAY

        pygame.draw.rect(screen, color, image_box)
        pygame.draw.rect(screen, DARK_BROWN, image_box, 2)

        if good.name in goods_images_30:
            screen.blit(goods_images_30[good.name], (box_x + 10, box_y + 10))
        if good.name in pinned:
            draw_pin_corner(screen, image_box, DARK_BROWN)

        if is_hovered:
            warning = None
            if game_state is not None and not game_state.is_good_sold_here(good.name):
                warning = "Not sold at this market"
            elif depot is not None and current_date is not None and not depot.has_license(good.name, current_date):
                warning = f"No Licence: fee +{UNLICENSED_SURCHARGE_RATE:.0%}"
            tooltips.append((good, mouse_pos, warning))
    # Render tooltips after all buttons are drawn: the good's name and yesterday's demand and supply
    if tooltips_out is not None:
        tooltips_out.extend(tooltips)
    else:
        _draw_box_tooltips(screen, main_font, tooltips, safe_right)

    return image_boxes


def _draw_box_tooltips(screen: pygame.Surface, main_font: pygame.font.Font,
                       tooltips: List[Tuple['Good', Tuple[int, int], Optional[str]]], safe_right: int) -> None:
    """The hovered goods' panels: each good's name and yesterday's demand and supply."""
    safe_bottom = screen.get_height() - 60  # stay above the bottom bar
    for good, pos, warning in tooltips:
        draw_flows_tooltip(screen, main_font, good.name, daily_flows(good.flows_yesterday), pos, safe_right,
                           safe_bottom, warning=warning)


def _draw_selection_arrows(screen: pygame.Surface, select_bar: pygame.Rect, arrow_width: int, scroll_offset: int, max_offset: int, mouse_pos: Tuple[int, int], suppress_hover: bool) -> List[Tuple[pygame.Rect, int]]:
    """Draw the selection bar's scroll arrows; returns those that lead somewhere,
    each with the scroll offset it leads to."""
    arrow_height = 50
    top = select_bar.top + 10
    arrows = [
        (pygame.Rect(select_bar.left + 8, top, arrow_width, arrow_height), -1, scroll_offset > 0),
        (pygame.Rect(select_bar.right - 8 - arrow_width, top, arrow_width, arrow_height), 1, scroll_offset < max_offset),
    ]
    hitboxes: List[Tuple[pygame.Rect, int]] = []
    for rect, direction, enabled in arrows:
        hovered = enabled and not suppress_hover and rect.collidepoint(mouse_pos)
        if hovered:
            pygame.draw.rect(screen, LIGHT_BROWN, rect, border_radius=4)
        color = (WHITE if hovered else DARK_BROWN) if enabled else GRAY
        tip_x = rect.centerx + direction * 6
        back_x = rect.centerx - direction * 6
        points = [(back_x, rect.centery - 14), (tip_x, rect.centery), (back_x, rect.centery + 14)]
        pygame.draw.lines(screen, color, False, points, 3)
        if enabled:
            hitboxes.append((rect, scroll_offset + direction))
    return hitboxes
