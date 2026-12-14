#!/usr/bin/env python3
import curses, math, random, time

SH = 15
SOLID = ("#", "B", "?", "-", "P")
PATTERNS = [
    [
        "                ?   B?B?B                         ?                     B?B                         ",
        "                                       BB                                                           ",
        "                        T                                      T                                    ",
        "        ?      BBB     ###?##                   ####          ###                ##                 ",
        "                                                                                ###                 ",
        "                                                                                ####                ",
        "               PP             PP               PP         PP                    #####               ",
        "               PP      G      PP        G      PP         PP                    ######              ",
        "######################################   #############   ###############################################",
        "######################################   #############   ###############################################",
    ],
    [
        "  ~                                                                                                 ",
        "                      ?     B?B                             ?                                       ",
        "                                         BBB                                   BB                   ",
        "             T                                           T                                          ",
        "     B?B              #####       ?                   ####          B?B        ###                  ",
        "                                                                               ####                 ",
        "             PP                     PP                        PP               #####                ",
        "             PP         G           PP          G             PP               ######               ",
        "######################################    #############    ###########################################",
        "######################################    #############    ###########################################",
    ],
    [
        "                                                         ~                                          ",
        "               ?       ?        B?B?B                                  ?       B?B                  ",
        "                                                  BB                                                ",
        "                                 T                                              T                   ",
        "         ###          BBB       ###?##       ?               #####      BBB     ###                 ",
        "                                                                                ####                ",
        "              PP                               PP                      PP       #####               ",
        "              PP        G                      PP         G            PP       ######              ",
        "######################################    #############    ###########################################",
        "######################################    #############    ###########################################",
    ],
]

def build_stage(repeats=15):
    top_sky = [" " * (repeats * 100) for _ in range(5)]
    rows = [[] for _ in range(10)]
    for i in range(repeats):
        pat = PATTERNS[i % len(PATTERNS)]
        for r in range(10):
            line = list(pat[r])
            # Keep enemy density low across the 15x run
            if i % 3 != 0:
                line = [" " if ch == "~" else ch for ch in line]
            if i % 2 != 0:
                line = [" " if ch == "T" else ch for ch in line]
            rows[r].extend(line)
    # Add finish flagpole near the end
    end_x = len(rows[0]) - 5
    top_sky[1] = top_sky[1][:end_x] + "|" + top_sky[1][end_x + 1:]
    top_sky[2] = top_sky[2][:end_x - 1] + "/ \\" + top_sky[2][end_x + 2:]
    for r in range(3, 5):
        top_sky[r] = top_sky[r][:end_x] + "|" + top_sky[r][end_x + 1:]
    for r in range(10):
        rows[r][end_x] = "|"
    return top_sky + ["".join(r) for r in rows]

STAGE = build_stage(15)
SW = len(STAGE[0])

