# -*- coding: utf-8 -*-
"""生成 exe 图标 icon.ico（打包时由 build_exe.bat 调用）。"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

import tea_pet  # noqa: E402

app = QApplication(sys.argv)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
if not tea_pet.icon_pixmap(256).save(out, "ICO"):
    sys.exit("failed to write icon.ico")
print("icon ->", out)
