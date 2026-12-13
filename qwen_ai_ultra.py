
"""
Key Bindings:

• Control + c :

Toggle syntax highlighting ON or OFF in the output window.

• Control + g :

Send the prompt from the bottom input window to Qwen and stream the response (or exit if typing "exit").

• Control + k :

Clear the top output window (1 / top), bottom input window (2 / bottom), or both (3 / both).

• Control + q :

Stop any active stream and exit the application cleanly.

• Control + r :

Prompt for a file extension, run the code in the bottom input window (.s, .py, .js, .go, .c, .cpp, .rs, or bash fallback), and pause before returning.

• Control + s :

Choose top (1 / top) or bottom (2 / bottom) window content, enter a filename, and save as UTF-8 text.

• Control + t :

Open an interactive bash subshell in the terminal.

• Control + v :

Stop an active Qwen response stream mid-generation.

• Tab         :

Insert four spaces of indentation into the bottom input window.

"""





from time import sleep
import asyncio
import json
import os
import tempfile
import threading
from pathlib import Path

import requests

from prompt_toolkit.application import Application, run_in_terminal
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, HSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.widgets import TextArea
from prompt_toolkit.lexers import PygmentsLexer, DynamicLexer, SimpleLexer
from prompt_toolkit.styles import Style, merge_styles, style_from_pygments_cls

from pygments.lexers import PythonLexer
from pygments.styles import get_style_by_name


ORANGE = "\033[1;38;2;255;170;0m"
GREY = "\033[1;38;2;200;200;200m"
RESET = "\033[0m"

file_name = "code"

URL = "http://127.0.0.1:9000/v1/chat/completions"

PYGMENTS_THEME = "lightbulb"

MAX_TOKENS = 768
TEMPERATURE = 0.7
TIMEOUT = 300

messages = [
    {
        "role": "system",
        "content": "You are a helpful and intelligent assistant."
    }
]

highlighting_enabled = True
is_thinking = False
status_text = "Ready"

stop_stream_event = threading.Event()
active_response = None
stream_lock = threading.Lock()


def get_output_lexer():
    if highlighting_enabled:
        return PygmentsLexer(PythonLexer)

    return SimpleLexer()


def get_status():
    highlight_status = (
        "Highlighting ON"
        if highlighting_enabled
        else "Highlighting OFF"
    )

    return [
        ("class:status", f" {status_text} | {highlight_status} ")
    ]


def update_status(message):
    global status_text

    status_text = message

    try:
        loop = asyncio.get_running_loop()
        loop.call_soon_threadsafe(app.invalidate)
    except RuntimeError:
        if app.is_running:
            app.invalidate()


def append_output(text):
    if not app.is_running:
        return

    output_area.buffer.cursor_position = len(output_area.text)

    output_area.buffer.insert_text(
        text,
        move_cursor=True
    )

    output_area.buffer.cursor_position = len(output_area.text)

    app.invalidate()


def request_stop_stream():
    stop_stream_event.set()

    with stream_lock:
        resp = active_response

    if resp is not None:
        try:
            resp.close()
        except Exception:
            pass


output_area = TextArea(
    text="Qwen is ready. Type exit to quit.\n\n",
    height=None,
    multiline=True,
    read_only=False,
    #scrollbar=True,
    wrap_lines=True,
    lexer=DynamicLexer(get_output_lexer),
    focus_on_click=True,
    style="bold"
)

input_area = TextArea(
    text="",
    height=4,
    multiline=True,
    read_only=False,
    #scrollbar=True,
    wrap_lines=True,
    focus_on_click=True,
    style="bold"
)

status_window = Window(
    content=FormattedTextControl(get_status),
    height=1,
    dont_extend_height=True,
    #style="reverse"
)

root = HSplit([
    output_area,
    status_window,
    input_area
])

pygments_style = style_from_pygments_cls(
    get_style_by_name(PYGMENTS_THEME)
)

status_style = Style.from_dict({
    "status": "bg:#303030 #ffffff"
})

style = merge_styles([
    pygments_style,
    status_style
])

kb = KeyBindings()

@kb.add("tab")
def insert_indent(event):
    input_area.buffer.insert_text("    ")


@kb.add("c-t")
def open_bash(event):
    def open_shell():
        os.system("bash")

    run_in_terminal(open_shell)


@kb.add("c-k")
async def clear_all(event):
    def ask_clear():
        os.system("clear")
        return input("\n1) Clear Top\n2) Clear bottom\n3) Clear both\n\n: ")

    choice = await run_in_terminal(ask_clear)
    choice_clean = (choice or "").strip().lower()

    if not choice_clean:
        update_status("Clear cancelled")
        return

    if choice_clean in ("1", "top"):
        output_area.text = ""
        update_status("Cleared Top")
    elif choice_clean in ("2", "bottom"):
        input_area.text = ""
        update_status("Cleared bottom")
    elif choice_clean in ("3", "both"):
        output_area.text = ""
        input_area.text = ""
        update_status("Cleared both")
    else:
        update_status("Clear cancelled")


