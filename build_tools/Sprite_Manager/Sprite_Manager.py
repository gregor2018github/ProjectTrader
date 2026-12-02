"""Sprite Manager: make and look after the walk and run animations of the NPCs and the player,
the plant and building sprites of the map, the growth stages of the crops on the fields, the
frames of the animals, the goods' pictures for the menus, the tavern dishes' pictures, and the
pieces the fences and walls are laid out of, and the spirits' standing sprites.

For every frame of a walk (or run) cycle the tool builds a 2x2 reference sheet from
the base chibi (see sheets.py) and the prompt that goes with it. The image
model draws the NPC into the sheet's red frame; the answer is cut out,
scaled like the NPC's standing sprite and, once accepted, saved as
<prefix>_<direction>_move<n>.png in the NPC's folder - the name the game
loads walk frames by.

Run from anywhere:

    python build_tools/Sprite_Manager/Sprite_Manager.py

The window opens in the left half of the screen, leaving the right half for
the browser with the Gemini web view. It can be resized or maximised; F11
switches to full screen.

0. The start page shows every sprite at a glance (view_home.py): how many
   there are, the ones new and redone today, the answers waiting, and a big
   card each for the humans, the plants and the buildings, and under them the
   crops, the animals, the goods, the food, the fences and the spirits, with how far they are. Click
   one (or 1 to 9) to go there; "Start page" or
   Escape there comes back, and Escape on the start page closes the tool.
1. Pick the NPC or the player, in their groups (traders, poor, commons,
   middling sort, nobility; see figures.py). Each card
   shows how many walk (and run) frames and standing sprites there are; the
   overview above adds them up over everyone, says how many sprites are new or
   redone today (by the dates of their files, see daily_progress.py) and shows how much of the name pool in
   medieval_names.py the townsfolk have used (a name only once).
   "+" at the end of a group adds a person: woman or man and a name (typed,
   or rolled from medieval_names.py), or for a trader his trade. Someone without a front standing sprite yet opens on
   "First sprite": describe them in description.txt ("Edit description"; the
   prompt follows the file as it is saved), send the split image - the
   player's front sprite beside an empty cell - to Gemini like any sheet,
   and accept an answer. It is scaled like the player, saved as
   <name>_front_static.png, and the person goes on to his walk frames.
   "Redo first sprite" (F) on the frames screen opens the same screen for
   someone who has a front sprite already; accepting replaces it.
2. Pick a direction on the left. Its sheets are rebuilt from the base files
   every time a direction or a frame is clicked, so edits to the chibi or
   ghost strips show up straight away. The box under the directions plays
   the frames the NPC already has. Down, up, left and right start with the
   NPC's standing sprite of that direction (<prefix>_<direction>_static.png).
   For up, left and right it can be made like a frame: its sheet shows the
   chibi standing front on and turned that way, the NPC's front standing
   sprite, and the ghost of the turned chibi to draw him on. "From other
   frame" also offers the standing sprites, e.g. the right one mirrored for
   the left. The front one is the reference for all of them; it is only shown.
3. Pick a frame. If it is already done, the frame in the game is shown under
   its sheet next to the ghost it was aimed at, and laid over it. "Head:
   Locked" above the sheet (H) puts the figure's own head, cut off its
   standing sprite, into the red frame where the ghost's head is, so the
   model has to keep it instead of drawing it anew; "Free" leaves it to the
   model. It is kept for every sheet, and only works where the standing
   sprite faces the frame's way: down, up, left, right. "Sheet:" under it
   (L) chooses the layout: the 2x2 grid (the default), or "Two cells, red
   ghost", only the figure beside the pose as a red ghost, with its own
   prompt, for when the model keeps copying the standing pose, or "Model
   figure on top", the grid with a figure whose walk is done (Bartholomew
   at first; "Model:" under it, or K, chooses another) standing and in the
   same frame in the top row, the grey mannequin still in the red frame
   (a frame the model lacks falls back to the grid). Then either
   - for free, through the Gemini web view: "Send in browser" (Ctrl+W)
     has the Gemini tab in Firefox (profile "ProjectTrader") open a new
     chat and send sheet and prompt (setting the thinking level is off
     for now, CHOOSE_MODEL in the userscript)
     and, once Gemini has drawn it, download the image, which the tool
     takes in by itself as if opened, with a short chime to say it is in,
     or a falling one if it did not come through (web_bridge.py and the userscript gemini_bridge.user.js; to install
     it, open http://127.0.0.1:47613/gemini_bridge.user.js in that profile with
     Violentmonkey or Tampermonkey while the tool runs). By hand: "Copy
     image" (Ctrl+C) and "Copy prompt" (Ctrl+Shift+C), paste both there.
     Then copy the answer and "Paste answer" (Ctrl+V) - or drop the image
     file onto the window, or "Open image" (Ctrl+O);
     "Send missing in browser" (Ctrl+Shift+W) sends every frame of the
     direction not done yet that way, one after another, each once the
     last one's answer is in, with the short chime for each answer and a
     full one when all are through; a sheet that fails stops the rest.
     Clicking it again stops them too (chime.py makes the chimes);
   - or through the API: "Send to Gemini" for this frame, or "Send missing"
     in the footer for every frame of the direction that is not done yet.
     "Settings" (S) chooses the model, aspect ratio, image size and how many
     answers to ask for per sheet.
4. Every answer opens for review: the image next to the frame it would
   become. "Accept" (Enter) saves the frame into the game, "Not good enough"
   (Del) keeps it on disk for later. "Review" (R) lists every answer.
   On a 2x2 answer the mannequins on top are the ones that were sent, not
   the model's copies of them, so a figure that strays from the pose shows;
   P switches to what the model drew there.

The player: in the game he only runs, so for him the run is what the game
plays, player_<direction>_move<n>.png, built from the chibi's run strips.
His walk is player_<direction>_walk<n>.png, which the game does not load
yet. Walk / Run above the directions (Tab) switches between the two. The
NPCs only walk: their walk is <prefix>_<direction>_move<n>.png.

Which figure gets which animations: the player walks and runs in all eight
directions; an NPC only walks, and only down, right, up and left. NPCs still
move any way on the map - walking diagonally, the game shows their walk down
or up (DirectionalAnimator.DIRECTION_FALLBACKS) - so diagonals are not worth
drawing for them.

Directions: the chibi was drawn walking down, up, right, down-right and
up-right. The left-hand directions are those mirrored; the game mirrors
right-hand frames on its own for an NPC without left-hand ones, so they are
only needed where the NPC is not symmetrical.

Frames from frames: "From other frame" (M) lists every frame the NPC already
has and saves the one clicked as the chosen frame, mirrored or as it is,
replacing the one there. The likely ones come first: the mirror partner's
frame of the same number, and for the walks down and up the frame half a
cycle on (1 <-> 4, 2 <-> 5, 3 <-> 6), which is the same step with the other
foot. In a direction with a mirror partner (left and right, and both
diagonal pairs) "Mirror missing from ..." in the footer mirrors every frame
the direction lacks and its partner has.

"Export..." under the animation asks GIF or video and saves the direction's
frames as the game plays them as <prefix>_<direction>_<walk|run>.gif or .mp4
in the output folder, and puts the file on the clipboard, to paste into a
chat, a browser or the Explorer. The GIF is see-through and loops; the video
(H.264, on white, repeated to a few seconds) is for WhatsApp, which mangles
GIFs. The GIF needs Pillow, the video PyAV (build_tools/requirements.txt).

"Edit in GIMP" (G) opens a frame the NPC already has in GIMP (found through
GIMP_PATH, the PATH or Program Files). Once it is saved back with File >
Overwrite, the tool notices and shows the new version.

"Even out colours" (E) under the animation fights flicker: every frame comes
back from the model a little lighter, darker or warmer here and there, and
played as a walk that flickers. It pulls the colours of all the direction's
frames onto its standing sprite (else the front one), material by material,
keeping each frame's shading (see even_colours.py), and saves over them. The
frames as they were go to colour_backups/ in the output folder; right after,
the button reads "Undo even out" and puts them back. It needs numpy
(build_tools/requirements.txt).

Ghosts: <Walk|Run>_<strip>_Sheet_Ghost.png is used where it exists. For the other
strips a ghost is made on the fly (outline black, skin in greys, face left
out); drawing one by hand gives the model a cleaner guide.

Sheets, prompts, answers and review.json live in build_tools/output/<npc>/walk/.

Plants and buildings: "Plants" and "Buildings" on the start page or the
humans' screen (Tab goes round the areas) switch to every plant, or every building and
decoration, by kind: needle and broadleaf trees, bushes, flowers ...;
dwellings, workshops, public buildings, farm buildings, market stalls, walls
and fences, decorations. Which kind each sprite is, is written down in
plant_catalog.json and building_catalog.json (plants.py, buildings.py); the
small plants exist only inside non_collision_deco.png and are cut out of it
on the fly. Right-click a sprite to change its kind or subcategory.
Clicking a sprite starts a new one with it as the example, in
build_tools/output/<plants|buildings>/<job>/:
1. Sketch the new sprite's rough shape with the mouse in the red frame
   beside the example (under it, if the example is wide), in as many flat
   colours as it takes (brush, line or fill tool; left button paints, right
   button rubs out, Shift+click with the brush goes on in a straight line,
   Shift with the line tool keeps to 15 degree steps, Alt+click takes up a
   colour, Ctrl+Z; the colours used last are quick picks under the wheel),
   then pick its type (the example's to begin with) and an optional
   subcategory ("oak", "bakery"; clicking the field proposes some). All of
   it goes into the prompt.
2. Send the split image as for the humans: copy image and prompt to the
   web view and paste the answer, or Send to Gemini.
3. Accept an answer: the sprite is cut out, scaled as the example was, saved
   as a single sprite (assets/map_sprites/trees/Tree_<n>.png,
   houses/House_<n>.png, ... which the "Trees" and "Houses" object layers
   load) and put into the first free place of its sprite collection,
   Trees.png, non_collision_deco.png or Houses.png, on the tile grid, for
   Tiled. The collection is backed up to
   build_tools/output/<domain>/atlas_backups/ first; the .xcf it was
   exported from does not get the new sprite. The status line gives the
   Tiled properties for its object: a tree's stem, a building's class, size
   and collision box (sprite_library.py has the whole story), and the tool
   goes back to the plants or buildings.

Crops: "Crops" on the start page (4) lists every crop of the fields, a folder
assets/map_sprites/fields/<crop>/ with a crop.json (crops.py), and "+" adds
one. A crop grows in stages, at least four: the ploughed field (ground tiles,
no sprites), then e.g. sprouting, young, growing and ripe, each with as many
variants as the game scatters over a field (<crop>_<stage>_<n>.png). On a
crop's screen (view_crop.py) the stages are on the left - add one after the
chosen one, take it out, change the variants, and the stage's title,
description and height, which go into its prompt - its variants in the
middle with the chosen variant growing stage by stage under them, and the
chosen variant's sheet on the right, sent as for the walk frames. A sheet
(crop_sheets.py) is two cells: a reference sprite, and the red frame with a
sketch of the new one, made on the sketch screen (view_crop_design.py, Enter
or a click on the sheet) as for a new plant, with dashed lines for the
ground and the height the stage grows to that are not sent. There the
reference is picked, and with it the prompt: another stage of the crop to
grow it from, another variant of the stage for a variation, or another
crop's ripe sprite for a crop with none yet. Its answers open in
view_crop_answers.py; accepting saves the stage sprite.

Animals: "Animals" on the start page (5) lists every folder under
assets/map_sprites/figurines/animals/ (animals.py), and "+" adds one. An
animal is seen from the side facing left: a standing sprite, four walk frames
and two grazing ones (<animal>_left_<frame>.png); accepting a frame saves it
mirrored as <animal>_right_<frame>.png too, which the game plays walking
right. The sheep is to the animals what the chibi is to the humans: every
other animal's walk and grazing frames are drawn on a 2x2 sheet in the
sheep's pose, its frame as a grey ghost in the red frame scaled to the
animal (animal_sheets.py). A new animal starts with its standing sprite,
drawn beside the sheep standing in its own style and at its scale. On an
animal's screen (view_animal.py) the frames are on the left, the chosen one
beside the sheep's pose and the walk and grazing playing in the middle, and
the sheet on the right, sent as for the walk frames; its answers open in
view_animal_answers.py (the crops' answers screen with an animal's frame).

Goods: "Goods" on the start page (6) collects the goods' pictures for
the game's menus (goods.py, view_goods.py): for every good of goods.json its
30px icon, its 1024px painting, the cut-out icon made from it, the picture on
its licence (the good toned sepia) and the snapshot of the signed licence
the game writes itself (a licence's head only). Each shows as the picture, as
"placeholder" (the disc in the chart colour with the initials that the goods
added in P1.3 got) or as "missing"; the good chosen on the right shows them
large with their files, sizes and uses. M shows only the goods with something
missing, O opens assets/pictures. "Make its picture" (Enter) opens the chosen
good's sketch screen (view_good_design.py): a 2x2 split image with three other
goods that have paintings, picked at random ("Other goods", R, picks again),
cut out onto white for the style, and bottom right the red frame to sketch the
new good in. Its description.txt in build_tools/output/goods/<good>/ says what
it is in the prompt (E edits it). It is sent as the other sketches are; its
answers open in view_good_answers.py, and accepting one cuts the good out of
the red frame and writes its painting, cut-out, 30px icon and licence
picture, the good toned sepia, keeping what they
replace in replaced/ (goods_sheets.py).

Food: "Food" on the start page (7) lists every tavern dish of
assets/texts/taverns/dishes.csv by its type, the csv's "type" column: plates,
bowls and drinks (food.py, view_food.py), each with its picture,
assets/pictures/dish_<name in snake case>.png, which the game shows when the
dish is ordered, or "missing". Over them, per type, how many have a picture
and its example: the picture every other dish of the type is to be drawn
after, so they all look alike (EXAMPLE_DISHES, else the type's first dish
with a picture; Roast Pigeons for the plates, none yet for bowls and
drinks). Clicking a type's block (or T) shows only it, M only the dishes without a
picture, O opens assets/pictures, "GIMP" opens the chosen dish's picture.
"Send in browser" (Ctrl+W) sends the chosen dish to the Gemini tab like any
sheet: its type's example picture as it is, and a prompt asking for the
same picture - the same plate, table, angle, light and pixel art - with
only the food changed to the dish (food_sheets.py). "Send missing ... in
browser" (Ctrl+Shift+W) sends every dish of the chosen one's type that has
no picture and no answer waiting, one after another (again to stop).
"Answers" (Enter) opens its answers (view_food_answers.py): accepting one
fits it to the example's proportions and size and saves it as the dish's
picture, keeping one it replaces in build_tools/output/food/<key>/replaced/.

Fences: "Fences" on the start page (8) lists every fence and wall style, a
folder assets/map_sprites/houses/fences/<style>/ with a fence.json (fences.py),
and "+" adds one, with its name, look and material: wood, stone or metal
(city walls later). A fence is laid out of straight pieces, horizontal
(<style>_h<n>.png, across the picture) and vertical (<style>_v<n>.png, away
from the viewer), n tiles between the end posts, and each piece is drawn and
saved on its raster at the game's 32 px a tile: a horizontal one (n + 1) x 2
tiles, half a tile beyond each end post, a vertical one 2 x (n + 2) tiles, so
pieces laid end to end meet post on post. Posts stand every posts_every
tiles (2 for wood and metal) or, for stone, at the ends only; lengths are
offered in those steps. On a style's screen (view_fence.py) its material,
post spacing, raster height, description and wanted lengths on the left, its
pieces in the middle, and on the right the chosen piece on its raster with
its Tiled properties and, under it, every piece drawn laid together into a
yard. "Sketch it" (Enter) opens the sketch screen (view_fence_design.py): the
reference above the sketch for a horizontal piece, beside it for a vertical
one, both on their rasters at one scale (fence_sheets.py); the raster, the
foot line and the posts' rings are not sent. A piece's first sketch is drafted
from the raster and the material (D drafts again). What it is drawn from:
another length of the style, the style turned, or another style or the old
hand-made walls for the look only. Its answers open in view_fence_answers.py:
the cut onto the raster, the piece twice end to end, arrows nudging the cut;
accepting saves the piece with its Tiled properties in the status line.
"Assemble" (A) makes a piece of another length from one drawn, without the
model, by laying its post-to-post segments end to end.

Spirits: "Spirits" on the start page (9) is the churchyard ghost (spirits.py, view_spirits.py), a
figure that floats instead of walking: only a standing sprite for each of the four directions it
heads in, assets/map_sprites/figurines/spirits/<key>/<key>_<direction>_static.png, which the game bobs
up and down and draws see-through. All four are made in one go from a pre-drawing painted by code
(ghost_sketch.py; D paints it again, E opens its folder to edit it by hand): a 2 x 4 sheet with a
townsperson's four standing sprites on top for the style and scale and the pre-drawing in red frames
under them, sent as the other sheets are. The screen shows the pre-drawing, the ghost floating as the
game will show it (H moving or hanging still, T see-through, P sprites or pre-drawing), the sheet, and
the answers, each cut into its four sprites; Enter accepts them into the game.

Interiors: "Interiors" on the start page (0) is what the buildings' insides are made of
(docs/interiors.md; interiors.py, view_interiors.py): the pieces of build_tools/Interior_Painter/
catalog.py by kind, in tabs (1 to 6, Left and Right): the floor kinds as a 4 x 4 patch of their variants,
the wall styles, what hangs on a back wall, the furniture at their true sizes with their footprints in red
(F), the partitions, and the rooms as the game draws them (a click shows one large, N day or night).
A piece listed but not made yet is a dashed card saying whether code or the image model is to make it.
"Paint pieces" (P) paints every piece again into assets/interiors/ (paint_interiors.py), "Build room"
(B) a room's pictures after it was changed in Tiled (build_room.py). A piece the image model draws
(the cupboard, the loom, the box bed) is chosen with a click and sent with "Send in browser" (Ctrl+W):
the painted pieces blown up 4 times and a prompt asking for it alone on magenta (interior_sheets.py);
its answers (A) are cut out and shrunk to its size in the room, and accepted into assets/interiors/
(view_interior_answers.py).

Farm: "Farm" on the start page (-) shows the farm's things painted by code, not by the image model
(farm_items.py, view_farm_items.py), in tabs (1 to 5, Left and Right): the troughs at every fill
(trough_painter.py), the farm's well and the water barrel at every level (farm_water_painter.py), the
farm fence's pieces and gates (farm_fence_painter.py), the bucket, hammer and axe (their painters), and
the eggs lying in a pen and a hen of every colour, which the game paints while it runs. Each tab's
pictures at one whole scale on grass (G the dark), each card saying whether the game's file is as its
painter paints it now, differs or is missing. R reads the painters again after changing one, "Paint
tab" (P) writes the pictures that differ or are missing, keeping the old ones in
build_tools/output/farm_items/replaced/.

The code, for whoever works on it next:

    Sprite_Manager.py  this file: the window, the main loop, shared state
    view.py            View, the base of every screen
    view_home.py       the start page: every sprite at a glance, and the way into each area
    splash.py          the splash shown while the sprites are read at start-up, fading into the start page
    view_npcs.py       screen 1, the NPC list
    view_frames.py     screen 2, directions, frames and the chosen sheet
    view_review.py     screens 3 and 4, all answers and one answer
    view_library.py    the plants or the buildings, by kind; setting a sprite's kind
    library_summary.py the overview above them: counts, kinds, newest, work, how full the collections are
    view_sprite_design.py  a new plant or building: sketch, type, subcategory and colour (SketchView, shared by the crops)
    view_sprite_answers.py its answers, and accepting one
    view_first.py      screen 2 for a new person: his first sprite
    new_figure.py      adding a person; his split image, description and prompt
    new_npc_dialog.py  the dialog asking for a new person's gender and name, or trade
    frame_picker.py    the dialog making a frame from another frame
    settings_dialog.py the dialog choosing the image model and size
    theme.py           paths, colours, sizes and the window
    widgets.py         buttons, cards, panels, card grid, notices, the goal comparison
    walk.py            motions, directions, frame names, mirror relations (no pygame)
    figures.py         the sprite folders, their groups and npc.json; making a new one
    npc.py             an NPC's or the player's folder: sprites and output
    medieval_names.py  the pool of townsfolk names
    chibi.py           the base chibi strips and ghosts
    sheets.py          the 2x2 sheets and prompts
    gemini_client.py   the Gemini API: key, models, settings, one request
    gemini_worker.py   requests sent in a background thread
    answers.py         answers from the web view and the API into review.json
    pose_review.py     review.json, and accepting an answer into the game
    extraction.py      cutting the sprite out of an answer and scaling it
    gif_export.py      animations as GIF files
    video_export.py    animations as MP4 videos
    export_dialog.py   the dialog choosing GIF or video
    daily_progress.py  the sprites new and redone today, by file dates
    even_colours.py    evening out the colours of a direction's frames against flicker
    crops.py           the crops: their stages, variants and sprites on disk, what a stage sprite is drawn from
    crop_sheets.py     a stage sprite's sketch, split image and prompt, and cutting its answer out
    view_crops.py      the crops, one card each
    view_crop.py       one crop: its stages, the chosen stage's variants, the growth strip, the sheet
    view_crop_design.py  sketching a stage sprite and picking what it is drawn from
    view_crop_answers.py  the answers for one stage sprite, and accepting one
    new_crop_dialog.py the dialog asking for a new crop's name and look
    animals.py         the animals: their frames on disk, the sheep as the pose guide, saving a frame and its mirror
    animal_sheets.py   an animal's frame: its split image and prompt, and cutting its answer out
    view_animals.py    the animals, one card each
    view_animal.py     one animal: its frames, the sheep's pose beside the chosen one, the animations, the sheet
    view_animal_answers.py  the answers for one frame, and accepting one
    new_animal_dialog.py  the dialog asking for a new animal's name and look
    sprite_library.py  plants and buildings alike: kinds, catalogs, finding the sprites, adding one
    plants.py          the plants: their kinds, proposals, prompt and stems
    buildings.py       the buildings and decorations: their kinds, proposals, prompt and Tiled boxes
    sprite_job.py      a new plant or building: its folder, sketch, split image and prompt
    sprite_extraction.py  cutting a new sprite out of an answer and scaling it
    colour_wheel.py    the colour wheel
    gimp.py            GIMP and the watch on files edited outside
    images.py          small surface helpers
    win_clipboard.py   the Windows clipboard
    web_bridge.py      sending a sheet to the Gemini tab in the browser, with gemini_bridge.user.js
    prompt_names.py    another name for a figure in the prompts sent or copied, this session only
    chime.py           the chimes of answers from the browser, made from sine waves
    win_window.py      snapping the window into the left half of the screen
    goods.py           the goods' menu pictures: which each good needs, where they are, placeholders
    view_goods.py      the goods area: a row per good with its pictures, and the chosen one large
    goods_sheets.py    a good's sketch beside three other goods, its prompt, and the pictures an answer makes
    view_good_design.py  sketching a good's picture; its description and the goods shown for the style
    view_good_answers.py  the answers for a good's picture, and writing the three files from one
    food.py            the tavern dishes: their types, pictures and each type's example
    view_food.py       the food: the dishes by type with their pictures, and the chosen one large
    food_sheets.py     a dish's picture: its example, prompt, and the picture an answer makes
    view_food_answers.py  the answers for a dish's picture, and saving one
    fences.py          the fences and walls: styles, materials, pieces on their rasters, references, assembling
    fence_sheets.py    a piece's sketch, draft, split image and prompt, and cutting its answer onto the raster
    view_fences.py     the fences and walls, one card each
    view_fence.py      one style: its settings, its pieces, the chosen one on its raster, all laid together
    view_fence_design.py  sketching a piece and picking what it is drawn from
    view_fence_answers.py  the answers for one piece, and accepting one
    new_fence_dialog.py  the dialog asking for a new style's name, look and material
    spirits.py         the spirits: their four standing sprites, pre-drawing, 2 x 4 sheet, prompt, cutting answers
    ghost_sketch.py    the churchyard ghost's pre-drawing, painted by code
    view_spirits.py    the spirits area: the pre-drawing, the floating preview, the sheet and the answers
    interiors.py       the interiors' pieces and rooms, read from build_tools/Interior_Painter and assets/interiors
    view_interiors.py  the interiors area: the pieces by kind, made or still to make, and the rooms as the game draws them
    interior_sheets.py a piece of furniture drawn by the image model: its sheet, prompt and cutting an answer out
    view_interior_answers.py  its answers, shrunk to the piece's size beside painted ones, to accept
    farm_items.py      the farm's things painted by code: each picture, its file and whether its painter paints it so now
    view_farm_items.py the farm area: troughs, well and barrel, fence and gates, tools, eggs and chickens, by kind
"""

