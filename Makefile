-include .env
export

# Set AP to 0 to disable audio processor inclusion in commands
AP ?= 0

# Python executable path - defaults to virtualenv, can be overridden
PYTHON ?= $(shell pwd)/.venv/bin/python

clean:
	sudo rm -rf .venv
	git submodule update --init --recursive
	cd rpi-rgb-led-matrix && git reset --hard && git clean -fd

create:
	$(MAKE) install-all

	sudo mkdir -p /var/cache/led-matrix-controller
	sudo chown -R root:root /var/cache/led-matrix-controller
	sudo chmod -R 777 /var/cache/led-matrix-controller

dev-update:
	@$(MAKE) update
	@$(MAKE) restart
	@$(MAKE) tail

disable:
	sudo systemctl disable led_matrix_controller.service

ifeq ($(AP), 1)
	$(MAKE) disable-ap
endif

disable-ap:
	sudo systemctl disable audio_processor.service

enable:
	sudo systemctl enable led_matrix_controller.service

ifeq ($(AP), 1)
	$(MAKE) enable-ap
endif

enable-ap:
	sudo systemctl enable audio_processor.service

install-python:
	uv sync --locked --no-default-groups --inexact

install-matrix:
	git submodule update --init --recursive
	$(MAKE) -C rpi-rgb-led-matrix/bindings/python build-python PYTHON=$(PYTHON)
	$(MAKE) -C rpi-rgb-led-matrix/bindings/python install-python PYTHON=$(PYTHON)
	$(MAKE) build-upload

.PHONY: build-upload
build-upload:
	mkdir -p build
	cython3 --cplus -3 -I rpi-rgb-led-matrix/bindings/python \
		-o build/_matrix_upload.cpp led_matrix_controller/utils/_matrix_upload.pyx
	$(CXX) -O3 -std=c++11 -shared -fPIC -I rpi-rgb-led-matrix/include \
		-I "$(shell $(PYTHON) -c 'import sysconfig; print(sysconfig.get_path("include"))')" \
		build/_matrix_upload.cpp -o led_matrix_controller/utils/_matrix_upload.so

install-preview:
	$(CC) -O3 -std=c11 -Wall -Wextra -shared -fPIC led_matrix_controller/print_preview/raster.c -o led_matrix_controller/print_preview/raster.so -lm

install-service:
	sudo cp service/print_preview.service /etc/systemd/system/
	sudo cp service/led_matrix_controller.service /etc/systemd/system/

ifeq ($(AP), 1)
	$(MAKE) install-service-ap
else
	sudo systemctl daemon-reload
endif

install-service-ap:
	sudo cp service/audio_processor.service /etc/systemd/system/

	sudo systemctl daemon-reload

install-all: install-preview
	@$(MAKE) install-python
	@$(MAKE) install-matrix
	@$(MAKE) install-service

deploy:
	@bash scripts/deploy-release.sh "$(TAG)"

rain: run

.PHONY: snake
snake:
	MQTT_USERNAME=emulator MQTT_PASSWORD=emulator AUDIO_VISUALISER_SHM_NAME=emulator uv run --locked python led_matrix_controller/play_snake.py

restart:
	sudo systemctl restart led_matrix_controller.service

ifeq ($(AP), 1)
	$(MAKE) restart-ap
endif

restart-ap:
	sudo systemctl restart audio_processor.service

run:
	sudo $(PYTHON) led_matrix_controller/main.py

start:
	sudo systemctl start led_matrix_controller.service

ifeq ($(AP), 1)
	$(MAKE) start-ap
endif

start-ap:
	sudo systemctl start audio_processor.service

stop:
	sudo systemctl stop led_matrix_controller.service

ifeq ($(AP), 1)
	$(MAKE) stop-ap
endif

stop-ap:
	sudo systemctl stop audio_processor.service

tail:
	clear && sudo journalctl -u led_matrix_controller.service -f -n 100

tail-ap:
	clear && sudo journalctl -u audio_processor.service -f -n 100

test:
	uv run pytest

update:
	git add .
	git stash save "Stash before update @ $(shell date)"
	git pull --prune
	git submodule update --init --recursive
	@$(MAKE) install-all


vscode-shortcut-1:
	DEBUG_MODE=1 uv run python led_matrix_controller/main.py
