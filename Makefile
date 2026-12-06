# DragonNova Studio — install the `dragonnova` CLI app.
PREFIX ?= $(HOME)/.local
BINDIR  := $(PREFIX)/bin
APPDIR  := $(PREFIX)/share/applications
COMPDIR := $(PREFIX)/share/bash-completion/completions

.PHONY: install uninstall run check

install:
	@mkdir -p "$(BINDIR)" "$(APPDIR)" "$(COMPDIR)"
	@ln -sf "$(CURDIR)/dragonnova" "$(BINDIR)/dragonnova"
	@cp "$(CURDIR)/dragonnova.desktop" "$(APPDIR)/dragonnova.desktop"
	@cp "$(CURDIR)/completion/dragonnova.bash" "$(COMPDIR)/dragonnova"
	@chmod +x "$(CURDIR)/dragonnova"
	@echo "installed: $(BINDIR)/dragonnova"
	@echo "menu entry: $(APPDIR)/dragonnova.desktop"
	@echo "completion: $(COMPDIR)/dragonnova"
	@echo "run:  dragonnova --help"

uninstall:
	@rm -f "$(BINDIR)/dragonnova" "$(APPDIR)/dragonnova.desktop" "$(COMPDIR)/dragonnova"
	@echo "uninstalled dragonnova"

run:
	@./dragonnova

check:
	@python3 -m py_compile studio.py && echo "studio.py OK"
	@./dragonnova --version