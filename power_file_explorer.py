"""                                        KEY BINDINGS:

-----------------------
Navigation (File List)
-----------------------

• Up Arrow           Move selection up one entry
• Down Arrow           Move selection down one entry
• Right Arrow / Enter  Open selected directory
• Left Arrow / Bksp    Go to parent directory
--------------------------------
Navigation (Top Preview Window)
--------------------------------

j / J                Scroll preview up 1 line
k / K                Scroll preview down 1 line
h / H                Scroll preview left 4 columns
l / L                Scroll preview right 4 columns
u / U                Scroll preview up 1 line
d / D                Scroll preview down 1 line
Page Up              Scroll preview up 1 page
Page Down            Scroll preview down 1 page

--------------------
Actions & Shortcuts
--------------------

• Ctrl + B             Open bash shell in current directory
• Ctrl + L             Toggle line numbers on/off in preview
• Ctrl + N             Prompt for filename and open in nano
• Ctrl + O             Open selected file in nano
• Ctrl + R             Run selected file (.sh, .c, .cpp, .py, .rs, .js)
• Ctrl + X             Delete selected file (with confirmation)
q / Q                Quit file_browser_3.py
"""



#!/usr/bin/env python3
import curses, keyword, os, re, shlex, subprocess, tempfile

MAX_PREVIEW_LINES = 500
MAX_PREVIEW_BYTES = 131072
TMP_DIR = tempfile.gettempdir()
CTRL_B = ord("b") & 0x1F
CTRL_L = ord("l") & 0x1F
CTRL_N = ord("n") & 0x1F
CTRL_O = ord("o") & 0x1F
CTRL_R = ord("r") & 0x1F
CTRL_X = ord("x") & 0x1F

PY_KW = set(keyword.kwlist)
C_KW = {
    "auto", "break", "case", "char", "const", "continue", "default", "do",
    "double", "else", "enum", "extern", "float", "for", "goto", "if",
    "inline", "int", "long", "register", "restrict", "return", "short",
    "signed", "sizeof", "static", "struct", "switch", "typedef", "union",
    "unsigned", "void", "volatile", "while", "_Bool", "_Complex", "_Imaginary",
}
CPP_KW = C_KW | {
    "alignas", "alignof", "and", "and_eq", "asm", "bitand", "bitor", "bool",
    "catch", "char8_t", "char16_t", "char32_t", "class", "compl", "concept",
    "consteval", "constexpr", "constinit", "const_cast", "co_await",
    "co_return", "co_yield", "decltype", "delete", "dynamic_cast", "explicit",
    "export", "false", "friend", "mutable", "namespace", "new", "noexcept",
    "not", "not_eq", "nullptr", "operator", "or", "or_eq", "private",
    "protected", "public", "reinterpret_cast", "requires", "static_assert",
    "static_cast", "template", "this", "thread_local", "throw", "true", "try",
    "typeid", "typename", "using", "virtual", "wchar_t", "xor", "xor_eq",
}
RS_KW = {
    "as", "async", "await", "break", "const", "continue", "crate", "dyn",
    "else", "enum", "extern", "false", "fn", "for", "if", "impl", "in",
    "let", "loop", "match", "mod", "move", "mut", "pub", "ref", "return",
    "self", "Self", "static", "struct", "super", "trait", "true", "type",
    "unsafe", "use", "where", "while",
}

TOKEN_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b|\b\d+(?:\.\d+)?\b")
STR_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
HAS_RGB_GOLD = False
KW_STYLE_COUNT = 4

def get_syntax_mode(filename):
    if filename.endswith(".py"):
        return "py"
    if filename.endswith(".c"):
        return "c"
    if filename.endswith(".cpp"):
        return "cpp"
    if filename.endswith(".rs"):
        return "rs"
    return None

def get_kw_set(syntax_mode):
    if syntax_mode == "py":
        return PY_KW
    if syntax_mode == "c":
        return C_KW
    if syntax_mode == "cpp":
        return CPP_KW
    if syntax_mode == "rs":
        return RS_KW
    return set()

def kw_style_for_token(tok):
    bucket = sum(ord(ch) for ch in tok) % KW_STYLE_COUNT
    return 1 + bucket

def load_entries(path):
    entries = []
    parent = os.path.dirname(path)
    if parent and parent != path:
        entries.append(("..", parent, True))
    try:
        names = sorted(os.listdir(path), key=lambda n: (not os.path.isdir(os.path.join(path, n)), n.lower()))
    except OSError as e:
        return entries, f"[Error reading directory: {e}]"
    for name in names:
        full = os.path.join(path, name)
        entries.append((name, full, os.path.isdir(full)))
    return entries, None

