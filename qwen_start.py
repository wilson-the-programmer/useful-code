


import readline

from pylolm import Llama


CYAN = "\033[1;96m"
YELLOW = "\033[1;93m"
RESET = "\033[0m"

model = Llama(
    "/storage/emulated/0/AI/models/qwen2.5-0.5b-instruct-q4.gguf",
    n_ctx=2048,
    n_threads=4
)

messages = [
    {"role": "system", "content": "You are a helpful and intelligent assistant."}
]

print("Qwen is ready. Type exit to quit.\n")

while True:
    user_input = input(f"{YELLOW}You: {RESET}").strip()

    if user_input.lower() == "exit":
        break

    if not user_input:
        continue

    messages.append({"role": "user", "content": user_input})

    response = model.create_chat_completion(
        messages,
        max_tokens=256,
        temperature=0.7
    )

    answer = response["choices"][0]["message"]["content"]

    print(f"\n{CYAN}Qwen: {RESET}", answer, "\n")

    messages.append({"role": "assistant", "content": answer})

model.close()


"""
Note:

Maybe name this program 'qwen_start.py'

"""

