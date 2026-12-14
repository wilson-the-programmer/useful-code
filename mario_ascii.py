
#!/usr/bin/env python3
import curses
import random
import time

BASE_SECTION = [
    "        (~)                     (~)                              (~)            ",
    "                                                                                ",
    "                                  ?     F                                       ",
    "                                                                                ",
    "                   [][][]?[][]              @  @                                ",
    "                                                                                ",
    "             [###]                                 [###]                        ",
    "                                           /\\                                   ",
    "      [###]                         [###] /  \\                     [|||]        ",
    "            @    @                       /    \\                    |   |        ",
    "                         [###]      e   /      \\        T          |   |     |> ",
    "=====================================================================   ========",
    "#####################################################################   ########",
]

SECTIONS = 100
LEVEL_MAP = []
for r_idx, base_row in enumerate(BASE_SECTION):
    row_parts = []
    for sec in range(SECTIONS):
        seg = list(base_row)
        if sec > 0 and r_idx == 2:
            if sec % 2 == 1:
                seg[22] = "?"
                seg[28] = "F"
            else:
                seg[44] = "?"
                seg[50] = "F"
        if sec > 0 and r_idx == 4:
            seg[19:26] = list("[][][]?")
            seg[26:28] = list("[]")
        if sec > 0 and r_idx == 6:
            if sec % 3 == 1:
                seg[13:18] = list("[###]")
                seg[51:56] = list("[###]")
            elif sec % 3 == 2:
                seg[27:32] = list("[###]")
                seg[59:64] = list("[###]")
        if sec > 0 and r_idx == 9:
            seg[13] = "@"
            seg[16] = "@"
        if sec > 0 and r_idx == 10:
            seg[37] = "e"
            if sec % 2 == 0:
                seg[56] = "T"
        if r_idx < 11 and sec < SECTIONS - 1:
            seg[76] = " "
        if r_idx >= 11 and sec == SECTIONS - 1:
            seg[70:78] = list("========" if r_idx == 11 else "########")
        row_parts.append("".join(seg))
    LEVEL_MAP.append("".join(row_parts))


def safe_addstr(win, y, x, text, attr=0):
    sh, sw = win.getmaxyx()
    if 0 <= y < sh and 0 <= x < sw:
        try:
            win.addstr(y, x, text[: max(0, sw - x)], attr)
        except curses.error:
            pass


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_RED, -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_GREEN, -1)
    curses.init_pair(4, curses.COLOR_WHITE, -1)
    curses.init_pair(5, curses.COLOR_CYAN, -1)


def is_solid_tile(grid, tx, ty):
    h, w = len(grid), len(grid[0])
    if tx < 0 or tx >= w:
        return True
    if ty < 0:
        return False
    if ty >= h:
        return False
    return grid[ty][tx] in ("=", "#", "?", "[", "]", "|")


def snap_to_surface(grid, tx, start_y, gh):
    y0 = max(0, min(gh - 1, int(round(start_y))))
    for y in range(y0, gh):
        if is_solid_tile(grid, tx, y):
            return float(y - 1), True
    return float(gh), False


def parse_world():
    grid = [list(r) for r in LEVEL_MAP]
    h, w = len(grid), len(grid[0])
    flowers = []
    coins = []
    enemies = []
    pipe_plants = []

    for y in range(h):
        for x in range(w):
            ch = grid[y][x]
            if ch == "F":
                sy, ok = snap_to_surface(grid, x, y, h)
                flowers.append({"x": float(x), "y": sy if ok else float(y), "collected": False})
                grid[y][x] = " "
            elif ch == "@":
                coins.append({"x": float(x), "y": float(y), "collected": False})
                grid[y][x] = " "
            elif ch in ("e", "T"):
                sy, ok = snap_to_surface(grid, x, y, h)
                enemies.append({
                    "x": float(x),
                    "y": sy if ok else float(y),
                    "vx": -4.5 if ch == "T" else -3.5,
                    "kind": ch,
                    "shell": False,
                    "alive": True,
                })
                grid[y][x] = " "
            elif ch == "]" and x >= 4 and grid[y][x - 4 : x + 1] == list("[|||]"):
                if y > 0:
                    pipe_plants.append({
                        "x": float(x - 2),
                        "base_y": float(y - 1),
                        "y": float(y - 1),
                        "phase": random.uniform(0.0, 6.28),
                        "stunned": 0.0,
                    })

    return grid, flowers, coins, enemies, pipe_plants


