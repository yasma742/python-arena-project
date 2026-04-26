"""
Pink Python Arena — Client
EECE 350 · AUB Spring 2026

Aesthetic: Kawaii pixel-art meets pastel maximalism.
Handcrafted pixel decorations, bouncy UI, soft gradients,
sparkles, hearts, and clouds — all drawn in pure Pygame.

Run: python client.py <server_ip> <port> <username>
"""

import socket
import sys
import threading
import time
import math
import pygame
from common import send_json, recv_json

# ── Window ────────────────────────────────────────────────────────────────────
W, H      = 1080, 680
MATCH_TIME = 90
MAX_HEALTH=10

# ── Palette ───────────────────────────────────────────────────────────────────
# Backgrounds
BG_TOP    = (255, 220, 235)   # blush sky
BG_BOT    = (255, 245, 250)   # near-white cream
GRASS1    = (210, 245, 195)
GRASS2    = (170, 228, 150)

# Panels
PANEL     = (255, 240, 248)
PANEL2    = (255, 225, 240)
PANEL3    = (255, 208, 228)
PANEL4    = (253, 195, 220)

# Outlines
OUT1      = (240, 150, 190)
OUT2      = (210, 100, 155)
OUT3      = (175,  65, 120)

# Text
TXT       = (120,  65, 100)
TXT_D     = ( 88,  38,  72)
TXT_L     = (200, 150, 175)

# Accents
HEART_L   = (255, 148, 190)
HEART_D   = (210,  65, 120)
LILAC     = (200, 160, 230)
LILAC_D   = (150, 100, 195)
MINT      = (155, 225, 200)
MINT_D    = ( 90, 180, 150)
PEACH     = (255, 200, 155)
PEACH_D   = (220, 140,  80)
YELLOW    = (255, 235, 120)
YELLOW_D  = (220, 185,  50)
WHITE     = (255, 255, 255)
BLACK     = ( 30,  20,  25)
GRAY      = (195, 170, 185)
RED       = (235,  90, 120)

# Board
BOARD_A   = (255, 235, 245)
BOARD_B   = (255, 225, 238)


# ── Pixel-art drawing helpers ─────────────────────────────────────────────────
def px(surf, color, x, y, s=1):
    """Draw one pixel block of size s."""
    pygame.draw.rect(surf, color, (x, y, s, s))


def panel(surf, rect, fill=PANEL, border=OUT1, thick=5, radius=10):
    pygame.draw.rect(surf, border, rect, border_radius=radius)
    inner = pygame.Rect(rect.x+thick, rect.y+thick,
                        rect.w-thick*2, rect.h-thick*2)
    pygame.draw.rect(surf, fill, inner, border_radius=max(0,radius-thick))


def soft_panel(surf, rect, fill=PANEL, border=OUT1, thick=4):
    """Rounded soft panel."""
    pygame.draw.rect(surf, border, rect, border_radius=14)
    inner = pygame.Rect(rect.x+thick, rect.y+thick,
                        rect.w-thick*2, rect.h-thick*2)
    pygame.draw.rect(surf, fill, inner, border_radius=10)


# ── Pixel art: heart ─────────────────────────────────────────────────────────
HEART_PX = [
    (1,0),(2,0),(4,0),(5,0),
    (0,1),(1,1),(2,1),(3,1),(4,1),(5,1),(6,1),
    (0,2),(1,2),(2,2),(3,2),(4,2),(5,2),(6,2),
    (1,3),(2,3),(3,3),(4,3),(5,3),
    (2,4),(3,4),(4,4),
    (3,5),
]
HEART_EDGE = [
    (1,0),(2,0),(4,0),(5,0),
    (0,1),(3,1),(6,1),
    (0,2),(6,2),
    (1,3),(5,3),
    (2,4),(4,4),
    (3,5),
]

def draw_heart(surf, x, y, s, light=HEART_L, dark=HEART_D):
    for bx,by in HEART_PX:
        px(surf, light, x+bx*s, y+by*s, s)
    for bx,by in HEART_EDGE:
        px(surf, dark,  x+bx*s, y+by*s, s)


