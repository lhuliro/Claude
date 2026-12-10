"""Shared page geometry for the printable doodle sheet and the photo cutter (all in mm)."""
PAGE_W, PAGE_H = 210.0, 297.0          # A4 portrait
COLS, ROWS = 3, 5                       # 15 boxes a page
SQUARE = 7.0                            # solid black corner squares
SQUARE_MARGIN = 8.0                     # distance from page edge to the square's outer edge
GRID_X0, GRID_X1 = 15.0, 195.0          # grid area
GRID_Y0, GRID_Y1 = 36.0, 282.0
BOX_INSET = 1.5                         # gap between neighbouring boxes
LABEL_GREY = (0.72, 0.72, 0.72)         # light enough that the cutter ignores it
WORDS_GREY = (0.78, 0.78, 0.78)
BORDER_GREY = (0.82, 0.82, 0.82)
PER_PAGE = COLS * ROWS


def square_centers():
    """Centres of the four corner squares: tl, tr, br, bl (mm, y down)."""
    c = SQUARE_MARGIN + SQUARE / 2
    return [(c, c), (PAGE_W - c, c), (PAGE_W - c, PAGE_H - c), (c, PAGE_H - c)]


def box_rect(index):
    """(x, y, w, h) in mm, y down, for box 0..14 on a page (row-major)."""
    col, row = index % COLS, index // COLS
    cw = (GRID_X1 - GRID_X0) / COLS
    ch = (GRID_Y1 - GRID_Y0) / ROWS
    return (GRID_X0 + col * cw + BOX_INSET, GRID_Y0 + row * ch + BOX_INSET,
            cw - 2 * BOX_INSET, ch - 2 * BOX_INSET)