def load_preview(entry):
    if not entry:
        return "NONE", ["No file selected."], None
    name, full_path, is_dir = entry
    if is_dir:
        return f"DIR: {name}", ["Directory selected. Press Right Arrow or Enter to open."], None
    syntax_mode = get_syntax_mode(name)
    try:
        size = os.path.getsize(full_path)
        with open(full_path, "rb") as f:
            raw = f.read(MAX_PREVIEW_BYTES)
        if b"\x00" in raw:
            return name, [f"[Binary file ({size} bytes) - preview skipped]"], None
        text = raw.decode("utf-8", errors="replace")
        lines = text.splitlines() or ["[Empty file]"]
        if len(lines) > MAX_PREVIEW_LINES:
            lines = lines[:MAX_PREVIEW_LINES] + [f"... (truncated at {MAX_PREVIEW_LINES} lines) ..."]
        return name, lines, syntax_mode
    except OSError as e:
        return name, [f"[Cannot read file: {e}]"], None

def draw_code_line(pwin, row_y, start_x, expanded_line, h_scroll, avail_w, syntax_mode):
    if avail_w <= 0:
        return
    kw_set = get_kw_set(syntax_mode)
    styles = [0] * len(expanded_line)
    comment_prefix = "#" if syntax_mode == "py" else "//"
    comment_pos = expanded_line.find(comment_prefix)
    code_end = comment_pos if comment_pos != -1 else len(expanded_line)

    for m in TOKEN_RE.finditer(expanded_line[:code_end]):
        tok = m.group(0)
        if tok in kw_set:
            st = kw_style_for_token(tok)
            for idx_c in range(m.start(), m.end()):
                styles[idx_c] = st
        elif tok[0].isdigit():
            for idx_c in range(m.start(), m.end()):
                styles[idx_c] = 5

    for m in STR_RE.finditer(expanded_line[:code_end]):
        for idx_c in range(m.start(), m.end()):
            styles[idx_c] = 7

    if comment_pos != -1:
        for idx_c in range(comment_pos, len(expanded_line)):
            styles[idx_c] = 6

    visible_end = min(len(expanded_line), h_scroll + avail_w)
    if h_scroll >= visible_end:
        return

    gold_attr = (curses.color_pair(5) | curses.A_BOLD) if HAS_RGB_GOLD else (curses.color_pair(2) | curses.A_BOLD)
    attr_map = {
        0: curses.color_pair(4),
        1: curses.color_pair(1) | curses.A_BOLD,
        2: curses.color_pair(2) | curses.A_BOLD,
        3: curses.color_pair(3) | curses.A_BOLD,
        4: curses.color_pair(4) | curses.A_BOLD,
        5: curses.color_pair(2) | curses.A_BOLD,
        6: curses.color_pair(3),
        7: gold_attr,
    }

    cur_x = start_x
    seg_start = h_scroll
    seg_st = styles[seg_start]
    for pos in range(seg_start + 1, visible_end + 1):
        at_end = pos == visible_end
        if at_end or styles[pos] != seg_st:
            chunk = expanded_line[seg_start:pos]
            try:
                pwin.addstr(row_y, cur_x, chunk, attr_map[seg_st])
            except curses.error:
                pass
            cur_x += len(chunk)
            seg_start = pos
            if not at_end:
                seg_st = styles[pos]

def restore_curses(stdscr):
    curses.reset_prog_mode()
    curses.curs_set(0)
    stdscr.keypad(True)
    stdscr.clear()
    stdscr.refresh()

def run_external(stdscr, cmd, pause=True, cwd=None):
    curses.def_prog_mode()
    curses.endwin()
    try:
        if isinstance(cmd, list):
            subprocess.run(cmd, cwd=cwd)
        else:
            subprocess.run(cmd, shell=True, cwd=cwd)
    except OSError as e:
        print(f"\nExecution error: {e}")
    finally:
        if pause:
            input("\nPress Enter to return to file browser...")
        restore_curses(stdscr)

def create_or_open_nano(stdscr, cwd):
    curses.def_prog_mode()
    curses.endwin()
    try:
        fname = input(f"New/open file in {cwd}: ").strip()
    except (EOFError, KeyboardInterrupt):
        fname = ""
    if not fname:
        restore_curses(stdscr)
        return None
    target = os.path.abspath(os.path.join(cwd, fname))
    try:
        subprocess.run(["nano", target])
    except OSError as e:
        print(f"\nFailed to launch nano: {e}")
        input("\nPress Enter to return to file browser...")
    finally:
        restore_curses(stdscr)
    return target

def delete_selected_file(stdscr, name, full_path):
    curses.def_prog_mode()
    curses.endwin()
    try:
        ans = input(f"\n\nDelete: {name} ??\n\n1) Yes    2) Cancel\n\n: ").strip().lower()
        if ans in ("1", "y"):
            os.remove(full_path)
            return True
    except (EOFError, KeyboardInterrupt):
        pass
    except OSError as e:
        print(f"\nDelete error: {e}")
        input("\nPress Enter to return to file browser...")
    finally:
        restore_curses(stdscr)
    return False

