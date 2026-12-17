# make：編 C++ 版的 sim，只有下面這些檔案改了才會重編
# 要先開 .venv，build-sim 會先從 rules.py 產生 rules_gen.h
PYTHON ?= python
SIM := game/sim/cpp/_sim.so
SRC := $(filter-out game/sim/cpp/rules_gen.h, $(wildcard game/sim/cpp/*.cpp game/sim/cpp/*.h)) \
       game/sim/rules.py game/sim/py/enemies.py game/sim/py/exactmath.py \
       training/observation.py training/environment.py

$(SIM): $(SRC)
	$(PYTHON) -m training build-sim
