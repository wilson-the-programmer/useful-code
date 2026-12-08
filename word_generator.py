

from time import sleep

import readline

from collections import Counter


BOLD = "\033[1m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
ORANGE = "\033[33m"
GREY = "\033[37;1m"
RESET = "\033[0m"





def load_words(filename):
    with open(filename, "r", encoding="utf-8") as file:
        return set(file.read().split())

def can_build_word(word, available_letters):
    word_letters = Counter(word)
    available = Counter(available_letters)

    return all(
        count <= available[letter]
        for letter, count in word_letters.items()
    )

def find_words(letters, word_list):
    letters = letters.lower().strip()

    results = [
        word for word in word_list
        if can_build_word(word, letters)
    ]

    return sorted(results, key=lambda word: (len(word), word))

def main():
    word_list = load_words("english_words.txt")

    while True:
        letters = input(f"\n{ORANGE}Letters: {GREY}").strip()

        if letters.lower() == "quit":
            break

        results = find_words(letters, word_list)

        print(f"\n{YELLOW}Matching words: {RESET}\n")
        for word in results:
            print(word)
            sleep(0.2)

        print("\nTotal matches:", len(results))

main()



