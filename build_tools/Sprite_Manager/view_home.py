"""The start page: all sprites at a glance, and a big card into each area, three to a row.

Along the top, over everything:

    All sprites   how many there are, and how many of them humans, plants, buildings
    Today         sprites new and redone today, by their file dates
    Work          answers waiting for review, and unfinished new plants and buildings

Under it one card per area, three to a row (four, with seven or eight areas) (humans, plants, buildings,
crops; animals, goods, food, fences, spirits, interiors, farm); clicking it (or 1 to 9, 0 the tenth, - the eleventh;
Tab is the humans) opens it,
and Escape there comes back here.

    Humans        the share of their sprites done, a bar per kind, and the figures
    Plants        how many, one bar split by kind with the biggest kinds, and the newest
    Buildings     the same
    Crops         the share of their stage sprites done, a bar per stage, and the ripe crops
    Animals       the share of their frames done, a bar for standing, walk and grazing, and the animals
    Goods         the share of the goods' menu pictures there, a bar per kind, and the goods' icons
    Food          the share of the tavern dishes with a picture, a bar per type, and the pictures
    Fences        the share of the fences' and walls' pieces drawn, a bar per style, and the longest pieces
    Spirits       the share of the spirits' standing sprites made, a bar per spirit, and the spirits
    Interiors     the share of the interiors' pieces made, a bar per kind, and the furniture
    Farm          the share of the farm's painted pictures as their painters paint them now, a bar per kind

On a wide card the bars take the left and the pictures the right; the pictures fill whatever room is
left, so a bigger window shows more.
"""

from dataclasses import dataclass, field
from typing import Optional

import pygame

import pose_review
from animals import GROUPS, find_animals
from crops import find_crops
from daily_progress import Today, made_today
from fences import find_styles
from spirits import DIRECTIONS as SPIRIT_DIRECTIONS, SPIRITS
from goods import KINDS as GOOD_KINDS, find_goods, tally
import food
import interiors
import farm_items
from figures import TRADER_CATEGORY
from images import pixel_fit, smooth_fit
from library_summary import Stats, gather, mini
from npc import PLAYER_CATEGORY
from pose_review import ReviewStore
from theme import BAR_BG, CARD_BG, CARD_HOVER, DONE_COLOR, PANEL_GAP, STATUS_COLORS, TEXT, TEXT_DIM, THUMB_BG
from view import View
from view_npcs import KINDS, figure_progress
from widgets import draw_panel, fit_text, progress_color

SUMMARY_H = 96
PAD = 18
ROW_H = 24
BAR_H = 8
LABEL_W = 116
COUNT_W = 70
PICTURE = 58             # the small pictures along an area's card
PICTURE_GAP = 8
PER_ROW = 3              # area cards to a row, while there are no more than MAX_ROWS rows of them
MAX_ROWS = 2             # more cards than that take more to a row
TALL_ROWS = 3            # ... or this many rows, where each card is still MIN_CARD_H tall
MIN_CARD_H = 260
SIDE_BY_SIDE_W = 380     # from this inner width a card puts its pictures beside its bars
WORK_H = 30              # the work line and the hint along a card's foot
NEW_COLOR = STATUS_COLORS[pose_review.ACCEPTED]
WAIT_COLOR = STATUS_COLORS[pose_review.PENDING]


@dataclass
class Humans:
    figures: int = 0
    traders: int = 0
    townsfolk: int = 0
    totals: dict = field(default_factory=dict)   # {kind: [done, needed]}
    waiting: int = 0
    today: Today = Today(0, 0)

    @property
    def done(self):
        return sum(done for done, _ in self.totals.values())

    @property
    def needed(self):
        return sum(needed for _, needed in self.totals.values())


def gather_humans(app):
    """The numbers of the humans' card, counted as their own screen counts them."""
    humans = Humans()
    for figure in app.npcs + app.new_figures:
        humans.figures += 1
        humans.traders += figure.category == TRADER_CATEGORY
        humans.townsfolk += figure.category not in (TRADER_CATEGORY, PLAYER_CATEGORY)
        for kind, done, needed in figure_progress(app, figure):
            totals = humans.totals.setdefault(kind, [0, 0])
            totals[0] += done
            totals[1] += needed
        humans.waiting += len(ReviewStore(figure.out_dir).pending())
    humans.today = made_today()
    return humans