import io
import os
import sys
from pathlib import Path

# The click that brings the window back from the browser also presses the
# button under the mouse, instead of SDL swallowing it as a focus click.
os.environ.setdefault('SDL_MOUSE_FOCUS_CLICKTHROUGH', '1')

import pygame  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gemini_client  # noqa: E402
from answers import AnswerError, record_answer  # noqa: E402
from chibi import strip_length  # noqa: E402
from chime import FAILED, SMALL, play_chime  # noqa: E402
from figures import FigureFolder, find_figure_folders, find_player_poses  # noqa: E402
from gemini_client import Settings  # noqa: E402
from gemini_worker import GeminiWorker  # noqa: E402
from gimp import ENV_GIMP, FileWatcher, find_gimp, open_in_gimp  # noqa: E402
from images import make_thumb  # noqa: E402
from new_figure import AddFigureDialog, NewFigure, find_new_figures  # noqa: E402
from npc import WalkNpc, player  # noqa: E402
from buildings import BUILDINGS  # noqa: E402
from plants import PLANTS  # noqa: E402
from pose_review import ReviewStore, load_player_shapes  # noqa: E402
from settings_dialog import SettingsDialog  # noqa: E402
from splash import Splash  # noqa: E402
from theme import (  # noqa: E402
    BG, CARD_BG, CARD_GAP, DONE_COLOR, ERROR_COLOR, FOOTER_HEIGHT, HEADER_HEIGHT, NPC_THUMB_SIZE,
    PANEL_GAP, ROOT, TEXT, TEXT_DIM, open_window, toggle_fullscreen, window_size,
)
from view_animal import AnimalView  # noqa: E402
from view_animals import AnimalsView  # noqa: E402
from view_crop import CropView  # noqa: E402
from view_crops import CropsView  # noqa: E402
from view_fence import FenceView  # noqa: E402
from view_fences import FencesView  # noqa: E402
from view_spirits import SpiritsView  # noqa: E402
from view_interiors import InteriorsView  # noqa: E402
from view_farm_items import FarmItemsView  # noqa: E402
from view_first import FirstSpriteView  # noqa: E402
from view_frames import FramesView  # noqa: E402
from view_goods import GoodsView  # noqa: E402
from view_food import FoodView  # noqa: E402
from view_food_answers import DishAnswersView  # noqa: E402
from food import FOOD_PICTURES  # noqa: E402
from view_good_design import GoodDesignView  # noqa: E402
from goods import find_goods  # noqa: E402
from goods_sheets import GOODS_PICTURES, GoodSketch, GoodSubject, remake_from_painting  # noqa: E402
from view_home import HomeView  # noqa: E402
from sprite_job import SpriteJob, find_jobs  # noqa: E402
from sprite_library import Catalog, find_sprites, restamp  # noqa: E402
from view_library import LibraryView  # noqa: E402
from view_npcs import NpcListView  # noqa: E402
from view_sprite_answers import AnswersView  # noqa: E402
from view_sprite_design import DesignView  # noqa: E402
from view_review import DetailView, ReviewView  # noqa: E402
from web_bridge import BRIDGE, BridgeError  # noqa: E402
from walk import ALL_DIRECTIONS, DEFAULT_DIRECTION  # noqa: E402
from widgets import PANEL_TITLE, Button, Fonts, Toast, fit_text, wrap_text  # noqa: E402