# ── Pixel art: star ──────────────────────────────────────────────────────────
STAR_PX = [(1,0),(0,1),(1,1),(2,1),(1,2)]

def draw_star(surf, x, y, s, color=YELLOW):
    for bx,by in STAR_PX:
        px(surf, color, x+bx*s, y+by*s, s)
    px(surf, YELLOW_D, x+1*s, y+1*s, s)


# ── Pixel art: cloud ─────────────────────────────────────────────────────────
CLOUD_PX = [
    (2,0),(3,0),(4,0),(5,0),
    (1,1),(2,1),(3,1),(4,1),(5,1),(6,1),
    (0,2),(1,2),(2,2),(3,2),(4,2),(5,2),(6,2),(7,2),
    (0,3),(1,3),(2,3),(3,3),(4,3),(5,3),(6,3),(7,3),
    (1,4),(2,4),(3,4),(4,4),(5,4),(6,4),
]
CLOUD_EDGE = [(2,0),(5,0),(1,1),(6,1),(0,2),(7,2),(0,3),(7,3),(1,4),(6,4)]
CLOUD_SHADE= [(3,0),(4,0),(2,1),(5,1),(1,2),(6,2)]

def draw_cloud(surf, x, y, s):
    for bx,by in CLOUD_PX:
        px(surf, (255,248,252), x+bx*s, y+by*s, s)
    for bx,by in CLOUD_SHADE:
        px(surf, (252,228,242), x+bx*s, y+by*s, s)
    for bx,by in CLOUD_EDGE:
        px(surf, (238,190,215), x+bx*s, y+by*s, s)


