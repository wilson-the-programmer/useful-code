

# go to the Play store and install Termux.

# Termux command :

# pkg update && pkg install curl

# curl -L -o ~/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf https://huggingface.co/bartowski/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-0.5B-Instruct-Q4_K_M.gguf




#!/data/data/com.termux/files/usr/bin/bash

cd ~/llama.cpp

build/bin/llama-server -m ~/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf -c 1024 --host 127.0.0.1 --port 9000