def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)      # Mario / Goomba / Fireball / Low energy
    curses.init_pair(2, curses.COLOR_YELLOW, -1)   # ? Blocks / Coins / Sky flyer / Mid energy
    curses.init_pair(3, curses.COLOR_WHITE, -1)    # Flagpole / Small Mario
    curses.init_pair(4, curses.COLOR_BLUE, -1)     # Sky accents
    curses.init_pair(5, curses.COLOR_GREEN, -1)    # Ground / Pipes / Turtles / Full energy
    curses.init_pair(6, curses.COLOR_MAGENTA, -1)  # Bricks / Mushroom

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    init_colors()

    def reset():
        grid = [list(row) for row in STAGE]
        walkers, turtles, flyers = [], [], []
        for y in range(SH):
            for x in range(SW):
                ch = grid[y][x]
                if ch == "G":
                    grid[y][x] = " "
                    walkers.append({"x": float(x), "y": float(y), "vx": -0.12, "alive": True})
                elif ch == "T":
                    grid[y][x] = " "
                    turtles.append({"x": float(x), "y": float(y), "vx": -0.11, "alive": True, "hit_cd": 0})
                elif ch == "~":
                    grid[y][x] = " "
                    flyers.append({"x": float(x), "by": float(y), "y": float(y), "vx": -0.12, "ph": float(x), "alive": True})
        return {
            "x": 2.0, "y": float(SH - 2), "vx": 0.0, "vy": 0.0, "dir": 1,
            "on_ground": False, "big": False, "coins": 0, "score": 0, "lives": 3,
            "energy": 100, "cam_x": 0.0, "grid": grid, "walkers": walkers, "turtles": turtles,
            "flyers": flyers, "items": [], "fireballs": [], "fire_cd": 0,
            "bullet": None, "bullet_cd": 60,
            "paused": False, "over": False, "win": False, "tick": 0
        }

    s = reset()
    GRAV, JUMP_V, MOVE_ACC, MAX_VX = 0.085, -0.92, 0.14, 0.52

    def tile_at(gx, gy):
        ix, iy = int(math.floor(gx)), int(math.floor(gy))
        if ix < 0 or ix >= SW:
            return "#"
        if iy < 0 or iy >= SH:
            return " "
        return s["grid"][iy][ix]

    def is_solid(gx, gy):
        return tile_at(gx, gy) in SOLID

    def body_blocked_x(nx, y_val, is_big):
        foot_row = int(math.floor(y_val)) - 1
        top_row = int(math.floor(y_val - (1.8 if is_big else 0.9)))
        for r in range(top_row, foot_row + 1):
            if is_solid(nx, r + 0.5):
                return True
        return False

    def lose_life():
        s["big"] = False
        s["lives"] -= 1
        if s["lives"] <= 0:
            s["lives"] = 0
            s["energy"] = 0
            s["over"] = True
        else:
            s["energy"] = 100
            s["x"], s["y"], s["vx"], s["vy"] = 2.0, float(SH - 3), 0.0, 0.0

    def apply_energy_loss(amt):
        s["energy"] -= amt
        if s["energy"] <= 0:
            lose_life()

    while True:
        t0 = time.time()
        sh, sw = stdscr.getmaxyx()
        vh = sh - 2

        k = stdscr.getch()
        while k != -1:
            if k in (ord("q"), ord("Q")):
                return
            if k in (ord("p"), ord("P")) and not s["over"]:
                s["paused"] = not s["paused"]
            if s["over"] and k in (ord("r"), ord("R"), ord(" ")):
                s = reset()
            elif not s["paused"] and not s["over"]:
                if k in (curses.KEY_LEFT, ord("a"), ord("A")):
                    s["dir"] = -1
                    s["vx"] = max(-MAX_VX, s["vx"] - MOVE_ACC * 2.2)
                elif k in (curses.KEY_RIGHT, ord("d"), ord("D")):
                    s["dir"] = 1
                    s["vx"] = min(MAX_VX, s["vx"] + MOVE_ACC * 2.2)
                elif k in (curses.KEY_UP, ord("w"), ord("W"), ord(" ")) and s["on_ground"]:
                    s["vy"] = JUMP_V
                    s["on_ground"] = False
                elif k in (ord("f"), ord("F"), ord("k"), ord("K")):
                    if s["big"] and s["fire_cd"] <= 0 and len(s["fireballs"]) < 4:
                        s["fireballs"].append({
                            "x": s["x"] + s["dir"] * 0.7,
                            "y": s["y"] - 0.8,
                            "vx": s["dir"] * 0.85,
                            "vy": -0.15,
                        })
                        s["fire_cd"] = 7
            k = stdscr.getch()

        if not s["paused"] and not s["over"]:
            s["tick"] += 1
            if s["fire_cd"] > 0:
                s["fire_cd"] -= 1

            s["vx"] *= 0.76
            if abs(s["vx"]) < 0.02:
                s["vx"] = 0.0

            nx = max(0.2, min(SW - 1.2, s["x"] + s["vx"]))
            if not body_blocked_x(nx, s["y"], s["big"]):
                s["x"] = nx
            else:
                s["vx"] = 0.0

            s["vy"] = min(1.05, s["vy"] + GRAV)
            ny = s["y"] + s["vy"]
            if s["vy"] >= 0:
                if is_solid(s["x"], ny):
                    s["y"] = float(int(math.floor(ny)))
                    s["vy"] = 0.0
                    s["on_ground"] = True
                else:
                    s["y"] = ny
                    s["on_ground"] = False
            else:
                head_y = ny - (1.8 if s["big"] else 0.9)
                ix, iy = int(math.floor(s["x"])), int(math.floor(head_y))
                if 0 <= ix < SW and 0 <= iy < SH and s["grid"][iy][ix] in SOLID:
                    t = s["grid"][iy][ix]
                    if t == "?":
                        s["grid"][iy][ix] = "-"
                        s["coins"] += 1
                        s["score"] += 200
                        if s["coins"] % 2 == 0 and iy > 1:
                            s["items"].append({"x": float(ix), "y": float(iy), "vx": 0.16, "vy": -0.25})
                    elif t == "B" and s["big"]:
                        s["grid"][iy][ix] = " "
                        s["score"] += 50
                    s["vy"] = 0.12
                else:
                    s["y"] = ny
                    s["on_ground"] = False

            if s["bullet"] is None:
                if s["bullet_cd"] > 0:
                    s["bullet_cd"] -= 1
                else:
                    view_right = min(float(SW - 2), s["cam_x"] + sw - 3)
                    spawn_x = max(s["x"] + 8.0, view_right)
                    spawn_y = float(random.randint(3, SH - 4))
                    if spawn_x < SW - 1:
                        s["bullet"] = {"x": spawn_x, "y": spawn_y, "vx": -0.18}
            else:
                b = s["bullet"]
                b["x"] += b["vx"]
                if b["x"] < max(0.0, s["cam_x"] - 2.0):
                    s["bullet"] = None
                    s["bullet_cd"] = random.randint(55, 95)
                else:
                    py_mid = s["y"] - (0.9 if s["big"] else 0.45)
                    if abs(b["x"] - s["x"]) < 0.9 and abs(b["y"] - py_mid) < (1.0 if s["big"] else 0.65):
                        s["bullet"] = None
                        s["bullet_cd"] = random.randint(65, 105)
                        apply_energy_loss(25)

            for fb in s["fireballs"][:]:
                fb["vy"] = min(0.7, fb["vy"] + GRAV * 0.8)
                fb_nx = fb["x"] + fb["vx"]
                if is_solid(fb_nx, fb["y"]):
                    s["fireballs"].remove(fb)
                    continue
                fb["x"] = fb_nx
                fb_ny = fb["y"] + fb["vy"]
                if is_solid(fb["x"], fb_ny):
                    fb["y"] = float(int(math.floor(fb_ny))) - 0.1
                    fb["vy"] = -0.45
                else:
                    fb["y"] = fb_ny
                if fb["x"] < 0 or fb["x"] >= SW or fb["y"] >= SH:
                    s["fireballs"].remove(fb)
                    continue
                hit_any = False
                for e in s["walkers"] + s["turtles"] + s["flyers"]:
                    if e["alive"] and abs(fb["x"] - e["x"]) < 1.1 and abs(fb["y"] - (e["y"] - 0.5)) < 1.1:
                        e["alive"] = False
                        s["score"] += 200
                        hit_any = True
                        break
                if hit_any and fb in s["fireballs"]:
                    s["fireballs"].remove(fb)

            for it in s["items"][:]:
                it["vy"] = min(0.85, it["vy"] + GRAV)
                ix_n = it["x"] + it["vx"]
                if body_blocked_x(ix_n, it["y"], False):
                    it["vx"] *= -1
                else:
                    it["x"] = ix_n
                iy_n = it["y"] + it["vy"]
                if is_solid(it["x"], iy_n):
                    it["y"] = float(int(math.floor(iy_n)))
                    it["vy"] = 0.0
                else:
                    it["y"] = iy_n
                if abs(it["x"] - s["x"]) < 1.1 and abs(it["y"] - s["y"]) < 1.2:
                    s["big"] = True
                    s["energy"] = min(100, s["energy"] + 25)
                    s["score"] += 500
                    s["items"].remove(it)
                elif it["y"] > SH + 2:
                    s["items"].remove(it)

            for e in s["walkers"]:
                if not e["alive"] or abs(e["x"] - s["x"]) > sw + 20:
                    continue
                ex_n = e["x"] + e["vx"]
                if body_blocked_x(ex_n, e["y"], False) or not is_solid(ex_n, e["y"] + 0.1):
                    e["vx"] *= -1
                else:
                    e["x"] = ex_n
                if abs(e["x"] - s["x"]) < 1.0 and abs(e["y"] - s["y"]) < 0.9:
                    if s["vy"] > 0 and s["y"] <= e["y"] + 0.25:
                        e["alive"] = False
                        s["vy"] = -0.65
                        s["score"] += 150
                    else:
                        e["alive"] = False
                        apply_energy_loss(30)

            for t_obj in s["turtles"]:
                if not t_obj["alive"] or abs(t_obj["x"] - s["x"]) > sw + 20:
                    continue
                if t_obj["hit_cd"] > 0:
                    t_obj["hit_cd"] -= 1
                ex_n = t_obj["x"] + t_obj["vx"]
                hit_left = body_blocked_x(ex_n - 0.35, t_obj["y"], False)
                hit_right = body_blocked_x(ex_n + 0.35, t_obj["y"], False)
                if hit_left or hit_right or ex_n < 1.0 or ex_n > SW - 2.0:
                    t_obj["vx"] *= -1
                else:
                    t_obj["x"] = ex_n
                if abs(t_obj["x"] - s["x"]) < 1.0 and abs(t_obj["y"] - s["y"]) < 0.9:
                    if t_obj["hit_cd"] <= 0:
                        t_obj["hit_cd"] = 22
                        apply_energy_loss(20)

            for f in s["flyers"]:
                if not f["alive"] or abs(f["x"] - s["x"]) > sw + 20:
                    continue
                f["ph"] += 0.12
                fx_n = f["x"] + f["vx"]
                if fx_n < 2.0 or fx_n > SW - 12.0 or body_blocked_x(fx_n, f["y"], False):
                    f["vx"] *= -1
                else:
                    f["x"] = fx_n
                fy_n = max(1.5, min(float(SH - 6), f["by"] + math.sin(f["ph"]) * 1.1))
                if not is_solid(f["x"], fy_n):
                    f["y"] = fy_n
                if abs(f["x"] - s["x"]) < 1.1 and abs(f["y"] - (s["y"] - 0.5)) < 1.1:
                    if s["vy"] > 0 and s["y"] <= f["y"] + 0.35:
                        f["alive"] = False
                        s["vy"] = -0.65
                        s["score"] += 200
                    else:
                        f["alive"] = False
                        apply_energy_loss(30)

            if s["y"] >= SH:
                lose_life()
            elif s["x"] >= SW - 4:
                s["score"] += 1000
                s["over"] = s["win"] = True

            target_cam = max(0.0, min(float(SW - sw + 1), s["x"] - sw * 0.35))
            s["cam_x"] += (target_cam - s["cam_x"]) * 0.25

        # --- RENDER ---
        stdscr.erase()
        cx0 = int(s["cam_x"])
        y_off = max(1, (vh - SH) // 2)

        for sy in range(SH):
            ry = y_off + sy
            if ry >= vh:
                break
            for sx in range(sw - 1):
                mx = cx0 + sx
                if mx >= SW:
                    break
                ch = s["grid"][sy][mx]
                try:
                    if ch == "#":
                        if sy == SH - 2 and mx < SW - 45:
                            stdscr.addch(ry, sx, "▀", curses.color_pair(5) | curses.A_BOLD)
                        else:
                            stdscr.addch(ry, sx, "█", curses.color_pair(1) | curses.A_DIM)
                    elif ch == "P":
                        stdscr.addch(ry, sx, "█", curses.color_pair(5) | curses.A_BOLD)
                    elif ch == "B":
                        stdscr.addch(ry, sx, "#", curses.color_pair(6) | curses.A_BOLD)
                    elif ch == "?":
                        col = curses.color_pair(2) | (curses.A_BOLD if (s["tick"] // 8) % 2 else curses.A_DIM)
                        stdscr.addch(ry, sx, "?", col)
                    elif ch == "-":
                        stdscr.addch(ry, sx, "=", curses.color_pair(2) | curses.A_DIM)
                    elif ch in ("|", "/", "\\"):
                        stdscr.addch(ry, sx, ch, curses.color_pair(5 if ch == "|" else 2) | curses.A_BOLD)
                except curses.error:
                    pass

        for it in s["items"]:
            sx = int(it["x"]) - cx0
            sy = y_off + int(math.floor(it["y"])) - 1
            if 0 <= sx < sw - 1 and 0 <= sy < vh:
                try: stdscr.addch(sy, sx, "M", curses.color_pair(6) | curses.A_BOLD)
                except curses.error: pass

        for fb in s["fireballs"]:
            sx = int(fb["x"]) - cx0
            sy = y_off + int(math.floor(fb["y"]))
            if 0 <= sx < sw - 1 and 0 <= sy < vh:
                try: stdscr.addch(sy, sx, "*", curses.color_pair(1) | curses.A_BOLD)
                except curses.error: pass

        if s["bullet"] is not None:
            bx = int(s["bullet"]["x"]) - cx0
            by = y_off + int(math.floor(s["bullet"]["y"]))
            if 0 <= bx < sw - 1 and 0 <= by < vh:
                try: stdscr.addch(by, bx, "€", curses.color_pair(3) | curses.A_BOLD)
                except curses.error: pass

        for e in s["walkers"]:
            if e["alive"]:
                sx = int(e["x"]) - cx0
                sy = y_off + int(math.floor(e["y"])) - 1
                if 0 <= sx < sw - 1 and 0 <= sy < vh:
                    try: stdscr.addch(sy, sx, "G", curses.color_pair(1) | curses.A_BOLD)
                    except curses.error: pass

        for t_obj in s["turtles"]:
            if t_obj["alive"]:
                sx = int(t_obj["x"]) - cx0
                sy = y_off + int(math.floor(t_obj["y"])) - 1
                if 0 <= sx < sw - 1 and 0 <= sy < vh:
                    try: stdscr.addch(sy, sx, "¥", curses.color_pair(5) | curses.A_BOLD)
                    except curses.error: pass


            for f in s["flyers"]:
                if not f["alive"] or abs(f["x"] - s["x"]) > sw + 20:
                    continue
                f["ph"] += 0.12
                fx_n = f["x"] + f["vx"]
                if fx_n < 2.0 or fx_n > SW - 12.0 or body_blocked_x(fx_n, f["y"], False):
                    f["vx"] *= -1
                else:
                    f["x"] = fx_n
                fy_n = max(1.5, min(float(SH - 6), f["by"] + math.sin(f["ph"]) * 1.1))
                if not is_solid(f["x"], fy_n):
                    f["y"] = fy_n
                if abs(f["x"] - s["x"]) < 1.1 and abs(f["y"] - (s["y"] - 0.5)) < 1.1:
                    if s["vy"] > 0 and s["y"] <= f["y"] + 0.35:
                        f["alive"] = False
                        s["vy"] = -0.65
                        s["score"] += 200
                    else:
                        f["alive"] = False
                        apply_energy_loss(30)

            if s["y"] >= SH:
                lose_life()
            elif s["x"] >= SW - 4:
                s["score"] += 1000
                s["over"] = s["win"] = True

            target_cam = max(0.0, min(float(SW - sw + 1), s["x"] - sw * 0.35))
            s["cam_x"] += (target_cam - s["cam_x"]) * 0.25

        # --- RENDER ---
        stdscr.erase()
        cx0 = int(s["cam_x"])
        y_off = max(1, (vh - SH) // 2)

        for sy in range(SH):
            ry = y_off + sy
            if ry >= vh:
                break
            for sx in range(sw - 1):
                mx = cx0 + sx
                if mx >= SW:
                    break
                ch = s["grid"][sy][mx]
                try:
                    if ch == "#":
                        if sy == SH - 2 and mx < SW - 45:
                            stdscr.addch(ry, sx, "▀", curses.color_pair(5) | curses.A_BOLD)
                        else:
                            stdscr.addch(ry, sx, "█", curses.color_pair(1) | curses.A_DIM)
                    elif ch == "P":
                        stdscr.addch(ry, sx, "█", curses.color_pair(5) | curses.A_BOLD)
                    elif ch == "B":
                        stdscr.addch(ry, sx, "#", curses.color_pair(6) | curses.A_BOLD)
                    elif ch == "?":
                        col = curses.color_pair(2) | (curses.A_BOLD if (s["tick"] // 8) % 2 else curses.A_DIM)
                        stdscr.addch(ry, sx, "?", col)
                    elif ch == "-":
                        stdscr.addch(ry, sx, "=", curses.color_pair(2) | curses.A_DIM)
                    elif ch in ("|", "/", "\\"):
                        stdscr.addch(ry, sx, ch, curses.color_pair(5 if ch == "|" else 2) | curses.A_BOLD)
                except curses.error:
                    pass

        for it in s["items"]:
            sx = int(it["x"]) - cx0
            sy = y_off + int(math.floor(it["y"])) - 1
            if 0 <= sx < sw - 1 and 0 <= sy < vh:
                try: stdscr.addch(sy, sx, "M", curses.color_pair(6) | curses.A_BOLD)
                except curses.error: pass

        for fb in s["fireballs"]:
            sx = int(fb["x"]) - cx0
            sy = y_off + int(math.floor(fb["y"]))
            if 0 <= sx < sw - 1 and 0 <= sy < vh:
                try: stdscr.addch(sy, sx, "*", curses.color_pair(1) | curses.A_BOLD)
                except curses.error: pass

        if s["bullet"] is not None:
            bx = int(s["bullet"]["x"]) - cx0
            by = y_off + int(math.floor(s["bullet"]["y"]))
            if 0 <= bx < sw - 1 and 0 <= by < vh:
                try: stdscr.addch(by, bx, "€", curses.color_pair(3) | curses.A_BOLD)
                except curses.error: pass

        for e in s["walkers"]:
            if e["alive"]:
                sx = int(e["x"]) - cx0
                sy = y_off + int(math.floor(e["y"])) - 1
                if 0 <= sx < sw - 1 and 0 <= sy < vh:
                    try: stdscr.addch(sy, sx, "G", curses.color_pair(1) | curses.A_BOLD)
                    except curses.error: pass

        for t_obj in s["turtles"]:
            if t_obj["alive"]:
                sx = int(t_obj["x"]) - cx0
                sy = y_off + int(math.floor(t_obj["y"])) - 1
                if 0 <= sx < sw - 1 and 0 <= sy < vh:
                    try: stdscr.addch(sy, sx, "¥", curses.color_pair(5) | curses.A_BOLD)
                    except curses.error: pass

        for f in s["flyers"]:
            if f["alive"]:
                sx = int(f["x"]) - cx0
                sy = y_off + int(math.floor(f["y"])) - 1
                if 0 <= sx < sw - 1 and 0 <= sy < vh:
                    try: stdscr.addch(sy, sx, "~", curses.color_pair(2) | curses.A_BOLD)
                    except curses.error: pass

        px_s = int(s["x"]) - cx0
        foot_sy = y_off + int(math.floor(s["y"])) - 1
        if 0 <= px_s < sw - 1:
            try:
                if s["big"] and 0 <= foot_sy - 1 < vh:
                    stdscr.addch(foot_sy - 1, px_s, "O", curses.color_pair(1) | curses.A_BOLD)
                if 0 <= foot_sy < vh:
                    stdscr.addch(foot_sy, px_s, "@", curses.color_pair(1 if s["big"] else 3) | curses.A_BOLD)
            except curses.error:
                pass

        clamped_e = max(0, min(100, s["energy"]))
        bar_len = 10
        filled = int(round((clamped_e / 100.0) * bar_len))
        dist_pct = min(100, int((s["x"] / max(1, SW - 4)) * 100))
        ebar = f"ENG [{'█' * filled}{'░' * (bar_len - filled)}] {clamped_e:3d}% | LIVES:{s['lives']} | GOAL:{dist_pct:2d}%"
        ecol = curses.color_pair(5 if clamped_e > 50 else (2 if clamped_e > 25 else 1)) | curses.A_BOLD
        try:
            stdscr.addstr(0, 1, ebar[: max(0, sw - 2)], ecol)
        except curses.error:
            pass

        fire_tag = "FIRE[F/K]" if s["big"] else "SML"
        hud = f" SCORE:{s['score']:05d} | COINS:{s['coins']:02d} | {fire_tag} | [A/D/L/R]Move [W/Up/Spc]Jump [P]Pause [Q]Quit "
        try:
            stdscr.addstr(sh - 1, 0, hud[: sw - 1].ljust(sw - 1), curses.color_pair(2) | curses.A_BOLD)
        except curses.error:
            pass

        if s["paused"] or s["over"]:
            msg = "PAUSED - PRESS P" if s["paused"] else ("COURSE CLEAR! [R]estart [Q]uit" if s["win"] else "GAME OVER! [R]estart [Q]uit")
            try:
                stdscr.addstr(max(1, vh // 2), max(0, (sw - len(msg)) // 2), msg, curses.color_pair(2) | curses.A_BOLD)
            except curses.error:
                pass

        stdscr.refresh()
        dt = time.time() - t0
        if dt < 0.033:
            time.sleep(0.033 - dt)

if __name__ == "__main__":
    curses.wrapper(main)