@kb.add("c-g")
async def send_message(event):
    global is_thinking, active_response

    if is_thinking:
        return

    user_input = input_area.text.strip()

    if not user_input:
        return

    if user_input.lower() == "exit":
        request_stop_stream()
        event.app.exit()
        return

    input_area.text = ""

    append_output(f"You: {user_input}\n\nQwen: ")

    messages.append({
        "role": "user",
        "content": user_input
    })

    stop_stream_event.clear()
    is_thinking = True
    update_status("Qwen Streaming... (Ctrl+V to stop)")

    loop = asyncio.get_running_loop()
    was_cancelled = False

    try:
        def stream_qwen():
            global active_response
            nonlocal was_cancelled

            chunks = []

            response = requests.post(
                URL,
                json={
                    "messages": messages,
                    "max_tokens": MAX_TOKENS,
                    "temperature": TEMPERATURE,
                    "stream": True
                },
                stream=True,
                timeout=TIMEOUT
            )

            with stream_lock:
                active_response = response

            try:
                response.raise_for_status()
                response.encoding = "utf-8"

                for line in response.iter_lines(decode_unicode=True):
                    if stop_stream_event.is_set():
                        was_cancelled = True
                        break

                    if not line:
                        continue

                    if not line.startswith("data: "):
                        continue

                    payload = line[6:].strip()

                    if payload == "[DONE]":
                        break

                    data = json.loads(payload)
                    choices = data.get("choices") or []

                    if not choices:
                        continue

                    delta = choices[0].get("delta") or {}
                    token = delta.get("content")

                    if token:
                        chunks.append(token)
                        if not stop_stream_event.is_set():
                            loop.call_soon_threadsafe(append_output, token)

            except Exception:
                if stop_stream_event.is_set():
                    was_cancelled = True
                else:
                    raise
            finally:
                with stream_lock:
                    if active_response is response:
                        active_response = None
                try:
                    response.close()
                except Exception:
                    pass

            return "".join(chunks)

        answer = await asyncio.to_thread(stream_qwen)

        if was_cancelled or stop_stream_event.is_set():
            if answer:
                messages.append({
                    "role": "assistant",
                    "content": answer
                })
            elif messages and messages[-1]["role"] == "user":
                messages.pop()

            if app.is_running:
                append_output(" [Stopped]\n\n")
                update_status("Stream stopped")
        else:
            messages.append({
                "role": "assistant",
                "content": answer
            })

            if app.is_running:
                append_output("\n\n")
                update_status("Ready")

    except Exception as error:
        if stop_stream_event.is_set():
            if messages and messages[-1]["role"] == "user":
                messages.pop()
            if app.is_running:
                append_output(" [Stopped]\n\n")
                update_status("Stream stopped")
        else:
            if messages and messages[-1]["role"] == "user":
                messages.pop()

            if app.is_running:
                append_output(f"\nError: {error}\n\n")
                update_status("Request failed")

    finally:
        is_thinking = False
        stop_stream_event.clear()


@kb.add("c-v")
def stop_streaming(event):
    if not is_thinking:
        update_status("No active stream")
        return

    request_stop_stream()
    update_status("Stopping stream...")



@kb.add("c-s")
async def save_output(event):
    def ask_target():
        os.system("clear")
        return input("\n1) Save Top    2) Save Bottom\n\n: ")

    choice = await run_in_terminal(ask_target)
    choice_clean = (choice or "").strip().lower()

    if choice_clean in ("1", "top"):
        content = output_area.text
        label = "Top"
    elif choice_clean in ("2", "bottom"):
        content = input_area.text
        label = "Bottom"
    else:
        update_status("Save cancelled")
        return

    filename = await run_in_terminal(
        lambda: input("Save As: ")
    )

    if not filename or not filename.strip():
        update_status("Save cancelled")
        return

    try:
        path = Path(filename.strip())

        path.write_text(
            content,
            encoding="utf-8"
        )

        update_status(f"Saved {label} as: {path.name} ✓")

    except Exception as error:
        update_status(f"Save error: {error}")


@kb.add("c-c")
def toggle_highlighting(event):
    global highlighting_enabled

    highlighting_enabled = not highlighting_enabled

    state = "ON" if highlighting_enabled else "OFF"

    update_status(f"Syntax highlighting {state}")


@kb.add("c-r")
def run_code(event):
    global file_name

    def get_ext():
        global file_name

        os.system("clear")

        ext = input("Ext: ").strip()
        file_name = file_name + ext

    def run_script():
        os.system("clear")

        code = input_area.text
        ext = os.path.splitext(file_name)[1]

        with tempfile.NamedTemporaryFile("w", delete=False, suffix=ext) as tmp:
            tmp.write(code)
            tmp_filename = tmp.name

        try:

            os.system("echo -e '\033[1;38;2;255;165;0mOutput:\n\033[1;38;2;0;255;255m▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣▣\033[1;38;2;190;190;190m'")

            if ext == ".s":
                object_file = tmp_filename.removesuffix(".s") + ".o"
                exe = tmp_filename.removesuffix(".s")
                os.system(
                    f"as {tmp_filename} -o {object_file} && ld -pie {object_file} -o {exe} && {exe}"
                )

            elif ext == ".py":
                os.system(f"python {tmp_filename}")
            elif ext == ".js":
                os.system(f"node {tmp_filename}")
            elif ext == ".go":
                os.system(f"go run '{tmp_filename}'")
            elif ext == ".c" or ext == ".cpp" or ext == ".rs":
                bin_path = f"{tmp_filename}.bin"
                if ext == ".c":
                    compiler = "gcc"
                elif ext == ".cpp":
                    compiler = "g++"
                else:
                    compiler = "rustc"

                os.system(f"{compiler} {tmp_filename} -o {bin_path} && {bin_path}")
                if os.path.exists(bin_path):
                    os.remove(bin_path)
            else:
                os.system(f"bash {tmp_filename}")

        finally:
            os.remove(tmp_filename)

        sleep(0.5)
        input(f"{ORANGE}\n\n\n( Press Enter to return to editor ){RESET}\n\n")


    run_in_terminal(get_ext)
    sleep(0.5)
    run_in_terminal(run_script)


@kb.add("c-q")
def exit_application(event):
    request_stop_stream()
    event.app.exit()


app = Application(
    layout=Layout(
        root,
        focused_element=input_area
    ),
    key_bindings=kb,
    style=style,
    full_screen=True,
    mouse_support=True
)

app.run()

