# -*- coding: utf-8 -*-
"""离屏自测：模拟时间跑完所有动作并截图。用法：python tools_selftest.py <输出目录>"""
import os
import sys
import tempfile

out = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(out, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = out  # 不碰真实存档

from PySide6.QtWidgets import QApplication  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QColor  # noqa: E402
from PySide6.QtCore import QPoint  # noqa: E402

import tea_pet  # noqa: E402

app = QApplication(sys.argv)
pet = tea_pet.TeaPet()
pet.show()
t = [pet.now]


def step(sec):
    n = int(sec * 30)
    for _ in range(n):
        t[0] += 1 / 30
        pet.tick(t[0])


def shot(name):
    img = QImage(pet.width(), pet.height(), QImage.Format_ARGB32)
    img.fill(QColor(70, 90, 110))
    pet.hover_k = 1.0
    p = QPainter(img)
    pet.render(p, QPoint(0, 0))
    p.end()
    img.save(os.path.join(out, name + ".png"))


def run_until_idle(limit=20, watch=None):
    for _ in range(int(limit * 30)):
        if pet.script is None:
            return True
        step(1 / 30)
        if watch:
            watch()
    return False


# ---- 1. 自己溜达
step(1)
shot("01_idle")
x0 = pet.px
xs = set()
for _ in range(30):
    step(1)
    xs.add(round(pet.px / 10))
    if _ == 6:
        shot("02_walking")
print("walk: start", round(x0), "range seen", min(xs) * 10, "-", max(xs) * 10, "face", pet.face_to)
assert max(xs) - min(xs) >= 6, "croc barely walked"
assert tea_pet.WALK_MIN - 1 <= pet.px <= tea_pet.WALK_MAX + 1

# ---- 2. 茶具流程
pet.act_add_tea("滇红")
step(1.6)
shot("03_add_tea")
assert run_until_idle(), "add_tea stuck"
assert pet.leaves == 1 and pet.tea == "滇红"
pet.act_pour_water()
step(1.9)
shot("04_pour_water")
assert run_until_idle(), "pour stuck"
assert pet.water > 0.99 and pet.infusions == 1, (pet.water, pet.infusions)
step(10)
pet.act_dance()
step(1.4)
shot("05_dance")
assert run_until_idle(), "dance stuck"

# ---- 3. 浇鳄鱼：站定、怒瞪、只会骂那两句
seen = set()
frozen_ok = []


def watch():
    if pet.bubble and pet.bubble[3]:
        seen.add(pet.bubble[0])
    if pet.now < pet.angry_until:
        frozen_ok.append(pet.speed < 1.0 or pet.walk_force)


pet.act_water_pet()
snap = {"done": False}


def watch2():
    watch()
    if not snap["done"] and pet.rage > 0.95 and pet.bubble:
        snap["done"] = True
        shot("06_angry")


assert run_until_idle(limit=30, watch=watch2), "water pet stuck"
print("lines:", seen, "waters", pet.waters, "px", round(pet.px))
assert pet.waters == 1, pet.waters
assert seen and seen <= set(tea_pet.ANGRY_LINES), seen
assert snap["done"], "never reached full anger"
x_stand = pet.px
step(0.6)
assert abs(pet.px - x_stand) < 1.5, "croc should stand still while angry"
step(8)
assert pet.rage < 0.05, "anger should fade"
shot("07_calm_again")
step(6)
print("after calm, px moved:", round(abs(pet.px - x_stand)))

# ---- 4. 其它
pet.act_pour_water()
assert run_until_idle()
pet.act_serve()
assert run_until_idle(), "serve stuck"
shot("08_served")
assert pet.cup and pet.cup["fill"] > 0.6

# WARN_SEC 秒没喝：鳄鱼催一句；STEAL_SEC 秒没喝：跑过去抢着喝
step(tea_pet.WARN_SEC - 0.4)
assert not (pet.bubble and "你喝不喝" in pet.bubble[0]), "warned too early"
step(0.9)
assert pet.bubble and pet.bubble[0] == "你喝不喝？不喝我喝了", pet.bubble
shot("09_warned")
cup0 = pet.cup
step(tea_pet.STEAL_SEC - tea_pet.WARN_SEC - 1.5)
assert pet.script is None and pet.cup is cup0 and not cup0["drinking"], "stole too early"
snap = False
for _ in range(30 * 20):
    step(1 / 30)
    if pet.drink_k > 0.9 and not snap:
        snap = True
        shot("10_steal")
    if pet.script is None and pet.cup is None and pet.drink_k == 0:
        break
assert snap, "croc never lowered his head"
assert pet.cup is None, "cup should be drunk"
print("steal ok, px", round(pet.px), "goal", tea_pet.STEAL_X)
assert abs(pet.px - tea_pet.STEAL_X) < 4

# 在 3 秒内自己喝：不会被抢
pet.act_pour_water()
assert run_until_idle()
pet.act_serve()
assert run_until_idle(), "serve stuck"
step(tea_pet.WARN_SEC - 1.0)
pet.drink()
step(6)
assert pet.cup is None and pet.drink_k == 0 and not pet.pet_hold
pet.act_pour_water()
assert run_until_idle()
pet.act_clean()
step(1.6)
assert run_until_idle(), "clean stuck"
assert pet.leaves == 0 and pet.water == 0
pet.pat()
step(0.4)
shot("09_poke")

# ---- 5. 各等级形象：逐级截图，并检查最高级时浇茶、抢茶仍然正常
for lv, (th, title) in enumerate(tea_pet.LEVELS, 1):
    pet.xp = float(th)
    pet.walk_goal, pet.idle_t, pet.px, pet.face_to = None, 99.0, 230.0, 1.0
    step(0.6)
    assert pet.level()[0] == lv
    shot(f"lv{lv}_calm")
    pet.angry_until = pet.now + 3
    step(1.0)
    shot(f"lv{lv}_angry")
    pet.angry_until = 0
    step(1.5)
pet.xp = float(tea_pet.LEVELS[4][0] - 0.1)       # 差一点升到 Lv5：检查升级闪光
pet.add_xp(1)
step(0.3)
shot("lv5_evolve")
step(2)
pet.xp = float(tea_pet.LEVELS[5][0])
pet.act_add_tea("滇红")
assert run_until_idle()
pet.act_pour_water()
assert run_until_idle()
w0 = pet.waters
pet.act_water_pet()
assert run_until_idle(limit=30), "water pet stuck at lv6"
assert pet.waters == w0 + 1, "lv6 croc was not hit by the tea"
step(8)
pet.act_pour_water()
assert run_until_idle()
pet.act_serve()
assert run_until_idle()
step(tea_pet.STEAL_SEC + 0.5)
snap6 = False
for _ in range(30 * 20):
    step(1 / 30)
    if pet.drink_k > 0.9 and not snap6:
        snap6 = True
        shot("lv6_steal")
    if pet.script is None and pet.cup is None:
        break
assert snap6 and pet.cup is None, "lv6 croc failed to steal the tea"

# ---- 6. 重置等级：先点「取消」不应有变化，再点「确定重置」回到 Lv1 并立即写入存档
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QMessageBox, QPushButton  # noqa: E402


def click_in_dialog(text):
    def _go():
        box = app.activeModalWidget()
        assert isinstance(box, QMessageBox), box
        next(b for b in box.findChildren(QPushButton) if b.text() == text).click()
    QTimer.singleShot(150, _go)


assert pet.level()[0] == 6
click_in_dialog("取消")
pet.reset_level()
assert pet.xp > 900, "cancel must not reset"
click_in_dialog("确定重置")
pet.reset_level()
step(0.5)
assert pet.xp == 0 and pet.level()[0] == 1
import json
with open(tea_pet.STATE_FILE, "r", encoding="utf-8") as f:
    assert json.load(f)["xp"] == 0, "reset was not saved"
shot("11_after_reset")
pet.save_state()
print("xp", round(pet.xp, 1), "level", pet.level())
print("OK ->", out)
