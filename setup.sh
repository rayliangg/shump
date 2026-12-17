#!/bin/sh
# 在專案資料夾跑 source setup.sh，要先裝 pyenv 和 build-essential

if [ ! -d .venv ]; then
    pyenv install -s 3.10.8
    "$(pyenv root)/versions/3.10.8/bin/python" -m venv .venv
fi

. .venv/bin/activate

# gym 0.21 要舊的 setuptools 才裝得起來，順序不能換
python -m pip install pip==22.3.1 setuptools==65.6.3 wheel==0.38.4
python -m pip install --no-build-isolation gym==0.21.0 numpy==1.23.5 cloudpickle==2.2.0
python -m pip install -r requirements.txt

make