def main(stdscr):
    curses.curs_set(0)
    stdscr.keypad(True)
    stdscr.nodelay(True)
    init_colors()

    grid, flowers, coins, enemies, pipe_plants = parse_world()
    gh, gw = len(grid), len(grid[0])

    start_x = 3.0
    start_y, _ = snap_to_surface(grid, int(start_x), gh - 3, gh)
    px, py = start_x, start_y
    vx, vy = 0.0, 0.0
    facing = 1
    active_dir = 0
    last_dir_time = 0.0

    max_run_speed = 14.0
    accel_rate = 38.0
    decel_rate = 12.5
    gravity = 36.0
    jump_speed = 15.5
    diag_speed = 13.5

    on_ground = True
    has_flower = False
    paused = False
    used_q_blocks = set()
    fireballs = []
    birds = []
    bird_spawn_timer = 3.5

    score = 0
    coin_count = 0
    lives = 3
    paused_total = 0.0
    pause_started = None
    start_clock = time.monotonic()
    status = "Left/Right move | Up/PageUp jump (45-deg when moving) | 'b' fireball | 'p' pause"

    prev_time = time.monotonic()

    while True:
        now = time.monotonic()
        dt = min(0.05, max(0.005, now - prev_time))
        prev_time = now

        sh, sw = stdscr.getmaxyx()
        if sh < 12 or sw < 24:
            stdscr.erase()
            safe_addstr(stdscr, 0, 0, "Resize terminal to at least 24x12.", curses.color_pair(1))
            stdscr.refresh()
            continue

        jump_req = False
        fire_req = False
        pause_req = False
        quit_req = False
        got_left = False
        got_right = False

        while True:
            k = stdscr.getch()
            if k == -1:
                break
            if k in (ord("q"), ord("Q")):
                quit_req = True
            elif k in (ord("p"), ord("P")):
                pause_req = True
            elif k == curses.KEY_LEFT:
                got_left = True
                active_dir = -1
                facing = -1
                last_dir_time = now
            elif k == curses.KEY_RIGHT:
                got_right = True
                active_dir = 1
                facing = 1
                last_dir_time = now
            elif k in (curses.KEY_UP, curses.KEY_PPAGE):
                jump_req = True
            elif k in (ord("b"), ord("B")):
                fire_req = True

        if quit_req:
            return

        if pause_req:
            if not paused:
                paused = True
                pause_started = now
                active_dir = 0
                status = "PAUSED — press 'p' to resume."
            else:
                paused = False
                if pause_started is not None:
                    paused_total += max(0.0, now - pause_started)
                    pause_started = None
                status = "RESUMED!"

        if not paused:
            if active_dir != 0 and (now - last_dir_time) > 0.14 and not (got_left or got_right):
                active_dir = 0

            if active_dir == 1:
                vx = min(max_run_speed, vx + accel_rate * dt)
            elif active_dir == -1:
                vx = max(-max_run_speed, vx - accel_rate * dt)
            else:
                if abs(vx) > 0.0:
                    drop = decel_rate * dt
                    if abs(vx) <= drop:
                        vx = 0.0
                    else:
                        vx -= drop * (1.0 if vx > 0.0 else -1.0)

            if jump_req and on_ground:
                if active_dir != 0 or abs(vx) > 1.5:
                    launch_dir = active_dir if active_dir != 0 else (1.0 if vx > 0.0 else -1.0)
                    vx = launch_dir * diag_speed
                    vy = -diag_speed
                    status = "45-degree diagonal jump!"
                else:
                    vy = -jump_speed
                    status = "Jump!"
                on_ground = False

            if fire_req:
                if has_flower:
                    fireballs.append({
                        "x": px + (0.7 * facing),
                        "y": py,
                        "vx": 18.0 * facing,
                        "vy": -4.0,
                        "life": 1.8,
                    })
                    status = "Launched fireball!"
                else:
                    status = "Grab a flower 'F' (or hit '?' block) first to shoot with 'b'!"

            vy = min(24.0, vy + gravity * dt)

            nx = max(0.0, min(float(gw - 1), px + vx * dt))
            body_y = int(round(py))
            probe_x = int(round(nx + (0.35 if vx > 0 else -0.35 if vx < 0 else 0.0)))
            if not is_solid_tile(grid, probe_x, body_y):
                px = nx
            else:
                vx = 0.0

            ny = py + vy * dt
            cur_tx = int(round(px))
            if vy >= 0.0:
                surf_y, has_surf = snap_to_surface(grid, cur_tx, py, gh)
                if has_surf and ny >= surf_y:
                    py = surf_y
                    vy = 0.0
                    on_ground = True
                else:
                    py = ny
                    on_ground = False
                    if py >= float(gh - 1):
                        lives -= 1
                        px, py = start_x, start_y
                        vx = vy = 0.0
                        active_dir = 0
                        if lives <= 0:
                            lives = 3
                            score = 0
                            coin_count = 0
                            paused_total = 0.0
                            start_clock = now
                            status = "Fell in pit — out of lives! Restarted."
                        else:
                            status = f"Fell in a pit! Lives left: {lives}"
            else:
                head_ty = int(round(ny - 0.5))
                if 0 <= head_ty < gh and is_solid_tile(grid, cur_tx, head_ty):
                    t_ch = grid[head_ty][cur_tx]
                    if t_ch == "?" and (cur_tx, head_ty) not in used_q_blocks:
                        used_q_blocks.add((cur_tx, head_ty))
                        fy, _ = snap_to_surface(grid, cur_tx, max(0, head_ty - 1), gh)
                        flowers.append({"x": float(cur_tx), "y": fy, "collected": False})
                        score += 250
                        status = "Hit '?' block! A Fire Flower 'F' appeared!"
                    elif t_ch == "#":
                        grid[head_ty][cur_tx] = " "
                        score += 50
                        status = "Broke brick '#' (+50)!"
                    vy = 1.5
                else:
                    py = ny
                    on_ground = False

            for fl in flowers:
                if not fl["collected"] and abs(px - fl["x"]) < 0.9 and abs(py - fl["y"]) < 0.9:
                    fl["collected"] = True
                    has_flower = True
                    score += 500
                    status = "Got Fire Flower 'F'! Mario stays 'M' — press 'b' to shoot!"

            for cn in coins:
                if not cn["collected"] and abs(px - cn["x"]) < 0.9 and abs(py - cn["y"]) < 0.9:
                    cn["collected"] = True
                    coin_count += 1
                    score += 200
                    status = f"Coin! @ x{coin_count:02d}  Score: {score}"

        view_w = max(12, sw - 2)
        view_h = max(6, sh - 4)
        cam_x = max(0, min(max(0, gw - view_w), int(round(px)) - view_w // 3))

        if not paused:
            bird_spawn_timer -= dt
            if bird_spawn_timer <= 0.0:
                bird_spawn_timer = random.uniform(3.2, 6.0)
                spawn_x = float(min(gw - 1, cam_x + view_w - 1))
                spawn_y = float(random.randint(1, max(2, min(gh - 4, view_h - 3))))
                birds.append({
                    "x": spawn_x,
                    "y": spawn_y,
                    "vx": random.uniform(-10.5, -7.0),
                    "phase": random.uniform(0.0, 6.28),
                    "alive": True,
                })

            for pp in pipe_plants:
                if pp["stunned"] > 0.0:
                    pp["stunned"] = max(0.0, pp["stunned"] - dt)
                    pp["y"] = pp["base_y"] + 1.0
                    continue
                pp["phase"] += dt * 2.2
                lift = (0.5 - 0.5 * (1.0 if (int(pp["phase"] / 3.14159) % 2 == 1) else -1.0))
                pp["y"] = pp["base_y"] - (lift * 1.4) + 0.4

            next_balls = []
            for fb in fireballs:
                fb["life"] -= dt
                if fb["life"] <= 0.0:
                    continue
                fb["vy"] = min(18.0, fb["vy"] + gravity * 0.7 * dt)
                fb_nx = fb["x"] + fb["vx"] * dt
                fb_ny = fb["y"] + fb["vy"] * dt
                fb_tx = int(round(fb_nx))
                fb_ty = int(round(fb_ny))
                if fb_tx < 0 or fb_tx >= gw or fb_ty >= gh:
                    continue
                if is_solid_tile(grid, fb_tx, fb_ty):
                    if is_solid_tile(grid, int(round(fb["x"])), int(round(fb_ny))):
                        fb["vy"] = -9.0
                        fb_ny = fb["y"]
                    else:
                        continue

                hit_any = False
                for en in enemies:
                    if en["alive"] and abs(fb_nx - en["x"]) < 0.95 and abs(fb_ny - en["y"]) < 0.95:
                        en["alive"] = False
                        hit_any = True
                        score += 300 if en["kind"] == "T" else 200
                        status = f"Fireball hit {'turtle' if en['kind'] == 'T' else 'enemy'}!"
                        break
                if not hit_any:
                    for bd in birds:
                        if bd["alive"] and abs(fb_nx - bd["x"]) < 1.0 and abs(fb_ny - bd["y"]) < 1.0:
                            bd["alive"] = False
                            hit_any = True
                            score += 250
                            status = "Fireball hit flying bird '€'! (+250)"
                            break
                if not hit_any:
                    for pp in pipe_plants:
                        if pp["stunned"] <= 0.0 and abs(fb_nx - pp["x"]) < 1.1 and abs(fb_ny - pp["y"]) < 1.1:
                            pp["stunned"] = 4.0
                            hit_any = True
                            score += 200
                            status = "Fireball drove pipe plant '¥' back into pipe! (+200)"
                            break
                if hit_any:
                    continue

                fb["x"], fb["y"] = fb_nx, fb_ny
                next_balls.append(fb)
            fireballs = next_balls

            next_birds = []
            for bd in birds:
                if not bd["alive"]:
                    continue
                bd["phase"] += dt * 5.0
                bd["x"] += bd["vx"] * dt
                bd_y = bd["y"] + (0.35 * (1.0 if (int(bd["phase"]) % 2 == 0) else -1.0)) * dt
                bd["y"] = max(1.0, min(float(gh - 3), bd_y))
                if bd["x"] < 0.0:
                    continue
                if abs(px - bd["x"]) < 0.9 and abs(py - bd["y"]) < 0.9:
                    if vy > 0.0 and py < bd["y"] - 0.15:
                        bd["alive"] = False
                        vy = -10.5
                        score += 250
                        status = "Stomped flying bird '€'! (+250)"
                        continue
                    lives -= 1
                    px, py = start_x, start_y
                    vx = vy = 0.0
                    active_dir = 0
                    if lives <= 0:
                        lives = 3
                        score = 0
                        coin_count = 0
                        paused_total = 0.0
                        start_clock = now
                        status = "Hit by flying bird '€'! Out of lives — restarted."
                    else:
                        status = f"Hit by flying bird '€'! Lost a life ({lives} left)."
                    continue
                next_birds.append(bd)
            birds = next_birds

            for en in enemies:
                if not en["alive"]:
                    continue
                step_x = en["x"] + en["vx"] * dt
                ey_i = int(round(en["y"]))
                front_tx = int(round(step_x + (0.45 if en["vx"] > 0 else -0.45)))
                below_ty = ey_i + 1
                if front_tx < 0 or front_tx >= gw or is_solid_tile(grid, front_tx, ey_i) or (below_ty < gh and not is_solid_tile(grid, front_tx, below_ty)):
                    en["vx"] *= -1.0
                else:
                    en["x"] = step_x
                    sy, ok = snap_to_surface(grid, int(round(en["x"])), en["y"], gh)
                    if ok:
                        en["y"] = sy

                if abs(px - en["x"]) < 0.85 and abs(py - en["y"]) < 0.85:
                    if vy > 0.0 and py < en["y"] - 0.15:
                        vy = -10.5
                        if en["kind"] == "T" and not en["shell"]:
                            en["shell"] = True
                            en["vx"] = 13.0 * (1.0 if px < en["x"] else -1.0)
                            score += 200
                            status = "Stomped turtle 'T' into shell 'O'!"
                        else:
                            en["alive"] = False
                            score += 150
                            status = "Stomped enemy! (+150)"
                    else:
                        lives -= 1
                        px, py = start_x, start_y
                        vx = vy = 0.0
                        active_dir = 0
                        if lives <= 0:
                            lives = 3
                            score = 0
                            coin_count = 0
                            paused_total = 0.0
                            start_clock = now
                            status = "Hit by enemy! Out of lives — restarted."
                        else:
                            status = f"Hit by {'turtle' if en['kind'] == 'T' else 'enemy'}! Lives left: {lives}"

            for pp in pipe_plants:
                if pp["stunned"] <= 0.0 and pp["y"] < pp["base_y"] + 0.35:
                    if abs(px - pp["x"]) < 0.9 and abs(py - pp["y"]) < 0.9:
                        lives -= 1
                        px, py = start_x, start_y
                        vx = vy = 0.0
                        active_dir = 0
                        if lives <= 0:
                            lives = 3
                            score = 0
                            coin_count = 0
                            paused_total = 0.0
                            start_clock = now
                            status = "Bitten by pipe plant '¥'! Restarted."
                        else:
                            status = f"Bitten by pipe plant '¥'! Lives left: {lives}"

        view_h = max(6, sh - 4)
        active_now = pause_started if paused and pause_started is not None else now
        elapsed_sec = int(max(0.0, active_now - start_clock - paused_total))
        time_left = max(0, 400 - elapsed_sec)

        stdscr.erase()
        fire_hud = "FIRE[b]:ON" if has_flower else "FIRE[b]:OFF"
        pause_hud = " [PAUSED] " if paused else ""
        hud = f" MARIO {score:06d}  @ x{coin_count:02d}  WORLD 1-1  TIME {time_left:03d}  LIVES {lives}  {fire_hud}{pause_hud} "
        safe_addstr(stdscr, 0, 0, hud[: max(0, sw - 1)].ljust(max(0, sw - 1)), curses.color_pair(4) | curses.A_BOLD)

        for sy_row in range(min(gh, view_h)):
            for sx_col in range(view_w):
                mx = cam_x + sx_col
                if mx >= gw:
                    break
                ch = grid[sy_row][mx]
                draw_ch = ch
                attr = curses.color_pair(4)

                if ch == "=":
                    attr = curses.color_pair(3) | curses.A_BOLD
                elif ch == "#":
                    attr = curses.color_pair(2)
                elif ch in ("[", "]"):
                    attr = curses.color_pair(2) | curses.A_BOLD
                elif ch == "?":
                    draw_ch = "-" if (mx, sy_row) in used_q_blocks else "?"
                    attr = curses.color_pair(2) | curses.A_BOLD
                elif ch == "|":
                    attr = curses.color_pair(3) | curses.A_BOLD
                elif ch in ("/", "\\"):
                    attr = curses.color_pair(3)
                elif ch in ("~", "(", ")"):
                    attr = curses.color_pair(4) | curses.A_BOLD
                elif ch == ">":
                    attr = curses.color_pair(1) | curses.A_BOLD

                safe_addstr(stdscr, 1 + sy_row, 1 + sx_col, draw_ch, attr)

        for cn in coins:
            if not cn["collected"]:
                csx, csy = int(round(cn["x"])) - cam_x, int(round(cn["y"]))
                if 0 <= csx < view_w and 0 <= csy < view_h:
                    safe_addstr(stdscr, 1 + csy, 1 + csx, "@", curses.color_pair(2) | curses.A_BOLD)

        for fl in flowers:
            if not fl["collected"]:
                fsx, fsy = int(round(fl["x"])) - cam_x, int(round(fl["y"]))
                if 0 <= fsx < view_w and 0 <= fsy < view_h:
                    safe_addstr(stdscr, 1 + fsy, 1 + fsx, "F", curses.color_pair(3) | curses.A_BOLD)

        for pp in pipe_plants:
            if pp["stunned"] <= 0.0 and pp["y"] < pp["base_y"] + 0.5:
                psx_p, psy_p = int(round(pp["x"])) - cam_x, int(round(pp["y"]))
                if 0 <= psx_p < view_w and 0 <= psy_p < view_h:
                    safe_addstr(stdscr, 1 + psy_p, 1 + psx_p, "¥", curses.color_pair(1) | curses.A_BOLD)

        for en in enemies:
            if en["alive"]:
                esx, esy = int(round(en["x"])) - cam_x, int(round(en["y"]))
                if 0 <= esx < view_w and 0 <= esy < view_h:
                    if en["kind"] == "T":
                        e_ch = "O" if en["shell"] else "T"
                        e_attr = curses.color_pair(3) | curses.A_BOLD
                    else:
                        e_ch = "e"
                        e_attr = curses.color_pair(1) | curses.A_BOLD
                    safe_addstr(stdscr, 1 + esy, 1 + esx, e_ch, e_attr)

        for bd in birds:
            if bd["alive"]:
                bsx, bsy = int(round(bd["x"])) - cam_x, int(round(bd["y"]))
                if 0 <= bsx < view_w and 0 <= bsy < view_h:
                    safe_addstr(stdscr, 1 + bsy, 1 + bsx, "€", curses.color_pair(1) | curses.A_BOLD)

        for fb in fireballs:
            fbsx, fbsy = int(round(fb["x"])) - cam_x, int(round(fb["y"]))
            if 0 <= fbsx < view_w and 0 <= fbsy < view_h:
                safe_addstr(stdscr, 1 + fbsy, 1 + fbsx, "*", curses.color_pair(1) | curses.A_BOLD)

        psx, psy = int(round(px)) - cam_x, int(round(py))
        if 0 <= psx < view_w and 0 <= psy < view_h:
            safe_addstr(stdscr, 1 + psy, 1 + psx, "M", curses.color_pair(1) | curses.A_BOLD)

        if paused:
            banner = " GAME PAUSED — Press 'p' to resume "
            bx = max(1, 1 + (view_w - len(banner)) // 2)
            by = max(1, 1 + view_h // 2)
            safe_addstr(stdscr, by, bx, banner, curses.color_pair(2) | curses.A_BOLD)

        safe_addstr(stdscr, max(1, sh - 2), 0, status[: max(0, sw - 1)].ljust(max(0, sw - 1)), curses.color_pair(5))
        safe_addstr(stdscr, max(0, sh - 1), 0, " [Left/Right]Move  [Up/PageUp]Jump  [b]Fireball  [p]Pause  [q]Quit "[: max(0, sw - 1)], curses.color_pair(4))
        stdscr.refresh()


if __name__ == "__main__":
    curses.wrapper(main)