@dataclass
class Crops:
    """The numbers of the crops' card, and of the animals' (crops then counts the animals, stages the groups)."""
    crops: int = 0
    stages: list = field(default_factory=list)   # [(stage title, done, needed)] over all crops, by stage
    done: int = 0
    needed: int = 0
    waiting: int = 0
    today: Optional[Today] = None
    pictures: list = field(default_factory=list)  # the crops' pictures
    placeholders: int = 0                         # the menu: pictures there only as placeholders


def gather_crops():
    """The numbers of the crops' card: their stage sprites by stage, summed over the crops by stage title."""
    totals = {}
    stats = Crops()
    paths = []
    for crop in find_crops():
        stats.crops += 1
        for stage in crop.growing:
            row = totals.setdefault(stage.title, [0, 0])
            row[0] += crop.done(stage)
            row[1] += crop.needed(stage)
            paths += [crop.sprite_path(stage.key, v) for v in range(1, crop.variants + 1)]
        stats.waiting += len(ReviewStore(crop.out_dir).pending())
        sprite = crop.thumb_sprite()
        if sprite is not None:
            stats.pictures.append(HomeView.face(sprite.subsurface(sprite.get_bounding_rect())))
    stats.stages = [(title, done, needed) for title, (done, needed) in totals.items()]
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.today = made_today([p for p in paths if p.is_file()])
    return stats


def gather_animals():
    """The numbers of the animals' card: their frames by group, standing, walk and grazing."""
    stats = Crops()
    totals = {title: [0, 0] for _, title in GROUPS}
    paths = []
    for animal in find_animals():
        stats.crops += 1
        for group, title in GROUPS:
            totals[title][0] += animal.done(group)
            totals[title][1] += animal.needed(group)
        paths += list(animal.folder.glob(f'{animal.name}_left_*.png'))
        stats.waiting += len(ReviewStore(animal.out_dir).pending())
        sprite = animal.thumb_sprite()
        if sprite is not None:
            stats.pictures.append(HomeView.face(sprite.subsurface(sprite.get_bounding_rect())))
    stats.stages = [(title, done, needed) for title, (done, needed) in totals.items()]
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.today = made_today(paths)
    return stats


def gather_menu():
    """The numbers of the goods' card: the goods' pictures by kind (crops counts the goods)."""
    stats = Crops()
    goods = find_goods()
    stats.crops = len(goods)
    totals = tally(goods)
    kinds = [kind for kind in GOOD_KINDS if kind.counted]
    stats.stages = [(kind.title, *totals[kind.key][:2]) for kind in kinds]
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.placeholders = sum(totals[kind.key][2] for kind in kinds)
    stats.today = made_today([p for p in (g.path(k.key) for g in goods for k in kinds if g.needs(k.key))
                              if p.is_file()])
    for good in goods:
        try:
            icon = pygame.image.load(str(good.path('small'))).convert_alpha()
        except (pygame.error, OSError):
            continue
        stats.pictures.append(HomeView.face(icon))
    return stats


def gather_food():
    """The numbers of the food's card: the dishes with a picture by type (crops counts the dishes)."""
    stats = Crops()
    dishes = food.find_dishes()
    stats.crops = len(dishes)
    totals = food.tally(dishes)
    stats.stages = [(title, *totals[key]) for key, title, _ in food.TYPES]
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    pictures = [d.picture for d in dishes if d.has_picture()]
    stats.today = made_today(pictures)
    for path in pictures:
        try:
            image = pygame.image.load(str(path)).convert_alpha()
        except (pygame.error, OSError):
            continue
        tile = pygame.Surface((PICTURE, PICTURE))
        tile.fill(THUMB_BG)
        image = smooth_fit(image, (PICTURE - 4, PICTURE - 4))
        tile.blit(image, image.get_rect(center=tile.get_rect().center))
        stats.pictures.append(tile)
    return stats


