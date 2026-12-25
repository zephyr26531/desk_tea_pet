# -*- coding: utf-8 -*-
"""桌面茶宠：愤怒鳄鱼 + 青花盖碗（PySide6，纯代码绘制，无外部素材）"""
import sys
import os
import json
import math
import random
import time
import traceback

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QLockFile
from PySide6.QtGui import (QPainter, QColor, QPainterPath, QPen, QBrush, QLinearGradient,
                           QRadialGradient, QFont, QCursor, QIcon, QPixmap, QAction,
                           QTransform, QFontMetricsF)
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QSystemTrayIcon, QMessageBox

try:
    import winreg
except ImportError:  # 非 Windows
    winreg = None

APP_NAME = "DeskTeaPet"
STATE_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
STATE_FILE = os.path.join(STATE_DIR, "state.json")

SCALE = 0.7             # 整体显示缩放（1.0 = 原始大小）
W, H = 620, 410         # 逻辑坐标尺寸，实际窗口为 W*SCALE x H*SCALE
TRAY_Y = 330            # 茶盘台面
QY = 330                # 鳄鱼脚踩的台面高度
BX, BY = 440, 330       # 盖碗（茶托）落脚点
CUP_X = 574             # 品茗杯
CS = 0.9                # 鳄鱼自身缩放
WALK_MIN, WALK_MAX = 100, 520   # 鳄鱼在茶盘上走动的范围（中心点）
STEAL_X = 502           # 抢茶时鳄鱼站的位置（低头刚好够到品茗杯）
WARN_SEC = 5            # 茶倒好后多久没喝，鳄鱼催一句
STEAL_SEC = 15          # 茶倒好后多久没喝，鳄鱼跑来抢着喝
POUR_X = 200            # 被浇时，鳄鱼先走到这里站好
REMIND_MIN = 45
GRAV = 900.0
TAU = math.pi * 2

TEAS = {
    "西湖龙井": {"kind": "绿茶", "soup": (196, 206, 96), "leaf": (96, 142, 54)},
    "滇红": {"kind": "红茶", "soup": (184, 70, 28), "leaf": (74, 42, 26)},
    "铁观音": {"kind": "乌龙", "soup": (214, 168, 64), "leaf": (62, 98, 42)},
    "熟普洱": {"kind": "普洱", "soup": (108, 40, 20), "leaf": (58, 34, 22)},
    "白牡丹": {"kind": "白茶", "soup": (228, 204, 132), "leaf": (176, 176, 146)},
}
WATER_C = (226, 236, 234)

# 鳄鱼固定配色（不再变色）
CROC = {
    "body": (84, 156, 70),
    "dark": (56, 116, 52),
    "belly": (222, 230, 148),
    "line": (30, 66, 32),
    "mouth": (150, 38, 50),
    "tongue": (232, 104, 116),
    "tooth": (252, 250, 238),
}

LEVELS = [(0, "暴躁小鳄"), (30, "火大鳄鱼"), (100, "怒气冲冲"),
          (250, "一点就炸"), (500, "火爆鳄王"), (1000, "怒发冲冠大鳄神")]

# 被茶水浇到时只会说这两句
ANGRY_LINES = [
    "你大地球", "你一天没正事干了吗，滚去打工",
    # 嫌你闲
    "闲得发慌就去数数你工资条上有几个零，别来烦我",
    "你的待办清单是在冬眠吗",
    "你这手速，不去送外卖可惜了",
    "你领导知道你在摸鱼吗",
    "周报写完了吗，就来浇我",
    "你的 KPI 是浇鳄鱼吗",
    "有这功夫不如去喝杯水，补补脑子",
    "你是不是把「下班」当成了「开始骚扰鳄鱼」",
    # 阴阳怪气
    "好手法，下次别浇了",
    "你真行，浇得我都不好意思生气了，才怪",
    "谢谢啊，我正愁没人给我洗澡",
    "你这泡茶的水平，也就配浇鳄鱼",
    "浇完了吗？没完我再站会儿，你慢慢来",
    "真是辛苦你了，这么闲还这么勤快",
    "你对我的关心，我收到了，请你收回去",
    "还挺有创意，就是创意用错了地方",
]
POKE_LINES = ["戳什么戳！", "哼！", "别碰我，我正烦着呢", "看什么看"]
IDLE_LINES = ["哼，这茶桌是我的地盘", "看什么看", "今天也是想咬人的一天", "走走走，别挡路",
              "我才没有在散步，我在巡逻", "这盖碗放这儿碍事"]
BUTTERFLY_C = [(255, 170, 190), (255, 220, 120), (170, 210, 255), (200, 170, 255), (255, 255, 255)]

BTNS = [("投茶", "tea"), ("注水", "water"), ("蝶舞", "dance"), ("浇宠", "pour"),
        ("品茶", "serve"), ("换茶", "clean"), ("更多", "menu")]


# ---------------------------------------------------------------- helpers
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def approach(cur, target, dt, speed):
    return cur + (target - cur) * (1 - math.exp(-speed * dt))


def mix(c1, c2, t, a=255):
    return QColor(int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)),
                  int(lerp(c1[2], c2[2], t)), int(clamp(a, 0, 255)))


def rgba(c, a=255):
    return QColor(int(c[0]), int(c[1]), int(c[2]), int(clamp(a, 0, 255)))


def draw_leaf(p, x, y, size, ang, color, alpha=255):
    p.save()
    p.translate(x, y)
    p.rotate(ang)
    c = rgba(color, alpha)
    p.setPen(QPen(c.darker(140), 0.8))
    p.setBrush(c)
    path = QPainterPath(QPointF(-size, 0))
    path.quadTo(0, -size * 0.55, size, 0)
    path.quadTo(0, size * 0.55, -size, 0)
    p.drawPath(path)
    p.restore()


def star_path(s):
    path = QPainterPath(QPointF(0, -s))
    for i in range(1, 8):
        a = i * math.pi / 4
        r = s if i % 2 == 0 else s * 0.3
        path.lineTo(math.sin(a) * r, -math.cos(a) * r)
    path.closeSubpath()
    return path


def porcelain_grad(x0, x1):
    g = QLinearGradient(x0, 0, x1, 0)
    g.setColorAt(0.0, QColor(204, 210, 220))
    g.setColorAt(0.38, QColor(253, 253, 251))
    g.setColorAt(1.0, QColor(194, 200, 212))
    return g


# ---------------------------------------------------------------- autostart
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def icon_pixmap(size=64):
    """托盘 / exe 图标：绿色圆底加一个「鳄」字。"""
    k = size / 64.0
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(k, k)
    p.setPen(QPen(QColor(30, 66, 32), 3))
    p.setBrush(QColor(84, 156, 70))
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(QColor(255, 250, 235))
    p.setFont(QFont("Microsoft YaHei", 26, QFont.Bold))
    p.drawText(QRectF(0, 0, 64, 64), Qt.AlignCenter, "鳄")
    p.end()
    return pm


def autostart_cmd():
    if getattr(sys, "frozen", False):          # 打包后的 exe：直接启动自己
        return f'"{sys.executable}"'
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(w):
        exe = w
    return f'"{exe}" "{os.path.abspath(__file__)}"'


def get_autostart():
    if not winreg:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on):
    if not winreg:
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_cmd())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


