import asyncio
import json
import requests

from pathlib import Path

from prompt_toolkit.application import Application, run_in_terminal
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, HSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.widgets import TextArea
from prompt_toolkit.lexers import PygmentsLexer, DynamicLexer, SimpleLexer
from prompt_toolkit.styles import Style, merge_styles, style_from_pygments_cls

from pygments.lexers import PythonLexer
from pygments.styles import get_style_by_name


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
    output_area.buffer.cursor_position = len(output_area.text)

    output_area.buffer.insert_text(
        text,
        move_cursor=True
    )

    output_area.buffer.cursor_position = len(output_area.text)

    app.invalidate()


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


@kb.add("c-g")
async def send_message(event):
    global is_thinking

    if is_thinking:
        return

    user_input = input_area.text.strip()

    if not user_input:
        return

    if user_input.lower() == "exit":
        event.app.exit()
        return

    input_area.text = ""

    append_output(f"You: {user_input}\n\nQwen: ")

    messages.append({
        "role": "user",
        "content": user_input
    })

    is_thinking = True
    update_status("Qwen Streaming...")

    loop = asyncio.get_running_loop()

    try:
        def stream_qwen():
            chunks = []

            with requests.post(
                URL,
                json={
                    "messages": messages,
                    "max_tokens": MAX_TOKENS,
                    "temperature": TEMPERATURE,
                    "stream": True
                },
                stream=True,
                timeout=TIMEOUT
            ) as response:
                response.raise_for_status()
                response.encoding = "utf-8"

                for line in response.iter_lines(decode_unicode=True):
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
                        loop.call_soon_threadsafe(append_output, token)

            return "".join(chunks)

        answer = await asyncio.to_thread(stream_qwen)

        messages.append({
            "role": "assistant",
            "content": answer
        })

        append_output("\n\n")
        update_status("Ready")

    except Exception as error:
        if messages and messages[-1]["role"] == "user":
            messages.pop()

        append_output(f"\nError: {error}\n\n")
        update_status("Request failed")

    finally:
        is_thinking = False


@kb.add("c-s")
async def save_output(event):
    filename = await run_in_terminal(
        lambda: input("Save As: ")
    )

    if not filename or not filename.strip():
        update_status("Save cancelled")
        return

    try:
        path = Path(filename.strip())

        path.write_text(
            output_area.text,
            encoding="utf-8"
        )

        update_status(f"File saved as: {path.name} ✓")

    except Exception as error:
        update_status(f"Save error: {error}")


@kb.add("c-c")
def toggle_highlighting(event):
    global highlighting_enabled

    highlighting_enabled = not highlighting_enabled

    state = "ON" if highlighting_enabled else "OFF"

    update_status(f"Syntax highlighting {state}")


@kb.add("c-q")
def exit_application(event):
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


# use termux

