# Запуск из корня репозитория:  make
# Реальные цели в каталоге py/

.PHONY: run install help

run install help:
	$(MAKE) -C py $@
