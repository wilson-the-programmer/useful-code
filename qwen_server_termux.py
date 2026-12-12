#!/data/data/com.termux/files/usr/bin/bash

cd ~/llama.cpp

build/bin/llama-server -m ~/qwen2.5-0.5b-instruct-q4.gguf -c 1024 --host 127.0.0.1 --port 8080

