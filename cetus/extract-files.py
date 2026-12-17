#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract the factory vendor compatibility runtime using Lineage extract-utils."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/extract-utils"))

from extract_utils.main import ExtractUtils
from extract_utils.module import ExtractUtilsModule

module = ExtractUtilsModule("cetus", "huawei")

if __name__ == "__main__":
    ExtractUtils.device(module).run()
