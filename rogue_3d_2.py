
#!/usr/bin/env python3
import curses, math, random

BACKPACK = [
    ["Compass", "Shows bearing and distance to stairs (>) and checkpoints (^)"],
    ["Pocket Knife", "Compact blade for close defense or cutting cord"],
    ["Metal Water Container", "Refillable canteen; restores +25 energy"],
    ["Sandwich", "Trail ration; restores +35 energy"],
    ["String / Rope", "Spool of cord for marking paths and rigging gear"],
    ["10-in-1 Multi-Tool", "Knife, scissors, chisel, screwdriver, woodcutter & more"],
]

ROOMS = [
    (1, 1, 5, 3),
    (6, 1, 9, 4),
    (16, 1, 11, 4),
    (1, 5, 20, 8),
    (22, 6, 4, 2),
    (28, 1, 8, 4),
    (28, 6, 8, 3),
    (37, 6, 8, 3),
    (46, 6, 11, 3),
    (35, 10, 8, 3),
    (44, 10, 13, 3),
]

WORLD_MAP = [
    "############################################################",
    "#....#.........#...........#........TTTT..~~~~~~..TTTT..#..#",
    "#..^.#...$.................#.......TT....~~~~~~....TT...#..#",
    "#....#.........#.....###...#......T.......~~~~......T...#..#",
    "#....#####.#####.....#.#...#..............~~...........#..#",
    "#....................#.#...##########.###################..#",
    "#........w...........#.#......#........#......s.........#..#",
    "#......#####.#####...###......#...^....#........$......#..#",
    "#......#.........#............#........#................#..#",
    "#......#....$................#####.#######.#############..#",
    "#......#.........#.................#.......#...............#",
    "#......###########.................#...w...#.....>.........#",
    "#..................................#.......#...............#",
    "############################################################",
]

OUTDOOR_BOUNDS = (35, 1, 58, 13)
HAS_CUSTOM_RGB = False

def init_palette():
    global HAS_CUSTOM_RGB
    curses.start_color()
    curses.use_default_colors()
    HAS_CUSTOM_RGB = False

    gray_fg = curses.COLOR_WHITE
    brown_fg = curses.COLOR_YELLOW
    gold_fg = curses.COLOR_YELLOW

    if curses.can_change_color() and curses.COLORS >= 16:
        try:
            curses.init_color(10, 320, 320, 340)
            curses.init_color(11, 420, 250, 110)
            curses.init_color(12, 1000, 843, 0)
            gray_fg = 10
            brown_fg = 11
            gold_fg = 12
            HAS_CUSTOM_RGB = True
        except curses.error:
            HAS_CUSTOM_RGB = False

    curses.init_pair(1, gray_fg, -1)
    curses.init_pair(2, brown_fg, -1)
    curses.init_pair(3, gold_fg, -1)

    curses.init_pair(4, curses.COLOR_WHITE, -1)
    curses.init_pair(5, curses.COLOR_CYAN, -1)
    curses.init_pair(6, curses.COLOR_BLUE, -1)
    curses.init_pair(7, curses.COLOR_RED, -1)
    curses.init_pair(8, curses.COLOR_GREEN, -1)

def is_outdoor(x, y):
    x0, y0, x1, y1 = OUTDOOR_BOUNDS
    return x0 <= x < x1 and y0 <= y < y1

def is_walkable(grid, x, y):
    h, w = len(grid), len(grid[0])
    if not (0 <= x < w and 0 <= y < h):
        return False
    return grid[y][x] not in ("#", "W", "G", "T", "~", "+")

def wall_attr_for_hit(hit_ch, dist):
    attr = curses.color_pair(1)
    if hit_ch == "W":
        attr = curses.color_pair(2)
    elif hit_ch == "G":
        attr = curses.color_pair(3) | curses.A_BOLD
    elif hit_ch == "T":
        attr = curses.color_pair(8)
    if dist < 3.5:
        attr |= curses.A_BOLD
    return attr