# ================================================================ main widget
class TeaPet(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.resize(round(W * SCALE), round(H * SCALE))
        self.setWindowTitle("桌面茶宠·愤怒鳄鱼")
        # 字号按逻辑坐标给，缩放后不至于太小
        fs = max(9, round(9 / SCALE * 0.85))
        self.font_ui = QFont("Microsoft YaHei", fs)
        self.font_b = QFont("Microsoft YaHei", fs, QFont.Bold)
        self.font_s = QFont("Microsoft YaHei", max(9, fs - 1))
        self.now = time.perf_counter()
        self.dt = 1 / 30

        # 茶宠
        self.xp = 0.0
        self.waters = 0
        self.brews = 0
        self.jump_start = -9.0
        self.blink_next = self.now + 2
        self.blink_until = 0.0
        self.last_hit = -999.0
        self.last_interact = self.now
        self.next_chat = self.now + random.uniform(25, 50)
        # 鳄鱼的位置与行走状态
        self.px = 230.0                  # 中心 x（逻辑坐标）
        self.face = 1.0                  # 朝向的平滑值：1 向右，-1 向左
        self.face_to = 1.0
        self.speed = 0.0
        self.walk_phase = 0.0
        self.walk_goal = None
        self.idle_t = 1.5
        self.angry_until = 0.0           # 在此之前站定并怒瞪
        self.angry_start = -9.0
        self.poke_until = 0.0
        self.pet_hold = False            # 被浇的过程中必须站着
        self.walk_force = False          # 浇茶前的快步走位，无视愤怒站定
        self.steam_acc = 0.0
        self.rage = 0.0                  # 0..1 的怒气强度，随时间平滑变化
        self.drink_k = 0.0               # 0..1 低头喝茶的幅度
        self.evolve_start = -9.0         # 最近一次升级（进化）的时刻

        # 盖碗
        self.tea = None
        self.leaves = 0
        self.water = 0.0
        self.temp = 25.0
        self.strength = 0.0
        self.potency = 1.0
        self.infusions = 0
        self.over_warned = False
        self.bowl_ox = self.bowl_oy = self.bowl_tilt = 0.0
        self.bowl_scripted = False
        self.pour_acc = 0.0
        self.lid_mode = "closed"          # closed / open / dance
        self.lid_x, self.lid_y, self.lid_rot = 0.0, -79.0, 0.0
        self.lid_flip = 0.0
        self.lid_spin = 0.0
        self.lid_spin_v = 0.0
        self.lid_wob = 0.0

        self.kettle = None
        self.caddy = None
        self.cup = None
        self.particles = []
        self.script = None
        self.bubble = None
        self.hover_k = 0.0

        # 交互
        self.press_pos = None
        self.press_g = None
        self.win_start = None
        self.press_target = None
        self.moved = False
        self.drag_mode = None
        self.drag_goal = (0.0, 0.0)

        self.reminder_on = True
        self.overnight = False
        self.load_state()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)
        self.save_timer = QTimer(self)
        self.save_timer.timeout.connect(self.save_state)
        self.save_timer.start(30000)
        self.remind_timer = QTimer(self)
        self.remind_timer.timeout.connect(self.remind)
        self.remind_timer.start(REMIND_MIN * 60 * 1000)

        self.icon = self.make_icon()
        self.setWindowIcon(self.icon)
        self.setup_tray()
        QTimer.singleShot(700, self.greet)

    # ------------------------------------------------------------ state
    def load_state(self):
        d = {}
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            pass
        elapsed = max(0.0, time.time() - d.get("t", time.time()))
        self.xp = float(d.get("xp", 0.0))
        self.waters = int(d.get("waters", 0))
        self.brews = int(d.get("brews", 0))
        tea = d.get("tea")
        self.tea = tea if tea in TEAS else None
        self.leaves = int(d.get("leaves", 0)) if self.tea else 0
        self.water = clamp(d.get("water", 0.0))
        self.strength = float(d.get("strength", 0.0))
        self.potency = float(d.get("potency", 1.0))
        self.infusions = int(d.get("infusions", 0))
        self.temp = 25 + (float(d.get("temp", 25)) - 25) * math.exp(-elapsed / 300)
        if self.water > 0.01 and self.leaves:
            self.strength = min(2.0, self.strength + self.potency * 0.004 * min(elapsed, 3600))
        self.overnight = self.water > 0.05 and elapsed > 4 * 3600
        self.reminder_on = bool(d.get("reminder", True))
        pos = d.get("pos")
        scr = QApplication.primaryScreen().availableGeometry()
        ww, wh = self.width(), self.height()
        if pos and any(s.availableGeometry().contains(pos[0] + ww // 2, pos[1] + wh // 2)
                       for s in QApplication.screens()):
            self.move(pos[0], pos[1])
        else:
            self.move(scr.right() - ww - 20, scr.bottom() - wh - 10)

    def save_state(self):
        d = dict(xp=self.xp, waters=self.waters, brews=self.brews,
                 tea=self.tea, leaves=self.leaves, water=self.water, strength=self.strength,
                 potency=self.potency, infusions=self.infusions, temp=self.temp,
                 reminder=self.reminder_on, pos=[self.x(), self.y()], t=time.time())
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            os.replace(tmp, STATE_FILE)
        except OSError:
            traceback.print_exc()

    # ------------------------------------------------------------ tray / menu
    def make_icon(self):
        return QIcon(icon_pixmap(64))

    def setup_tray(self):
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("桌面茶宠·愤怒鳄鱼")
        m = QMenu()
        a = QAction("显示 / 隐藏", m)
        a.triggered.connect(self.toggle_visible)
        m.addAction(a)
        a = QAction("退出", m)
        a.triggered.connect(self.quit_app)
        m.addAction(a)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(
            lambda r: self.toggle_visible() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def quit_app(self):
        self.save_state()
        self.tray.hide()
        QApplication.quit()

    def tea_menu(self):
        m = QMenu(self)
        for name, info in TEAS.items():
            a = QAction(f"{name}（{info['kind']}）", m)
            a.triggered.connect(lambda _=False, n=name: self.act_add_tea(n))
            m.addAction(a)
        return m

    def show_menu(self):
        m = QMenu(self)
        tm = self.tea_menu()
        tm.setTitle("投茶")
        m.addMenu(tm)
        for text, fn in (("注水", self.act_pour_water), ("盖碗蝶舞", self.act_dance),
                         ("浇鳄鱼一身茶", self.act_water_pet), ("出汤品茶", self.act_serve),
                         ("洗杯换茶", self.act_clean)):
            a = QAction(text, m)
            a.triggered.connect(fn)
            m.addAction(a)
        m.addSeparator()
        a = QAction("戳戳鳄鱼", m)
        a.triggered.connect(self.pat)
        m.addAction(a)
        a = QAction("茶况 / 养成", m)
        a.triggered.connect(self.report)
        m.addAction(a)
        a = QAction("重置鳄鱼等级", m)
        a.triggered.connect(lambda _=False: self.reset_level())
        m.addAction(a)
        m.addSeparator()
        a = QAction(f"喝水提醒（每 {REMIND_MIN} 分钟）", m)
        a.setCheckable(True)
        a.setChecked(self.reminder_on)
        a.toggled.connect(self.set_reminder)
        m.addAction(a)
        if winreg:
            a = QAction("开机自启", m)
            a.setCheckable(True)
            a.setChecked(get_autostart())
            a.toggled.connect(set_autostart)
            m.addAction(a)
        a = QAction("隐藏到托盘", m)
        a.triggered.connect(self.hide)
        m.addAction(a)
        a = QAction("退出", m)
        a.triggered.connect(self.quit_app)
        m.addAction(a)
        m.exec(QCursor.pos())

    def reset_level(self, confirm=True):
        """把鳄鱼的经验清零，回到 Lv1。会二次确认，因为无法撤销。"""
        if confirm:
            lv, title = self.level()
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("重置鳄鱼等级")
            box.setText(f"当前是 Lv{lv}「{title}」，累计经验 {int(self.xp)}。\n重置后回到 Lv1，经验清零，无法恢复。确定吗？")
            yes = box.addButton("确定重置", QMessageBox.DestructiveRole)
            cancel = box.addButton("取消", QMessageBox.RejectRole)
            box.setDefaultButton(cancel)
            box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            box.exec()
            if box.clickedButton() is not yes:
                return
        self.xp = 0.0
        self.evolve_start = -9.0
        self.save_state()
        self.say("等级清零了？行，你给我等着", 4, angry=True)
        self.burst_sparks(self.px, QY - 80, 12)

    def set_reminder(self, on):
        self.reminder_on = on
        self.say("哼，到点我会吼你喝茶的" if on else "不提醒就不提醒，爱喝不喝")

    def remind(self):
        if not self.reminder_on:
            return
        msg = f"坐了 {REMIND_MIN} 分钟了，起来喝口茶、活动活动"
        self.say(msg, 6)
        self.tray.showMessage("茶宠提醒", msg, self.icon, 5000)

    # ------------------------------------------------------------ speech / xp
    def say(self, text, dur=3.6, angry=False):
        self.bubble = (text, self.now + dur, self.now, angry)

    def greet(self):
        h = time.localtime().tm_hour
        if 5 <= h < 11:
            s = "早上好……别跟我说话"
        elif 11 <= h < 14:
            s = "中午了，饭吃了没"
        elif 14 <= h < 18:
            s = "下午了，别摸鱼"
        elif 18 <= h < 23:
            s = "晚上了，还不下班？"
        else:
            s = "这么晚还不睡，我都替你累"
        if self.overnight:
            s = "碗里是隔夜茶，点「换茶」倒掉"
        self.say(s, 5)

    def level(self):
        idx = 0
        for i, (th, _) in enumerate(LEVELS):
            if self.xp >= th:
                idx = i
        return idx + 1, LEVELS[idx][1]

    def add_xp(self, v):
        before = self.level()[0]
        self.xp += v
        lv, title = self.level()
        if lv > before:
            self.evolve_start = self.now           # 触发进化闪光和弹跳
            self.say(f"升级了，现在是「{title}」，哼", 4.5)
            self.burst_sparks(self.px, QY - 110, 30)

    def strength_desc(self):
        s = self.strength
        if s < 0.3:
            return "还淡"
        if s < 0.8:
            return "渐浓"
        if s < 1.35:
            return "正好"
        return "过浓"

    def report(self):
        lv, title = self.level()
        if self.tea and self.water > 0.02:
            t = f"{self.tea}·第{self.infusions}泡 {int(self.temp)}℃ {self.strength_desc()}"
        elif self.tea:
            t = f"碗里有{self.tea}，还没注水"
        else:
            t = "盖碗空着"
        self.say(f"Lv{lv}「{title}」\n{t}\n被浇{self.waters}次 泡茶{self.brews}次", 5)

    # ------------------------------------------------------------ geometry
    def bowl_tr(self, home=False):
        tr = QTransform()
        if home:
            tr.translate(BX, BY - 12)
            return tr
        tr.translate(BX + self.bowl_ox, BY - 12 + self.bowl_oy)
        tr.translate(0, -40)
        tr.rotate(self.bowl_tilt)
        tr.translate(0, 40)
        return tr

    @staticmethod
    def bowl_offset_for(lip_local, tilt, target):
        """求盖碗偏移，使碗沿某点在给定倾角下落在 target。"""
        tr = QTransform()
        tr.translate(0, -40)
        tr.rotate(tilt)
        tr.translate(0, 40)
        v = tr.map(QPointF(*lip_local))
        return target[0] - BX - v.x(), target[1] - (BY - 12) - v.y()

    def jump_offset(self):
        t = self.now - self.jump_start
        if 0 <= t < 0.6:
            return math.sin(math.pi * t / 0.6) * 42
        return 0.0

    def croc_to_local(self, x, y):
        """世界坐标 -> 鳄鱼自身坐标（朝右为 +x，脚底为原点）。"""
        sg = 1.0 if self.face >= 0 else -1.0
        cs = self.cs()
        return (x - self.px) / (sg * cs), (y - (QY - self.jump_offset())) / cs

    def croc_to_world(self, lx, ly):
        sg = 1.0 if self.face >= 0 else -1.0
        cs = self.cs()
        return self.px + sg * cs * lx, QY - self.jump_offset() + cs * ly

    def cs(self):
        """鳄鱼当前大小：等级越高，体型越大。"""
        return CS * (1 + 0.03 * (self.level()[0] - 1))

    def pet_hit(self, x, y):
        lx, ly = self.croc_to_local(x, y)
        if ((lx - 24) / 48) ** 2 + ((ly + 108) / 30) ** 2 < 1:    # 头 + 吻
            return True
        if (lx / 32) ** 2 + ((ly + 52) / 38) ** 2 < 1:            # 身子
            return True
        if ((lx + 46) / 28) ** 2 + ((ly + 28) / 14) ** 2 < 1:     # 尾巴
            return True
        if (lx / 26) ** 2 + ((ly + 8) / 12) ** 2 < 1:             # 脚
            return True
        return False

    def btn_rects(self):
        bw, bh, gap = 58, 26, 6
        total = len(BTNS) * bw + (len(BTNS) - 1) * gap
        x0 = (W - total) / 2
        y = TRAY_Y + 30
        return [QRectF(x0 + i * (bw + gap), y, bw, bh) for i in range(len(BTNS))]

    def hit_target(self, pos):
        x, y = pos.x(), pos.y()
        if self.hover_k > 0.3:
            for i, r in enumerate(self.btn_rects()):
                if r.contains(pos):
                    return f"btn:{i}"
        if self.cup and QRectF(CUP_X - 22, BY - 42, 44, 42).contains(pos):
            return "cup"
        inv, ok = self.bowl_tr().inverted()
        if ok:
            lp = inv.map(QPointF(x, y))
            if self.lid_mode != "open" and abs(lp.x()) < 58 and self.lid_y - 32 < lp.y() < self.lid_y + 5:
                return "lid"
            if abs(lp.x()) < 63 and -82 < lp.y() < 2:
                return "bowl"
        if self.pet_hit(x, y):
            return "pet"
        if QRectF(28, TRAY_Y - 6, W - 56, 30).contains(pos):
            return "tray"
        return "none"

    # ------------------------------------------------------------ script helpers
    def tween(self, dur):
        start = self.now
        while True:
            t = clamp((self.now - start) / dur) if dur > 0 else 1.0
            yield t
            if t >= 1:
                return

    def wait(self, dur):
        end = self.now + dur
        while self.now < end:
            yield

    def busy(self):
        return self.script is not None or self.drag_mode == "bowl"

    def run(self, gen):
        if self.busy():
            self.say("等我忙完这一下~", 1.5)
            gen.close()
            return False
        self.last_interact = self.now
        self.script = gen
        return True

    def soup_rgb(self):
        if self.water <= 0 or not self.tea or not self.leaves:
            return WATER_C
        base = TEAS[self.tea]["soup"]
        s = self.strength
        c = [lerp(WATER_C[i], base[i], clamp(s)) for i in range(3)]
        if s > 1:
            f = 1 - 0.35 * clamp(s - 1)
            c = [v * f for v in c]
        return tuple(c)

    # ------------------------------------------------------------ actions
    def act_add_tea(self, name):
        if self.busy():
            self.say("等我忙完这一下~", 1.5)
            return
        if self.leaves >= 3:
            self.say("茶叶够多啦，再投就苦了~")
            return
        if self.tea and self.tea != name and self.leaves > 0:
            self.say(f"碗里是{self.tea}，先「换茶」再投新茶~")
            return

        def gen():
            try:
                self.lid_mode = "open"
                yield from self.wait(0.5)
                self.caddy = {"x": BX + 66, "y": BY - 190, "tilt": 0.0, "alpha": 0.0, "fill": 1.0,
                              "leaf": TEAS[name]["leaf"]}
                for t in self.tween(0.4):
                    self.caddy["alpha"] = t
                    self.caddy["tilt"] = -8 * t
                    yield
                for t in self.tween(0.5):
                    self.caddy["tilt"] = -8 - 30 * ease(t)
                    yield
                start = self.now
                acc = 0.0
                while self.now - start < 1.2:
                    acc += self.dt * 26
                    tr = QTransform()
                    tr.translate(self.caddy["x"], self.caddy["y"])
                    tr.rotate(self.caddy["tilt"])
                    tip = tr.map(QPointF(-50, -2))
                    while acc >= 1:
                        acc -= 1
                        self.particles.append(dict(
                            k="leaf", x=tip.x() + random.uniform(-3, 3), y=tip.y(),
                            vx=random.uniform(-25, 10), vy=random.uniform(20, 60), term=110,
                            ph=random.uniform(0, TAU), rot=random.uniform(0, 180),
                            vr=random.uniform(-260, 260), size=random.uniform(3.5, 5),
                            color=TEAS[name]["leaf"], into=True, life=4.0, max=4.0))
                    self.caddy["fill"] = 1 - (self.now - start) / 1.2
                    yield
                yield from self.wait(0.7)
                for t in self.tween(0.4):
                    self.caddy["tilt"] = -38 * (1 - t)
                    self.caddy["alpha"] = 1 - t
                    yield
                self.caddy = None
                self.tea = name
                self.leaves += 1
                self.add_xp(1)
                if self.water > 0.05:
                    self.say(f"{name}入碗，香气出来了~")
                else:
                    self.say(f"投了一则{name}，该注水啦")
                yield from self.wait(0.4)
                self.lid_mode = "closed"
            finally:
                self.caddy = None
        self.run(gen())

    def act_pour_water(self):
        if self.water > 0.95:
            self.say("碗里满着呢")
            return

        def gen():
            try:
                self.lid_mode = "open"
                yield from self.wait(0.5)
                self.kettle = {"x": BX + 100, "y": BY - 215, "tilt": 0.0, "alpha": 0.0, "pouring": False}
                for t in self.tween(0.4):
                    self.kettle["alpha"] = t
                    yield
                for t in self.tween(0.5):
                    self.kettle["tilt"] = -42 * ease(t)
                    yield
                if self.water < 0.02:
                    self.strength = 0.0
                    self.over_warned = False
                    if self.leaves:
                        self.infusions += 1
                        self.potency = (0.6 + 0.3 * self.leaves) * (0.8 ** (self.infusions - 1))
                self.kettle["pouring"] = True
                while self.water < 1.0:
                    add = min(1.0 - self.water, self.dt * 0.45)
                    new = self.water + add
                    self.strength *= self.water / new
                    self.temp = (self.temp * self.water + 98 * add) / new
                    self.water = new
                    if random.random() < 0.6:
                        self.splash(BX + random.uniform(-10, 6), BY - 92, WATER_C, 1, up=True)
                    yield
                self.kettle["pouring"] = False
                for t in self.tween(0.4):
                    self.kettle["tilt"] = -42 * (1 - ease(t))
                    yield
                for t in self.tween(0.35):
                    self.kettle["alpha"] = 1 - t
                    yield
                self.kettle = None
                if self.leaves:
                    self.brews += 1
                    self.add_xp(2)
                    if self.infusions >= 7:
                        self.say(f"第{self.infusions}泡了，茶味淡了，可以换茶啦")
                    else:
                        self.say(f"第{self.infusions}泡{self.tea}，闷一会儿再出汤~")
                else:
                    self.say("注了一碗热水，投点茶叶吧")
                yield from self.wait(0.8)
                self.lid_mode = "closed"
            finally:
                self.kettle = None
        self.run(gen())

    def act_dance(self):
        def gen():
            if self.lid_mode != "closed":
                self.lid_mode = "closed"
                yield from self.wait(0.45)
            self.lid_mode = "dance"
            self.lid_spin_v = 16
            y0 = -79.0
            for t in self.tween(0.45):
                self.lid_y = y0 - 62 * ease(t)
                self.lid_flip += 12 * self.dt * t
                yield
            start = self.now
            while self.now - start < 1.5:
                el = self.now - start
                self.lid_flip += 12 * self.dt
                self.lid_y = y0 - 62 + math.sin(el * 5) * 6
                self.lid_rot = math.sin(el * 4) * 15
                if random.random() < 0.3:
                    pt = self.bowl_tr().map(QPointF(self.lid_x, self.lid_y - 8))
                    self.particles.append(dict(
                        k="butterfly", x=pt.x() + random.uniform(-30, 30), y=pt.y(),
                        vx=random.uniform(-45, 45), vy=random.uniform(-55, -25),
                        ph=random.uniform(0, TAU), color=random.choice(BUTTERFLY_C),
                        life=2.8, max=2.8))
                yield
            f0 = self.lid_flip
            f1 = math.ceil(f0 / TAU) * TAU + TAU
            r0, yc = self.lid_rot, self.lid_y
            for t in self.tween(0.55):
                e = ease(t)
                self.lid_flip = lerp(f0, f1, e)
                self.lid_y = lerp(yc, y0, t * t)
                self.lid_rot = lerp(r0, 0, e)
                yield
            self.lid_flip = 0.0
            self.lid_y = y0
            self.lid_wob = 10
            self.lid_spin_v = max(self.lid_spin_v, 9)
            pt = self.bowl_tr().map(QPointF(0, -90))
            self.burst_sparks(pt.x(), pt.y(), 8)
            self.float_text(pt.x() + 40, pt.y() - 10, "叮~")
            self.lid_mode = "closed"
            self.add_xp(1)
            yield from self.wait(0.9)
            self.say(random.choice(["转得还行", "耍什么杂技呢", "盖碗转起来，茶香飘起来"]))
        self.run(gen())

    def _pour_to(self, lip, target, base_tilt, stop):
        """把盖碗端到 target 上方并倾倒，直到 stop() 为真。lip=(±60,-79)。"""
        side = 1 if lip[0] > 0 else -1
        if self.lid_mode != "closed":
            self.lid_mode = "closed"
            yield from self.wait(0.45)
        self.bowl_scripted = True
        ox, oy = self.bowl_offset_for(lip, side * base_tilt, target)
        sx, sy = self.bowl_ox, self.bowl_oy
        for t in self.tween(0.9):
            e = ease(t)
            self.bowl_ox = lerp(sx, ox, e)
            self.bowl_oy = lerp(sy, oy, e) - math.sin(math.pi * t) * 20
            self.bowl_tilt = side * 14 * e
            yield
        tilt = 14.0
        for t in self.tween(0.5):
            tilt = lerp(14, base_tilt, ease(t))
            self.bowl_tilt = side * tilt
            self.bowl_ox, self.bowl_oy = self.bowl_offset_for(lip, side * tilt, target)
            yield
        start = self.now
        while not stop() and self.water > 0.01 and self.now - start < 6:
            need = 74 - 46 * self.water
            tilt = approach(tilt, clamp(max(base_tilt, need + 12), 0, 100), self.dt, 4)
            self.bowl_tilt = side * (tilt + math.sin(self.now * 3) * 1.5)
            self.bowl_ox, self.bowl_oy = self.bowl_offset_for(lip, self.bowl_tilt, target)
            yield
        t0 = self.bowl_tilt
        for t in self.tween(0.45):
            self.bowl_tilt = lerp(t0, 0, ease(t))
            yield
        ox2, oy2 = self.bowl_ox, self.bowl_oy
        for t in self.tween(0.8):
            e = ease(t)
            self.bowl_ox = lerp(ox2, 0, e)
            self.bowl_oy = lerp(oy2, 0, e)
            yield
        self.bowl_scripted = False

    def act_water_pet(self):
        if self.water < 0.05:
            self.say("盖碗里没茶水啦，先注水~")
            return

        def gen():
            try:
                # 先让鳄鱼走到浇茶位，转身面向盖碗，再倒茶
                self.walk_force = True
                self.walk_goal = float(POUR_X)
                start = self.now
                while abs(self.px - POUR_X) > 3 and self.now - start < 9:
                    yield
                self.walk_force = False
                self.walk_goal = None
                self.face_to = 1.0
                self.pet_hold = True
                yield from self.wait(0.4)
                yield from self._pour_to((-60, -79), (self.px + 64, QY - 170), 62, lambda: False)
            finally:
                self.walk_force = False
                self.pet_hold = False
                self.bowl_scripted = False
        self.run(gen())

    def act_serve(self):
        if self.water < 0.12:
            self.say("碗里没多少茶啦")
            return
        if self.cup and self.cup["fill"] > 0.4:
            self.say("杯里还有茶，先点杯子喝了吧")
            return

        def gen():
            try:
                self.cup = {"fill": 0.0, "alpha": 0.0, "color": self.soup_rgb(), "born": self.now,
                            "drinking": False, "strength": self.strength,
                            "tea": self.tea if self.leaves else None, "temp": self.temp}
                for t in self.tween(0.35):
                    self.cup["alpha"] = t
                    yield
                yield from self._pour_to((60, -79), (CUP_X - 22, BY - 82), 60,
                                         lambda: self.cup is None or self.cup["fill"] >= 1)
                if self.cup:
                    self.cup["born"] = self.now
                    self.cup["ready"] = True       # 开始计时：WARN_SEC 催促，STEAL_SEC 被鳄鱼抢
                    self.say("主人请用茶~（点一下杯子就能喝）", 2.8)
                self.add_xp(1)
            finally:
                self.bowl_scripted = False
        self.run(gen())

    def act_steal(self):
        """用户 5 秒没喝，鳄鱼跑过去低头把茶喝光。"""
        goal = float(STEAL_X)

        def gone():
            return self.cup is None or self.cup["drinking"]

        def gen():
            try:
                self.walk_force = True
                self.walk_goal = goal
                start = self.now
                while abs(self.px - goal) > 3 and self.now - start < 12 and not gone():
                    yield
                self.walk_force = False
                self.walk_goal = None
                if gone():
                    self.say("哼，算你手快")
                    return
                self.face_to = 1.0
                self.pet_hold = True
                yield from self.wait(0.35)
                for t in self.tween(0.45):          # 低头凑到杯口
                    self.drink_k = ease(t)
                    yield
                if self.cup is None or self.cup["drinking"]:
                    self.say("哼，算你手快")
                    return
                self.cup["drinking"] = True
                self.say("我喝了！", 1.6)
                start = self.now
                while self.cup is not None and self.now - start < 4:
                    self.drink_k = 1 - 0.1 * abs(math.sin((self.now - start) * 9))
                    if random.random() < self.dt * 3:
                        self.float_text(CUP_X - 8, BY - 52, "咕咚")
                    yield
                for t in self.tween(0.4):           # 抬头
                    self.drink_k = 1 - ease(t)
                    yield
                self.drink_k = 0.0
                self.say(random.choice(["嗝～ 谁让你不喝", "哼，下次手快点", "还行，不烫"]), 3.5)
                self.add_xp(1)
                yield from self.wait(0.6)
            finally:
                self.drink_k = 0.0
                self.walk_force = False
                self.pet_hold = False
        self.run(gen())

    def act_clean(self):
        if not self.leaves and self.water < 0.01:
            self.say("碗是干净的~")
            return

        def gen():
            try:
                self.lid_mode = "open"
                yield from self.wait(0.45)
                self.bowl_scripted = True
                for t in self.tween(0.6):
                    e = ease(t)
                    self.bowl_ox = -40 * e
                    self.bowl_oy = -40 * e
                    yield
                for t in self.tween(0.6):
                    self.bowl_tilt = -105 * ease(t)
                    yield
                n = self.leaves * 7
                tr = self.bowl_tr()
                lip = tr.map(QPointF(-60, -79))
                lc = TEAS[self.tea]["leaf"] if self.tea else (90, 90, 60)
                for _ in range(n):
                    self.particles.append(dict(
                        k="leaf", x=lip.x() + random.uniform(-6, 6), y=lip.y() + random.uniform(-4, 4),
                        vx=random.uniform(-90, -30), vy=random.uniform(0, 40), term=170,
                        ph=random.uniform(0, TAU), rot=random.uniform(0, 180),
                        vr=random.uniform(-200, 200), size=random.uniform(4, 6.5),
                        color=lc, into=False, life=5.0, max=5.0))
                start = self.now
                while self.water > 0.01 and self.now - start < 3:
                    yield
                self.water = 0.0
                yield from self.wait(0.3)
                for t in self.tween(0.5):
                    self.bowl_tilt = -105 * (1 - ease(t))
                    yield
                for t in self.tween(0.6):
                    e = ease(t)
                    self.bowl_ox = -40 * (1 - e)
                    self.bowl_oy = -40 * (1 - e)
                    yield
                self.bowl_scripted = False
                self.tea, self.leaves, self.strength = None, 0, 0.0
                self.infusions, self.potency, self.temp = 0, 1.0, 25.0
                self.overnight = False
                self.lid_mode = "closed"
                self.say("洗净啦，换个茶喝？")
            finally:
                self.bowl_scripted = False
        self.run(gen())

    def pat(self):
        """戳一下：嫌弃地哼一声。"""
        self.last_interact = self.now
        self.poke_until = self.now + 1.2
        self.add_xp(0.5)
        self.float_text(self.px + 6, QY - 150, "哼!")
        self.say(random.choice(POKE_LINES), 2.6)

    def jump(self):
        self.jump_start = self.now
        self.burst_sparks(self.px, QY - 50, 10)
        self.say(random.choice(["别闹！", "蹦什么蹦", "吵死了"]), 2)

    def drink(self):
        c = self.cup
        if not c or c["drinking"] or c["fill"] < 0.05:
            return
        c["drinking"] = True
        self.float_text(CUP_X - 10, BY - 60, "咕咚~")
        s = c["strength"]
        if not c["tea"]:
            msg = "白开水，也挺好~"
        elif s < 0.3:
            msg = "淡了点，下次多闷一会儿"
        elif s > 1.35:
            msg = "是不是有点苦？下次早点出汤"
        elif c["temp"] < 40:
            msg = "茶有点凉了，下次趁热喝~"
        else:
            msg = f"{c['tea']}正好入口，回甘吧？"
        self.say(msg)
        self.add_xp(1)
        if self.reminder_on:
            self.remind_timer.start(REMIND_MIN * 60 * 1000)

    # ------------------------------------------------------------ particles
    def splash(self, x, y, color, n=3, up=False):
        for _ in range(n):
            self.particles.append(dict(k="splash", x=x, y=y, vx=random.uniform(-50, 50),
                                       vy=random.uniform(-140, -60) if up else random.uniform(-110, -30),
                                       color=color, life=0.35, max=0.35))

    def burst_sparks(self, x, y, n):
        for _ in range(n):
            a = random.uniform(0, TAU)
            sp = random.uniform(40, 120)
            self.particles.append(dict(k="spark", x=x, y=y, vx=math.cos(a) * sp, vy=math.sin(a) * sp,
                                       size=random.uniform(3, 6), life=0.9, max=0.9))

    def float_text(self, x, y, text):
        self.particles.append(dict(k="txt", x=x, y=y, vx=0, vy=-28, text=text, life=1.4, max=1.4))

    def on_pet_hit(self, q):
        """茶水浇到鳄鱼：站定，怒瞪，骂一句（只会这两句）。"""
        self.last_interact = self.now
        self.add_xp(0.12)
        if self.now - self.last_hit > 1.6:          # 新的一次浇淋
            self.waters += 1
            self.angry_start = self.now
            self.say(random.choice(ANGRY_LINES), 4.8, angry=True)
        self.angry_until = max(self.angry_until, self.now + 3.2)
        if self.bubble and self.bubble[3]:           # 浇着的时候，骂声一直挂着
            t, u, st, a = self.bubble
            self.bubble = (t, max(u, self.now + 2.5), st, a)
        self.last_hit = self.now

    # ------------------------------------------------------------ tick
    def tick(self, now=None):
        t = time.perf_counter() if now is None else now
        dt = clamp(t - self.now, 0.0, 0.05)
        self.now = t
        self.dt = dt
        if self.script is not None:
            try:
                next(self.script)
            except StopIteration:
                self.script = None
            except Exception:
                traceback.print_exc()
                self.script = None
                self.bowl_scripted = False
        self.update_bowl(dt)
        self.update_lid(dt)
        self.update_pet(dt)
        self.update_particles(dt)
        inside = self.isVisible() and self.frameGeometry().contains(QCursor.pos())
        self.hover_k = approach(self.hover_k, 1.0 if (inside or self.drag_mode) else 0.0, dt, 8)
        if self.bubble and self.now > self.bubble[1]:
            self.bubble = None
        self.update()

    def update_bowl(self, dt):
        if self.drag_mode == "bowl":
            gx, gy = self.drag_goal
            self.bowl_ox = approach(self.bowl_ox, gx, dt, 16)
            self.bowl_oy = approach(self.bowl_oy, gy, dt, 16)
            if self.bowl_ox < -50:
                tt = -95 * clamp((-self.bowl_ox - 50) / 110)
            elif self.bowl_ox > 50:
                tt = 95 * clamp((self.bowl_ox - 50) / 70)
            else:
                tt = 0.0
            self.bowl_tilt = approach(self.bowl_tilt, tt, dt, 5)
        elif not self.bowl_scripted:
            self.bowl_ox = approach(self.bowl_ox, 0, dt, 7)
            self.bowl_oy = approach(self.bowl_oy, 0, dt, 7)
            self.bowl_tilt = approach(self.bowl_tilt, 0, dt, 7)

        # 倾倒
        need = 74 - 46 * self.water
        a = abs(self.bowl_tilt)
        if self.water > 0.004 and a > need:
            self.pour_acc += dt * 75 * clamp((a - need) / 12, 0.25, 1)
            side = -1 if self.bowl_tilt < 0 else 1
            tr = self.bowl_tr()
            color = self.soup_rgb()
            while self.pour_acc >= 1 and self.water > 0.004:
                self.pour_acc -= 1
                lip = tr.map(QPointF(60 * side, -79))
                self.water = max(0.0, self.water - 0.0045)
                self.particles.append(dict(
                    k="drop", x=lip.x() + random.uniform(-2, 2), y=lip.y() + random.uniform(-1, 2),
                    vx=side * random.uniform(70, 115), vy=random.uniform(-10, 25), color=color,
                    heat=self.temp, bitter=self.strength > 1.35 and self.leaves > 0,
                    safe=self.bowl_scripted and not self.pet_hold,   # 倒进杯子/倒茶渣时不会误淋到鳄鱼
                    tea=self.leaves > 0, life=3.0, max=3.0))
        else:
            self.pour_acc = 0.0

        # 闷泡与降温
        if self.water > 0.004:
            tau = 240 if self.lid_mode == "open" else 360
            self.temp += (25 - self.temp) * (1 - math.exp(-dt / tau))
            if self.leaves:
                rate = self.potency * 0.018 * clamp((self.temp - 20) / 75, 0.15, 1)
                self.strength = min(2.0, self.strength + rate * dt)
                if self.strength > 1.35 and not self.over_warned:
                    self.over_warned = True
                    self.say("茶闷太久啦，再不出汤要苦了！")
            if self.temp > 48:
                rate = (self.temp - 48) / 50 * (10 if self.lid_mode == "open" else 3.5)
                if random.random() < rate * dt:
                    tr = self.bowl_tr(home=self.lid_mode == "open")
                    if self.lid_mode == "open":
                        pt = tr.map(QPointF(random.uniform(-40, 40), -82))
                    else:
                        pt = tr.map(QPointF(random.choice((-1, 1)) * random.uniform(40, 56), -82))
                    self.particles.append(dict(k="steam", x=pt.x(), y=pt.y(), vx=0, vy=random.uniform(-26, -16),
                                               ph=random.uniform(0, TAU), size=5, life=2.2, max=2.2))
        else:
            self.water = 0.0

        # 品茗杯
        c = self.cup
        if c:
            if c["drinking"]:
                c["fill"] = max(0.0, c["fill"] - dt * 1.2)
                if c["fill"] <= 0:
                    c["alpha"] -= dt * 1.2
            elif c.get("ready"):
                age = self.now - c["born"]
                if age > WARN_SEC and not c.get("warned"):
                    c["warned"] = True
                    self.say("你喝不喝？不喝我喝了", 3.6)
                if age > STEAL_SEC and not c.get("stealing") and not self.busy():
                    c["stealing"] = True
                    self.act_steal()
            if c["fill"] > 0.2 and c["temp"] > 45 and random.random() < dt * 2.5:
                self.particles.append(dict(k="steam", x=CUP_X + random.uniform(-10, 10), y=BY - 38,
                                           vx=0, vy=-18, ph=random.uniform(0, TAU), size=3,
                                           life=1.6, max=1.6))
            if c["alpha"] <= 0 and c["drinking"]:
                self.cup = None

    def update_lid(self, dt):
        if self.lid_mode in ("closed", "open"):
            tx, ty, tr_ = (0.0, -79.0, 0.0) if self.lid_mode == "closed" else (76.0, -58.0, 82.0)
            self.lid_x = approach(self.lid_x, tx, dt, 9)
            self.lid_y = approach(self.lid_y, ty, dt, 9)
            self.lid_rot = approach(self.lid_rot, tr_, dt, 9)
            target_flip = round(self.lid_flip / TAU) * TAU
            self.lid_flip = approach(self.lid_flip, target_flip, dt, 8)
        self.lid_spin += self.lid_spin_v * dt
        self.lid_spin_v *= math.exp(-dt * (0.8 if self.lid_mode == "dance" else 1.6))
        self.lid_wob *= math.exp(-dt * 1.4)

    def update_pet(self, dt):
        now = self.now
        angry = now < self.angry_until
        self.rage = approach(self.rage, 1.0 if angry else 0.0, dt, 10 if angry else 2.5)
        if now > self.blink_next:
            self.blink_until = now + 0.14
            self.blink_next = now + random.uniform(2.5, 5.5)
        if now > self.next_chat:
            self.next_chat = now + random.uniform(35, 90)
            if not self.bubble and not self.busy():
                self.say(self.idle_line(), 3.2)

        # ---- 在茶盘上来回溜达；被浇、被戳、正在倒茶时站定
        hold = (angry or now < self.poke_until or self.pet_hold
                or self.drag_mode == "bowl") and not self.walk_force
        goal_speed = 0.0
        if not hold:
            if self.walk_goal is None:
                self.idle_t -= dt
                if self.idle_t <= 0:
                    g = random.uniform(WALK_MIN, WALK_MAX)
                    if abs(g - self.px) < 50:
                        g = clamp(self.px + random.choice((-1, 1)) * random.uniform(80, 200),
                                  WALK_MIN, WALK_MAX)
                    self.walk_goal = g
            if self.walk_goal is not None:
                d = self.walk_goal - self.px
                if abs(d) < 3:
                    self.walk_goal = None
                    self.idle_t = random.uniform(1.2, 4.0)
                else:
                    self.face_to = 1.0 if d > 0 else -1.0
                    goal_speed = 92 if self.walk_force else 40
        self.speed = approach(self.speed, goal_speed, dt, 8)
        if self.walk_goal is not None and self.speed > 0.3:
            d = self.walk_goal - self.px
            self.px += min(self.speed * dt, abs(d)) * (1 if d > 0 else -1)
        self.px = clamp(self.px, 40, W - 40)
        self.walk_phase += self.speed * dt * 0.17
        self.face = approach(self.face, self.face_to, dt, 12)

        # 生气时鼻孔冒白烟
        if self.rage > 0.3:
            self.steam_acc += dt * 16 * self.rage
            while self.steam_acc >= 1:
                self.steam_acc -= 1
                nx, ny = self.croc_to_world(66, -120)
                self.particles.append(dict(k="steam", x=nx, y=ny, vx=0, vy=random.uniform(-34, -22),
                                           ph=random.uniform(0, TAU), size=2.6, life=0.9, max=0.9))

    def idle_line(self):
        if self.cup and self.cup["fill"] > 0.3:
            return "杯里的茶要凉了，还不喝"
        if self.water > 0.05 and self.strength > 1.35:
            return "碗里的茶闷太久了，苦死你"
        return random.choice(IDLE_LINES)

    def update_particles(self, dt):
        alive = []
        now = self.now
        for q in self.particles:
            q["life"] -= dt
            if q["life"] <= 0:
                continue
            k = q["k"]
            if k == "drop":
                q["vy"] += GRAV * dt
                q["x"] += q["vx"] * dt
                q["y"] += q["vy"] * dt
                x, y = q["x"], q["y"]
                if not q.get("safe") and self.pet_hit(x, y):
                    self.on_pet_hit(q)
                    self.splash(x, y, q["color"], 2)
                    continue
                c = self.cup
                if c and not c["drinking"] and abs(x - CUP_X) < 17 and BY - 42 < y < BY - 28:
                    c["fill"] = min(1.0, c["fill"] + 0.03)
                    continue
                if y >= TRAY_Y + 2:
                    self.splash(x, TRAY_Y + 2, q["color"], 2)
                    continue
                if x < -20 or x > W + 20:
                    continue
            elif k == "splash":
                q["vy"] += 700 * dt
                q["x"] += q["vx"] * dt
                q["y"] += q["vy"] * dt
            elif k == "leaf":
                if not q.get("landed"):
                    q["vy"] = approach(q["vy"], q["term"], dt, 3)
                    q["vx"] *= math.exp(-dt * 1.5)
                    q["x"] += (q["vx"] + math.sin(now * 6 + q["ph"]) * 28) * dt
                    q["y"] += q["vy"] * dt
                    q["rot"] += q["vr"] * dt
                    if q["into"] and q["y"] >= BY - 92 and abs(q["x"] - BX) < 54:
                        continue
                    if q["y"] >= TRAY_Y:
                        q["y"] = TRAY_Y
                        q["landed"] = True
                        q["life"] = min(q["life"], 2.5)
                        q["max"] = 2.5
            elif k == "steam":
                q["x"] += math.sin(now * 2 + q["ph"]) * 10 * dt
                q["y"] += q["vy"] * dt
                q["size"] += 6 * dt
            elif k == "butterfly":
                q["x"] += (q["vx"] + math.sin(now * 4 + q["ph"]) * 40) * dt
                q["y"] += q["vy"] * dt
            else:
                q["x"] += q["vx"] * dt
                q["y"] += q["vy"] * dt
                if k == "spark":
                    q["vx"] *= math.exp(-dt * 3)
                    q["vy"] *= math.exp(-dt * 3)
            alive.append(q)
        self.particles = alive[-700:]

    # ------------------------------------------------------------ mouse
    @staticmethod
    def to_local(pt):
        """窗口像素坐标 -> 逻辑绘制坐标。"""
        return QPointF(pt.x() / SCALE, pt.y() / SCALE)

    def cursor_local(self):
        return self.to_local(QPointF(self.mapFromGlobal(QCursor.pos())))

    def mousePressEvent(self, e):
        self.last_interact = self.now
        if e.button() == Qt.RightButton:
            self.show_menu()
            return
        if e.button() != Qt.LeftButton:
            return
        self.press_pos = self.to_local(e.position())
        self.press_g = e.globalPosition().toPoint()
        self.win_start = self.pos()
        self.moved = False
        self.press_target = self.hit_target(self.press_pos)

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton) or self.press_g is None:
            return
        d = e.globalPosition().toPoint() - self.press_g
        if not self.moved and abs(d.x()) + abs(d.y()) > 5:
            self.moved = True
            if self.press_target in ("bowl", "lid") and not self.script:
                self.drag_mode = "bowl"
            elif self.press_target in ("pet", "tray", "none"):
                self.drag_mode = "window"
        if self.drag_mode == "window":
            self.move(self.win_start + d)
        elif self.drag_mode == "bowl":
            pos = self.to_local(e.position())
            self.drag_goal = (clamp(pos.x() - self.press_pos.x(), -360, 140),
                              clamp(pos.y() - self.press_pos.y(), -250, 20))

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if not self.moved and self.press_target:
            self.on_click(self.press_target)
        if self.drag_mode == "window":
            self.save_state()
        self.drag_mode = None
        self.press_g = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self.hit_target(self.to_local(e.position())) == "pet":
            self.jump()

    def wheelEvent(self, e):
        if self.hit_target(self.to_local(e.position())) in ("lid", "bowl") and self.lid_mode == "closed":
            self.lid_spin_v += e.angleDelta().y() / 120 * 4
            self.lid_wob = min(8, self.lid_wob + 1.5)

    def on_click(self, target):
        if target.startswith("btn:"):
            key = BTNS[int(target[4:])][1]
            if key == "tea":
                self.tea_menu().exec(QCursor.pos())
            elif key == "water":
                self.act_pour_water()
            elif key == "dance":
                self.act_dance()
            elif key == "pour":
                self.act_water_pet()
            elif key == "serve":
                self.act_serve()
            elif key == "clean":
                self.act_clean()
            elif key == "menu":
                self.show_menu()
        elif target == "lid":
            self.act_dance()
        elif target == "bowl":
            if self.busy():
                return
            if not self.leaves:
                self.tea_menu().exec(QCursor.pos())
            elif self.water < 0.2:
                self.act_pour_water()
            else:
                self.report()
        elif target == "pet":
            self.pat()
        elif target == "cup":
            self.drink()

    # ------------------------------------------------------------ painting
    def paintEvent(self, _):
        p = QPainter(self)
        p.scale(SCALE, SCALE)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        self.draw_tray(p)
        self.draw_pet(p)
        self.draw_cup(p)
        self.draw_saucer(p)
        if self.lid_mode == "open":
            self.draw_lid(p)
        self.draw_bowl(p)
        if self.lid_mode != "open":
            self.draw_lid(p)
        self.draw_kettle(p)
        self.draw_caddy(p)
        self.draw_particles(p)
        self.draw_bubble(p)
        if self.hover_k > 0.02:
            self.draw_toolbar(p)
        p.end()

    def draw_tray(self, p):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawRoundedRect(QRectF(34, TRAY_Y + 14, W - 68, 10), 5, 5)
        front = QRectF(28, TRAY_Y + 4, W - 56, 16)
        g = QLinearGradient(0, front.top(), 0, front.bottom())
        g.setColorAt(0, QColor(128, 82, 46))
        g.setColorAt(1, QColor(92, 56, 30))
        p.setPen(QPen(QColor(70, 42, 22), 1.2))
        p.setBrush(g)
        p.drawRoundedRect(front, 6, 6)
        top = QRectF(28, TRAY_Y - 6, W - 56, 12)
        g = QLinearGradient(0, top.top(), 0, top.bottom())
        g.setColorAt(0, QColor(186, 128, 76))
        g.setColorAt(1, QColor(156, 102, 58))
        p.setBrush(g)
        p.drawRoundedRect(top, 6, 6)
        p.setPen(QPen(QColor(90, 56, 30, 140), 1))
        x = 44
        while x < W - 40:
            p.drawLine(QPointF(x, top.top() + 2), QPointF(x - 3, top.bottom() - 2))
            x += 15
        p.setPen(QPen(QColor(255, 220, 170, 70), 1))
        p.drawLine(QPointF(36, top.top() + 1), QPointF(W - 36, top.top() + 1))

    def draw_pet(self, p):
        """愤怒鳄鱼：直立行走的 Q 版小鳄鱼，配色固定。局部坐标朝右为 +x，脚底为原点。"""
        now = self.now
        rage = self.rage
        poke = now < self.poke_until
        r_vis = max(rage, 0.35 if poke else 0.0)
        walking = self.speed > 4
        jump = self.jump_offset()
        ph = self.walk_phase
        lv = self.level()[0]
        cs = self.cs()
        et = now - self.evolve_start
        pop = 1.0 + 0.14 * math.sin(math.pi * clamp(et / 0.7)) if et < 0.7 else 1.0

        body_c = QColor(*CROC["body"])
        dark_c = QColor(*CROC["dark"])
        belly_c = QColor(*CROC["belly"])
        lc = QColor(*CROC["line"])
        tooth_c = QColor(*CROC["tooth"])
        ink = QColor(26, 20, 18)
        OUT = 2.3

        def shape(s):
            if s[0] == "e":
                p.drawEllipse(QPointF(s[1], s[2]), s[3], s[4])
            else:
                p.drawRoundedRect(s[1], s[2], s[2])

        def blob(shapes, color):
            """先描粗边再填色：几个形状融成一个带外轮廓的整体。"""
            p.setPen(QPen(lc, OUT * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(lc)
            for s in shapes:
                shape(s)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            for s in shapes:
                shape(s)

        def poly(pts):
            path = QPainterPath(QPointF(*pts[0]))
            for q in pts[1:]:
                path.lineTo(QPointF(*q))
            path.closeSubpath()
            return path

        spike_c = QColor(196, 52, 44) if lv >= 3 else dark_c       # Lv3 起背棘变成红色大尖刺
        spike_k = 1.35 if lv >= 3 else 1.0
        gold_c = QColor(250, 200, 56)
        gold_n = {4: 1, 5: 2, 6: 4}.get(lv, 0)                    # 金牙数量

        def spike(x, y, s, ang):
            s = s * spike_k
            p.save()
            p.translate(x, y)
            p.rotate(ang)
            p.setPen(QPen(lc, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(spike_c)
            p.drawPath(poly([(-s, 2), (0, -s * 1.5), (s, 2)]))
            p.restore()

        def leg(x0, phase, col):
            lift = max(0.0, math.sin(phase)) * 7 if walking else 0.0
            sw = math.cos(phase) * 6 if walking else 0.0
            p.save()
            p.translate(sw, -lift)
            blob([("r", QRectF(x0 - 7, -28, 14, 22), 6), ("e", x0 + 6, -4.5, 13, 5.5)], col)
            p.setPen(QPen(lc, 1.1))
            p.setBrush(tooth_c)
            for cy in (-7.5, -4.5, -1.5):
                p.drawEllipse(QPointF(x0 + 17.5 + (0.8 if cy == -4.5 else 0), cy), 2.0, 2.0)
            p.restore()

        def arm(x, y, ang, col):
            p.save()
            p.translate(x, y)
            p.rotate(ang)
            blob([("r", QRectF(-5, -4, 10, 22), 5), ("e", 0, 18, 6.5, 6.5)], col)
            p.restore()

        # 影子
        sh = 1 - clamp(jump / 60) * 0.4
        p.save()
        p.translate(self.px, QY)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QPointF(0, -2), 56 * sh, 8 * sh)
        p.restore()

        sx = self.face if abs(self.face) > 0.06 else (0.06 if self.face >= 0 else -0.06)
        shake = math.sin(now * 55) * 1.3 * rage
        bob = abs(math.sin(ph)) * 2.4 if walking else 0.0
        br = math.sin(now * 2.4)
        p.save()
        p.translate(self.px + shake, QY - jump - bob)
        p.scale(sx * cs * pop, cs * pop)
        p.scale(1 - 0.008 * br, 1 + 0.012 * br)

        # ---- 光环（Lv5 橙红、Lv6 金色）与升级闪光
        if lv >= 5:
            big = lv >= 6
            g = QRadialGradient(QPointF(0, -60), 100 if big else 85)
            a0 = int((95 + 25 * math.sin(now * 3)) if big else 55)
            col = (255, 196, 64) if big else (255, 110, 50)
            g.setColorAt(0, QColor(*col, a0))
            g.setColorAt(1, QColor(*col, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(0, -60), 100 if big else 85, 100 if big else 85)
            if big:
                for i in range(6):          # 绕身旋转的金星
                    a = now * 0.9 + i * TAU / 6
                    p.save()
                    p.translate(78 * math.cos(a), -62 + 58 * math.sin(a))
                    p.rotate(now * 120 + i * 40)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(255, 224, 110, 220))
                    p.drawPath(star_path(3.6 + 1.2 * math.sin(now * 5 + i)))
                    p.restore()
        if et < 1.4:
            fa = 1 - et / 1.4
            g = QRadialGradient(QPointF(0, -60), 130)
            g.setColorAt(0, QColor(255, 250, 220, int(210 * fa)))
            g.setColorAt(1, QColor(255, 220, 120, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(0, -60), 130, 130)

        # ---- Lv5 起的披风（在身体后面飘动，走得越快飘得越远）
        if lv >= 5:
            flow = 6 + min(self.speed, 60) * 0.35
            w = math.sin(now * 4) * 3
            cape = QPainterPath(QPointF(-2, -86))
            cape.quadTo(QPointF(-44 - flow, -74), QPointF(-56 - flow, -12 + w))
            cape.quadTo(QPointF(-30 - flow * 0.6, -24 + w * 0.5), QPointF(-8, -20))
            cape.quadTo(QPointF(2, -48), QPointF(6, -80))
            cape.closeSubpath()
            p.setPen(QPen(gold_c if lv >= 6 else lc, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(QColor(176, 30, 40) if lv >= 6 else QColor(186, 40, 46))
            p.drawPath(cape)

        # ---- 远侧的腿、手臂
        leg(-10, ph + math.pi, dark_c)
        if rage < 0.5:
            swing = math.sin(ph) * 30 if walking else 4
            arm(-4, -68, -swing, dark_c)

        # ---- 尾巴：怒时快速甩动
        lash = 3 + rage * 11
        tail = []
        for i in range(6):
            x = -20 - i * 9.0
            y = -26 - i * 0.4 + math.sin(now * lash - i * 0.75) * (1.0 + i * 1.15) * (1 + rage * 1.2)
            r = 12 - i * 1.7
            tail.append((x, y, r))
        for x, y, r in tail[1:5]:
            spike(x, y - r + 1, 3.6, -8)
        blob([("e", x, y, r, r * 0.92) for x, y, r in tail], body_c)

        # ---- Lv4 起：背上燃着怒火，越生气烧得越旺
        if lv >= 4:
            fa = 0.55 + 0.45 * rage
            for i, a in enumerate((140, 160, 180, 200, 220, 240, 260)[:{4: 4, 5: 5}.get(lv, 7)]):
                ar = math.radians(a)
                fx, fy = 29 * math.cos(ar), -52 + 33 * math.sin(ar)
                fs = 10 + (3 if lv >= 6 else 0)
                h = fs * (1.3 + 0.4 * math.sin(now * 13 + i * 1.7))
                for sc, col in ((1.0, (255, 112, 28)), (0.55, (255, 214, 80))):
                    path = QPainterPath(QPointF(fx - fs * sc * 0.55, fy))
                    path.quadTo(QPointF(fx - fs * sc * 0.7, fy - h * sc * 0.6),
                                QPointF(fx + math.sin(now * 9 + i) * fs * 0.25, fy - h * sc * 1.7))
                    path.quadTo(QPointF(fx + fs * sc * 0.7, fy - h * sc * 0.6),
                                QPointF(fx + fs * sc * 0.55, fy))
                    path.closeSubpath()
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(*col, int(215 * fa)))
                    p.drawPath(path)

        # ---- 背棘 + 身体
        for a in (150, 175, 200, 225, 250):
            ar = math.radians(a)
            spike(30 * math.cos(ar), -52 + 34 * math.sin(ar), 4.6, a - 270)
        blob([("e", 0, -52, 30, 34)], body_c)
        p.setPen(Qt.NoPen)
        p.setBrush(belly_c)
        p.drawEllipse(QPointF(7, -48), 19, 26)
        p.setPen(QPen(QColor(150, 164, 86), 1.3, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for yy in (-62, -52, -42):
            p.drawArc(QRectF(-7, yy - 4, 28, 8), 200 * 16, 140 * 16)

        # ---- 近侧的腿
        leg(9, ph, body_c)

        # ---- 手臂：走路时摆动，生气时抱胸
        if rage >= 0.5:
            for yy, a in ((-60, 12), (-49, -10)):
                p.save()
                p.translate(-12, yy)
                p.rotate(-90 + a)
                blob([("r", QRectF(-5.5, 0, 11, 38), 5.5)], body_c)
                p.restore()
            blob([("e", 26, -52, 6.2, 6.2), ("e", 26, -56, 6.2, 6.2)], body_c)
        else:
            swing = math.sin(ph) * 30 if walking else 4
            arm(10, -66, swing, body_c)

        # ---- 头：怒时前探
        dk = self.drink_k
        hx = 8 + 3 * rage + 12 * dk
        hy = -104 + 2 * rage + math.sin(now * 2.4) * 1.2 + (bob * 0.5 if walking else 0.0) + 34 * dk
        tilt = math.sin(now * 1.4) * 1.5 + math.sin(now * 40) * 1.2 * rage + 4 * rage + 28 * dk
        p.save()
        p.translate(hx, hy)
        p.rotate(tilt)

        # 下颌 + 口腔
        op = clamp(0.1 + 0.9 * rage + (0.3 if poke else 0.0) + 0.4 * dk)
        if rage > 0.5:
            op = clamp(op + 0.12 * math.sin(now * 22))
        ang = op * 24
        ar = math.radians(ang)
        if op > 0.12:
            p.setPen(QPen(lc, 1.6))
            p.setBrush(QColor(*CROC["mouth"]))
            p.drawPath(poly([(12, 3), (63, 3), (12 + 52 * math.cos(ar), 4 + 52 * math.sin(ar))]))
        p.save()
        p.translate(12, 4)
        p.rotate(ang)
        blob([("r", QRectF(-6, 0, 56, 12.5), 6)], belly_c)
        if op > 0.12:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(*CROC["tongue"]))
            p.drawEllipse(QPointF(24, -0.5), 17, 3.2)
        p.setPen(QPen(lc, 1.0))
        p.setBrush(tooth_c)
        for tx in (24, 36, 47):
            p.drawPath(poly([(tx - 3, 1), (tx, -6), (tx + 3, 1)]))
        p.restore()

        # 头骨 + 上吻 + 眼包 + 鼻包 融成一体
        blob([("e", 0, 0, 26, 22), ("r", QRectF(6, -15, 58, 19), 9.5),
              ("e", 2, -21, 11.5, 11.5), ("e", 21, -22, 11.5, 11.5), ("e", 58, -15.5, 5.5, 5)], body_c)
        p.setPen(QPen(lc, 1.0))
        for i, tx in enumerate((22, 33, 44, 56)):
            p.setBrush(gold_c if i >= 4 - gold_n else tooth_c)      # Lv4 起换金牙
            p.drawPath(poly([(tx - 3, 3), (tx, 10.5), (tx + 3, 3)]))
        p.setPen(Qt.NoPen)
        p.setBrush(lc)
        p.drawEllipse(QPointF(59.5, -16), 1.9, 1.4)
        if r_vis > 0.3:      # 鼻梁皱纹
            p.setPen(QPen(lc, 1.4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(30, -12.5), QPointF(36, -9))
            p.drawLine(QPointF(36, -14), QPointF(42, -10.5))

        # Lv3 起：脸上一道刀疤
        if lv >= 3:
            p.setPen(QPen(QColor(226, 168, 140), 2.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(-14, 3), QPointF(2, 14))
            p.setPen(QPen(QColor(120, 40, 36), 1.2, Qt.SolidLine, Qt.RoundCap))
            for t_ in (0.3, 0.55, 0.8):
                sx_, sy_ = -14 + 16 * t_, 3 + 11 * t_
                p.drawLine(QPointF(sx_ - 2.2, sy_ - 2.2), QPointF(sx_ + 2.2, sy_ + 2.2))

        # Lv2 起：红头巾，绕在眼睛后面的头上，脑后飘着两条带子
        if lv >= 2:
            band = QPainterPath(QPointF(-7, -24))
            band.quadTo(QPointF(-23, -4), QPointF(-12, 17))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(lc, 8.4, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(band)
            p.setPen(QPen(QColor(214, 46, 46), 5.4, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(band)
            fl = math.sin(now * (9 if walking else 4)) * (5 if walking else 2.5)
            for k_, (ex_, ey_) in enumerate(((-34, -34), (-38, -20))):
                tail_ = QPainterPath(QPointF(-8, -25))
                tail_.quadTo(QPointF(-22, -30 + fl * (1 - k_)), QPointF(ex_, ey_ + fl * (k_ + 0.5)))
                p.setPen(QPen(lc, 5.6, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(tail_)
                p.setPen(QPen(QColor(214, 46, 46), 3.2, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(tail_)
            p.setPen(QPen(lc, 1.2))
            p.setBrush(QColor(214, 46, 46))
            p.drawEllipse(QPointF(-8, -25), 4, 3.6)

        # 眼睛：平时半睁眼不耐烦，生气时眼睑斜压、瞳孔缩小盯着你
        cur = self.cursor_local()
        blink = now < self.blink_until and r_vis < 0.5
        for ex, d in ((2, 1), (21, -1)):
            ey = -21 if ex == 2 else -22
            p.setPen(QPen(lc, 1.3))
            p.setBrush(QColor(255, 252, 238))
            p.drawEllipse(QPointF(ex, ey), 8.4, 8.8)
            if r_vis > 0.5:
                gx, gy = ex, ey + 0.8
            else:
                lx, ly = self.croc_to_local(cur.x(), cur.y())
                dx, dy = lx - (hx + ex), ly - (hy + ey)
                dist = math.hypot(dx, dy) or 1.0
                k = min(3.0, dist / 25) / dist
                gx, gy = ex + dx * k, ey + dy * k
            pr = 3.2 if r_vis > 0.5 else 4.6
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            p.drawEllipse(QPointF(gx, gy), pr, pr * 1.12)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QPointF(gx - 1.2, gy - 1.4), 1.2, 1.2)
            if rage > 0.3:   # 红血丝
                p.setPen(QPen(QColor(214, 40, 40, int(200 * rage)), 1.0))
                for aa in (200, 250, 20, 330):
                    ra = math.radians(aa)
                    p.drawLine(QPointF(ex + 8.2 * math.cos(ra), ey + 8.6 * math.sin(ra)),
                               QPointF(ex + 4.8 * math.cos(ra), ey + 5.0 * math.sin(ra)))
            slope = 0.1 + 0.55 * r_vis
            base = (ey + 4.0) if blink else (ey - 3.2 + 1.2 * r_vis)

            def lid_y(x, ex=ex, d=d, base=base, slope=slope):
                return base + slope * d * (x - ex)

            p.save()
            clip = QPainterPath()
            clip.addEllipse(QPointF(ex, ey), 9.8, 10.2)
            p.setClipPath(clip)
            p.setPen(Qt.NoPen)
            p.setBrush(body_c)
            p.drawPath(poly([(ex - 14, lid_y(ex - 14)), (ex + 14, lid_y(ex + 14)),
                             (ex + 14, ey - 22), (ex - 14, ey - 22)]))
            p.setPen(QPen(lc, 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(ex - 12, lid_y(ex - 12)), QPointF(ex + 12, lid_y(ex + 12)))
            p.restore()
            if r_vis > 0.3:      # 浓眉
                p.setPen(QPen(QColor(*CROC["line"], int(255 * min(1.0, r_vis * 1.4))), 3.4,
                              Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(ex - 11, lid_y(ex - 11) - 3.4), QPointF(ex + 11, lid_y(ex + 11) - 3.4))

        # 怒筋
        if rage > 0.2:
            s_ = (0.85 + 0.2 * math.sin(now * 16)) * min(1.0, rage * 1.3)
            p.save()
            p.translate(-9, -46)
            p.scale(s_, s_)
            p.setPen(QPen(QColor(226, 44, 44), 3.2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            for ax in (-1, 1):
                for ay in (-1, 1):
                    path = QPainterPath(QPointF(ax * 3.2, ay * 10))
                    path.quadTo(ax * 3.2, ay * 3.2, ax * 10, ay * 3.2)
                    p.drawPath(path)
            p.restore()

        # Lv6：双眼泛红光
        if lv >= 6:
            for ex, ey in ((2, -21), (21, -22)):
                g = QRadialGradient(QPointF(ex, ey), 17)
                g.setColorAt(0, QColor(255, 60, 40, int(100 + 100 * rage)))
                g.setColorAt(1, QColor(255, 60, 40, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(ex, ey), 17, 17)

        # Lv5 起：戴王冠（Lv6 更大，镶红宝石）
        if lv >= 5:
            big = lv >= 6
            cw, ch = (17, 17) if big else (14, 12)
            p.save()
            p.translate(10, -30)
            p.rotate(-5)
            pts = [(-cw, 0), (-cw, -ch), (-cw * 0.5, -ch * 0.45), (0, -ch * 1.2),
                   (cw * 0.5, -ch * 0.45), (cw, -ch), (cw, 0)]
            p.setPen(QPen(lc, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(gold_c)
            p.drawPath(poly(pts))
            p.setBrush(QColor(196, 138, 24))
            p.drawRect(QRectF(-cw, -3.6, cw * 2, 3.6))
            p.setPen(QPen(lc, 1.0))
            p.setBrush(QColor(255, 236, 140))
            for tx_, ty_ in ((-cw, -ch), (0, -ch * 1.2), (cw, -ch)):
                p.drawEllipse(QPointF(tx_, ty_), 2.0, 2.0)
            p.setBrush(QColor(220, 40, 56))
            p.drawEllipse(QPointF(0, -ch * 0.5), 3.2 if big else 2.4, 3.2 if big else 2.4)
            if big:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 200))
                p.drawEllipse(QPointF(-1, -ch * 0.5 - 1), 1.0, 1.0)
            p.restore()
        p.restore()  # head
        p.restore()  # body

    def draw_saucer(self, p):
        p.save()
        p.translate(BX, BY)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(QPointF(0, -1), 76, 8)
        pen = QPen(QColor(140, 150, 168), 1.3)
        p.setPen(pen)
        p.setBrush(QColor(188, 196, 208))
        p.drawEllipse(QPointF(0, -6), 72, 13)
        p.setBrush(porcelain_grad(-72, 72))
        p.drawEllipse(QPointF(0, -9), 72, 13)
        p.setBrush(QColor(226, 230, 236))
        p.drawEllipse(QPointF(0, -11), 46, 7.5)
        p.setPen(QPen(QColor(40, 82, 168, 170), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0, -9), 66, 11)
        p.restore()

    def draw_bowl(self, p):
        p.save()
        p.setTransform(self.bowl_tr(), True)
        blue = QColor(38, 78, 165)
        pen = QPen(QColor(140, 150, 168), 1.4)
        p.setPen(pen)
        p.setBrush(porcelain_grad(-60, 60))
        p.drawRoundedRect(QRectF(-22, -13, 44, 13), 3, 3)
        body = QPainterPath(QPointF(-24, -11))
        body.cubicTo(-42, -16, -58, -50, -61, -78)
        body.lineTo(61, -78)
        body.cubicTo(58, -50, 42, -16, 24, -11)
        body.closeSubpath()
        p.drawPath(body)
        # 青花纹
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(blue, 2.4))
        p.drawArc(QRectF(-59, -76, 118, 16), 180 * 16, 180 * 16)
        p.setPen(QPen(blue, 1.2))
        p.drawArc(QRectF(-57, -71, 114, 14), 180 * 16, 180 * 16)
        p.drawArc(QRectF(-36, -27, 72, 10), 180 * 16, 180 * 16)
        p.setPen(QPen(blue, 1.6))
        for cx in (-30, 0, 30):
            y = -44 + abs(cx) * 0.05
            p.drawArc(QRectF(cx - 11, y - 4, 10, 10), 0, 300 * 16)
            p.drawArc(QRectF(cx + 1, y - 4, 10, 10), -120 * 16, 300 * 16)
            p.drawArc(QRectF(cx - 6, y - 10, 12, 10), 0, 180 * 16)
        p.setBrush(blue)
        p.setPen(Qt.NoPen)
        for cx in (-15, 15):
            p.drawEllipse(QPointF(cx, -50), 2, 2)
        # 碗口
        p.setPen(pen)
        p.setBrush(QColor(250, 250, 248))
        p.drawEllipse(QPointF(0, -78), 61, 12)
        inner = QPainterPath()
        inner.addEllipse(QPointF(0, -77), 55, 9.5)
        ig = QLinearGradient(0, -87, 0, -67)
        ig.setColorAt(0, QColor(196, 202, 210))
        ig.setColorAt(1, QColor(240, 242, 244))
        p.setBrush(ig)
        p.setPen(QPen(QColor(170, 178, 190), 1))
        p.drawPath(inner)
        if self.lid_mode != "closed" or abs(self.lid_y + 79) > 3:
            p.save()
            p.setClipPath(inner)
            if self.water > 0.01:
                c = self.soup_rgb()
                k = self.water
                sg = QLinearGradient(0, -86, 0, -68)
                sg.setColorAt(0, mix(c, (255, 255, 255), 0.25, 235))
                sg.setColorAt(1, rgba(c, 235))
                p.setPen(Qt.NoPen)
                p.setBrush(sg)
                p.drawEllipse(QPointF(0, -77 + (1 - k) * 7), 55 * (0.55 + 0.45 * k), 9.5 * (0.55 + 0.45 * k))
            if self.leaves and self.tea:
                lc = TEAS[self.tea]["leaf"]
                wet = self.water > 0.01
                rnd = random.Random(7)
                for _ in range(self.leaves * 6):
                    ang = rnd.uniform(0, TAU)
                    r = rnd.uniform(0, 0.8)
                    sp = rnd.uniform(0.5, 1.5)
                    rot = rnd.uniform(0, 180)
                    if wet:
                        ang += self.now * 0.15 * sp
                    x = math.cos(ang) * r * 46
                    y = -77 + math.sin(ang) * r * 7 + (0 if wet else 3)
                    if wet:
                        draw_leaf(p, x, y, 6, rot + self.now * 8 * sp, lc, 230)
                    else:
                        draw_leaf(p, x, y, 3.5, rot, tuple(v * 0.75 for v in lc))
            p.restore()
        p.restore()

    def draw_lid(self, p):
        p.save()
        p.setTransform(self.bowl_tr(home=self.lid_mode == "open"), True)
        wob = self.lid_wob + (min(4.0, abs(self.lid_spin_v) * 0.25) if self.lid_mode == "closed" else 0)
        p.translate(self.lid_x, self.lid_y)
        p.rotate(self.lid_rot + math.sin(self.now * 13) * wob)
        sy = math.cos(self.lid_flip)
        if abs(sy) < 0.08:
            sy = 0.08 if sy >= 0 else -0.08
        p.scale(1, sy)
        blue = QColor(38, 78, 165)
        pen = QPen(QColor(140, 150, 168), 1.4)
        g = porcelain_grad(-57, 57)
        dome = QPainterPath(QPointF(-57, 0))
        dome.cubicTo(-53, -25, 53, -25, 57, 0)
        dome.arcTo(QRectF(-57, -8, 114, 16), 0, -180)
        dome.closeSubpath()
        p.setPen(pen)
        p.setBrush(g)
        p.drawPath(dome)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(blue, 2))
        p.drawArc(QRectF(-52, -9, 104, 14), 195 * 16, 150 * 16)
        for i in range(4):
            a = self.lid_spin + i * math.pi / 2
            c = math.cos(a)
            if c > 0.05:
                p.save()
                p.translate(math.sin(a) * 38, -11)
                p.scale(c, 1)
                p.setPen(Qt.NoPen)
                p.setBrush(blue)
                for j in range(5):
                    b = j * TAU / 5
                    p.drawEllipse(QPointF(math.sin(b) * 3.2, -math.cos(b) * 2.4), 2.2, 1.8)
                p.setBrush(QColor(250, 250, 250))
                p.drawEllipse(QPointF(0, 0), 1.3, 1.3)
                p.restore()
        p.setPen(pen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(-9, -30, 18, 12), 4, 4)
        p.drawEllipse(QPointF(0, -30), 10, 3.5)
        p.setPen(QPen(blue, 1.4))
        p.drawLine(QPointF(-8, -22), QPointF(8, -22))
        p.restore()

    def draw_kettle(self, p):
        k = self.kettle
        if not k:
            return
        p.save()
        if k["pouring"]:
            tr = QTransform()
            tr.translate(k["x"], k["y"])
            tr.rotate(k["tilt"])
            tip = tr.map(QPointF(-63, -25))
            tx, ty = BX - 4, BY - 90
            dy = max(10.0, ty - tip.y())
            T = math.sqrt(2 * dy / GRAV)
            vx = (tx - tip.x()) / T
            path = QPainterPath(tip)
            for i in range(1, 17):
                t = T * i / 16
                path.lineTo(tip.x() + vx * t + math.sin(self.now * 30 + i) * 0.6, tip.y() + 0.5 * GRAV * t * t)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(205, 230, 250, 200), 5, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
            p.setPen(QPen(QColor(255, 255, 255, 170), 1.6, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
        p.setOpacity(k["alpha"])
        p.translate(k["x"], k["y"])
        p.rotate(k["tilt"])
        dark = QColor(92, 52, 26)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(dark, 5, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(12, -28, 40, 46), -80 * 16, 170 * 16)
        spout = QPainterPath(QPointF(-26, -10))
        spout.quadTo(-44, -12, -60, -29)
        spout.lineTo(-65, -23)
        spout.quadTo(-46, -2, -28, 6)
        spout.closeSubpath()
        g = QRadialGradient(QPointF(-10, -12), 50)
        g.setColorAt(0, QColor(236, 170, 100))
        g.setColorAt(1, QColor(158, 90, 44))
        p.setPen(QPen(dark, 1.5))
        p.setBrush(g)
        p.drawPath(spout)
        p.drawEllipse(QPointF(0, 0), 36, 30)
        p.drawEllipse(QPointF(0, -27), 16, 5)
        p.drawEllipse(QPointF(0, -34), 5, 4)
        p.setPen(QPen(QColor(255, 230, 190, 120), 2))
        p.drawArc(QRectF(-28, -22, 30, 26), 100 * 16, 70 * 16)
        p.restore()

    def draw_caddy(self, p):
        c = self.caddy
        if not c:
            return
        p.save()
        p.setOpacity(c["alpha"])
        p.translate(c["x"], c["y"])
        p.rotate(c["tilt"])
        path = QPainterPath(QPointF(-50, -6))
        path.cubicTo(-40, 14, 32, 14, 46, -4)
        path.lineTo(46, 3)
        path.cubicTo(32, 20, -40, 20, -50, 1)
        path.closeSubpath()
        p.setPen(QPen(QColor(140, 105, 55), 1.4))
        p.setBrush(QColor(214, 180, 112))
        p.drawPath(path)
        p.setPen(QPen(QColor(150, 112, 60), 1.2))
        p.drawLine(QPointF(18, 3), QPointF(18, 13))
        n = int(9 * clamp(c["fill"]))
        for i in range(n):
            draw_leaf(p, -28 + i * 6, 4 + (i % 2), 4, i * 40, c["leaf"])
        p.restore()

    def draw_cup(self, p):
        c = self.cup
        if not c:
            return
        p.save()
        p.setOpacity(clamp(c["alpha"]))
        p.translate(CUP_X, BY - 3)
        pen = QPen(QColor(140, 150, 168), 1.2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawEllipse(QPointF(0, 1), 22, 4)
        p.setPen(pen)
        p.setBrush(porcelain_grad(-20, 20))
        p.drawRoundedRect(QRectF(-10, -5, 20, 5), 2, 2)
        body = QPainterPath(QPointF(-11, -4))
        body.cubicTo(-16, -8, -21, -24, -20, -33)
        body.lineTo(20, -33)
        body.cubicTo(21, -24, 16, -8, 11, -4)
        body.closeSubpath()
        p.drawPath(body)
        p.setPen(QPen(QColor(38, 78, 165), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-19, -32, 38, 8), 180 * 16, 180 * 16)
        p.setPen(pen)
        p.setBrush(QColor(250, 250, 248))
        p.drawEllipse(QPointF(0, -33), 20, 5)
        p.setBrush(QColor(226, 230, 236))
        p.drawEllipse(QPointF(0, -33), 17.5, 4)
        if c["fill"] > 0.01:
            f = c["fill"]
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(c["color"], 235))
            p.drawEllipse(QPointF(0, -33 + (1 - f) * 2.5), 17.5 * (0.5 + 0.5 * f), 4 * (0.5 + 0.5 * f))
        p.restore()

    def draw_particles(self, p):
        now = self.now
        for q in self.particles:
            a = clamp(q["life"] / q["max"])
            k = q["k"]
            x, y = q["x"], q["y"]
            if k == "drop":
                p.setPen(Qt.NoPen)
                p.setBrush(rgba(q["color"], 220))
                p.drawEllipse(QPointF(x, y), 2.4, 3.2)
            elif k == "splash":
                p.setPen(Qt.NoPen)
                p.setBrush(rgba(q["color"], 200 * a))
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)
            elif k == "leaf":
                draw_leaf(p, x, y, q["size"], q["rot"], q["color"], 255 * min(1, a * 2))
            elif k == "steam":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, int(70 * a)))
                p.drawEllipse(QPointF(x, y), q["size"], q["size"] * 1.3)
            elif k == "spark":
                p.save()
                p.translate(x, y)
                p.rotate(now * 200)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 226, 110, int(255 * a)))
                p.drawPath(star_path(q["size"]))
                p.restore()
            elif k == "butterfly":
                flap = abs(math.sin(now * 16 + q["ph"]))
                col = rgba(q["color"], 230 * min(1, a * 1.5))
                p.save()
                p.translate(x, y)
                p.rotate(math.sin(now * 3 + q["ph"]) * 20)
                for side in (-1, 1):
                    p.save()
                    p.scale(side * (0.2 + 0.8 * flap), 1)
                    p.setPen(QPen(col.darker(130), 0.8))
                    p.setBrush(col)
                    p.drawEllipse(QPointF(6, -4), 6, 5)
                    p.drawEllipse(QPointF(5, 4), 4, 3.5)
                    p.restore()
                p.setPen(QPen(QColor(60, 40, 30, int(230 * a)), 1.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(0, -6), QPointF(0, 6))
                p.restore()
            elif k == "txt":
                text = q["text"]
                size = 11
                f = QFont("Microsoft YaHei", int(size), QFont.Bold)
                p.setFont(f)
                p.setPen(QColor(80, 60, 50, int(220 * a)))
                p.drawText(QPointF(x + 1, y + 1), text)
                p.setPen(QColor(255, 246, 225, int(255 * a)))
                p.drawText(QPointF(x, y), text)

    def draw_bubble(self, p):
        if not self.bubble:
            return
        text, until, start, angry = self.bubble
        a = clamp((until - self.now) / 0.4) * clamp((self.now - start) / 0.15)
        font = self.font_b if angry else self.font_ui
        p.save()
        p.setOpacity(a)
        p.setFont(font)
        fm = QFontMetricsF(font)
        br = fm.boundingRect(QRectF(0, 0, 230, 400), Qt.TextWordWrap | Qt.AlignCenter, text)
        bw, bh = br.width() + 24, br.height() + 16
        hx = self.croc_to_world(30, -120)[0]
        cx = clamp(hx, bw / 2 + 4, W - bw / 2 - 4)
        bottom = QY - 166 - self.jump_offset()
        shake = math.sin(self.now * 50) * 1.5 * self.rage if angry else 0.0
        r = QRectF(cx - bw / 2 + shake, bottom - bh, bw, bh)
        path = QPainterPath()
        path.addRoundedRect(r, 10, 10)
        tx = clamp(hx, r.left() + 16, r.right() - 16)
        tail = QPainterPath(QPointF(tx - 7, bottom - 1))
        tail.lineTo(tx + 2, bottom + 11)
        tail.lineTo(tx + 8, bottom - 1)
        tail.closeSubpath()
        path = path.united(tail)
        if angry:
            p.setPen(QPen(QColor(200, 36, 36), 2.2))
            p.setBrush(QColor(255, 240, 232, 245))
        else:
            p.setPen(QPen(QColor(70, 120, 66), 1.4))
            p.setBrush(QColor(246, 252, 238, 240))
        p.drawPath(path)
        p.setPen(QColor(176, 24, 24) if angry else QColor(40, 64, 36))
        p.drawText(r, Qt.TextWordWrap | Qt.AlignCenter, text)
        p.restore()

    def draw_toolbar(self, p):
        p.save()
        p.setOpacity(self.hover_k)
        cur = self.cursor_local()
        p.setFont(self.font_b)
        for (label, _), r in zip(BTNS, self.btn_rects()):
            hot = r.contains(QPointF(cur))
            p.setPen(QPen(QColor(255, 210, 140, 200 if hot else 110), 1.2))
            p.setBrush(QColor(120, 60, 30, 235) if hot else QColor(58, 38, 28, 215))
            p.drawRoundedRect(r, 13, 13)
            p.setPen(QColor(255, 236, 200))
            p.drawText(r, Qt.AlignCenter, label)
        lv, title = self.level()
        if self.tea and self.water > 0.02:
            tea = f"{self.tea} 第{self.infusions}泡 {int(self.temp)}℃ {self.strength_desc()}"
        elif self.tea:
            tea = f"{self.tea}（未注水）"
        elif self.water > 0.02:
            tea = f"清水 {int(self.temp)}℃"
        else:
            tea = "盖碗空着"
        status = f"Lv{lv}「{title}」  被浇 {self.waters} 次  |  {tea}"
        p.setFont(self.font_s)
        sr = QRectF(0, TRAY_Y + 56, W, 24)
        p.setPen(QColor(0, 0, 0, 160))
        p.drawText(sr.translated(1, 1), Qt.AlignCenter, status)
        p.setPen(QColor(255, 240, 214))
        p.drawText(sr, Qt.AlignCenter, status)
        p.restore()

    def closeEvent(self, e):
        self.save_state()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    os.makedirs(STATE_DIR, exist_ok=True)
    lock = QLockFile(os.path.join(STATE_DIR, "running.lock"))
    if not lock.tryLock(100):
        print("茶宠已经在运行了")
        return 0
    pet = TeaPet()
    pet.show()
    rc = app.exec()
    lock.unlock()
    return rc


if __name__ == "__main__":
    sys.exit(main())