def gather_fences():
    """The numbers of the fences' card: their pieces drawn by style (crops counts the styles)."""
    stats = Crops()
    paths = []
    for style in find_styles():
        stats.crops += 1
        stats.stages.append((style.title, style.done(), style.needed()))
        paths += [p.path for p in style.pieces() if p.exists()]
        stats.waiting += len(ReviewStore(style.out_dir).pending())
        sprite = style.thumb_sprite()
        if sprite is not None and sprite.get_bounding_rect().w:
            stats.pictures.append(HomeView.face(sprite.subsurface(sprite.get_bounding_rect())))
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.today = made_today(paths)
    return stats


def gather_spirits():
    """The numbers of the spirits' card: their standing sprites made, by spirit (crops counts the spirits)."""
    stats = Crops()
    paths = []
    for spirit in SPIRITS:
        stats.crops += 1
        stats.stages.append((spirit.title[4:].capitalize() if spirit.title.startswith('the ') else spirit.title,
                             spirit.done(), spirit.needed()))
        paths += [spirit.sprite_path(d) for d in SPIRIT_DIRECTIONS if spirit.sprite_path(d).is_file()]
        stats.waiting += len(ReviewStore(spirit.out_dir).pending())
        for direction in SPIRIT_DIRECTIONS:
            sprite = spirit.sprite(direction) or spirit.sketch(direction)
            if sprite is not None and sprite.get_bounding_rect().w:
                stats.pictures.append(HomeView.face(sprite.subsurface(sprite.get_bounding_rect())))
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.today = made_today(paths)
    return stats


def gather_interiors():
    """The numbers of the interiors' card: the pieces made by kind (crops counts the rooms)."""
    stats = Crops()
    stats.crops = len(interiors.rooms())
    stats.stages = interiors.tally()
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.today = made_today(interiors.files())
    for piece in interiors.catalog.of_kind('furniture'):
        picture = interiors.preview(piece) if interiors.is_made(piece) else None
        if picture is not None and picture.get_bounding_rect().w:
            stats.pictures.append(HomeView.face(picture.subsurface(picture.get_bounding_rect())))
    return stats


#: The farm card's pictures, by farm_items key
FARM_PICTURES = ('farm_well', 'water_barrel', 'trough_water_4', 'trough_feed_4', 'tool_bucket_full')


def gather_farm():
    """The numbers of the farm's card: its pictures as painted, by kind (crops counts the pictures)."""
    stats = Crops()
    try:
        stats.stages = farm_items.tally()
    except Exception:                     # a painter half edited must not stop the start page
        return stats
    stats.done = sum(done for _, done, _ in stats.stages)
    stats.needed = sum(needed for _, _, needed in stats.stages)
    stats.crops = stats.needed
    stats.today = made_today(farm_items.files())
    shown = {item.key: item for tab in ('water', 'troughs', 'tools') for item in farm_items.items(tab)}
    for key in FARM_PICTURES:
        picture = shown[key].shown() if key in shown else None
        if picture is not None and picture.get_bounding_rect().w:
            stats.pictures.append(HomeView.face(picture.subsurface(picture.get_bounding_rect())))
    return stats


#: The start page's keys for its cards, in order
SHORTCUTS = '1234567890-'


class Area:
    """One of the cards: which screen it opens, and its rect as last drawn."""

    def __init__(self, key, title, shortcut):
        self.key = key
        self.title = title
        self.shortcut = shortcut
        self.rect = pygame.Rect(0, 0, 0, 0)


