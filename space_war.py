"""
Controls:

A / Left Arrow  : Move Left
D / Right Arrow : Move Right
W / Up Arrow    : Move Up
Z / Down Arrow  : Move Down
space / "k" : Shoot
"p" : Pause / Resume 
"q" : Exit game.
"""

#!/usr/bin/env python3
"""
Terminal Asteroids Game using Python's built-in `curses` library.

Controls:
  A / Left Arrow  : Move Left
  D / Right Arrow : Move Right
  W / Up Arrow    : Move Up
  Z / Down Arrow  : Move Down
  Space           : Shoot
  P               : Pause / Resume
  Q               : Quit
"""

import curses
import math
import random
import time


class Entity:
    def __init__(self, x, y, vx, vy, symbol, color_pair, hp=1, points=10):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.symbol = symbol
        self.color_pair = color_pair
        self.hp = hp
        self.points = points

    def update(self, max_x, max_y, wrap=False):
        self.x += self.vx
        self.y += self.vy
        if wrap:
            if self.x < 1:
                self.x = max_x - 2
            elif self.x >= max_x - 1:
                self.x = 1
            if self.y < 2:
                self.y = max_y - 2
            elif self.y >= max_y - 1:
                self.y = 2


class Particle:
    def __init__(self, x, y, vx, vy, char, color_pair, life):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.char = char
        self.color_pair = color_pair
        self.life = life

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    # Pair 1: Player (Bright Cyan)
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    # Pair 2: Player Lasers (Bright Yellow)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    # Pair 3: Asteroids (White / Grey)
    curses.init_pair(3, curses.COLOR_WHITE, -1)
    # Pair 4: Enemy UFOs / Fighters (Bright Red)
    curses.init_pair(4, curses.COLOR_RED, -1)
    # Pair 5: Enemy Lasers / Hazards (Magenta)
    curses.init_pair(5, curses.COLOR_MAGENTA, -1)
    # Pair 6: Power-ups / Shields (Bright Green)
    curses.init_pair(6, curses.COLOR_GREEN, -1)
    # Pair 7: Stars / Background (Blue)
    curses.init_pair(7, curses.COLOR_BLUE, -1)


def spawn_explosion(particles, x, y, color_pair, count=8):
    chars = ["*", "+", ".", "x", "o"]
    for _ in range(count):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(0.2, 1.2)
        vx = math.cos(angle) * speed * 1.5  # account for terminal aspect ratio
        vy = math.sin(angle) * speed * 0.75
        particles.append(
            Particle(x, y, vx, vy, random.choice(chars), color_pair, random.randint(5, 12))
        )


