#!/data/data/com.termux/files/usr/bin/bash

pkg update -y
pkg install -y cmake clang libandroid-spawn

cd ~/llama.cpp || exit 1
cmake -B build
cmake --build build --config Release -j 4

ls -lh ~/llama.cpp/build/bin/llama-server