class HomeView(View):
    def __init__(self, app):
        super().__init__(app)
        # 1 to 9, 0 for the tenth, - for the eleventh
        self.areas = [Area(key, title, SHORTCUTS[index] if index < len(SHORTCUTS) else '')
                      for index, (key, title) in enumerate(app.screens())]
        self.humans = Humans()
        self.domains = {}    # {domain key: library_summary.Stats}
        self.today = {}      # {domain key: Today}, of the plants' and buildings' files
        self.faces = []      # small pictures of the figures, for the humans' card
        self.crops = Crops()
        self.animals = Crops()
        self.menu = Crops()
        self.food = Crops()
        self.fences = Crops()
        self.spirits = Crops()
        self.interiors = Crops()
        self.farm = Crops()

    def refresh(self):
        app = self.app
        self.humans = gather_humans(app)
        for domain in app.domains():
            sprites = app.library(domain)
            self.domains[domain.key] = gather(domain, sprites, app.jobs(domain), app.atlas_fills)
            self.today[domain.key] = made_today([s.path for s in sprites if s.path])
        self.faces = [self.face(app.npc_thumbs[n.name]) for n in app.npcs]
        self.crops = gather_crops()
        self.animals = gather_animals()
        self.menu = gather_menu()
        self.food = gather_food()
        self.fences = gather_fences()
        self.spirits = gather_spirits()
        self.interiors = gather_interiors()
        self.farm = gather_farm()

    def grown(self, key):
        """The crops', the animals' or the menu's numbers, for a card of theirs; None for the other areas."""
        return {'crops': self.crops, 'animals': self.animals, 'menu': self.menu, 'food': self.food,
                'fences': self.fences, 'spirits': self.spirits, 'interiors': self.interiors,
                'farm': self.farm}.get(key)

    @staticmethod
    def face(thumb):
        tile = pygame.Surface((PICTURE, PICTURE))
        tile.fill(THUMB_BG)
        image = pixel_fit(thumb, (PICTURE - 4, PICTURE - 4))
        tile.blit(image, image.get_rect(center=tile.get_rect().center))
        return tile

    def header(self):
        return ('Sprite Manager',
                'Every sprite of the game at a glance. Click an area, or press its key (1 to 9, 0, -), to work on it; '
                'Escape there comes back here, and here closes the tool.')

    def footer(self):
        return (), (self.app.settings_button,)

    def stats(self, key):
        return self.domains.get(key, Stats())

    # --- drawing ----------------------------------------------------------

    def draw(self, screen, mouse):
        area = self.app.card_area()
        self.draw_summary(screen, pygame.Rect(area.x, area.y, area.w, SUMMARY_H))
        top = area.y + SUMMARY_H + PANEL_GAP + 8
        room = area.bottom - top
        max_rows = TALL_ROWS if room - (TALL_ROWS - 1) * PANEL_GAP >= TALL_ROWS * MIN_CARD_H else MAX_ROWS
        per_row = max(PER_ROW, -(-len(self.areas) // max_rows))
        rows = (len(self.areas) + per_row - 1) // per_row
        height = (area.bottom - top - (rows - 1) * PANEL_GAP) // rows
        width = (area.w - (per_row - 1) * PANEL_GAP) // per_row
        for index, card in enumerate(self.areas):
            row, col = divmod(index, per_row)
            card.rect = pygame.Rect(area.x + col * (width + PANEL_GAP), top + row * (height + PANEL_GAP),
                                    width, height)
            self.draw_area(screen, card, mouse)

    def draw_summary(self, screen, rect):
        """All sprites, today's and the work waiting, over every area."""
        third = (rect.w - 2 * PANEL_GAP) // 3
        panels = [pygame.Rect(rect.x + i * (third + PANEL_GAP), rect.y, third, rect.h) for i in range(3)]
        domains = {key: self.stats(key).total for key in self.domains}
        counts = [('humans', self.humans.done)] + list(domains.items()) + [('crops', self.crops.done),
                                                                          ('animals', self.animals.done),
                                                                          ('menu', self.menu.done),
                                                                          ('food', self.food.done),
                                                                          ('fences', self.fences.done),
                                                                          ('spirits', self.spirits.done),
                                                                          ('interiors', self.interiors.done),
                                                                          ('farm', self.farm.done)]
        self.draw_numbers(screen, panels[0], 'All sprites', [(sum(n for _, n in counts), 'sprites', TEXT)],
                          ', '.join(f'{n} {key}' for key, n in counts))
        today = [self.humans.today, *self.today.values(), self.crops.today or Today(0, 0),
                 self.animals.today or Today(0, 0), self.menu.today or Today(0, 0),
                 self.food.today or Today(0, 0), self.fences.today or Today(0, 0),
                 self.spirits.today or Today(0, 0), self.interiors.today or Today(0, 0),
                 self.farm.today or Today(0, 0)]
        new = sum(t.new for t in today)
        redone = sum(t.redone for t in today)
        self.draw_numbers(screen, panels[1], 'Today', [(new, 'new', NEW_COLOR), (redone, 'redone', DONE_COLOR)])
        waiting = (self.humans.waiting + self.crops.waiting + self.animals.waiting + self.fences.waiting
                   + self.spirits.waiting
                   + sum(self.stats(key).waiting for key in self.domains))
        unfinished = sum(self.stats(key).unfinished for key in self.domains)
        self.draw_numbers(screen, panels[2], 'Work',
                          [(waiting, 'to review', WAIT_COLOR), (unfinished, 'unfinished', DONE_COLOR)])

    def draw_numbers(self, screen, panel, title, numbers, note=''):
        """A panel of big numbers side by side, each with its label, and a dim line under them."""
        fonts = self.app.fonts
        draw_panel(screen, fonts, panel, title)
        part = panel.w // len(numbers)
        for index, (number, label, color) in enumerate(numbers):
            centre = panel.x + part * index + part // 2
            big = fonts.title.render(str(number), True, color if number else TEXT_DIM)
            text = fonts.small.render(label, True, TEXT_DIM)
            height = big.get_height() + text.get_height()
            y = panel.centery - height // 2 - (9 if note else 0)
            screen.blit(big, big.get_rect(midtop=(centre, y)))
            screen.blit(text, text.get_rect(midtop=(centre, y + big.get_height() - 4)))
            if index:
                pygame.draw.line(screen, BAR_BG, (panel.x + part * index, panel.y + 14),
                                 (panel.x + part * index, panel.bottom - 14), 2)
        if note:
            line = fonts.small.render(fit_text(fonts.small, note, panel.w - 2 * PAD), True, TEXT_DIM)
            screen.blit(line, line.get_rect(midbottom=(panel.centerx, panel.bottom - 8)))

    def draw_area(self, screen, card, mouse):
        """An area's card: its title and big number, its pictures, its rows and its work."""
        fonts = self.app.fonts
        rect = card.rect
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(screen, CARD_HOVER if hover else CARD_BG, rect, border_radius=10)
        if hover:
            pygame.draw.rect(screen, DONE_COLOR, rect, 2, border_radius=10)
        clip = screen.get_clip()
        screen.set_clip(rect)
        inner = rect.inflate(-2 * PAD, -2 * PAD)

        if card.key == 'humans':
            humans = self.humans
            share = humans.done / humans.needed if humans.needed else 0
            big, big_color = f'{humans.done * 100 // max(1, humans.needed)}%', progress_color(share)
            subtitle = f'{humans.figures} figures: {humans.traders} traders, {humans.townsfolk} townsfolk'
            pictures = self.faces
        elif self.grown(card.key):
            crops = self.grown(card.key)
            share = crops.done / crops.needed if crops.needed else 0
            big, big_color = f'{crops.done * 100 // max(1, crops.needed)}%', progress_color(share)
            if card.key == 'crops':
                subtitle = (f'{crops.crops} crop{"" if crops.crops == 1 else "s"}, '
                            f'{crops.done} of {crops.needed} stage sprites')
            elif card.key == 'menu':
                subtitle = (f'{crops.crops} goods, {crops.done} of {crops.needed} pictures, '
                            f'{crops.placeholders} placeholders')
            elif card.key == 'food':
                subtitle = f'{crops.crops} dishes, {crops.done} with a picture'
            elif card.key == 'fences':
                subtitle = (f"{crops.crops} style{'' if crops.crops == 1 else 's'} of fence and wall, "
                            f'{crops.done} of {crops.needed} pieces')
            elif card.key == 'farm':
                subtitle = f'{crops.done} of {crops.needed} pictures painted by code as their painters paint them'
            elif card.key == 'interiors':
                subtitle = (f"{crops.crops} room{'' if crops.crops == 1 else 's'}, "
                            f'{crops.done} of {crops.needed} pieces made')
            elif card.key == 'spirits':
                subtitle = (f"{crops.crops} spirit{'' if crops.crops == 1 else 's'}, "
                            f'{crops.done} of {crops.needed} standing sprites, floating, no walk')
            else:
                subtitle = (f'{crops.crops} animal{"" if crops.crops == 1 else "s"}, '
                            f'{crops.done} of {crops.needed} frames')
            pictures = crops.pictures
        else:
            stats = self.stats(card.key)
            big, big_color = str(stats.total), TEXT
            parts = [f'{stats.singles} files'] + ([f'{stats.motifs} cut out'] if stats.motifs else [])
            subtitle = f'{stats.total} sprites: ' + ', '.join(parts)
            pictures = [mini(sprite) for sprite in stats.newest]   # made lazily: only the first few are drawn

        number = fonts.title.render(big, True, big_color)
        title = fonts.title.render(card.title, True, TEXT)
        if title.get_width() + number.get_width() + 12 > inner.w:     # a narrow card: a smaller title
            small_title = fonts.font.render(card.title, True, TEXT)
            screen.blit(small_title, small_title.get_rect(midleft=(inner.x, inner.y + title.get_height() // 2)))
        else:
            screen.blit(title, inner.topleft)
        screen.blit(number, number.get_rect(topright=inner.topright))
        y = inner.y + title.get_height()
        line = fonts.small.render(fit_text(fonts.small, subtitle, inner.w), True, TEXT_DIM)
        screen.blit(line, (inner.x, y))
        y += line.get_height() + 12

        # The bars, and beside them on a wide card (else under them) the pictures, above the work line;
        # only whole rows of bars, on a short card
        side = inner.w >= SIDE_BY_SIDE_W
        rows_h = (inner.bottom - WORK_H - y) // ROW_H * ROW_H
        bars = pygame.Rect(inner.x, y, inner.w * 58 // 100 if side else inner.w, max(0, rows_h))
        screen.set_clip(bars.clip(rect))
        if card.key == 'humans':
            bottom = self.draw_kind_rows(screen, bars, y)
        elif self.grown(card.key):
            bottom = self.draw_stage_rows(screen, bars, y, self.grown(card.key))
        else:
            bottom = self.draw_kinds(screen, bars, y, self.stats(card.key))
        screen.set_clip(rect)
        if side:
            left = bars.right + PAD
            room = pygame.Rect(left, y + 4, inner.right - left, inner.bottom - WORK_H - y - 16)
        else:
            room = pygame.Rect(inner.x, bottom + 12, inner.w, inner.bottom - WORK_H - 12 - bottom - 12)
        self.draw_pictures(screen, room, pictures)
        self.draw_work(screen, card, inner)
        screen.set_clip(clip)

    @staticmethod
    def draw_pictures(screen, rect, pictures):
        """The figures, or the newest sprites, in rows, as many as fit into `rect`."""
        per_row = max(1, (rect.w + PICTURE_GAP) // (PICTURE + PICTURE_GAP))
        rows = max(0, (rect.h + PICTURE_GAP) // (PICTURE + PICTURE_GAP))
        for index, picture in enumerate(pictures[:per_row * rows]):
            row, col = divmod(index, per_row)
            screen.blit(picture, (rect.x + col * (PICTURE + PICTURE_GAP), rect.y + row * (PICTURE + PICTURE_GAP)))

    def draw_kind_rows(self, screen, inner, y):
        """The humans: a bar per kind of sprite, with done / needed."""
        fonts = self.app.fonts
        for kind, label in KINDS:
            done, needed = self.humans.totals.get(kind, (0, 0))
            if not needed:
                continue
            self.draw_row(screen, inner, y, label, done / needed, f'{done} / {needed}', progress_color(done / needed))
            y += ROW_H
        missing = self.humans.needed - self.humans.done
        text = fonts.small.render(f'{missing} still to make' if missing else 'all done', True, TEXT_DIM)
        screen.blit(text, (inner.x, y + 4))
        return y + ROW_H

    def draw_stage_rows(self, screen, inner, y, stats):
        """The crops: a bar per growth stage, with done / needed; the animals: one per group of frames."""
        for title, done, needed in stats.stages:
            self.draw_row(screen, inner, y, title, done / max(1, needed), f'{done} / {needed}',
                          progress_color(done / max(1, needed)))
            y += ROW_H
        return y

    def draw_kinds(self, screen, inner, y, stats):
        """Plants or buildings: one bar split by kind, then the kinds largest first."""
        total = sum(n for _, n, _ in stats.kinds) or 1
        bar = pygame.Rect(inner.x, y, inner.w, BAR_H + 4)
        pygame.draw.rect(screen, BAR_BG, bar, border_radius=bar.h // 2)
        shown = [(title, n, color) for title, n, color in stats.kinds if n]
        x = bar.x
        for index, (_, n, color) in enumerate(shown):
            width = bar.right - x if index == len(shown) - 1 else round(bar.w * n / total)
            pygame.draw.rect(screen, color, (x, bar.y, width, bar.h))
            x += width
        y = bar.bottom + 12
        biggest = max((n for _, n, _ in shown), default=1)
        for title, n, color in sorted(shown, key=lambda k: -k[1]):
            self.draw_row(screen, inner, y, title, n / biggest, str(n), color)
            y += ROW_H
        return y

    def draw_row(self, screen, inner, y, label, share, count, color):
        """A label, a bar filled to `share` and a count, on one line."""
        small = self.app.fonts.small
        middle = y + ROW_H // 2
        text = small.render(fit_text(small, label, LABEL_W - 6), True, TEXT)
        screen.blit(text, text.get_rect(midleft=(inner.x, middle)))
        bar = pygame.Rect(inner.x + LABEL_W, middle - BAR_H // 2, max(20, inner.w - LABEL_W - COUNT_W), BAR_H)
        pygame.draw.rect(screen, BAR_BG, bar, border_radius=BAR_H // 2)
        if round(bar.w * share):
            pygame.draw.rect(screen, color, (bar.x, bar.y, max(BAR_H, round(bar.w * share)), bar.h),
                             border_radius=BAR_H // 2)
        number = small.render(count, True, TEXT)
        screen.blit(number, number.get_rect(midright=(inner.right, middle)))

    def draw_work(self, screen, card, inner):
        """Along the card's foot: what is waiting there, and how to open it."""
        small = self.app.fonts.small
        if card.key == 'humans':
            humans = self.humans
            work = [(humans.waiting, 'to review', WAIT_COLOR), (humans.today.new, 'new today', NEW_COLOR),
                    (humans.today.redone, 'redone today', DONE_COLOR)]
        elif card.key == 'menu':
            stats = self.menu
            today = stats.today or Today(0, 0)
            work = [(stats.needed - stats.done - stats.placeholders, 'missing', WAIT_COLOR),
                    (stats.placeholders, 'placeholders', DONE_COLOR), (today.new, 'new today', NEW_COLOR)]
        elif card.key == 'food':
            stats = self.food
            today = stats.today or Today(0, 0)
            work = [(stats.needed - stats.done, 'missing', WAIT_COLOR), (today.new, 'new today', NEW_COLOR),
                    (today.redone, 'redone today', DONE_COLOR)]
        elif self.grown(card.key):
            stats = self.grown(card.key)
            today = stats.today or Today(0, 0)
            work = [(stats.waiting, 'to review', WAIT_COLOR), (today.new, 'new today', NEW_COLOR),
                    (today.redone, 'redone today', DONE_COLOR)]
        else:
            stats = self.stats(card.key)
            work = [(stats.waiting, 'to review', WAIT_COLOR), (stats.unfinished, 'unfinished', DONE_COLOR),
                    (stats.today, 'new today', NEW_COLOR)]
        x = inner.x
        bottom = inner.bottom
        for number, label, color in work:
            text = small.render(f'{number} {label}', True, color if number else TEXT_DIM)
            screen.blit(text, text.get_rect(bottomleft=(x, bottom)))
            x += text.get_width() + 18
        hint = small.render(f'Open ({card.shortcut})', True, TEXT_DIM)
        if hint.get_width() <= inner.right - x:
            screen.blit(hint, hint.get_rect(bottomright=(inner.right, bottom)))
        pygame.draw.line(screen, BAR_BG, (inner.x, bottom - WORK_H), (inner.right, bottom - WORK_H), 2)

    # --- input ------------------------------------------------------------

    def click(self, pos):
        for card in self.areas:
            if card.rect.collidepoint(pos):
                self.app.switch_to(card.key)
                return

    def key(self, event):
        for card in self.areas:
            if event.unicode == card.shortcut:
                self.app.switch_to(card.key)
                return
        if event.key == pygame.K_TAB:
            self.app.switch_to(self.areas[0].key)
