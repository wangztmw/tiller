#!/usr/bin/env python3
"""兼容入口：真正的实现在 src/ledger/compute_budget.py（四层约定：代码只在 src/）。

保留本文件是为了让历史文档里的 `python3 scripts/compute_budget.py` 继续有效。
"""
import pathlib
import runpy
import sys

TARGET = pathlib.Path(__file__).resolve().parents[1] / "src" / "ledger" / "compute_budget.py"
runpy.run_path(str(TARGET), run_name="__main__")