def run_selected_file(stdscr, full_path):
    q = shlex.quote(full_path)
    out_c = shlex.quote(os.path.join(TMP_DIR, "fb_c_out"))
    out_cpp = shlex.quote(os.path.join(TMP_DIR, "fb_cpp_out"))
    out_rs = shlex.quote(os.path.join(TMP_DIR, "fb_rs_out"))
    if full_path.endswith(".sh"):
        run_external(stdscr, ["sh", full_path])
    elif full_path.endswith(".c"):
        run_external(stdscr, f"gcc {q} -o {out_c} && {out_c}")
    elif full_path.endswith(".cpp"):
        run_external(stdscr, f"g++ {q} -o {out_cpp} && {out_cpp}")
    elif full_path.endswith(".py"):
        run_external(stdscr, ["python3", full_path])
    elif full_path.endswith(".rs"):
        run_external(stdscr, f"rustc {q} -o {out_rs} && {out_rs}")
    elif full_path.endswith(".js"):
        run_external(stdscr, ["node", full_path])
    else:
        run_external(stdscr, f"echo Unsupported file extension: {q}")

def init_colors():
    global HAS_RGB_GOLD
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_GREEN, -1)
    curses.init_pair(4, curses.COLOR_WHITE, -1)
    HAS_RGB_GOLD = False
    if curses.can_change_color() and curses.COLORS >= 16:
        try:
            gold_idx = 14
            curses.init_color(gold_idx, 1000, 843, 0)
            curses.init_pair(5, gold_idx, -1)
            HAS_RGB_GOLD = True
        except curses.error:
            HAS_RGB_GOLD = False

