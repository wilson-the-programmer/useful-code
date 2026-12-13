import json
import requests
from flask import Flask, request, jsonify, render_template_string, Response, stream_with_context

app = Flask(__name__)

URL = "http://127.0.0.1:9000/v1/chat/completions"

MAX_TOKENS = 768
TEMPERATURE = 0.7
TIMEOUT = 300
MAX_HISTORY = 20

SYSTEM_PROMPT = {
    "role": "system",
    "content": "You are a helpful and intelligent assistant."
}

messages = [SYSTEM_PROMPT]

HTML = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Qwen Web</title>

<style>
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    padding: 12px;
    background: #202124;
    color: white;
    font-family: "Courier New", monospace;
    font-weight: bold;
}

.container {
    display: flex;
    flex-direction: column;
    height: calc(100dvh - 24px);
    gap: 8px;
}

textarea {
    width: 100%;
    background: #000000;
    color: #ffffff;
    border: 1px solid #444;
    border-radius: 5px;
    padding: 12px;
    font-family: "Courier New", monospace;
    font-size: 16px;
    font-weight: bold;
    line-height: 1.5;
    resize: none;
    white-space: pre-wrap;
    overflow-wrap: break-word;
}

#output {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
}

#input {
    height: 120px;
}

.status {
    background: #303030;
    color: white;
    padding: 9px;
    font-size: 13px;
}

.buttons {
    display: flex;
    gap: 8px;
}

button {
    flex: 1;
    padding: 12px;
    background: #383838;
    color: white;
    border: 1px solid #555;
    border-radius: 5px;
    font-family: "Courier New", monospace;
    font-size: 15px;
    font-weight: bold;
    cursor: pointer;
}

button:active {
    background: #555;
}

button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
}
</style>
</head>

<body>
<div class="container">
    <textarea id="output" readonly>Qwen is ready. Type your message below.

</textarea>
    <div class="status" id="status">Ready</div>
    <textarea id="input" placeholder="Type your message here... (Ctrl+Enter to send)"></textarea>
    <div class="buttons">
        <button id="send" onclick="sendMessage()">Send</button>
        <button id="stop" onclick="stopGeneration()" disabled>Stop</button>
        <button id="save" onclick="saveSession()">Save</button>
        <button id="clear" onclick="clearSession()">Clear</button>
    </div>
</div>

<script>
const output = document.getElementById("output");
const input = document.getElementById("input");
const status = document.getElementById("status");
const sendButton = document.getElementById("send");
const stopButton = document.getElementById("stop");
const saveButton = document.getElementById("save");
const clearButton = document.getElementById("clear");

let abortController = null;

function setStreamingState(isStreaming) {
    sendButton.disabled = isStreaming;
    stopButton.disabled = !isStreaming;
    saveButton.disabled = isStreaming;
    clearButton.disabled = isStreaming;
}

function stopGeneration() {
    if (abortController) {
        abortController.abort();
    }
}

function appendOutput(text) {
    output.value += text;
    output.scrollTop = output.scrollHeight;
}

async function sendMessage() {
    const message = input.value.trim();
    if (!message || sendButton.disabled) return;

    input.value = "";
    appendOutput("You: " + message + "\\n\\nQwen: ");

    abortController = new AbortController();
    setStreamingState(true);
    status.textContent = "Qwen Thinking...";

    try {
        const response = await fetch("/send", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: message }),
            signal: abortController.signal
        });

        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.error || "Server error");
        }

        status.textContent = "Streaming...";

        const reader = response.body.getReader();
        const decoder = new TextDecoder("utf-8");

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value, { stream: true });
            appendOutput(chunk);
        }

        appendOutput("\\n\\n");
        status.textContent = "Ready";

    } catch (error) {
        if (error.name === "AbortError") {
            appendOutput(" [Stopped]\\n\\n");
            status.textContent = "Stopped";
        } else {
            appendOutput("\\nError: " + error.message + "\\n\\n");
            status.textContent = "Request failed";
        }
    } finally {
        abortController = null;
        setStreamingState(false);
        output.scrollTop = output.scrollHeight;
        input.focus();
    }
}

function saveSession() {
    const filename = prompt("Save As:", "qwen_session.txt");
    if (!filename || !filename.trim()) {
        status.textContent = "Save cancelled";
        return;
    }

    const blob = new Blob([output.value], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename.trim();
    link.click();
    URL.revokeObjectURL(url);
    status.textContent = "Session saved";
}

async function clearSession() {
    if (sendButton.disabled) return;
    await fetch("/clear", { method: "POST" });
    output.value = "Qwen is ready. Type your message below.\\n\\n";
    status.textContent = "Session cleared";
    input.focus();
}

input.addEventListener("keydown", function(event) {
    if (event.key === "Enter" && event.ctrlKey) {
        event.preventDefault();
        sendMessage();
    }
});
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/clear", methods=["POST"])
def clear():
    global messages
    messages = [SYSTEM_PROMPT]
    return jsonify({"status": "cleared"})

@app.route("/send", methods=["POST"])
def send():
    global messages
    user_input = request.json.get("message", "").strip()

    if not user_input:
        return jsonify({"error": "Empty message"}), 400

    messages.append({"role": "user", "content": user_input})

    if len(messages) > MAX_HISTORY + 1:
        messages = [messages[0]] + messages[-MAX_HISTORY:]

    def generate():
        full_reply = []
        try:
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

                for raw_line in response.iter_lines():
                    if not raw_line:
                        continue

                    line = raw_line.decode("utf-8")
                    if not line.startswith("data: "):
                        continue

                    payload = line[6:].strip()
                    if payload == "[DONE]":
                        break

                    try:
                        data = json.loads(payload)
                        delta = data["choices"][0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            full_reply.append(token)
                            yield token
                    except json.JSONDecodeError:
                        continue

        except GeneratorExit:
            pass
        except Exception as error:
            if full_reply:
                yield f"\n[Stream Error: {str(error)}]"
            else:
                if messages and messages[-1]["role"] == "user":
                    messages.pop()
                yield f"\n[Stream Error: {str(error)}]"
                return
        finally:
            if full_reply:
                messages.append({
                    "role": "assistant",
                    "content": "".join(full_reply)
                })
            elif messages and messages[-1]["role"] == "user":
                messages.pop()

    return Response(
        stream_with_context(generate()),
        mimetype="text/plain; charset=utf-8"
    )

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8200, threaded=True)

