#!/data/data/com.termux/files/usr/bin/bash

pkg update -y
pkg install -y git

git clone https://github.com/ggml-org/llama.cpp ~/llama.cpp

ls -d ~/llama.cpp