def main(stdscr):
    curses.curs_set(0)
    stdscr.keypad(True)
    init_colors()

    cwd = os.path.abspath(os.getcwd())
    idx = 0
    list_scroll = 0
    view_scroll = 0
    h_scroll = 0
    show_line_nums = False
    last_target = None
    preview_title = "PREVIEW"
    preview_lines = []
    preview_syntax = None

    while True:
        sh, sw = stdscr.getmaxyx()
        if sh < 10 or sw < 24:
            stdscr.erase()
            stdscr.addstr(0, 0, "Terminal too small (min 24x10).")
            stdscr.refresh()
            if stdscr.getch() in (ord("q"), ord("Q")):
                return
            continue

        entries, err = load_entries(cwd)
        if idx >= len(entries):
            idx = max(0, len(entries) - 1)

        cur_entry = entries[idx] if entries else None
        target_key = (cwd, cur_entry[1] if cur_entry else None, err)
        if target_key != last_target:
            last_target = target_key
            view_scroll = 0
            h_scroll = 0
            if err:
                preview_title = "ERROR"
                preview_lines = [err]
                preview_syntax = None
            else:
                preview_title, preview_lines, preview_syntax = load_preview(cur_entry)

        list_h = min(5, max(3, sh // 5))
        top_h = max(4, sh - list_h - 2)
        list_top = top_h + 1
        inner_h = max(1, top_h - 2)
        inner_w = max(1, sw - 2)

        lnum_w = (len(str(max(1, len(preview_lines)))) + 3) if show_line_nums else 0
        if show_line_nums and lnum_w >= inner_w:
            lnum_w = 0
        code_avail_w = max(1, inner_w - lnum_w)

        max_view_scroll = max(0, len(preview_lines) - inner_h)
        view_scroll = max(0, min(view_scroll, max_view_scroll))
        max_line_len = max((len(l.replace("\t", "    ")) for l in preview_lines), default=0)
        max_h_scroll = max(0, max_line_len - code_avail_w)
        h_scroll = max(0, min(h_scroll, max_h_scroll))

        if idx < list_scroll:
            list_scroll = idx
        elif idx >= list_scroll + list_h:
            list_scroll = idx - list_h + 1

        stdscr.erase()

        pwin = curses.newwin(top_h, sw, 0, 0)
        pwin.attron(curses.color_pair(1))
        pwin.box()
        pwin.attroff(curses.color_pair(1))
        try:
            pos_tag = f" [{view_scroll + 1}/{max(1, len(preview_lines))}]" if len(preview_lines) > inner_h else ""
            col_tag = f" +{h_scroll}" if h_scroll > 0 else ""
            ln_tag = " #LN" if show_line_nums else ""
            hdr_title = f" {preview_title}{pos_tag}{col_tag}{ln_tag} "
            pwin.addstr(0, 2, hdr_title[: max(1, sw - 5)], curses.color_pair(2) | curses.A_BOLD)
        except curses.error:
            pass

        num_digits = len(str(max(1, len(preview_lines))))
        for i in range(inner_h):
            li = view_scroll + i
            if li >= len(preview_lines):
                break
            cur_x = 1
            if show_line_nums and lnum_w > 0:
                ln_str = f"{li + 1:>{num_digits}} | "
                try:
                    pwin.addstr(1 + i, cur_x, ln_str[:lnum_w], curses.color_pair(3))
                except curses.error:
                    pass
                cur_x += lnum_w

            expanded = preview_lines[li].replace("\t", "    ")
            if preview_syntax:
                draw_code_line(pwin, 1 + i, cur_x, expanded, h_scroll, code_avail_w, preview_syntax)
            else:
                line = expanded[h_scroll:]
                try:
                    pwin.addstr(1 + i, cur_x, line[:code_avail_w], curses.color_pair(4))
                except curses.error:
                    pass

        dir_hdr = f" DIR: {cwd} "
        try:
            stdscr.addstr(top_h, 0, dir_hdr[: sw - 1].ljust(sw - 1), curses.color_pair(3) | curses.A_BOLD)
        except curses.error:
            pass

        for row in range(list_h):
            e_idx = list_scroll + row
            if e_idx >= len(entries):
                break
            name, _, is_dir = entries[e_idx]
            label = f"{name}/" if is_dir and name != ".." else name
            attr = (curses.color_pair(1) | curses.A_BOLD) if is_dir else curses.color_pair(4)
            if e_idx == idx:
                attr = curses.color_pair(2) | curses.A_BOLD | curses.A_REVERSE
            try:
                stdscr.addstr(list_top + row, 0, label[: sw - 1].ljust(sw - 1), attr)
            except curses.error:
                pass

        help_txt = " [Up/Dn]File [J/K]Up/Dn [H/L]L/R [^L]#LN [^B]Bash [^N]New [^O]Nano [^R]Run [^X]Del [Q]Quit "
        try:
            stdscr.addstr(sh - 1, 0, help_txt[: sw - 1].ljust(sw - 1), curses.color_pair(1) | curses.A_BOLD)
        except curses.error:
            pass

        stdscr.refresh()
        pwin.refresh()

        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            return
        elif key == curses.KEY_UP:
            if entries:
                idx = (idx - 1) % len(entries)
        elif key == curses.KEY_DOWN:
            if entries:
                idx = (idx + 1) % len(entries)
        elif key in (ord("j"), ord("J"), ord("u"), ord("U")):
            view_scroll = max(0, view_scroll - 1)
        elif key in (ord("k"), ord("K"), ord("d"), ord("D")):
            view_scroll = min(max_view_scroll, view_scroll + 1)
        elif key in (ord("h"), ord("H")):
            h_scroll = max(0, h_scroll - 4)
        elif key in (ord("l"), ord("L")):
            h_scroll = min(max_h_scroll, h_scroll + 4)
        elif key == curses.KEY_PPAGE:
            view_scroll = max(0, view_scroll - inner_h)
        elif key == curses.KEY_NPAGE:
            view_scroll = min(max_view_scroll, view_scroll + inner_h)
        elif key == CTRL_L:
            show_line_nums = not show_line_nums
        elif key == CTRL_B:
            run_external(stdscr, ["bash"], pause=False, cwd=cwd)
            last_target = None
        elif key == CTRL_N:
            target = create_or_open_nano(stdscr, cwd)
            if target:
                updated_entries, _ = load_entries(cwd)
                for i_e, (_, full_e, _) in enumerate(updated_entries):
                    if os.path.abspath(full_e) == target:
                        idx = i_e
                        break
                last_target = None
        elif key == CTRL_O:
            if cur_entry and not cur_entry[2]:
                run_external(stdscr, ["nano", cur_entry[1]], pause=False)
                last_target = None
        elif key == CTRL_R:
            if cur_entry and not cur_entry[2]:
                run_selected_file(stdscr, cur_entry[1])
                last_target = None
        elif key == CTRL_X:
            if cur_entry and not cur_entry[2] and cur_entry[0] != "..":
                if delete_selected_file(stdscr, cur_entry[0], cur_entry[1]):
                    last_target = None
        elif key in (curses.KEY_LEFT, curses.KEY_BACKSPACE, 127, 8):
            parent = os.path.dirname(cwd)
            if parent and parent != cwd:
                cwd = parent
                idx = 0
                list_scroll = 0
        elif key in (curses.KEY_RIGHT, ord("\n"), ord("\r"), curses.KEY_ENTER):
            if entries:
                _, full, is_dir = entries[idx]
                if is_dir:
                    cwd = os.path.abspath(full)
                    idx = 0
                    list_scroll = 0

if __name__ == "__main__":
    curses.wrapper(main)


