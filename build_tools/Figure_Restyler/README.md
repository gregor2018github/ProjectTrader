# Figure Restyler

Makes a new townsperson out of an existing one's frames by code, no image
model: the walk stays exactly the original's, the looks change.

`konrad.py` turns Bartholomew (`middling_bartholomew`) into Konrad
(`middling_konrad`):

```bash
python build_tools/Figure_Restyler/konrad.py --preview out.png   # contact sheet only
python build_tools/Figure_Restyler/konrad.py                     # writes the 28 frames
```

It works on the figure as the small pixel art it is meant to be, not on the
noisy 208 x 336 picture the image model gave:

1. `pixel_grid.py` reduces every frame to its grid of 4 x 4 logical pixels
   (52 x 84 cells; the grid's phase is found per frame), and each cell is
   matched to Bartholomew's palette of named colours (`BART`, one character
   per colour, by material).
2. The body is recoloured by a lookup (`BODY`), the dark greys by place
   (`BELT` in the middle, `BOOTS` below the coat), and the coat's last
   `HEM_ROWS` cells per column become a hem band (`HEM`).
3. The head is drawn by hand: `heads/front.txt`, `left.txt`, `back.txt`,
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

To change a pixel, edit the text file and run it again. For another variant,
copy `konrad.py` and the `heads/` folder, change `BODY`, `BELT`, `BOOTS`,
`HEM` and the heads. A source figure other than Bartholomew needs its own
named palette: fit one with `pixel_grid.fit_palette` over its frames, look
at it, and name the colours by material.