def cast_3d_column(grid, px, py, angle, max_dist=18.0):
    h, w = len(grid), len(grid[0])
    dx = math.cos(angle)
    dy = math.sin(angle)
    dist = 0.0
    step = 0.04
    hit_ch = "#"
    while dist < max_dist:
        dist += step
        tx = int(px + dx * dist)
        ty = int(py + dy * dist)
        if not (0 <= tx < w and 0 <= ty < h):
            hit_ch = "#"
            break
        ch = grid[ty][tx]
        if ch in ("#", "W", "G", "T"):
            hit_ch = ch
            break
    return max(0.15, dist), hit_ch

def safe_add(win, y, x, text, attr=0):
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass

def make_floor_state(floor_num):
    w = max(len(row) for row in WORLD_MAP)
    grid = [list(row.ljust(w, "#").replace("+", ".")) for row in WORLD_MAP]
    h = len(grid)
    pickups = {}
    checkpoints = set()
    enemies = {}

    for y in range(h):
        for x in range(w):
            ch = grid[y][x]
            if ch == "$":
                pickups[(x, y)] = {"label": "Supply Cache", "energy": 25}
                grid[y][x] = "."
            elif ch == "^":
                checkpoints.add((x, y))
                grid[y][x] = "."
            elif ch == "w":
                enemies[(x, y)] = {"kind": "w", "hp": 1}
                grid[y][x] = "."
            elif ch == "s":
                enemies[(x, y)] = {"kind": "s", "hp": 2}
                grid[y][x] = "."

    extra_items = [
        (8, 2, "Field Ration", 30),
        (18, 2, "Canteen Sip", 20),
        (13, 11, "Explorer Kit", 25),
        (42, 3, "Trail Fruit", 20),
        (49, 10, "Cache Box", 30),
    ]
    for ix, iy, lbl, eng in extra_items:
        if grid[iy][ix] == "." and (ix, iy) not in pickups and (ix, iy) not in checkpoints and (ix, iy) not in enemies:
            if (ix + iy + floor_num) % 2 == 0:
                pickups[(ix, iy)] = {"label": lbl, "energy": eng}

    if floor_num >= 2:
        for gx, gy in [(6, 5), (27, 5), (44, 5)]:
            if grid[gy][gx] == "#":
                grid[gy][gx] = "G"

    return {
        "grid": grid,
        "px": 2.5,
        "py": 2.5,
        "angle": 0.0,
        "pickups": pickups,
        "checkpoints": checkpoints,
        "enemies": enemies,
        "seen": set(),
    }

def discovered_rooms(state):
    found = 0
    for rx, ry, rw, rh in ROOMS:
        hit = False
        for y in range(ry, ry + rh):
            for x in range(rx, rx + rw):
                if (x, y) in state["seen"]:
                    hit = True
                    break
            if hit:
                break
        if hit:
            found += 1
    return found, len(ROOMS)

def step_enemies_3d(state):
    grid = state["grid"]
    px_i, py_i = int(state["px"]), int(state["py"])
    occupied = set(state["enemies"].keys()) | {(px_i, py_i)}
    new_enemies = {}
    attackers = []

    for (ex, ey), info in sorted(state["enemies"].items()):
        occupied.discard((ex, ey))
        if abs(px_i - ex) + abs(py_i - ey) == 1:
            attackers.append(info["kind"])
            new_enemies[(ex, ey)] = info
            occupied.add((ex, ey))
            continue

        cands = []
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = ex + dx, ey + dy
            if is_walkable(grid, nx, ny) and (nx, ny) not in occupied:
                cands.append((nx, ny))

        chosen = (ex, ey)
        if cands:
            dist = abs(px_i - ex) + abs(py_i - ey)
            if info["kind"] == "w":
                chosen = random.choice(cands)
            elif dist <= 7:
                cands.sort(key=lambda p: abs(p[0] - px_i) + abs(p[1] - py_i))
                chosen = cands[0] if random.random() < 0.75 else random.choice(cands)
            else:
                chosen = random.choice(cands)

        new_enemies[chosen] = info
        occupied.add(chosen)

    state["enemies"] = new_enemies
    return attackers

