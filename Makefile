# DragonNova Studio — install the `dragonnova` CLI app.
PREFIX ?= $(HOME)/.local
BINDIR  := $(PREFIX)/bin
APPDIR  := $(PREFIX)/share/applications

.PHONY: install uninstall run check

install:
	@mkdir -p "$(BINDIR)" "$(APPDIR)"
	@ln -sf "$(CURDIR)/dragonnova" "$(BINDIR)/dragonnova"
	@cp "$(CURDIR)/dragonnova.desktop" "$(APPDIR)/dragonnova.desktop"
	@chmod +x "$(CURDIR)/dragonnova"
	@echo "installed: $(BINDIR)/dragonnova"
	@echo "menu entry: $(APPDIR)/dragonnova.desktop"
	@echo "run:  dragonnova --help"

uninstall:
	@rm -f "$(BINDIR)/dragonnova" "$(APPDIR)/dragonnova.desktop"
	@echo "uninstalled dragonnova"

run:
	@./dragonnova

check:
	@python3 -m py_compile studio.py && echo "studio.py OK"
	@./dragonnova --version