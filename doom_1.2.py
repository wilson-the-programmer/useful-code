

"""
MOVEMENT & ROTATION

  Up Arrow / f / F       : Move forward
  Down Arrow / b / B     : Move backward
  Left Arrow / a / A     : Rotate left (counter-clockwise) in place
  Right Arrow / s / S    : Rotate right (clockwise) in place

COMBAT & INTERACTION

  Space / k / K          : Shoot
  e / E / o / O          : Open / close door in front of you

SYSTEM

  p / P                  : Pause / resume (shows map while paused)
  r / R / Space          : Restart after win or death
  q / Q                  : Quit game

"""


"""
Here is the updated compact doom.py with food (F) and water (W) pickups alongside health (H) and ammo (A), plus A to rotate counter-clockwise and S to rotate clockwise in place.
​What's Added
​Rotate in Place (A / S): Press A to turn counter-clockwise (left) and S to turn clockwise (right) without stepping forward or backward, alongside your Left/Right arrow keys.
​Food & Water Pickups:
​F (Food): Restores +20 HP and gives a quick stamina/morale score boost (+15 pts).
​W (Water): Restores +15 HP and clears combat hurt/stagger state while granting +15 pts.
​H (Medkit): Restores +30 HP.
​A (Ammo): Adds +18 rounds.



"""








#!/usr/bin/env python3
import curses, math, random, time

MAP = [
    "################################",
    "#.......#........#.............#",
    "#..###..#..####..#..#######....#",
    "#..#........#.........#...#....#",
    "#..#.######.#..######.#...#....#",
    "#...........#.........#........#",
    "#####..###..#######D###..#######",
    "#.......#.............#........#",
    "#..###..#..######.....#..###...#",
    "#..#.......#....#.........##...#",
    "#..#######.#....#####..#######.#",
    "#..........#...................#",
    "#.######...#######D######..###.#",
    "#.#....#................#......#",
    "#.#....#####..#####.....#..###.#",
    "#.........#...#................#",
    "#####..####...#####..####..#####",
    "#................#.............#",
    "#..####...####...#...####......#",
    "#..#........#........#.........#",
    "#...........#..................#",
    "#.######....#####....######....#",
    "#..............................#",
    "#..........#...........#.......#",
    "################################",
]
MW, MH = len(MAP[0]), len(MAP)

CREATURES = {
    "imp":   {"hp": 2, "spd": 0.032, "rng": 6.5, "cd": 42, "dmg": (3, 6),   "art": [" <I> ", "/| |\\", " / \\ "], "col": 2},
    "demon": {"hp": 3, "spd": 0.055, "rng": 7.5, "cd": 24, "dmg": (5, 9),   "art": [" (D) ", "/###\\", " / \\ "], "col": 1},
    "caco":  {"hp": 4, "spd": 0.035, "rng": 7.0, "cd": 36, "dmg": (5, 10),  "art": [" {C} ", "(###)", "  v  "], "col": 2},
    "baron": {"hp": 7, "spd": 0.028, "rng": 8.0, "cd": 34, "dmg": (7, 12),  "art": [" [B] ", "/###\\", "/ L \\"], "col": 1},
}

ITEMS = {
    "H": {"art": ["[+]", "HP "], "col": 5},
    "A": {"art": ["[A]", "AMO"], "col": 2},
    "F": {"art": ["(F)", "FOD"], "col": 2},
    "W": {"art": ["~W~", "H2O"], "col": 6},
}