def draw_centered(stdscr, y, text, attr=0):
    _, max_x = stdscr.getmaxyx()
    x = max(0, (max_x - len(text)) // 2)
    try:
        stdscr.addstr(y, x, text[: max_x - 1], attr)
    except curses.error:
        pass


def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    init_colors()

    max_y, max_x = stdscr.getmaxyx()
    if max_y < 20 or max_x < 50:
        stdscr.nodelay(False)
        stdscr.addstr(0, 0, "Terminal too small! Resize to at least 50x20 and restart.")
        stdscr.getch()
        return

    def reset_game():
        my, mx = stdscr.getmaxyx()
        stars = [
            (random.randint(1, mx - 2), random.randint(2, my - 2), random.choice([".", "·", "+"]))
            for _ in range((mx * my) // 45)
        ]
        return {
            "px": mx // 4,
            "py": my // 2,
            "lives": 3,
            "score": 0,
            "wave": 1,
            "invuln": 30,
            "rapid_fire": 0,
            "bullets": [],
            "enemy_bullets": [],
            "asteroids": [],
            "enemies": [],
            "obstacles": [],
            "powerups": [],
            "particles": [],
            "stars": stars,
            "paused": False,
            "game_over": False,
            "tick": 0,
            "shoot_cooldown": 0,
        }

    state = reset_game()

    def spawn_asteroid(mx, my, size="L", x=None, y=None):
        if x is None:
            x = mx - 3
        if y is None:
            y = random.randint(3, my - 3)
        vy = random.uniform(-0.25, 0.25)
        if size == "L":
            vx = -random.uniform(0.25, 0.55)
            return Entity(x, y, vx, vy, "(O)", 3, hp=3, points=30)
        elif size == "M":
            vx = -random.uniform(0.4, 0.8)
            return Entity(x, y, vx, vy, "<*>", 3, hp=2, points=20)
        else:
            vx = -random.uniform(0.6, 1.1)
            return Entity(x, y, vx, vy, "o", 3, hp=1, points=10)

    def spawn_enemy(mx, my, wave):
        y = random.randint(3, my - 3)
        kind = random.choice(["fighter", "ufo", "mine_layer"])
        if kind == "fighter":
            return Entity(mx - 4, y, -random.uniform(0.5, 0.9), random.choice([-0.2, 0.2]), "<=X", 4, hp=2, points=50)
        elif kind == "ufo":
            return Entity(mx - 4, y, -random.uniform(0.3, 0.6), 0.0, "<UFO>", 4, hp=3, points=80)
        else:
            return Entity(mx - 4, y, -0.35, random.uniform(-0.15, 0.15), "{#}", 5, hp=2, points=60)

    def spawn_obstacle(mx, my):
        # Indestructible or heavy space debris / plasma barrier
        y = random.randint(3, my - 4)
        length = random.randint(2, 4)
        return {
            "x": float(mx - 2),
            "y": y,
            "len": length,
            "vx": -0.3,
        }

    TARGET_FPS = 30
    FRAME_TIME = 1.0 / TARGET_FPS

    while True:
        frame_start = time.time()
        max_y, max_x = stdscr.getmaxyx()

        # --- INPUT HANDLING ---
        key = stdscr.getch()
        while key != -1:
            if key in (ord("q"), ord("Q")):
                return
            if key in (ord("p"), ord("P")) and not state["game_over"]:
                state["paused"] = not state["paused"]

            if state["game_over"]:
                if key in (ord("r"), ord("R"), ord(" ")):
                    state = reset_game()
            elif not state["paused"]:
                # Movement: a/left, d/right, w/up, z/down
                if key in (ord("a"), ord("A"), curses.KEY_LEFT):
                    state["px"] = max(2, state["px"] - 2)
                elif key in (ord("d"), ord("D"), curses.KEY_RIGHT):
                    state["px"] = min(max_x - 5, state["px"] + 2)
                elif key in (ord("w"), ord("W"), curses.KEY_UP):
                    state["py"] = max(2, state["py"] - 1)
                elif key in (ord("z"), ord("Z"), curses.KEY_DOWN):
                    state["py"] = min(max_y - 2, state["py"] + 1)
                elif key == ord(" ") or key == ord("k"):
                    if state["shoot_cooldown"] <= 0:
                        state["bullets"].append(
                            Entity(state["px"] + 3, state["py"], 1.8, 0.0, "─", 2)
                        )
                        if state["rapid_fire"] > 0:
                            # Spread shot when powered up
                            state["bullets"].append(
                                Entity(state["px"] + 3, state["py"], 1.7, -0.25, "╱", 2)
                            )
                            state["bullets"].append(
                                Entity(state["px"] + 3, state["py"], 1.7, 0.25, "╲", 2)
                            )
                            state["shoot_cooldown"] = 3
                        else:
                            state["shoot_cooldown"] = 5
            key = stdscr.getch()

        # --- GAME LOGIC UPDATE ---
        if not state["paused"] and not state["game_over"]:
            state["tick"] += 1
            if state["invuln"] > 0:
                state["invuln"] -= 1
            if state["rapid_fire"] > 0:
                state["rapid_fire"] -= 1
            if state["shoot_cooldown"] > 0:
                state["shoot_cooldown"] -= 1

            # Wave progression
            state["wave"] = 1 + state["score"] // 400

            # Parallax background stars
            if state["tick"] % 2 == 0:
                new_stars = []
                for sx, sy, schar in state["stars"]:
                    sx -= 1
                    if sx < 1:
                        sx = max_x - 2
                        sy = random.randint(2, max_y - 2)
                    new_stars.append((sx, sy, schar))
                state["stars"] = new_stars

            # Spawning entities
            asteroid_rate = max(14, 38 - state["wave"] * 3)
            if state["tick"] % asteroid_rate == 0:
                size = random.choices(["L", "M", "S"], weights=[3, 4, 3])[0]
                state["asteroids"].append(spawn_asteroid(max_x, max_y, size))

            enemy_rate = max(35, 95 - state["wave"] * 6)
            if state["tick"] % enemy_rate == 0:
                state["enemies"].append(spawn_enemy(max_x, max_y, state["wave"]))

            if state["tick"] % 130 == 0:
                state["obstacles"].append(spawn_obstacle(max_x, max_y))

            # Update player bullets
            for b in state["bullets"]:
                b.update(max_x, max_y)
            state["bullets"] = [
                b for b in state["bullets"] if 1 <= b.x < max_x - 1 and 2 <= b.y < max_y - 1
            ]

            # Update enemy bullets
            for eb in state["enemy_bullets"]:
                eb.update(max_x, max_y)
            state["enemy_bullets"] = [
                eb for eb in state["enemy_bullets"] if 1 <= eb.x < max_x - 1 and 2 <= eb.y < max_y - 1
            ]

            # Update asteroids
            for a in state["asteroids"]:
                a.update(max_x, max_y)
                if a.y <= 2 or a.y >= max_y - 2:
                    a.vy *= -1
            state["asteroids"] = [a for a in state["asteroids"] if a.x > 1]

            # Update enemies & enemy firing
            for e in state["enemies"]:
                e.update(max_x, max_y)
                if e.y <= 2 or e.y >= max_y - 2:
                    e.vy *= -1
                if e.symbol == "<UFO>" and state["tick"] % 15 == 0:
                    e.vy = random.choice([-0.35, 0.0, 0.35])

                # Enemy shooting
                if random.random() < 0.025 + (state["wave"] * 0.003):
                    if e.symbol == "<UFO>":
                        # Aim roughly toward player
                        dx = state["px"] - e.x
                        dy = state["py"] - e.y
                        dist = max(1.0, math.hypot(dx, dy))
                        state["enemy_bullets"].append(
                            Entity(e.x - 1, e.y, (dx / dist) * 1.1, (dy / dist) * 0.6, "*", 5)
                        )
                    else:
                        state["enemy_bullets"].append(
                            Entity(e.x - 1, e.y, -1.1, 0.0, "«", 5)
                        )
            state["enemies"] = [e for e in state["enemies"] if e.x > 1]

            # Update obstacles (indestructible space walls)
            for obs in state["obstacles"]:
                obs["x"] += obs["vx"]
            state["obstacles"] = [obs for obs in state["obstacles"] if obs["x"] > 1]

            # Update powerups
            for p in state["powerups"]:
                p.update(max_x, max_y)
            state["powerups"] = [p for p in state["powerups"] if p.x > 1]

            # Update particles
            for pt in state["particles"]:
                pt.update()
            state["particles"] = [pt for pt in state["particles"] if pt.life > 0]

            # --- COLLISIONS ---
            # 1. Player bullets vs Obstacles (blocked!)
            remaining_bullets = []
            for b in state["bullets"]:
                hit_obs = False
                for obs in state["obstacles"]:
                    if abs(b.x - obs["x"]) < 1.2 and obs["y"] <= round(b.y) < obs["y"] + obs["len"]:
                        hit_obs = True
                        spawn_explosion(state["particles"], b.x, b.y, 5, count=3)
                        break
                if not hit_obs:
                    remaining_bullets.append(b)
            state["bullets"] = remaining_bullets

            # 2. Player bullets vs Asteroids
            remaining_bullets = []
            new_asteroids = []
            for b in state["bullets"]:
                hit = False
                for a in state["asteroids"]:
                    if abs(b.x - a.x) <= len(a.symbol) * 0.7 and abs(b.y - a.y) < 1.1:
                        hit = True
                        a.hp -= 1
                        spawn_explosion(state["particles"], b.x, b.y, 2, count=3)
                        if a.hp <= 0:
                            state["score"] += a.points
                            spawn_explosion(state["particles"], a.x, a.y, 3, count=8)
                            # Split large/medium asteroids into smaller ones
                            if a.symbol == "(O)":
                                new_asteroids.append(spawn_asteroid(max_x, max_y, "M", a.x, max(3, a.y - 1)))
                                new_asteroids.append(spawn_asteroid(max_x, max_y, "M", a.x, min(max_y - 3, a.y + 1)))
                            elif a.symbol == "<*>":
                                new_asteroids.append(spawn_asteroid(max_x, max_y, "S", a.x, a.y))
                            # Chance to drop power-up
                            if random.random() < 0.12:
                                p_sym = random.choice(["[+]", "[W]"])
                                state["powerups"].append(Entity(a.x, a.y, -0.35, 0.0, p_sym, 6))
                        break
                if not hit:
                    remaining_bullets.append(b)
            state["bullets"] = remaining_bullets
            state["asteroids"] = [a for a in state["asteroids"] if a.hp > 0] + new_asteroids

            # 3. Player bullets vs Enemies
            remaining_bullets = []
            for b in state["bullets"]:
                hit = False
                for e in state["enemies"]:
                    if abs(b.x - e.x) <= len(e.symbol) * 0.7 and abs(b.y - e.y) < 1.1:
                        hit = True
                        e.hp -= 1
                        spawn_explosion(state["particles"], b.x, b.y, 4, count=4)
                        if e.hp <= 0:
                            state["score"] += e.points
                            spawn_explosion(state["particles"], e.x, e.y, 4, count=12)
                            if random.random() < 0.25:
                                p_sym = random.choice(["[+]", "[W]"])
                                state["powerups"].append(Entity(e.x, e.y, -0.35, 0.0, p_sym, 6))
                        break
                if not hit:
                    remaining_bullets.append(b)
            state["bullets"] = remaining_bullets
            state["enemies"] = [e for e in state["enemies"] if e.hp > 0]

            # 4. Player vs Power-ups
            px, py = state["px"], state["py"]
            remaining_powerups = []
            for p in state["powerups"]:
                if abs(px + 1 - p.x) <= 2.5 and abs(py - p.y) < 1.2:
                    if p.symbol == "[+]":
                        state["lives"] = min(5, state["lives"] + 1)
                    elif p.symbol == "[W]":
                        state["rapid_fire"] = 240  # 8 seconds of triple spread shot
                    state["score"] += 25
                    spawn_explosion(state["particles"], p.x, p.y, 6, count=6)
                else:
                    remaining_powerups.append(p)
            state["powerups"] = remaining_powerups

            # 5. Player vs Hazards (Asteroids, Enemies, Enemy Bullets, Obstacles)
            if state["invuln"] <= 0:
                player_hit = False

                for a in state["asteroids"]:
                    if abs(px + 1 - a.x) <= (len(a.symbol) / 2 + 1.5) and abs(py - a.y) < 1.0:
                        player_hit = True
                        a.hp = 0
                        break

                if not player_hit:
                    for e in state["enemies"]:
                        if abs(px + 1 - e.x) <= (len(e.symbol) / 2 + 1.5) and abs(py - e.y) < 1.0:
                            player_hit = True
                            e.hp = 0
                            break

                if not player_hit:
                    for eb in state["enemy_bullets"]:
                        if abs(px + 1 - eb.x) <= 1.5 and abs(py - eb.y) < 0.9:
                            player_hit = True
                            eb.x = -10
                            break

                if not player_hit:
                    for obs in state["obstacles"]:
                        if abs(px + 1 - obs["x"]) <= 1.5 and obs["y"] <= py < obs["y"] + obs["len"]:
                            player_hit = True
                            break

                if player_hit:
                    state["lives"] -= 1
                    state["invuln"] = 45
                    state["rapid_fire"] = 0
                    spawn_explosion(state["particles"], px + 1, py, 1, count=16)
                    if state["lives"] <= 0:
                        state["game_over"] = True

        # --- RENDERING ---
        stdscr.erase()

        # Draw Border
        try:
            stdscr.attron(curses.color_pair(7))
            stdscr.border()
            stdscr.attroff(curses.color_pair(7))
        except curses.error:
            pass

        # Top HUD Bar
        lives_str = "♥ " * state["lives"]
        weapon_str = "TRIPLE-SHOT" if state["rapid_fire"] > 0 else "STANDARD"
        hud = (
            f" SCORE: {state['score']:05d} | WAVE: {state['wave']} | "
            f"LIVES: {lives_str:<10} | WEAPON: {weapon_str} | [P]ause [Q]uit "
        )
        try:
            stdscr.addstr(0, 2, hud[: max_x - 4], curses.color_pair(2) | curses.A_BOLD)
        except curses.error:
            pass

        # Stars
        for sx, sy, schar in state["stars"]:
            try:
                stdscr.addch(int(sy), int(sx), schar, curses.color_pair(7) | curses.A_DIM)
            except curses.error:
                pass

        # Obstacles (Indestructible Energy Barriers)
        for obs in state["obstacles"]:
            ox = int(round(obs["x"]))
            for dy in range(obs["len"]):
                oy = obs["y"] + dy
                if 1 <= ox < max_x - 1 and 2 <= oy < max_y - 1:
                    try:
                        stdscr.addch(oy, ox, "█", curses.color_pair(5) | curses.A_BOLD)
                    except curses.error:
                        pass

        # Power-ups
        for p in state["powerups"]:
            try:
                stdscr.addstr(
                    int(round(p.y)),
                    int(round(p.x)),
                    p.symbol,
                    curses.color_pair(p.color_pair) | curses.A_BOLD,
                )
            except curses.error:
                pass

        # Asteroids
        for a in state["asteroids"]:
            try:
                stdscr.addstr(
                    int(round(a.y)),
                    int(round(a.x)),
                    a.symbol,
                    curses.color_pair(a.color_pair),
                )
            except curses.error:
                pass

        # Enemies
        for e in state["enemies"]:
            try:
                stdscr.addstr(
                    int(round(e.y)),
                    int(round(e.x)),
                    e.symbol,
                    curses.color_pair(e.color_pair) | curses.A_BOLD,
                )
            except curses.error:
                pass


       # Bullets
        for b in state["bullets"]:
            try:
                stdscr.addstr(
                    int(round(b.y)),
                    int(round(b.x)),
                    b.symbol,
                    curses.color_pair(b.color_pair) | curses.A_BOLD,
                )
            except curses.error:
                pass

        for eb in state["enemy_bullets"]:
            try:
                stdscr.addstr(
                    int(round(eb.y)),
                    int(round(eb.x)),
                    eb.symbol,
                    curses.color_pair(eb.color_pair) | curses.A_BOLD,
                )
            except curses.error:
                pass

        # Particles
        for pt in state["particles"]:
            px_i, py_i = int(round(pt.x)), int(round(pt.y))
            if 1 <= px_i < max_x - 1 and 2 <= py_i < max_y - 1:
                try:
                    stdscr.addch(py_i, px_i, pt.char, curses.color_pair(pt.color_pair))
                except curses.error:
                    pass

        # Player Ship (flashes when invulnerable)
        if not state["game_over"]:
            if state["invuln"] == 0 or (state["tick"] % 4 < 2):
                ship = "=>=>" if state["rapid_fire"] > 0 else "=>>"
                try:
                    stdscr.addstr(
                        int(state["py"]),
                        int(state["px"]),
                        ship,
                        curses.color_pair(1) | curses.A_BOLD,
                    )
                except curses.error:
                    pass

        # Overlays
        if state["paused"]:
            cy = max_y // 2
            draw_centered(stdscr, cy - 1, "==============================", curses.color_pair(2) | curses.A_BOLD)
            draw_centered(stdscr, cy,     "         GAME PAUSED          ", curses.color_pair(2) | curses.A_BOLD)
            draw_centered(stdscr, cy + 1, "   Press 'P' to Resume Play   ", curses.color_pair(1))
            draw_centered(stdscr, cy + 2, "==============================", curses.color_pair(2) | curses.A_BOLD)

        elif state["game_over"]:
            cy = max_y // 2
            draw_centered(stdscr, cy - 2, "====================================", curses.color_pair(4) | curses.A_BOLD)
            draw_centered(stdscr, cy - 1, "             GAME OVER              ", curses.color_pair(4) | curses.A_BOLD)
            draw_centered(stdscr, cy,     f"       FINAL SCORE: {state['score']:05d}           ", curses.color_pair(2) | curses.A_BOLD)
            draw_centered(stdscr, cy + 1, "   Press 'R' to Restart or 'Q' Quit ", curses.color_pair(1))
            draw_centered(stdscr, cy + 2, "====================================", curses.color_pair(4) | curses.A_BOLD)

        stdscr.refresh()

        # Maintain consistent 30 FPS
        elapsed = time.time() - frame_start
        if elapsed < FRAME_TIME:
            time.sleep(FRAME_TIME - elapsed)


if __name__ == "__main__":
    curses.wrapper(main)

