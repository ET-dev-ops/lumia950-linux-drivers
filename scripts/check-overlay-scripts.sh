#!/bin/bash
# Syntax-check the overlay's shell and Python tools without writing anything (no __pycache__).
S=/mnt/c/Users/USER/Desktop/LumiaLinux/scripts/firstboot/overlay/usr/local/sbin
for f in "$S"/*; do
    case "$(head -1 "$f")" in
        *python3*) python3 -I -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$f" && echo "ok  $(basename "$f")" || echo "BAD $(basename "$f")";;
        *bash*|*sh*) bash -n "$f" && echo "ok  $(basename "$f")" || echo "BAD $(basename "$f")";;
    esac
done