def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)      # Brown/tan (dimmed) / Enemies
    curses.init_pair(2, curses.COLOR_YELLOW, -1)   # Beige / Muzzle / Imps / Doors / Food
    curses.init_pair(3, curses.COLOR_WHITE, -1)    # Grey (dimmed) / Gun
    curses.init_pair(4, curses.COLOR_BLUE, -1)     # Dark blue walls / Ceiling
    curses.init_pair(5, curses.COLOR_GREEN, -1)    # Floor / Health
    curses.init_pair(6, curses.COLOR_CYAN, -1)     # HUD / Map / Water

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    init_colors()

    def reset():
        open_doors = set()
        spawns = [
            ("imp", 7.5, 2.5), ("imp", 15.5, 3.5), ("demon", 22.5, 4.5),
            ("imp", 28.5, 3.5), ("demon", 6.5, 11.5), ("caco", 16.5, 9.5),
            ("imp", 25.5, 9.5), ("demon", 12.5, 15.5), ("caco", 21.5, 15.5),
            ("imp", 5.5, 19.5), ("demon", 15.5, 20.5), ("baron", 26.5, 20.5),
            ("imp", 9.5, 23.5), ("caco", 23.5, 23.5),
        ]
        enemies = [
            {"kind": k, "x": x, "y": y, "hp": CREATURES[k]["hp"], "cd": random.randint(15, 35)}
            for k, x, y in spawns
        ]
        items = [
            {"x": 2.5, "y": 5.5, "t": "F"}, {"x": 14.5, "y": 5.5, "t": "A"},
            {"x": 27.5, "y": 7.5, "t": "W"}, {"x": 9.5, "y": 11.5, "t": "H"},
            {"x": 22.5, "y": 11.5, "t": "F"}, {"x": 4.5, "y": 15.5, "t": "A"},
            {"x": 18.5, "y": 17.5, "t": "W"}, {"x": 29.5, "y": 19.5, "t": "H"},
            {"x": 14.5, "y": 23.5, "t": "F"}, {"x": 28.5, "y": 23.5, "t": "W"},
        ]
        return {
            "px": 1.6, "py": 1.6, "pa": 0.35,
            "hp": 150, "ammo": 55, "score": 0, "kills": 0, "total": len(enemies),
            "flash": 0, "hurt": 0, "bob": 0.0,
            "paused": False, "over": False, "win": False,
            "doors": open_doors, "enemies": enemies, "items": items
        }

    s = reset()
    FOV = math.pi / 3.0

    def cell_at(x, y):
        ix, iy = int(x), int(y)
        if ix < 0 or iy < 0 or ix >= MW or iy >= MH:
            return "#"
        return MAP[iy][ix]

    def blocked(x, y):
        c = cell_at(x, y)
        if c == "#":
            return True
        if c == "D" and (int(x), int(y)) not in s["doors"]:
            return True
        return False

    def toggle_door():
        for step in (0.7, 1.3, 1.9):
            tx = int(s["px"] + math.cos(s["pa"]) * step)
            ty = int(s["py"] + math.sin(s["pa"]) * step)
            if 0 <= tx < MW and 0 <= ty < MH and MAP[ty][tx] == "D":
                pos = (tx, ty)
                if pos in s["doors"]:
                    if int(s["px"]) != tx or int(s["py"]) != ty:
                        s["doors"].remove(pos)
                else:
                    s["doors"].add(pos)
                return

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
                spd, rot = 0.25, 0.15
                nx, ny = s["px"], s["py"]
                moved = False
                if k in (curses.KEY_UP, ord("f"), ord("F")):
                    nx += math.cos(s["pa"]) * spd
                    ny += math.sin(s["pa"]) * spd
                    moved = True
                elif k in (curses.KEY_DOWN, ord("b"), ord("B")):
                    nx -= math.cos(s["pa"]) * spd
                    ny -= math.sin(s["pa"]) * spd
                    moved = True
                elif k in (curses.KEY_LEFT, ord("a"), ord("A")):
                    s["pa"] -= rot
                elif k in (curses.KEY_RIGHT, ord("s"), ord("S")):
                    s["pa"] += rot
                elif k in (ord("e"), ord("E"), ord("o"), ord("O")):
                    toggle_door()
                elif k in (ord(" "), ord("k"), ord("K")) and s["ammo"] > 0 and s["flash"] == 0:
                    s["ammo"] -= 1
                    s["flash"] = 3
                    best_e, best_d = None, 99.0
                    for e in s["enemies"]:
                        if e["hp"] <= 0:
                            continue
                        dx, dy = e["x"] - s["px"], e["y"] - s["py"]
                        dist = math.hypot(dx, dy)
                        ang = (math.atan2(dy, dx) - s["pa"] + math.pi) % (2 * math.pi) - math.pi
                        if abs(ang) < 0.17 and dist < best_d:
                            occluded = any(
                                blocked(s["px"] + math.cos(s["pa"]) * (st / 4.0),
                                        s["py"] + math.sin(s["pa"]) * (st / 4.0))
                                for st in range(1, int(dist * 4))
                            )
                            if not occluded:
                                best_e, best_d = e, dist
                    if best_e:
                        best_e["hp"] -= 1
                        if best_e["hp"] <= 0:
                            s["kills"] += 1
                            s["score"] += 100
                if moved:
                    if not blocked(nx, s["py"]): s["px"] = nx
                    if not blocked(s["px"], ny): s["py"] = ny
                    s["bob"] += 0.6
            k = stdscr.getch()

        if not s["paused"] and not s["over"]:
            if s["flash"] > 0: s["flash"] -= 1
            if s["hurt"] > 0: s["hurt"] -= 1

            for it in s["items"][:]:
                if math.hypot(it["x"] - s["px"], it["y"] - s["py"]) < 0.75:
                    t = it["t"]
                    if t == "H":
                        s["hp"] = min(150, s["hp"] + 30)
                    elif t == "A":
                        s["ammo"] += 18
                    elif t == "F":
                        s["hp"] = min(150, s["hp"] + 20)
                        s["score"] += 15
                    elif t == "W":
                        s["hp"] = min(150, s["hp"] + 15)
                        s["hurt"] = 0
                        s["score"] += 15
                    s["items"].remove(it)

            alive = 0
            for e in s["enemies"]:
                if e["hp"] <= 0:
                    continue
                alive += 1
                cfg = CREATURES[e["kind"]]
                dx, dy = s["px"] - e["x"], s["py"] - e["y"]
                dist = math.hypot(dx, dy)
                if dist < cfg["rng"]:
                    stop_d = 1.2 if e["kind"] == "demon" else 2.4
                    if dist > stop_d:
                        ex = e["x"] + (dx / dist) * cfg["spd"]
                        ey = e["y"] + (dy / dist) * cfg["spd"]
                        if not blocked(ex, e["y"]): e["x"] = ex
                        if not blocked(e["x"], ey): e["y"] = ey
                    if e["cd"] > 0:
                        e["cd"] -= 1
                    elif dist < cfg["rng"] - 1.0 and random.random() < 0.04:
                        lo, hi = cfg["dmg"]
                        s["hp"] -= random.randint(lo, hi)
                        s["hurt"] = 3
                        e["cd"] = cfg["cd"]

            if alive == 0:
                s["over"] = s["win"] = True
            elif s["hp"] <= 0:
                s["hp"] = 0
                s["over"] = True

        # --- 3D RAYCAST ---
        stdscr.erase()
        zbuf = [99.0] * sw
        shades = ["█", "▓", "▒", "░", "·"]

        for x in range(sw - 1):
            ra = (s["pa"] - FOV / 2.0) + (x / float(sw)) * FOV
            rx, ry = math.cos(ra), math.sin(ra)
            dist = 0.0
            hit_kind = None
            while hit_kind is None and dist < 20.0:
                dist += 0.08
                tx, ty = s["px"] + rx * dist, s["py"] + ry * dist
                c = cell_at(tx, ty)
                if c == "#":
                    hit_kind = ("wall", (int(tx) // 8 + int(ty) // 8) % 4)
                elif c == "D" and (int(tx), int(ty)) not in s["doors"]:
                    hit_kind = ("door", 0)
            corr = max(0.2, dist * math.cos(ra - s["pa"]))
            zbuf[x] = corr
            wall_h = int(vh / corr)
            top = max(0, (vh - wall_h) // 2)
            bot = min(vh - 1, (vh + wall_h) // 2)

            si = min(4, int(corr / 3.5))
            if hit_kind and hit_kind[0] == "door":
                ch = "║" if si < 2 else "│"
                col = curses.color_pair(2) | (curses.A_BOLD if si < 2 else curses.A_DIM)
            else:
                ch = shades[si]
                z = hit_kind[1] if hit_kind else 0
                if z == 0:
                    col = curses.color_pair(3) | curses.A_DIM
                elif z == 1:
                    col = curses.color_pair(2) | curses.A_DIM
                elif z == 2:
                    col = curses.color_pair(1) | curses.A_DIM
                else:
                    col = curses.color_pair(4) | (curses.A_BOLD if si < 2 else curses.A_DIM)

            for y in range(vh):
                try:
                    if y < top:
                        if y % 3 == 0 and x % 4 == 0:
                            stdscr.addch(y, x, ".", curses.color_pair(4) | curses.A_DIM)
                    elif y <= bot:
                        stdscr.addch(y, x, ch, col)
                    else:
                        stdscr.addch(y, x, "-" if y < vh - 3 else "=", curses.color_pair(5) | curses.A_DIM)
                except curses.error:
                    pass

        # --- SPRITES ---
        sprites = []
        for e in s["enemies"]:
            if e["hp"] > 0:
                sprites.append((e["x"], e["y"], e["kind"]))
        for it in s["items"]:
            sprites.append((it["x"], it["y"], it["t"]))
        sprites.sort(key=lambda sp: math.hypot(sp[0] - s["px"], sp[1] - s["py"]), reverse=True)

        for sx, sy, tag in sprites:
            dx, dy = sx - s["px"], sy - s["py"]
            dist = math.hypot(dx, dy)
            ang = (math.atan2(dy, dx) - s["pa"] + math.pi) % (2 * math.pi) - math.pi
            if abs(ang) < FOV * 0.7 and dist > 0.4:
                scr_x = int((0.5 + ang / FOV) * sw)
                spr_h = min(vh - 2, max(2, int(vh / dist)))
                spr_w = max(2, spr_h)
                y0 = (vh - spr_h) // 2
                if tag in CREATURES:
                    art = CREATURES[tag]["art"]
                    scol = curses.color_pair(CREATURES[tag]["col"]) | curses.A_BOLD
                else:
                    art = ITEMS[tag]["art"]
                    scol = curses.color_pair(ITEMS[tag]["col"]) | curses.A_BOLD

                for dx_i in range(-spr_w // 2, spr_w // 2 + 1):
                    cx = scr_x + dx_i
                    if 0 <= cx < sw - 1 and dist < zbuf[cx]:
                        for dy_i in range(spr_h):
                            cy = y0 + dy_i
                            if 0 <= cy < vh:
                                r = art[min(len(art) - 1, dy_i * len(art) // spr_h)]
                                c = r[min(len(r) - 1, (dx_i + spr_w // 2) * len(r) // max(1, spr_w))]
                                if c != " ":
                                    try: stdscr.addch(cy, cx, c, scol)
                                    except curses.error: pass

        # --- WEAPON & CROSSHAIR ---
        cx, cy = sw // 2, vh // 2
        try:
            stdscr.addstr(cy, cx - 1, "-+-", curses.color_pair(2) | curses.A_BOLD)
            gy = vh - 4 + int(abs(math.sin(s["bob"])) * 1.5)
            if s["flash"] > 0:
                stdscr.addstr(gy - 1, cx - 2, "\\*/", curses.color_pair(2) | curses.A_BOLD)
            stdscr.addstr(gy,     cx - 2, " /|\\ ", curses.color_pair(3) | curses.A_BOLD)
            stdscr.addstr(gy + 1, cx - 3, " [===] ", curses.color_pair(3) | curses.A_BOLD)
            stdscr.addstr(gy + 2, cx - 3, " |###| ", curses.color_pair(1) | curses.A_BOLD)
        except curses.error:
            pass

        # --- PAUSE-ONLY MAP ---
        if s["paused"] and sw >= MW + 4 and vh >= MH + 4:
            ox = (sw - MW) // 2
            oy = max(1, (vh - MH) // 2)
            for my in range(MH):
                for mx in range(MW):
                    raw = MAP[my][mx]
                    if raw == "#":
                        mc, mcol = "#", curses.color_pair(4) | curses.A_BOLD
                    elif raw == "D":
                        mc = "/" if (mx, my) in s["doors"] else "D"
                        mcol = curses.color_pair(2) | curses.A_BOLD
                    else:
                        mc, mcol = ".", curses.color_pair(3) | curses.A_DIM
                    if int(s["px"]) == mx and int(s["py"]) == my:
                        mc, mcol = "@", curses.color_pair(2) | curses.A_BOLD
                    else:
                        for e in s["enemies"]:
                            if e["hp"] > 0 and int(e["x"]) == mx and int(e["y"]) == my:
                                mc, mcol = e["kind"][0].upper(), curses.color_pair(1) | curses.A_BOLD
                                break
                    try: stdscr.addch(oy + my, ox + mx, mc, mcol)
                    except curses.error: pass
            try:
                stdscr.addstr(max(0, oy - 1), ox, " PAUSED [A/S:Turn E:Door] ", curses.color_pair(6) | curses.A_BOLD)
            except curses.error:
                pass
        elif s["over"]:
            msg = "LEVEL CLEARED! [R]estart [Q]uit" if s["win"] else "YOU DIED! [R]estart [Q]uit"
            try:
                stdscr.addstr(cy - 2, max(0, (sw - len(msg)) // 2), msg, curses.color_pair(2) | curses.A_BOLD)
            except curses.error:
                pass

        # --- HUD BAR ---
        hud = f" HP:{s['hp']:3d} | AMMO:{s['ammo']:2d} | PTS:{s['score']:3d} | KILLS:{s['kills']:2d}/{s['total']} | [A/S]Turn [F/Up]Fwd [B/Dn]Back [E]Door [Spc/K]Fire [P]Pause [Q]Quit "
        hcol = curses.color_pair(2 if s["hurt"] > 0 else 6) | curses.A_BOLD
        try:
            stdscr.addstr(sh - 1, 0, hud[: sw - 1].ljust(sw - 1), hcol)
        except curses.error:
            pass

        stdscr.refresh()
        dt = time.time() - t0
        if dt < 0.04:
            time.sleep(0.04 - dt)

if __name__ == "__main__":
    curses.wrapper(main)

