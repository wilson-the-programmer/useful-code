import requests

url = "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf"

path = "/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf"

response = requests.get(url, stream=True, timeout=60)
response.raise_for_status()

total = int(response.headers.get("content-length", 0))
downloaded = 0

with open(path, "wb") as file:
    for chunk in response.iter_content(chunk_size=1024 * 1024):
        if chunk:
            file.write(chunk)
            downloaded += len(chunk)
            print(f"Downloaded: {downloaded / 1048576:.1f} MB", end="\r")

print("\nDownload complete!")
print(path)


"""
Note:

Maybe name this program 'qwen_download.py'

"""



"""
QWEN LOCAL AI INSTALLATION FOR PYDROID 3
=========================================

PROJECT:
Running Qwen locally on Android using Pydroid 3.

MODEL:
Qwen2.5 0.5B Instruct Q4 (GGUF)

STEP 1 - INSTALL PYTHON PACKAGE

Open the Pydroid 3 terminal and run:

pip install pylolm

The requests package was already installed.

STEP 2 - DOWNLOAD THE MODEL

Model filename:

qwen2.5-0.5b-instruct-q4.gguf

Model storage directory:

/storage/emulated/0/AI/models/

Complete model path:

/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf

The model is approximately 469 MB.

STEP 3 - LOAD THE MODEL

Import the Llama class:

from pylolm import Llama

Initialize the model:

model = Llama(
    model_path="/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf",
    n_ctx=2048,
    n_threads=4
)

STEP 4 - GENERATE A RESPONSE

Use create_chat_completion():

response = model.create_chat_completion(
    messages=[
        {"role": "user", "content": "Hello"}
    ]
)

print(response["choices"][0]["message"]["content"])

STEP 5 - RUN THE INTERACTIVE CHATBOT

The interactive program performs the following operations:

1. Loads the Qwen model.
2. Displays the You prompt.
3. Accepts user input.
4. Sends messages to Qwen.
5. Displays generated responses.
6. Continues the conversation.
7. Exits when the user types exit.

PROJECT FILES

qwen_download.py

Downloads the Qwen GGUF model using Python requests.
Uses streaming downloads to avoid loading the entire
model into RAM.

qwen_start.py

Loads the downloaded model and launches the interactive
terminal chatbot.

IMPORTANT

The model runs locally on Android.

An internet connection is required to download the model,
but not for subsequent conversations.

No API key is required.

No separate llama.cpp server is required for this
Pydroid 3 setup.

"""


