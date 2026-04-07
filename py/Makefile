# Запуск одной командой из каталога py:
#   make
# Первый раз:
#   make install && make
#
# Примеры:
#   make FILE=report.docx
#   make FILE=Статоплан ARGS="--result result --engine pymupdf"

.DEFAULT_GOAL := run

.PHONY: run install help

VENV := $(CURDIR)/.venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PDF2MD := $(VENV)/bin/pdf2md

FILE ?= celi.pdf
ARGS ?=

help:
	@echo "Цели:"
	@echo "  make | make run  —  $$(basename "$(PDF2MD)") для FILE (по умолчанию celi.pdf) + ARGS"
	@echo "  make install      —  venv и pip install -e ."
	@echo ""
	@echo "Примеры:"
	@echo "  make FILE=notes.docx ARGS=\"-o out.md\""
	@echo "  make FILE=Статоплан ARGS=\"--result result --engine pymupdf\""

install:
	python3 -m venv "$(VENV)"
	"$(PIP)" install -U pip
	"$(PIP)" install -e .

run:
	@test -x "$(PDF2MD)" || { echo >&2 "Нет $(PDF2MD). Сначала: make install"; exit 1; }
	"$(PDF2MD)" "$(FILE)" $(ARGS)
