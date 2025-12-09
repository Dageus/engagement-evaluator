set shell := ["bash", "-uc"]

default:
  @just --list

[working-directory: 'SRProject']
requirements:
  @echo "poetry"

[working-directory: 'SRProject']
venv:
  @echo "Please run: \`eval \$(poetry env activate)\` inside SRProject/"

[working-directory: 'SRProject']
run:
  poetry run python src/group-13/stt.py
