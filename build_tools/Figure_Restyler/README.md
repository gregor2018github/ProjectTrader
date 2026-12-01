# Figure Restyler

Makes a new townsperson out of an existing one's frames by code, no image
model: the walk stays exactly the original's, the looks change.

- `konrad.py` turns Bartholomew (`middling_bartholomew`) into Konrad
  (`middling_konrad`): his head taken off and a new one drawn (a ginger bowl
  cut, muttonchops), a green coat.
- `mechthild.py` turns Lucia (`commons_lucia`) into Mechthild
  (`commons_mechthild`), a dyer's daughter: only recoloured (a woad-blue
  dress, an undyed linen apron, her bonnet a madder headscarf, black hair)
  and a long braid laid over her back, nothing of her head taken off.
- `wendel.py` turns Ralph (`commons_ralph`) into Wendel (`commons_wendel`):
  his tunic dyed woad blue and his head replaced by Tristan's (from Tristan's
  standing frame, lined up by outline), its ginger hair and full beard blond,
  under a moss-green felt hat with a leather band and a white plume. The hat
  is drawn in `heads/wendel/hat_<dir>.txt`; `build_heads()` makes the head
  files `<dir>.txt` from it and Tristan's head on every run (above the brim
  only the hat), so edit the hat files, not those.

```bash
python build_tools/Figure_Restyler/konrad.py --preview out.png   # contact sheet only
python build_tools/Figure_Restyler/konrad.py                     # writes the 28 frames
```

Each is a `Figure` of `restyle.py`, which does the rest for all of them.
The steps below are Konrad's; Mechthild's are the same with `cut` 0 (her
head kept), and the bonnet placing the braid from behind (`face` per
direction). Her head is the *standing* frame's in every frame (`lead`, the
rows down to the neck), placed at the shift her own has: the image model
drew Lucia's face a little differently in each walking frame (from the side
a pale strip like a second eye, a thicker edge to the head), which flickers
in the walk. Under it her own chin's outline is hidden where it reaches
lower (`nape_hides`). Konrad's drawn head does the same by construction.
Wherever the new head and the old body do not quite meet, the see-through
cells left between them (a chin a row short of the collar, a braid a cell off
the back) are inked (`restyle.gaps`, from `GAP_ABOVE` rows above where the
head ends down to `GAP_BELOW` under the lowest drawn row).

It works on the figure as the small pixel art it is meant to be, not on the
noisy 208 x 336 picture the image model gave:

1. `pixel_grid.py` reduces every frame to its grid of 4 x 4 logical pixels
   (52 x 84 cells; the grid's phase is found per frame), and each cell is
   matched to Bartholomew's palette of named colours (`BART`, one character
   per colour, by material).
2. The body is recoloured by a lookup (`BODY`), the dark greys by place
   (`BELT` in the middle, `BOOTS` below the coat), and the coat's last
   `HEM_ROWS` cells per column become a hem band (`HEM`).
3. The head is drawn by hand: `heads/konrad/front.txt`, `left.txt`, `back.txt`,
   one character per logical pixel (`HEAD` the colours: `D d h g G y` the
   ginger hair from ink to highlight, `1 2 3` skin, `w v b` eyes, `4 5 6`
   the ears' shading, `k o n` inks, `M` a mouth, `c` the collar in the chin's shadow). Above the row `CUT[dir]`
   a `.` clears Bartholomew's head; below it a `.` keeps the body, so the
   whiskers may hang over the collar. Each frame pastes it at the shift
   Bartholomew's face has there, so it bobs with his walk.
   Just under the cut, his neck and dark nape hair are hidden too
   (`NAPE_ROWS`), and any loose bit of `SPECK` cells or fewer is dropped,
   so nothing of him is left floating beside the new head.
4. The grid is scaled back up x4 at the frame's phase. Right is left
   mirrored, as in his frames.

To change a pixel, edit the text file and run it again. For another variant:

1. Fit a palette over the source's frames (`pixel_grid.fit_palette`, k = 24),
   print a standing frame of each direction as characters, and name the
   colours by material (`LUCIA` in `mechthild.py`). Where one colour means
   two things, tell them apart by place (rows) or by what is round them
   (`restyle.neighbours`).
2. Write its `recolour(chars, direction)`, and draw its heads in
   `heads/<name>/` (a file of one row of dots draws nothing).
3. Make it a `Figure` and call `restyle.main`; preview the sheet, look at
   it zoomed, fix, then write it and its `npc.json`.
