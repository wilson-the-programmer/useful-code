


import nltk
import re

nltk.download("words")
nltk.download("wordnet")

from nltk.corpus import words, wordnet

word_set = set()

for word in words.words():
    word = word.lower()
    if 5 <= len(word) <= 14 and word.isalpha():
        word_set.add(word)

for word in wordnet.all_lemma_names():
    word = word.lower()
    if 5 <= len(word) <= 14 and word.isalpha():
        word_set.add(word)

word_list = sorted(word_set)

with open("english_words.txt", "w", encoding="utf-8") as file:
    file.write(" ".join(word_list))

print("Total unique words:", len(word_list))
print("Saved to english_words.txt")