def use_backpack_item(item_name, energy, px, py, grid):
    if item_name == "Sandwich":
        return min(100, energy + 35), "Ate a sandwich (+35 energy)."
    if item_name == "Metal Water Container":
        return min(100, energy + 25), "Drank from metal water container (+25 energy)."
    if item_name == "Compass":
        stairs = [(x, y) for y in range(len(grid)) for x in range(len(grid[0])) if grid[y][x] == ">"]
        if stairs:
            sx, sy = stairs[0]
            dx_s, dy_s = sx - px, sy - py
            bearing = f"{'N' if dy_s < 0 else 'S' if dy_s > 0 else ''}{'E' if dx_s > 0 else 'W' if dx_s < 0 else ''}" or "HERE"
            return energy, f"Compass bearing: {bearing} toward stairs (dist {int(math.hypot(dx_s, dy_s))})."
    if item_name == "10-in-1 Multi-Tool":
        return energy, "Multi-tool readied (knife, scissors, chisel, screwdriver, woodcutter & more)."
    if item_name == "Pocket Knife":
        return energy, "Pocket knife readied."
    return energy, f"Checked {item_name} in backpack."

def render_3d_scene(stdscr, state, view_top, view_h, view_w):
    grid = state["grid"]
    px, py, angle = state["px"], state["py"], state["angle"]
    horizon = view_top + view_h // 2
    fov = math.pi / 3.0
    outdoor_here = is_outdoor(int(px), int(py))
    z_buffer = [18.0] * view_w

    for col in range(view_w):
        cam_x = (2.0 * col / max(1, view_w - 1)) - 1.0
        ray_angle = angle + math.atan(cam_x * math.tan(fov / 2.0))
        dist, hit_ch = cast_3d_column(grid, px, py, ray_angle)
        corrected_dist = max(0.2, dist * math.cos(ray_angle - angle))
        z_buffer[col] = corrected_dist
        wall_h = min(view_h, max(1, int(view_h / corrected_dist)))
        top_y = max(view_top, horizon - wall_h // 2)
        bot_y = min(view_top + view_h - 1, horizon + wall_h // 2)

        for y in range(view_top, top_y):
            if outdoor_here:
                sky_attr = curses.color_pair(4) | curses.A_BOLD if (y - view_top) < (view_h // 4) else curses.color_pair(5) | curses.A_BOLD
                safe_add(stdscr, y, col, "." if (col + y) % 7 == 0 else " ", sky_attr)
            else:
                safe_add(stdscr, y, col, " ", curses.color_pair(1))

        w_attr = wall_attr_for_hit(hit_ch, corrected_dist)
        glyph = "#" if hit_ch == "#" else ("W" if hit_ch == "W" else ("G" if hit_ch == "G" else ("T" if hit_ch == "T" else ":")))
        if corrected_dist > 7.5:
            glyph = ":"
        for y in range(top_y, bot_y + 1):
            safe_add(stdscr, y, col, glyph, w_attr)

        for y in range(bot_y + 1, view_top + view_h):
            if outdoor_here and hit_ch in ("T", "#") and (col + y) % 5 == 0 and y > horizon + 2:
                safe_add(stdscr, y, col, "~", curses.color_pair(6) | curses.A_BOLD)
                continue
            safe_add(stdscr, y, col, "." if (y + col) % 3 == 0 else " ", curses.color_pair(2) if outdoor_here else curses.color_pair(1))

    sprites = []
    for (ex, ey), info in state["enemies"].items():
        sx, sy = ex + 0.5 - px, ey + 0.5 - py
        dist_s = math.hypot(sx, sy)
        if dist_s < 0.3:
            continue
        ang_s = math.atan2(sy, sx) - angle
        while ang_s > math.pi:
            ang_s -= 2.0 * math.pi
        while ang_s < -math.pi:
            ang_s += 2.0 * math.pi
        if abs(ang_s) < (fov * 0.65):
            sprites.append((dist_s, ang_s, info["kind"]))

    sprites.sort(key=lambda item: item[0], reverse=True)
    for dist_s, ang_s, kind in sprites:
        screen_x = int((0.5 + (ang_s / fov)) * view_w)
        sp_h = min(view_h, max(1, int((view_h * 0.75) / dist_s)))
        sp_w = max(1, sp_h // 2)
        sp_top = max(view_top, horizon - sp_h // 2 + sp_h // 6)
        sp_bot = min(view_top + view_h - 1, sp_top + sp_h - 1)
        sp_attr = curses.color_pair(8) | curses.A_BOLD if kind == "s" else curses.color_pair(3) | curses.A_BOLD
        for x_off in range(-sp_w // 2, sp_w // 2 + 1):
            col_s = screen_x + x_off
            if 0 <= col_s < view_w and dist_s < z_buffer[col_s]:
                for y_s in range(sp_top, sp_bot + 1):
                    safe_add(stdscr, y_s, col_s, kind, sp_attr)

def render_nearby_banner(stdscr, state, view_w):
    grid = state["grid"]
    gh, gw = len(grid), len(grid[0])
    cx_i, cy_i = int(state["px"]), int(state["py"])
    nearby = []
    for dx_n in range(-2, 3):
        for dy_n in range(-2, 3):
            nx_i, ny_i = cx_i + dx_n, cy_i + dy_n
            if (nx_i, ny_i) in state["pickups"]:
                nearby.append(f"Item:{state['pickups'][(nx_i, ny_i)]['label']}([g/t])")
            elif (nx_i, ny_i) in state["checkpoints"]:
                nearby.append("Checkpoint(^)")
            elif (nx_i, ny_i) in state["enemies"]:
                k_lbl = "Bat(w)" if state["enemies"][(nx_i, ny_i)]["kind"] == "w" else "Snake(s)"
                nearby.append(k_lbl)
            elif 0 <= nx_i < gw and 0 <= ny_i < gh and grid[ny_i][nx_i] == ">":
                nearby.append("Stairs(>)")
    if nearby:
        info_line = " Nearby: " + ", ".join(dict.fromkeys(nearby)) + " "
        safe_add(stdscr, 1, 1, info_line[: max(0, view_w - 2)], curses.color_pair(3) | curses.A_BOLD)

def render_corner_minimap(stdscr, state, sh, sw):
    grid = state["grid"]
    gh, gw = len(grid), len(grid[0])
    px_i, py_i = int(state["px"]), int(state["py"])
    box_w = min(21, max(9, sw // 3))
    box_h = min(11, max(5, sh // 3))
    x0, y0 = max(1, sw - box_w - 1), 2
    half_w, half_h = box_w // 2, box_h // 2
    safe_add(stdscr, y0 - 1, x0, " RADAR([n]) "[:box_w].ljust(box_w), curses.color_pair(5) | curses.A_BOLD)
    for dy_m in range(-half_h, half_h + 1):
        row_y = y0 + dy_m + half_h
        if row_y >= sh - 2:
            break
        for dx_m in range(-half_w, half_w + 1):
            col_x = x0 + dx_m + half_w
            mx, my = px_i + dx_m, py_i + dy_m
            if not (0 <= mx < gw and 0 <= my < gh):
                ch, attr = " ", curses.color_pair(1)
            elif (mx, my) == (px_i, py_i):
                ch, attr = "@", curses.color_pair(3) | curses.A_BOLD
            elif (mx, my) not in state["seen"]:
                ch, attr = " ", curses.color_pair(1)
            elif (mx, my) in state["pickups"]:
                ch, attr = "$", curses.color_pair(3) | curses.A_BOLD
            elif (mx, my) in state["checkpoints"]:
                ch, attr = "^", curses.color_pair(8) | curses.A_BOLD
            else:
                ch = grid[my][mx]
                attr = curses.color_pair(6) if ch == "~" else curses.color_pair(4)
            safe_add(stdscr, row_y, col_x, ch, attr)

def render_pause_map(stdscr, state, floor_num, sh, sw):
    grid = state["grid"]
    gh, gw = len(grid), len(grid[0])
    px_i, py_i = int(state["px"]), int(state["py"])
    disc_r, tot_r = discovered_rooms(state)
    hdr = f" PAUSED - FLOOR {floor_num} | Rooms: {disc_r}/{tot_r} ([p] resume) "
    safe_add(stdscr, 1, 1, hdr[: max(0, sw - 2)].ljust(max(0, sw - 2)), curses.color_pair(3) | curses.A_BOLD)
    leg = " @ You  # Stone  G Gold  T Tree  ~ Water  $ Item  ^ Checkpoint  > Stairs  w Bat  s Snake "
    safe_add(stdscr, 2, 1, leg[: max(0, sw - 2)], curses.color_pair(4))
    for r in range(min(gh, max(1, sh - 6))):
        line = []
        for c in range(min(gw, max(1, sw - 3))):
            if (c, r) == (px_i, py_i):
                line.append("@")
            elif (c, r) in state["enemies"]:
                line.append(state["enemies"][(c, r)]["kind"])
            elif (c, r) in state["seen"]:
                if (c, r) in state["pickups"]:
                    line.append("$")
                elif (c, r) in state["checkpoints"]:
                    line.append("^")
                else:
                    line.append(grid[r][c])
            else:
                line.append(" ")
        safe_add(stdscr, 3 + r, 1, "".join(line), curses.color_pair(4))

def render_backpack(stdscr, bag_idx, bag_scroll, sh, sw):
    box_w = min(64, max(20, sw - 4))
    box_x = max(1, sw - box_w - 1)
    vis_rows = max(1, min(len(BACKPACK), sh - 6))
    if bag_idx < bag_scroll:
        bag_scroll = bag_idx
    elif bag_idx >= bag_scroll + vis_rows:
        bag_scroll = bag_idx - vis_rows + 1
    safe_add(stdscr, 2, box_x, " BACKPACK ([m] close, [Enter/Spc/u] use) "[:box_w].ljust(box_w), curses.color_pair(3) | curses.A_BOLD)
    for i in range(vis_rows):
        idx_b = bag_scroll + i
        if idx_b >= len(BACKPACK):
            break
        item_name, desc = BACKPACK[idx_b]
        row_txt = f" {item_name}: {desc} "[:box_w].ljust(box_w)
        attr = curses.color_pair(3) | curses.A_BOLD | curses.A_REVERSE if idx_b == bag_idx else curses.color_pair(4)
        safe_add(stdscr, 3 + i, box_x, row_txt, attr)
    return bag_scroll

def main(stdscr):
    curses.curs_set(0)
    stdscr.keypad(True)
    init_palette()

    floor_num, lives, energy = 1, 3, 100
    blocking = paused = bag_open = hurt_flash = False
    radar_on = True
    bag_idx = bag_scroll = 0
    state = make_floor_state(floor_num)
    status_msg = "Explore rooms! [f/Up]Fwd [b/Dn]Back [L/R]Strafe [a/s]Turn [g/t]Grab [m]Bag [u]Use [n]Radar [p]Map"

    while True:
        sh, sw = stdscr.getmaxyx()
        grid = state["grid"]
        gh, gw = len(grid), len(grid[0])
        px, py, angle = state["px"], state["py"], state["angle"]

        for dy_s in range(-2, 3):
            for dx_s in range(-2, 3):
                sx, sy = int(px) + dx_s, int(py) + dy_s
                if 0 <= sx < gw and 0 <= sy < gh:
                    state["seen"].add((sx, sy))

        stdscr.erase()
        disc_r, tot_r = discovered_rooms(state)
        low_health = lives <= 1 or energy <= 25
        hud_attr = curses.color_pair(7) | curses.A_BOLD if (hurt_flash or low_health) else curses.color_pair(8) | curses.A_BOLD
        block_tag = " [SHIELD]" if blocking else ""
        hud = f" Flr {floor_num} | Rooms {disc_r}/{tot_r} | Hearts: {'<3 ' * max(0, lives)}| Energy: {max(0, energy)}{block_tag} "
        safe_add(stdscr, 0, 0, hud[: max(0, sw - 1)].ljust(max(0, sw - 1)), hud_attr)

        if paused:
            render_pause_map(stdscr, state, floor_num, sh, sw)
        else:
            view_top, view_h, view_w = 1, max(4, sh - 3), max(1, sw - 1)
            render_3d_scene(stdscr, state, view_top, view_h, view_w)
            render_nearby_banner(stdscr, state, view_w)
            if radar_on and not bag_open:
                render_corner_minimap(stdscr, state, sh, sw)
            if bag_open:
                bag_scroll = render_backpack(stdscr, bag_idx, bag_scroll, sh, sw)

        status_attr = curses.color_pair(7) | curses.A_BOLD if hurt_flash else curses.color_pair(4)
        safe_add(stdscr, max(1, sh - 2), 0, status_msg[: max(0, sw - 1)].ljust(max(0, sw - 1)), status_attr)
        safe_add(stdscr, max(0, sh - 1), 0, " [Up/f]Fwd [b/Dn]Back [L/R]Strafe [a/s]Turn [g/t]Grab [m]Bag [u]Use [v]Block [n]Radar [p]Map [q]Quit "[: max(0, sw - 1)], curses.color_pair(8))
        stdscr.refresh()

        hurt_flash = False
        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            return
        if key in (ord("p"), ord("P")):
            paused = not paused
            status_msg = "Paused: exploring floor map ([p] resume)." if paused else "Resumed 3D exploration."
            continue
        if paused:
            continue
        if key in (ord("n"), ord("N")):
            radar_on = not radar_on
            status_msg = "Corner radar ON." if radar_on else "Corner radar OFF."
            continue
        if key in (ord("m"), ord("M")):
            bag_open = not bag_open
            status_msg = "Backpack open: [Up/Dn/PgUp/PgDn] scroll, [Enter/Space/u] use." if bag_open else "Backpack closed."
            continue
        if bag_open:
            if key == curses.KEY_UP:
                bag_idx = (bag_idx - 1) % len(BACKPACK)
            elif key == curses.KEY_DOWN:
                bag_idx = (bag_idx + 1) % len(BACKPACK)
            elif key == curses.KEY_PPAGE:
                bag_idx = max(0, bag_idx - 3)
            elif key == curses.KEY_NPAGE:
                bag_idx = min(len(BACKPACK) - 1, bag_idx + 3)
            elif key in (ord("\n"), ord("\r"), curses.KEY_ENTER, ord(" "), ord("u"), ord("U")):
                energy, status_msg = use_backpack_item(BACKPACK[bag_idx][0], energy, px, py, grid)
            continue

        blocking = False
        acted = False
        move_step, rot_step = 0.45, 0.22
        npx, npy = px, py

        if key in (ord("u"), ord("U")):
            energy, status_msg = use_backpack_item(BACKPACK[bag_idx][0], energy, px, py, grid)
            acted = True
        elif key in (ord("g"), ord("G"), ord("t"), ord("T")):
            acted = True
            grabbed = False
            fx_i, fy_i = int(px + math.cos(angle) * 1.1), int(py + math.sin(angle) * 1.1)
            for spot in [(int(px), int(py)), (fx_i, fy_i)]:
                if spot in state["pickups"]:
                    item_info = state["pickups"].pop(spot)
                    energy = min(100, energy + item_info["energy"])
                    status_msg = f"Grabbed {item_info['label']} (+{item_info['energy']} energy)."
                    grabbed = True
                    break
            if not grabbed:
                status_msg = "No item right here to grab."
        elif key in (ord("a"), ord("A")) or key == curses.KEY_PPAGE:
            state["angle"] = (angle - rot_step) % (2.0 * math.pi)
            status_msg = "Turned counterclockwise."
            continue
        elif key in (ord("s"), ord("S")) or key == curses.KEY_NPAGE:
            state["angle"] = (angle + rot_step) % (2.0 * math.pi)
            status_msg = "Turned clockwise."
            continue
        elif key in (curses.KEY_UP, ord("f"), ord("F")):
            npx, npy = px + math.cos(angle) * move_step, py + math.sin(angle) * move_step
        elif key in (curses.KEY_DOWN, ord("b"), ord("B")):
            npx, npy = px - math.cos(angle) * move_step, py - math.sin(angle) * move_step
        elif key in (ord("v"), ord("V")):
            blocking = True
            acted = True
            energy -= 1
            status_msg = "Raised small shield to block (-1 energy)."
        elif key == curses.KEY_LEFT:
            npx, npy = px + math.cos(angle - math.pi / 2.0) * move_step, py + math.sin(angle - math.pi / 2.0) * move_step
        elif key == curses.KEY_RIGHT:
            npx, npy = px + math.cos(angle + math.pi / 2.0) * move_step, py + math.sin(angle + math.pi / 2.0) * move_step
        elif key == ord(" "):
            acted = True
            if grid[int(py)][int(px)] == ">":
                floor_num += 1
                state = make_floor_state(floor_num)
                energy = min(100, energy + 15)
                status_msg = f"Descended to Floor {floor_num}!"
            else:
                status_msg = "Searched area. ([g/t] to grab items, [u] to use selected gear)."
        elif key in (ord("k"), ord("K")):
            acted = True
            energy -= 2
            hit_any = False
            fx_i, fy_i = int(px + math.cos(angle) * 1.2), int(py + math.sin(angle) * 1.2)
            for target in [(fx_i, fy_i), (int(px), int(py))]:
                if target in state["enemies"]:
                    enemy = state["enemies"][target]
                    enemy["hp"] -= 1
                    hit_any = True
                    k_lbl = "snake" if enemy["kind"] == "s" else "bat"
                    if enemy["hp"] <= 0:
                        del state["enemies"][target]
                        status_msg = f"Defeated the {k_lbl}!"
                    else:
                        status_msg = f"Hit the {k_lbl} ({enemy['hp']} HP left)!"
                    break
            if not hit_any:
                status_msg = "Swung at empty air (-2 energy)."

        if not acted and (npx, npy) != (px, py):
            ix_n, iy_n = int(npx), int(npy)
            if is_walkable(grid, ix_n, iy_n):
                px, py = npx, npy
                state["px"], state["py"] = px, py
                energy -= 1
                acted = True
                if (ix_n, iy_n) in state["checkpoints"]:
                    energy = min(100, energy + 35)
                    status_msg = "Checkpoint reached! Energy replenished (+35)."
                elif grid[iy_n][ix_n] == ">":
                    status_msg = "Found stairs (>)! Press Space to descend."
                else:
                    zone = "Outdoor Clearing" if is_outdoor(ix_n, iy_n) else "Dungeon"
                    status_msg = f"Floor {floor_num} ({zone}) — ({px:.1f}, {py:.1f})."

        if acted and key not in (ord("g"), ord("G"), ord("t"), ord("T"), ord("u"), ord("U")):
            attackers = step_enemies_3d(state)
            if attackers:
                total_dmg = sum(((10 if k == "s" else 6) // 3) if blocking else (10 if k == "s" else 6) for k in attackers)
                energy -= total_dmg
                hurt_flash = not blocking
                status_msg = f"{'Shield blocked most of attack' if blocking else 'Enemy struck you'} (-{total_dmg} energy)!"

        if energy <= 0:
            lives -= 1
            hurt_flash = True
            if lives > 0:
                energy = 100
                status_msg = f"Energy hit 0! Lost 1 heart ({lives} left). Energy restored to 100."
            else:
                energy = 0
                status_msg = "All hearts lost! Press q to exit."

if __name__ == "__main__":
    curses.wrapper(main)