# ── Pixel art: flower ────────────────────────────────────────────────────────
def draw_flower(surf, x, y, s, petal=HEART_L, center=YELLOW):
    offsets = [(0,-1),(1,0),(0,1),(-1,0)]
    for ox,oy in offsets:
        px(surf, petal, x+ox*s, y+oy*s, s)
    px(surf, center, x, y, s)
    px(surf, YELLOW_D, x, y, s//2 if s>1 else 1)


# ── Pixel art: mushroom ──────────────────────────────────────────────────────
def draw_mushroom(surf, x, y, s):
    cap = [(1,0),(2,0),(3,0),(0,1),(1,1),(2,1),(3,1),(4,1),(1,2),(2,2),(3,2)]
    stem= [(1,3),(2,3),(1,4),(2,4)]
    spots=[(1,1),(3,1)]
    for bx,by in cap:  px(surf, RED,   x+bx*s, y+by*s, s)
    for bx,by in stem: px(surf, PANEL3,x+bx*s, y+by*s, s)
    for bx,by in spots:px(surf, WHITE, x+bx*s, y+by*s, s)
    # outline
    pygame.draw.rect(surf, HEART_D,
                     pygame.Rect(x+s, y, s*3, s*3+s), 1)


# ── Sparkle helper ────────────────────────────────────────────────────────────
def draw_sparkle(surf, x, y, size, color=YELLOW):
    for dx,dy in [(0,-size),(0,size),(-size,0),(size,0)]:
        pygame.draw.line(surf, color, (x,y), (x+dx,y+dy), 2)
    d = max(1, size//2)
    for dx,dy in [(-d,-d),(-d,d),(d,-d),(d,d)]:
        pygame.draw.line(surf, color, (x,y), (x+dx,y+dy), 1)


# ── Gradient background ───────────────────────────────────────────────────────
def draw_gradient_bg(surf):
    """Vertical gradient from blush pink to cream."""
    for y in range(H):
        t = y / H
        r = int(BG_TOP[0]*(1-t) + BG_BOT[0]*t)
        g = int(BG_TOP[1]*(1-t) + BG_BOT[1]*t)
        b = int(BG_TOP[2]*(1-t) + BG_BOT[2]*t)
        pygame.draw.line(surf, (r,g,b), (0,y), (W,y))


# ── Animated background scene ─────────────────────────────────────────────────
def draw_scene(surf, t):
    draw_gradient_bg(surf)
    # Grass strips
    pygame.draw.rect(surf, GRASS1, (0, H-100, W, 100))
    pygame.draw.rect(surf, GRASS2, (0, H-55,  W, 55))

    # Animated clouds (slow float)
    ox = int(math.sin(t*0.3)*18)
    draw_cloud(surf, 40+ox,  28, 9)
    draw_cloud(surf, 310+ox, 52, 7)
    draw_cloud(surf, 620-ox, 38, 8)
    draw_cloud(surf, 880-ox, 62, 6)

    # Stars / sparkles
    draw_sparkle(surf, 195, 110, 7, YELLOW)
    draw_sparkle(surf, 870,  95, 6, LILAC)
    draw_sparkle(surf, 530, 130, 5, HEART_L)
    draw_sparkle(surf, 750, 165, 4, MINT)

    # Ground flowers
    for fx in range(30, W-30, 70):
        fy = H - 90
        draw_flower(surf, fx, fy, 5, HEART_L, YELLOW)
    for fx in range(55, W-30, 90):
        draw_mushroom(surf, fx, H-82, 4)
    # Small hearts scattered
    for hx, hy in [(160,H-95),(440,H-88),(700,H-92),(950,H-90)]:
        draw_heart(surf, hx, hy, 3)


# ── Health bar ────────────────────────────────────────────────────────────────
def draw_health_bar(surf, x, y, w, h, val, mx=MAX_HEALTH):
    soft_panel(surf, pygame.Rect(x,y,w,h), PANEL2, OUT2, 3)
    fw = int((w-10)*max(0,val)/mx)
    if fw > 0:
        pygame.draw.rect(surf, HEART_D, (x+5,y+5,fw,h-10), border_radius=4)
        pygame.draw.rect(surf, HEART_L, (x+5,y+5,fw,(h-10)//2), border_radius=4)


# ── Button ────────────────────────────────────────────────────────────────────
def draw_button(surf, font, label, rect,
                fill=PANEL3, border=OUT2, active=True, hover=False):
    f = tuple(min(255,c+20) for c in fill) if hover else fill
    soft_panel(surf, rect, f, border if active else GRAY)
    s = font.render(label, True, TXT_D if active else GRAY)
    surf.blit(s, (rect.centerx-s.get_width()//2,
                  rect.centery-s.get_height()//2))


def is_hover(rect):
    return rect.collidepoint(pygame.mouse.get_pos())


# ── Title text with outline ───────────────────────────────────────────────────
def draw_outlined_text(surf, font, text, x, y,
                       fill=TXT_D, outline=OUT2, center=False):
    s = font.render(text, True, outline)
    ox, oy = (x-s.get_width()//2, y) if center else (x, y)
    for dx,dy in [(-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,-1),(-1,1),(1,1)]:
        surf.blit(s, (ox+dx, oy+dy))
    s2 = font.render(text, True, fill)
    surf.blit(s2, (ox, oy))


# ── Main Client ───────────────────────────────────────────────────────────────
class GameClient:
    def __init__(self, server_ip, port, username):
        self.server_ip  = server_ip
        self.port       = port
        self.username   = username
        self.sock       = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.running    = True
        self.users      = []
        self.in_game    = False
        self.game_over  = None
        self.state      = None
        self.messages   = []
        self.my_color   = [236, 150, 184]
        self._t         = 0.0      # animation timer

    def connect(self):
        self.sock.connect((self.server_ip, self.port))
        send_json(self.sock, {
            "type":     "join",
            "username": self.username,
            "color":    self.my_color,
        })
        reply = recv_json(self.sock)
        if not reply.get("ok"):
            raise Exception(reply.get("message","Join failed"))
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        while self.running:
            try:
                msg   = recv_json(self.sock)
                mtype = msg.get("type")
                if   mtype == "lobby":
                    self.users     = msg.get("users", [])
                elif mtype == "match_start":
                    self.in_game   = True
                    self.game_over = None
                    self.state     = None
                elif mtype == "state":
                    self.state     = msg
                elif mtype == "game_over":
                    self.game_over = msg
                    self.in_game   = False
                elif mtype in ("error","info"):
                    self.messages.append(msg.get("message",""))
            except Exception:
                self.running = False
                break

    def send_move(self, direction):
        send_json(self.sock, {"type":"move","direction":direction})

    def choose_opponent(self, opponent):
        send_json(self.sock, {"type":"select_opponent","opponent":opponent})

    # ── LOBBY SCREEN ──────────────────────────────────────────────────────────
    def draw_lobby(self, surf, tfont, bfont, sfont):
        draw_scene(surf, self._t)

        # ── Left card ─────────────────────────────────────────────────────────
        lc = pygame.Rect(42, 68, 370, 520)
        panel(surf, lc, PANEL, OUT1, 6, 14)

        # Title badge
        tb = pygame.Rect(90, 88, 274, 62)
        panel(surf, tb, PANEL3, OUT2, 5, 10)
        draw_outlined_text(surf, tfont, "✦ PLAYERS ✦",
                           tb.centerx, tb.y+12, TXT_D, OUT2, center=True)
        draw_heart(surf, 52,  94, 6)
        draw_heart(surf, 352, 94, 6)

        # Username banner
        ub = pygame.Rect(68, 166, 318, 42)
        soft_panel(surf, ub, PANEL2, OUT1)
        ns = bfont.render(f"♡  {self.username}", True, TXT_D)
        surf.blit(ns, (ub.centerx-ns.get_width()//2, ub.y+10))

        others = [u for u in self.users if u != self.username]

        ol = sfont.render("ONLINE NOW:", True, OUT2)
        surf.blit(ol, (68, 222))

        if not others:
            wb = pygame.Rect(68, 255, 318, 130)
            soft_panel(surf, wb, PANEL2, OUT1)
            w1 = bfont.render("Waiting for a", True, RED)
            w2 = bfont.render("friend to join…", True, RED)
            surf.blit(w1, (wb.centerx-w1.get_width()//2, wb.y+22))
            surf.blit(w2, (wb.centerx-w2.get_width()//2, wb.y+54))
            draw_heart(surf, wb.centerx-15, wb.y+88, 4)
        else:
            y = 255
            for i, user in enumerate(others, 1):
                card = pygame.Rect(68, y, 318, 54)
                soft_panel(surf, card, PANEL2, OUT1)
                num  = bfont.render(f"{i}.", True, OUT2)
                name = bfont.render(user, True, TXT_D)
                surf.blit(num,  (84,  y+14))
                surf.blit(name, (116, y+14))
                # Small heart
                draw_heart(surf, card.right-46, y+16, 4)
                y += 68

        # Controls hint
        ch = pygame.Rect(68, 532, 318, 42)
        soft_panel(surf, ch, PANEL2, OUT1)
        hs = sfont.render("Press 1-9 to challenge a player", True, TXT)
        surf.blit(hs, (ch.centerx-hs.get_width()//2, ch.y+12))

        # ── Right card ────────────────────────────────────────────────────────
        rc = pygame.Rect(450, 68, 590, 520)
        panel(surf, rc, PANEL, OUT1, 6, 14)

        # Title
        draw_outlined_text(surf, tfont, "✿ PINK PYTHON ARENA ✿",
                           rc.centerx, 88, TXT_D, OUT2, center=True)

        # Decorative hearts row
        for hx in range(470, 1020, 58):
            draw_heart(surf, hx, 136, 4)

        # Info box
        ib = pygame.Rect(470, 168, 550, 98)
        soft_panel(surf, ib, PANEL2, OUT1)
        tips = [
            "♡  Collect hearts to gain HP",
            "✦  Dodge obstacles and snakes",
            "☆  WASD keys to slither",
        ]
        for i, tip in enumerate(tips):
            ts = sfont.render(tip, True, TXT_D)
            surf.blit(ts, (490, 182+i*27))

        # Status box
        sb = pygame.Rect(470, 282, 550, 140)
        soft_panel(surf, sb, PANEL2, OUT1)
        stl = bfont.render("STATUS", True, OUT2)
        surf.blit(stl, (490, 296))
        if self.messages:
            for i, m in enumerate(self.messages[-4:]):
                ms = sfont.render(m, True, TXT_D)
                surf.blit(ms, (490, 326+i*26))
        else:
            ns2 = sfont.render("No alerts — all clear! ♡", True, GRAY)
            surf.blit(ns2, (490, 330))

        # Big decorative panel
        dp = pygame.Rect(470, 438, 550, 138)
        soft_panel(surf, dp, PANEL3, OUT2)
        draw_heart(surf, 490, 460, 7)
        draw_heart(surf, 556, 460, 7)
        draw_heart(surf, 622, 460, 7)
        draw_heart(surf, 688, 460, 7)
        draw_heart(surf, 754, 460, 7)
        draw_heart(surf, 820, 460, 7)
        draw_heart(surf, 886, 460, 7)
        draw_heart(surf, 952, 460, 7)
        rt = bfont.render("Ready to battle?  ♡", True, TXT_D)
        surf.blit(rt, (dp.centerx-rt.get_width()//2, dp.y+80))

        # Sparkles on right card
        draw_sparkle(surf, 480, 90, 8, YELLOW)
        draw_sparkle(surf, 1010, 90, 8, YELLOW)
        draw_sparkle(surf, 740, 560, 6, LILAC)

        # Footer
        ft = pygame.Rect(42, 602, 998, 46)
        panel(surf, ft, PANEL2, OUT1, 4, 10)
        fts = sfont.render("WASD  ·  move in game      ♡      ESC  ·  quit", True, TXT)
        surf.blit(fts, (ft.centerx-fts.get_width()//2, ft.y+13))

    # ── GAME BOARD ────────────────────────────────────────────────────────────
    def draw_board(self, surf, grid):
        cell  = grid["cell"]
        bx    = 42
        by    = 42
        bw    = grid["w"] * cell
        bh    = grid["h"] * cell

        # Board border
        border_rect = pygame.Rect(bx-8, by-8, bw+16, bh+16)
        panel(surf, border_rect, PANEL, OUT2, 7, 8)

        # Checkered board tiles
        for row in range(grid["h"]):
            for col in range(grid["w"]):
                c = BOARD_A if (row+col)%2==0 else BOARD_B
                pygame.draw.rect(surf, c,
                    (bx+col*cell, by+row*cell, cell, cell))

        # Obstacles (cute pink rocks)
        for ox, oy in self.state["obstacles"]:
            r = pygame.Rect(bx+ox*cell+2, by+oy*cell+2, cell-4, cell-4)
            pygame.draw.rect(surf, LILAC,   r, border_radius=5)
            pygame.draw.rect(surf, LILAC_D, r, 2, border_radius=5)
            pygame.draw.rect(surf, WHITE,
                (r.x+4, r.y+4, r.w//3, r.h//3), border_radius=2)

        # Pies (pixel hearts)
        for ppx, ppy in self.state["pies"]:
            draw_heart(surf, bx+ppx*cell+3, by+ppy*cell+2, 3)

        # Snakes
        for name, pdata in self.state["players"].items():
            base  = tuple(pdata["color"])
            dark  = tuple(max(0, c-55) for c in base)
            light = tuple(min(255,c+40) for c in base)
            for i, (sx, sy) in enumerate(pdata["snake"]):
                r = pygame.Rect(bx+sx*cell+2, by+sy*cell+2, cell-4, cell-4)
                # Gradient: lighter toward tail
                shade = max(0, 1 - i*0.04)
                seg   = tuple(int(dark[k] + (base[k]-dark[k])*shade)
                               for k in range(3))
                pygame.draw.rect(surf, seg,  r, border_radius=5)
                pygame.draw.rect(surf, dark, r, 2, border_radius=5)
                # Eyes on head
                if i == 0:
                    e = 3
                    pygame.draw.rect(surf, WHITE,
                        (r.x+4, r.y+5, e+1, e+1))
                    pygame.draw.rect(surf, WHITE,
                        (r.x+r.w-6, r.y+5, e+1, e+1))
                    pygame.draw.rect(surf, BLACK,
                        (r.x+5, r.y+6, e-1, e-1))
                    pygame.draw.rect(surf, BLACK,
                        (r.x+r.w-5, r.y+6, e-1, e-1))
                    # Blush cheeks
                    blush = tuple(min(255,c+60) for c in base)
                    pygame.draw.circle(surf, blush,
                        (r.x+4, r.y+r.h-5), 3)
                    pygame.draw.circle(surf, blush,
                        (r.x+r.w-4, r.y+r.h-5), 3)
        return bx, by, bw, bh

    # ── SIDEBAR ───────────────────────────────────────────────────────────────
    def draw_sidebar(self, surf, tfont, bfont, sfont):
        sx = 812
        sp2 = pygame.Rect(sx, 42, 228, 540)
        panel(surf, sp2, PANEL, OUT2, 6, 12)

        draw_outlined_text(surf, tfont, "MATCH",
                           sx+114, 56, TXT_D, OUT2, center=True)

        # Hearts decoration
        for hx in range(sx+18, sx+210, 40):
            draw_heart(surf, hx, 104, 5)

        # Timer bar
        tl = self.state["time_left"]
        tb_rect = pygame.Rect(sx+14, 148, 200, 22)
        draw_health_bar(surf, sx+14, 148, 200, 22, tl, MATCH_TIME)
        ts = sfont.render(f"{tl}s", True, TXT_D)
        surf.blit(ts, (sx+114-ts.get_width()//2, 174))

        # Player cards
        y = 208
        for name, pdata in self.state["players"].items():
            cc = pygame.Rect(sx+10, y, 208, 104)
            col = tuple(pdata["color"])
            soft_panel(surf, cc, PANEL2, OUT1)
            # Color dot
            pygame.draw.circle(surf, col,    (sx+28, y+18), 10)
            pygame.draw.circle(surf, tuple(max(0,c-55) for c in col),
                               (sx+28, y+18), 10, 2)
            ns = sfont.render(name, True, TXT_D)
            surf.blit(ns, (sx+46, y+10))
            hs = bfont.render(f"♥ {pdata['health']}", True, HEART_D)
            surf.blit(hs, (cc.centerx-hs.get_width()//2, y+38))
            draw_health_bar(surf, sx+18, y+70, 192, 18,
                            pdata["health"], 10)
            y += 120

        # Controls note
        cn = pygame.Rect(sx+14, 464, 200, 36)
        soft_panel(surf, cn, PANEL2, OUT1)
        cns = sfont.render("WASD to move", True, TXT)
        surf.blit(cns, (cn.centerx-cns.get_width()//2, cn.y+10))

        # Sparkles
        draw_sparkle(surf, sx+20,  58, 6, YELLOW)
        draw_sparkle(surf, sx+208, 58, 6, LILAC)

    # ── GAME SCREEN ───────────────────────────────────────────────────────────
    def draw_game(self, surf, tfont, bfont, sfont):
        draw_scene(surf, self._t)
        bx, by, bw, bh = self.draw_board(surf, self.state["grid"])
        self.draw_sidebar(surf, tfont, bfont, sfont)

        # Top banner
        bnr = pygame.Rect(bx+80, by-30, 340, 24)
        soft_panel(surf, bnr, PANEL3, OUT2)
        bl2 = sfont.render("collect ♡ hearts  ·  dodge obstacles", True, TXT_D)
        surf.blit(bl2, (bnr.centerx-bl2.get_width()//2, bnr.y+4))

        # Bottom title strip
        bs = pygame.Rect(bx-8, by+bh+12, bw+16, 44)
        soft_panel(surf, bs, PANEL3, OUT2)
        gt = bfont.render("✿  Pink Python Arena  ✿", True, OUT2)
        surf.blit(gt, (bs.centerx-gt.get_width()//2, bs.y+10))

    # ── GAME OVER SCREEN ──────────────────────────────────────────────────────
    def draw_game_over(self, surf, tfont, bfont, sfont):
        draw_scene(surf, self._t)

        # Big card
        card = pygame.Rect(200, 90, 680, 460)
        panel(surf, card, PANEL, OUT2, 8, 18)

        # Floating clouds inside card
        draw_cloud(surf, 230, 110, 8)
        draw_cloud(surf, 700, 118, 7)

        # Hearts rain at top
        for hx in range(230, 860, 52):
            draw_heart(surf, hx, 108, 5)

        draw_outlined_text(surf, tfont, "✦  GAME OVER  ✦",
                           540, 164, TXT_D, OUT2, center=True)

        winner = self.game_over["winner"]
        if winner == "DRAW":
            wt = bfont.render("✿  It's a Draw!  ✿", True, LILAC_D)
        else:
            wt = bfont.render(f"♡  {winner}  wins!  ♡", True, HEART_D)
        surf.blit(wt, (540-wt.get_width()//2, 224))

        # Big winner heart
        draw_heart(surf, 510, 264, 7)

        # Score box
        sb = pygame.Rect(300, 320, 480, 110)
        soft_panel(surf, sb, PANEL2, OUT1)
        sy = 338
        for name, score in self.game_over["scores"].items():
            is_winner = (name == winner)
            col = HEART_D if is_winner else TXT
            sl = bfont.render(f"{'♡ ' if is_winner else '   '}{name}:  {score} HP", True, col)
            surf.blit(sl, (sb.centerx-sl.get_width()//2, sy))
            sy += 36

        # Buttons
        esc_btn = pygame.Rect(240, 452, 200, 50)
        play_btn= pygame.Rect(640, 452, 200, 50)
        draw_button(surf, bfont, "ESC ✦ Quit", esc_btn,
                    PANEL3, OUT2, hover=is_hover(esc_btn))
        draw_button(surf, bfont, "♡ Play Again", play_btn,
                    PANEL4, HEART_D, hover=is_hover(play_btn))

        # Sparkles
        draw_sparkle(surf, 215, 100, 10, YELLOW)
        draw_sparkle(surf, 865, 100, 10, YELLOW)
        draw_sparkle(surf, 540, 530,  8, LILAC)

    # ── MAIN LOOP ─────────────────────────────────────────────────────────────
    def run(self):
        pygame.init()
        surf  = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Pink Python Arena ♡")
        try:
            tfont = pygame.font.SysFont("couriernew", 34, bold=True)
            bfont = pygame.font.SysFont("couriernew", 22, bold=True)
            sfont = pygame.font.SysFont("couriernew", 16, bold=True)
        except Exception:
            tfont = pygame.font.SysFont(None, 34, bold=True)
            bfont = pygame.font.SysFont(None, 22, bold=True)
            sfont = pygame.font.SysFont(None, 16, bold=True)

        clock = pygame.time.Clock()

        while self.running:
            self._t += 0.016

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.running = False

                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        self.running = False

                    if self.game_over:
                        continue

                    if self.in_game:
                        if   ev.key == pygame.K_w: self.send_move("UP")
                        elif ev.key == pygame.K_s: self.send_move("DOWN")
                        elif ev.key == pygame.K_a: self.send_move("LEFT")
                        elif ev.key == pygame.K_d: self.send_move("RIGHT")
                    else:
                        others = [u for u in self.users if u != self.username]
                        if pygame.K_1 <= ev.key <= pygame.K_9:
                            idx = ev.key - pygame.K_1
                            if idx < len(others):
                                self.choose_opponent(others[idx])

                elif ev.type == pygame.MOUSEBUTTONDOWN:
                    if self.game_over:
                        # Play Again button
                        play_btn = pygame.Rect(640, 452, 200, 50)
                        if play_btn.collidepoint(ev.pos):
                            self.game_over = None

            if self.game_over:
                self.draw_game_over(surf, tfont, bfont, sfont)
            elif self.in_game and self.state:
                self.draw_game(surf, tfont, bfont, sfont)
            else:
                self.draw_lobby(surf, tfont, bfont, sfont)

            pygame.display.flip()
            clock.tick(60)

        pygame.quit()
        try:
            self.sock.close()
        except Exception:
            pass


# ── Entry ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python client.py <server_ip> <port> <username>")
        sys.exit(1)
    ip, port, username = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    client = GameClient(ip, port, username)
    client.connect()
    client.run()
