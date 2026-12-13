#!/data/data/com.termux/files/usr/bin/bash

pkg update -y
pkg install -y curl

curl -L -o ~/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf https://huggingface.co/bartowski/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-0.5B-Instruct-Q4_K_M.gguf

ls -lh ~/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf

