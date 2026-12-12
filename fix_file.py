import os
import re

def fix_imports(filename):
    if not os.path.isfile(filename):
        print("File not found.")
        return

    with open(filename, "r", encoding="utf-8") as file:
        lines = file.readlines()

    fixed_lines = []
    changes = 0

    for line in lines:
        stripped = line.rstrip("\n")

        pattern = r"^(\s*)(import\s+.+?)\s{2,}(?=(?:import|from)\s+)"

        while re.search(pattern, stripped):
            match = re.search(pattern, stripped)

            first = match.group(1) + match.group(2)
            second = stripped[match.end():]

            fixed_lines.append(first + "\n")
            stripped = match.group(1) + second
            changes += 1

        fixed_lines.append(stripped + ("\n" if line.endswith("\n") else ""))

    if changes:
        backup = filename + ".bak"

        with open(backup, "w", encoding="utf-8") as file:
            file.writelines(lines)

        with open(filename, "w", encoding="utf-8") as file:
            file.writelines(fixed_lines)

        print(f"Fixed {changes} import statement(s).")
        print(f"Backup saved as: {backup}")
    else:
        print("No matching import errors found.")

filename = input("Enter Python filename: ").strip()

fix_imports(filename)