WINDOW_TITLE = "Merchant's Rise - Sprite Manager"
DOMAINS = {d.key: d for d in (PLANTS, BUILDINGS)}
SCREENS = (('humans', 'Humans'), ('plants', 'Plants'), ('buildings', 'Buildings'), ('crops', 'Crops'),
           ('animals', 'Animals'), ('menu', 'Goods'), ('food', 'Food'),
           ('fences', 'Fences'), ('spirits', 'Spirits'),
           ('interiors', 'Interiors'), ('farm', 'Farm'))   # Tab goes round them, as the start page's cards
FPS = 30
SWITCH_BUTTON_W = 84        # the footer's buttons to the other areas: all ten fit a 1280 px window


class SpriteManager:
    """The window and what every screen shares; shows one View at a time."""

    def __init__(self):
        pygame.init()
        self.screen = open_window(WINDOW_TITLE)
        self.fonts = Fonts(pygame.font.SysFont('segoeui', 18),
                           pygame.font.SysFont('segoeui', 15),
                           pygame.font.SysFont('segoeui', 30, bold=True))
        self.clock = pygame.time.Clock()
        splash = Splash()             # shown while the sprites are read, see load()
        self.toast = Toast()
        self.status = ''
        self.status_error = False
        self.dialog = None            # a modal on top of the view, if one is open
        self.settings = Settings.load()
        self.worker = None            # the Gemini requests running, or last run
        self.web_queue = []           # [(sheet, label, deliver)] still to go to the browser, one after another
        self.web_sending = None       # the id of the queue's sheet in the browser now, see send_next_queued()
        self.web_open = set()         # ids of the sheets sent to the browser and not through yet
        self.web_taken = set()        # ids of those whose answer was taken in
        self.web_run = [0, 0]         # [answers in, sheets sent] of the queue's run, for the message at its end

        self.counts = {}              # {Direction: frames}
        self.npcs = []                # the player and every NPC with a front standing sprite
        self.new_figures = []         # NPC folders without one yet
        self.npc_thumbs = {}
        self._player_references = None
        self.npc = None               # the NPC being worked on
        self.store = None             # its answers
        self.frames = None            # its frames screen, kept while it is open
        self.last_direction = DEFAULT_DIRECTION
        self._libraries = {}          # {domain key: sprites}, found once (sprite_library.find_sprites())
        self._catalogs = {}           # {domain key: Catalog}
        self.atlas_fills = {}         # {collection key: share of its tiles used}, for the overviews
        self._gimp = None             # the GIMP executable, looked for when first needed
        self.gimp_edits = {}          # {plant or building file opened in GIMP: its domain}
        self.gimp_watcher = FileWatcher()

        # Footer buttons several screens show; the app handles them
        self.back_button = Button('Back', w=90)
        self.home_button = Button('Start page', w=130)
        self.folder_button = Button('Open folder', w=130)
        self.settings_button = Button('Settings', w=110)

        try:
            BRIDGE.start()            # Gemini tabs and the userscript's install page find it from the start
        except BridgeError as exc:
            self.set_status(str(exc), error=True)

        self.view = None
        self.view = splash.run_while(self.load)
        self.place_footer()
        splash.fade_out(lambda: self.draw(flip=False))

    def load(self):
        """Read the sprites and make the start page; runs on a worker thread behind the splash."""
        self.counts = {d: strip_length(d) for d in ALL_DIRECTIONS}
        self.reload_npcs()
        home = HomeView(self)
        home.refresh()
        return home

    # --- shared state -----------------------------------------------------

    def set_status(self, text, error=False):
        self.status = text
        self.status_error = error

    def busy(self):
        return self.worker is not None and not self.worker.finished

    def reload_npcs(self):
        """Read the sprite folders again, after a person was added or got his first sprite."""
        self.npcs = [player()] + [WalkNpc(f) for f in find_figure_folders() if f.has_front()]
        self.new_figures = find_new_figures()
        for npc in self.npcs:
            if npc.name not in self.npc_thumbs:
                self.npc_thumbs[npc.name] = make_thumb(npc.base_path, NPC_THUMB_SIZE)

    def model_figure(self):
        """The WalkNpc chosen as the model of the "Model figure on top" sheets, or None if it is gone."""
        name = self.settings.model_figure
        return next((n for n in self.npcs if n.name == name), None)

    def player_references(self):
        """({pose: path}, {pose: mask}) of the player, which a first sprite is scaled against."""
        if self._player_references is None:
            poses = find_player_poses()
            self._player_references = (poses, load_player_shapes(poses))
        return self._player_references

    # --- screens ----------------------------------------------------------

    def show(self, view):
        """Make `view` the screen shown, brought up to date with the files."""
        self.view = view
        view.refresh()
        self.place_footer()

    def open_npc(self, npc):
        """Work on a figure: his frames, or his first sprite if he has none yet."""
        self.npc = npc
        self.store = ReviewStore(npc.out_dir)
        self.worker = None
        self.set_status('')
        if getattr(npc, 'is_new', False):
            self.frames = None
            self.show(FirstSpriteView(self))
            return
        self.frames = FramesView(self, npc.direction_like(self.last_direction))
        self.show(self.frames)

    def redo_first_sprite(self):
        """Make the front standing sprite of the figure being worked on anew; back returns to his frames."""
        npc = self.npc
        if npc.is_player:
            return
        figure = NewFigure(FigureFolder(npc.folder))
        self.npc = figure
        self.store = ReviewStore(figure.out_dir)
        self.frames = self.worker = None
        self.set_status('')
        self.show(FirstSpriteView(self, return_to=npc))

    def open_add_dialog(self, category, title):
        """Add a person to a group."""
        self.dialog = AddFigureDialog(category, title, self.fonts, self.figure_created)

    def figure_created(self, folder):
        self.reload_npcs()
        figure = next(f for f in self.new_figures if f.folder == folder)
        self.open_npc(figure)
        note = ' - write his Trader subclass to put him in town' if figure.category == 'trader' else ''
        self.set_status(f'Created {folder.relative_to(ROOT)}{note}')

    def first_sprite_saved(self, folder):
        """A person has a new front standing sprite: on to his other sprites."""
        self.npc_thumbs.pop(folder.name, None)  # it shows the front sprite, which may have changed
        self.reload_npcs()
        self.open_npc(next(n for n in self.npcs if n.folder == folder))

    def close_npc(self):
        self.npc = self.store = self.frames = self.worker = None
        self.set_status('')
        self.show(NpcListView(self))

    def open_review(self):
        self.show(ReviewView(self))

    def open_detail(self, entry, return_to):
        """Judge one answer; back from it goes to `return_to`."""
        try:
            view = DetailView(self, entry, return_to)
        except ValueError as exc:
            self.set_status(str(exc), error=True)
            return
        except Exception as exc:  # a deleted or unreadable file
            self.set_status(f'Cannot open {entry.image}: {exc}', error=True)
            return
        self.show(view)
        self.set_status(*view.opening_status())

    def back(self):
        """Escape or Back; False if there is nowhere to go back to."""
        return self.view.back()

    # --- plants and buildings ---------------------------------------------

    def catalog(self, domain):
        if domain.key not in self._catalogs:
            self._catalogs[domain.key] = Catalog(domain.catalog_path)
        return self._catalogs[domain.key]

    def library(self, domain):
        """Every sprite of a domain; cutting motifs out of a collection takes a moment, so only once."""
        if domain.key not in self._libraries:
            self._libraries[domain.key] = find_sprites(domain, self.catalog(domain))
        return self._libraries[domain.key]

    def reload_library(self, domain):
        """The sprites or the catalog changed: list them anew."""
        self._libraries.pop(domain.key, None)
        self._catalogs.pop(domain.key, None)
        self.atlas_fills.clear()      # a new sprite went into a collection
        if isinstance(self.view, LibraryView):
            self.view.refresh()

    def edit_in_gimp(self, domain, path):
        """Open a plant or building sprite (or, with GOODS_PICTURES, a good's picture) in GIMP;
        watch_gimp_edits() takes it back when saved."""
        if self._gimp is None:
            self._gimp = find_gimp() or False
        if not self._gimp:
            self.set_status(f'GIMP not found - set {ENV_GIMP} to its gimp.exe', error=True)
            return
        try:
            open_in_gimp(self._gimp, path)
        except OSError as exc:
            self.set_status(f'Could not start GIMP: {exc}', error=True)
            return
        self.gimp_edits[path] = domain
        self.set_status(f'{path.name} opened in GIMP - File > Overwrite {path.name} to save it back')
        self.toast.show('Opening in GIMP')

    def watch_gimp_edits(self):
        """A sprite saved back from GIMP: into its collection again, and shown anew."""
        for path in self.gimp_watcher.changed(list(self.gimp_edits)):
            domain = self.gimp_edits[path]
            if domain == GOODS_PICTURES:
                self.good_picture_saved(path)
                continue
            if domain == FOOD_PICTURES:
                self.set_status(f'{path.name} saved back from GIMP')
                if isinstance(self.view, FoodView):
                    self.view.refresh()
                continue
            try:
                message, updated = restamp(domain, path, self.catalog(domain))
            except (pygame.error, OSError) as exc:
                self.set_status(f'{path.name} saved, but its collection could not be updated: {exc}', error=True)
            else:
                self.set_status(message, error=not updated)
            self.reload_library(domain)

    def good_picture_saved(self, path):
        """A good's picture saved back from GIMP. A painting makes the cut-out, the 30px icon and the licence
        picture again, which come from it; any of those fixed by hand is only read again."""
        good = next((g for g in find_goods() if g.path('painting') == path), None)
        if good is None:
            self.set_status(f'{path.name} saved back from GIMP')
        else:
            try:
                written = remake_from_painting(GoodSubject(good))
            except (pygame.error, OSError, ValueError) as exc:
                self.set_status(f'{path.name} saved, but the pictures made from it could not be made: {exc}',
                                error=True)
            else:
                self.set_status(f'{path.name} saved back from GIMP - made {", ".join(written)} from it')
        if isinstance(self.view, GoodsView):
            self.view.refresh()

    # --- crops --------------------------------------------------------------

    def open_crop(self, crop):
        """Work on a crop's stage sprites."""
        self.npc = crop
        self.store = ReviewStore(crop.out_dir)
        self.worker = None
        self.set_status('')
        self.show(CropView(self))

    def close_crop(self):
        self.npc = self.store = self.worker = None
        self.set_status('')
        self.show(CropsView(self))

    # --- animals ------------------------------------------------------------

    def open_animal(self, animal):
        """Work on an animal's frames."""
        self.npc = animal
        self.store = ReviewStore(animal.out_dir)
        self.worker = None
        self.set_status('')
        self.show(AnimalView(self))

    def close_animal(self):
        self.npc = self.store = self.worker = None
        self.set_status('')
        self.show(AnimalsView(self))

    # --- fences and walls ---------------------------------------------------

    def open_fence(self, styles_view, style):
        """Work on a fence or wall style's pieces."""
        self.npc = style
        self.store = ReviewStore(style.out_dir)
        self.worker = None
        self.set_status('')
        self.show(FenceView(self, styles_view))

    def close_fence(self, styles_view):
        self.npc = self.store = self.worker = None
        self.set_status('')
        self.show(styles_view)

    # --- goods' pictures ----------------------------------------------------

    def open_good(self, goods_view, good):
        """Make a good's picture for the menus: its sketch beside three other goods."""
        subject = GoodSubject(good)
        try:
            sketch = GoodSketch(subject, goods_view.goods)
        except (pygame.error, OSError) as exc:
            self.set_status(f'Cannot start {good.name}: {exc}', error=True)
            return
        self.npc = subject
        self.store = ReviewStore(subject.out_dir)
        self.worker = None
        self.set_status('')
        self.show(GoodDesignView(self, goods_view, sketch))

    def close_good(self, goods_view):
        """Back to the goods area, read again; the status line keeps what was last said."""
        self.npc = self.store = self.worker = None
        self.show(goods_view)

    # --- dishes' pictures --------------------------------------------------

    def open_dish_answers(self, food_view, sheet, entry=None):
        """The answers for a dish's picture; `entry` shown first.

        `entry` may come from another ReviewStore of the dish (the browser's delivery books into its own):
        the screen gets this store's copy of it, else accepting would mark the other copy and leave the
        answer pending on disk."""
        self.npc = sheet.subject
        self.store = ReviewStore(sheet.subject.out_dir)
        if entry is not None:
            entry = next((e for e in self.store.entries if e.image == entry.image), None)
        self.worker = None
        self.show(DishAnswersView(self, food_view, sheet, entry))

    def open_furniture_answers(self, interiors_view, sheet, entry=None):
        """The answers for a piece of interior furniture drawn by the image model; `entry` shown first
        (this store's copy of it, as for a dish)."""
        from view_interior_answers import InteriorAnswersView
        self.npc = sheet.subject
        self.store = ReviewStore(sheet.subject.out_dir)
        if entry is not None:
            entry = next((e for e in self.store.entries if e.image == entry.image), None)
        self.worker = None
        self.show(InteriorAnswersView(self, interiors_view, sheet, entry))

    def close_dish(self, food_view):
        """Back to the food, read again; the status line keeps what was last said."""
        self.npc = self.store = self.worker = None
        self.show(food_view)

    @staticmethod
    def screens():
        """(key, title) of humans, plants, buildings, crops, animals, the goods, the food, the fences and the
        spirits."""
        return SCREENS

    @staticmethod
    def domains():
        return tuple(DOMAINS.values())

    @staticmethod
    def jobs(domain):
        return find_jobs(domain)

    def switch_buttons(self, current):
        """Footer buttons to the other areas; each knows its screen."""
        buttons = []
        for key, title in SCREENS:
            if key != current:
                button = Button(title, w=SWITCH_BUTTON_W)
                button.screen = key
                buttons.append(button)
        return buttons

    def go_home(self):
        """The start page, over every sprite."""
        self.switch_to('home')

    def switch_to(self, screen):
        """Show the start page, the humans, the plants, the buildings, the crops, the animals, the goods,
        the food, the fences or the spirits."""
        self.npc = self.store = self.frames = self.worker = None
        self.set_status('')
        if screen == 'home':
            self.show(HomeView(self))
        elif screen == 'humans':
            self.show(NpcListView(self))
        elif screen == 'crops':
            self.show(CropsView(self))
        elif screen == 'animals':
            self.show(AnimalsView(self))
        elif screen == 'menu':
            self.show(GoodsView(self))
        elif screen == 'food':
            self.show(FoodView(self))
        elif screen == 'fences':
            self.show(FencesView(self))
        elif screen == 'spirits':
            self.show(SpiritsView(self))
        elif screen == 'interiors':
            self.show(InteriorsView(self))
        elif screen == 'farm':
            self.show(FarmItemsView(self))
        else:
            self.show(LibraryView(self, DOMAINS[screen]))

    def switch_to_next(self):
        keys = [key for key, _ in SCREENS]
        if isinstance(self.view, LibraryView):
            current = self.view.domain.key
        elif isinstance(self.view, CropsView):
            current = 'crops'
        elif isinstance(self.view, GoodsView):
            current = 'menu'
        elif isinstance(self.view, FoodView):
            current = 'food'
        elif isinstance(self.view, FencesView):
            current = 'fences'
        elif isinstance(self.view, SpiritsView):
            current = 'spirits'
        elif isinstance(self.view, InteriorsView):
            current = 'interiors'
        elif isinstance(self.view, FarmItemsView):
            current = 'farm'
        else:
            current = 'animals' if isinstance(self.view, AnimalsView) else 'humans'
        self.switch_to(keys[(keys.index(current) + 1) % len(keys)])

    def start_job(self, domain, sprite):
        """Make a new plant or building with `sprite` as the example."""
        try:
            job = SpriteJob.create(domain, sprite)
        except (pygame.error, OSError) as exc:
            self.set_status(f'Cannot start a new {domain.noun}: {exc}', error=True)
            return
        self.open_job(job)
        self.set_status(f'New {domain.noun} from {job.example_label} - sketch its shape in the red frame')

    def open_job(self, job):
        """Work on a new sprite: its design, or its answers once it has some."""
        self.npc = job
        self.store = ReviewStore(job.out_dir)
        self.worker = None
        self.set_status('')
        if self.store.entries:
            self.show(AnswersView(self))
        else:
            self.show(DesignView(self))

    def open_design(self):
        self.show(DesignView(self))

    def open_answers(self, entry=None):
        """The answers of the new sprite; `entry` is shown first, e.g. one just pasted."""
        if self.store.entries:
            self.set_status('Answer in - Accept (Enter) if it is right' if entry else '')
            self.show(AnswersView(self, entry))

    def close_job(self):
        domain = self.npc.domain
        self.drop_untouched_job()
        self.npc = self.store = self.worker = None
        self.show(LibraryView(self, domain))

    def drop_untouched_job(self):
        """Delete the open plant or building job if nothing was sketched or asked for yet.

        A job's folder is made as soon as an example is clicked; one only
        looked at and closed should not stay behind as an unfinished sprite.
        """
        job = self.npc
        if isinstance(job, SpriteJob) and not job.has_sketch() and not self.store.entries and not job.accepted:
            job.discard()

    # --- Gemini API -------------------------------------------------------

    def send(self, sheets):
        """Send sheets with their prompts to the API in the background."""
        if self.busy() or not sheets:
            return
        if gemini_client.SDK_ERROR:
            self.set_status(f'Gemini: {gemini_client.SDK_ERROR}', error=True)
            return
        jobs = [(s.pose, s.path, s.prompt, s.layout) for s in sheets for _ in range(self.settings.tries)]
        self.worker = GeminiWorker(self.npc, jobs, self.settings, record_answer(self.npc, self.store))
        self.set_status(self.worker.status())

    def poll_worker(self):
        if self.worker is None:
            return
        was_finished = self.worker.finished
        before = len(self.store.entries)
        self.worker.poll()
        self.set_status(self.worker.status(), error=bool(self.worker.error))
        if len(self.store.entries) != before or (self.worker.finished and not was_finished):
            self.view.refresh()

    # --- the Gemini web view ----------------------------------------------

    def send_web(self, sheet, label, deliver=None):
        """Hand a sheet to the Gemini tab in the browser (web_bridge.py), which sends it.

        deliver(path) takes in the image the tab downloads once Gemini has drawn
        it; it may raise AnswerError. Returns the sheet's job id, or None if it
        could not be handed over.
        """
        png = io.BytesIO()
        try:
            pygame.image.save(sheet.surface, png, 'sheet.png')
            message = BRIDGE.submit(png.getvalue(), sheet.prompt, label, deliver)
        except (pygame.error, BridgeError) as exc:
            self.set_status(str(exc), error=True)
            play_chime(FAILED)
            return None
        self.set_status(message)
        self.toast.show('Sent to the browser')
        self.web_open.add(BRIDGE.last_id)
        return BRIDGE.last_id

    def send_web_queue(self, items):
        """Send sheets to the browser one after another, each once the last one's answer is in or failed.

        items: [(sheet, label, deliver)] as for send_web(); a chime says when all are through.
        """
        if self.web_queue_busy() or not items:
            return
        self.web_run = [0, 0]
        self.web_queue = list(items)
        self.send_next_queued()

    def web_queue_busy(self):
        return bool(self.web_queue) or self.web_sending is not None

    def web_queue_left(self):
        """How many sheets of the queue are not through yet, the one in the browser included."""
        return len(self.web_queue) + (self.web_sending is not None)

    def stop_web_queue(self):
        """Send nothing more; the sheet already in the browser still comes in."""
        dropped = len(self.web_queue)
        self.web_queue = []
        self.set_status(f'Browser queue stopped - {dropped} sheet(s) not sent')
        self.toast.show('Queue stopped')

    def send_next_queued(self):
        """Send the queue's next sheet; if it cannot go out, the rest stay unsent."""
        sheet, label, deliver = self.web_queue.pop(0)
        number = self.web_run[1] + 1
        self.web_sending = self.send_web(sheet, f'{label} ({number} of {number + len(self.web_queue)})', deliver)
        if self.web_sending is None:
            self.web_queue = []
        else:
            self.web_run[1] = number

    def poll_web_bridge(self):
        news = BRIDGE.poll()
        if news:
            self.set_status(*news)
        answer = BRIDGE.downloaded()
        if answer:
            job_id, label, path, deliver = answer
            try:
                if not deliver:
                    raise AnswerError('nothing here is waiting for it any more')
                deliver(path)
            except AnswerError as exc:
                self.set_status(f'{label} downloaded to {path}, but not taken in: {exc}', error=True)
            else:
                self.web_taken.add(job_id)
                self.set_status(f'{label}: the answer is in - have a look')
                self.toast.show('Answer in')
        self.check_web_sheets()

    def check_web_sheets(self):
        """Chime for the sheets that came through, or failed, since the last look, and move the queue on.

        A failed sheet of the queue stops it: what broke it would most likely
        break the rest as well.
        """
        through = {i for i in self.web_open if not BRIDGE.in_flight(i)}
        if not through:
            return
        failed = through - self.web_taken
        self.web_open -= through
        self.web_taken -= through
        queued = self.web_sending in through
        if queued:
            self.web_sending = None
        if failed:
            if queued and self.web_queue:
                self.set_status(f'{self.status} - queue stopped, {len(self.web_queue)} sheet(s) not sent', error=True)
                self.web_queue = []
            play_chime(FAILED)
            return
        if queued:
            self.web_run[0] += 1
            if self.web_queue:
                self.send_next_queued()
            else:
                got, sent = self.web_run
                self.set_status(f'Browser queue done: {got} of {sent} answer(s) in')
                self.toast.show('All sent and back')
                play_chime()
                return
        play_chime(SMALL)

    # --- dialogs ----------------------------------------------------------

    def open_settings(self):
        self.dialog = SettingsDialog(self.settings, self.fonts)

    def close_dialog(self):
        if isinstance(self.dialog, SettingsDialog):
            self.settings = self.dialog.settings
            self.settings.save()
        self.dialog = None

    def open_folder(self):
        folder = self.npc.out_dir
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == 'win32':
            os.startfile(folder)
        else:
            self.set_status(str(folder))

    # --- layout -----------------------------------------------------------

    def body(self):
        """The area between header and footer."""
        width, height = window_size()
        top = HEADER_HEIGHT + PANEL_TITLE
        return pygame.Rect(PANEL_GAP, top, width - 2 * PANEL_GAP,
                           height - FOOTER_HEIGHT - 10 - top)

    def card_area(self):
        """Where a screen that is only cards puts them."""
        return self.body().inflate(0, -CARD_GAP)

    def place_footer(self):
        """Line the view's footer buttons up along the foot of the window."""
        self.screen = pygame.display.get_surface()
        if not self.view:
            return
        width, height = window_size()
        y = height - FOOTER_HEIGHT + 13
        left, right = self.view.footer()
        x = 20
        for button in left:
            button.rect.topleft = (x, y)
            x += button.rect.w + 12
        x = width - 20
        for button in reversed(right):
            button.rect.topright = (x, y)
            x -= button.rect.w + 12

    # --- drawing ----------------------------------------------------------

    def draw_header(self):
        width = window_size()[0]
        small = self.fonts.small
        title, hint = self.view.header()
        title_text = self.fonts.title.render(title, True, TEXT)
        self.screen.blit(title_text, (20, 12))
        if self.status:
            # Right of the title and above the settings summary: two lines at most.
            room = width - 20 - (20 + title_text.get_width() + 40)
            lines = wrap_text(small, self.status, room, 2)
            color = ERROR_COLOR if self.status_error else DONE_COLOR
            y = 20 if len(lines) == 1 else 4
            for line in lines:
                text = small.render(line, True, color)
                self.screen.blit(text, text.get_rect(topright=(width - 20, y)))
                y += small.get_linesize()
        summary = small.render(self.settings.summary(), True, TEXT_DIM)
        summary_rect = summary.get_rect(topright=(width - 20, 44))
        self.screen.blit(summary, summary_rect)
        hint = fit_text(small, hint, summary_rect.x - 40)
        self.screen.blit(small.render(hint, True, TEXT_DIM), (22, 56))

    def draw_footer(self, mouse):
        width, height = window_size()
        pygame.draw.line(self.screen, CARD_BG, (0, height - FOOTER_HEIGHT),
                         (width, height - FOOTER_HEIGHT), 2)
        self.view.update_footer()
        for group in self.view.footer():
            for button in group:
                button.draw(self.screen, self.fonts.font, mouse)

    def draw(self, flip=True):
        mouse = pygame.mouse.get_pos()
        self.screen.fill(BG)
        self.view.draw(self.screen, mouse)
        self.draw_header()
        self.draw_footer(mouse)
        if self.dialog:
            self.dialog.draw(self.screen, mouse)
        self.toast.draw(self.screen, self.fonts)
        if flip:
            pygame.display.flip()

    # --- input ------------------------------------------------------------

    def click(self, pos):
        if self.dialog:
            if self.dialog.click(pos) == 'close':
                self.close_dialog()
            return
        left, right = self.view.footer()
        if self.settings_button in right and self.settings_button.hit(pos):
            self.open_settings()
        elif self.back_button in left and self.back_button.hit(pos):
            self.back()
        elif self.home_button in left and self.home_button.hit(pos):
            self.go_home()
        elif self.folder_button in left and self.folder_button.hit(pos):
            self.open_folder()
        else:
            self.view.click(pos)

    def dialog_event(self, event):
        """Typing into a dialog that takes it; Escape closes any other."""
        if hasattr(self.dialog, 'event'):
            if self.dialog.event(event) == 'close':
                self.close_dialog()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close_dialog()

    def key(self, event):
        """Handles one key; returns 'quit' when the tool should close."""
        if self.dialog:
            self.dialog_event(event)
            return None
        if self.view.captures_keys():
            self.view.key(event)
            return None
        if event.key == pygame.K_F11:
            toggle_fullscreen()
            self.place_footer()
        elif event.key == pygame.K_ESCAPE:
            if not self.back():
                return 'quit'
        elif event.key == pygame.K_s and not event.mod & pygame.KMOD_CTRL:
            self.open_settings()
        else:
            self.view.key(event)
        return None

    def scroll(self, steps):
        if self.dialog:
            scroll = getattr(self.dialog, 'scroll_by', None) or self.dialog.scroll_models
            scroll(steps)
        else:
            self.view.scroll_by(steps)

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.VIDEORESIZE:
                    self.place_footer()
                elif event.type == pygame.KEYDOWN:
                    if self.key(event) == 'quit':
                        return
                elif event.type == pygame.TEXTINPUT and self.dialog:
                    self.dialog_event(event)
                elif event.type == pygame.TEXTINPUT and self.view.captures_keys():
                    self.view.text_input(event.text)
                elif event.type == pygame.DROPFILE and not self.dialog:
                    self.view.drop_file(Path(event.file))
                elif event.type == pygame.MOUSEWHEEL:
                    self.scroll(event.y)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3 and not self.dialog:
                    self.view.right_click(event.pos)
                elif event.type == pygame.MOUSEMOTION and not self.dialog:
                    self.view.mouse_motion(event.pos, event.buttons)
                elif event.type == pygame.MOUSEBUTTONUP and not self.dialog:
                    self.view.mouse_up(event.pos, event.button)
            self.poll_worker()
            self.poll_web_bridge()
            self.watch_gimp_edits()
            self.view.tick()
            self.draw()
            self.clock.tick(FPS)


if __name__ == '__main__':
    manager = SpriteManager()
    manager.run()
    manager.drop_untouched_job()
    pygame.quit()
