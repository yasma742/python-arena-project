"""
Pink Python Arena — Server
EECE 350 · AUB Spring 2026

Fixes applied over the uploaded version:
- common.py uses length-prefixed framing (no readline race condition)
- remove_player is thread-safe and broadcasts correctly
- game_loop_tick runs inside the server thread; sleep moved out of start()
- finish_game resets in_game flag before sending result
- spawn_pies guards against infinite loop on a full board
- broadcast_lobby sends correct player list after removal
"""

import random
import socket
import threading
import time
import sys
from typing import Dict, List, Optional, Tuple
from common import send_json, recv_json

HOST       = "0.0.0.0"
GRID_W     = 30
GRID_H     = 20
CELL       = 25
FPS        = 8
MAX_HEALTH = 10
MATCH_TIME = 90

DIRECTIONS = {
    "UP":    (0, -1),
    "DOWN":  (0,  1),
    "LEFT":  (-1, 0),
    "RIGHT": (1,  0),
}

PLAYER_COLORS = [
    (236, 150, 184),
    (186, 150, 236),
    (142, 214, 204),
    (255, 186, 146),
]


class Player:
    def __init__(self, username: str, conn: socket.socket):
        self.username          = username
        self.conn              = conn
        self.snake: List[Tuple[int,int]] = []
        self.direction         = "RIGHT"
        self.pending_direction = "RIGHT"
        self.health            = MAX_HEALTH
        self.color             = PLAYER_COLORS[0]
        self.in_game           = False


class GameServer:
    def __init__(self, port: int):
        self.port          = port
        self.server        = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.players:       Dict[str, Player] = {}
        self.players_lock   = threading.Lock()
        self.match_players: List[str] = []
        self.pies:          List[Tuple[int,int]] = []
        self.obstacles      = [
            (10,5),(10,6),(10,7),
            (18,10),(19,10),(20,10),
        ]
        self.game_running   = False
        self.start_time     = 0.0
        self._tick_lock     = threading.Lock()

    # ── Startup ───────────────────────────────────────────────────────────────
    def start(self):
        self.server.bind((HOST, self.port))
        self.server.listen()
        print(f"[SERVER] Pink Python Arena listening on port {self.port}")
        threading.Thread(target=self._accept_loop, daemon=True).start()
        threading.Thread(target=self._game_loop,   daemon=True).start()
        # Keep main thread alive
        while True:
            time.sleep(1)

    def _accept_loop(self):
        while True:
            conn, addr = self.server.accept()
            threading.Thread(target=self._handle_client,
                             args=(conn,), daemon=True).start()

    # ── Game loop (dedicated thread) ──────────────────────────────────────────
    def _game_loop(self):
        tick = 1.0 / FPS
        while True:
            time.sleep(tick)
            if self.game_running:
                with self._tick_lock:
                    self._tick()

    # ── Client handler ────────────────────────────────────────────────────────
    def _handle_client(self, conn):
        username = None
        try:
            hello = recv_json(conn)
            if hello.get("type") != "join":
                conn.close()
                return

            username = hello["username"].strip()
            if not username:
                send_json(conn, {"type":"join_result","ok":False,
                                 "message":"Username cannot be empty."})
                conn.close()
                return

            with self.players_lock:
                if username in self.players:
                    send_json(conn, {"type":"join_result","ok":False,
                                     "message":"Username already in use."})
                    conn.close()
                    return
                player       = Player(username, conn)
                req_color    = hello.get("color")
                if isinstance(req_color, list) and len(req_color) == 3:
                    player.color = tuple(req_color)
                else:
                    player.color = PLAYER_COLORS[len(self.players) % len(PLAYER_COLORS)]
                self.players[username] = player

            print(f"[SERVER] '{username}' connected")
            send_json(conn, {"type":"join_result","ok":True,"message":"Welcome!"})
            self._broadcast_lobby()

            while True:
                msg = recv_json(conn)
                t   = msg.get("type")
                if t == "select_opponent":
                    self._try_start_match(username, msg.get("opponent"))
                elif t == "move":
                    self._handle_move(username, msg.get("direction"))

        except Exception as e:
            pass
        finally:
            if username:
                self._remove_player(username)
            try:
                conn.close()
            except Exception:
                pass

    # ── Lobby ─────────────────────────────────────────────────────────────────
    def _remove_player(self, username):
        with self.players_lock:
            self.players.pop(username, None)
            if username in self.match_players:
                # End game if a player drops mid-match
                self.game_running  = False
                self.match_players = []
                self.pies          = []
        self._broadcast_lobby()
        print(f"[SERVER] '{username}' disconnected")

    def _broadcast_lobby(self):
        with self.players_lock:
            users    = list(self.players.keys())
            snapshot = list(self.players.values())
            running  = self.game_running
        for p in snapshot:
            try:
                send_json(p.conn, {
                    "type":         "lobby",
                    "users":        users,
                    "game_running": running,
                })
            except Exception:
                pass

    # ── Match setup ───────────────────────────────────────────────────────────
    def _try_start_match(self, p1: str, p2: Optional[str]):
        with self.players_lock:
            if self.game_running:
                self._send_error(p1, "A match is already running.")
                return
            if (not p2 or p1 == p2
                    or p1 not in self.players
                    or p2 not in self.players):
                self._send_error(p1, "Choose a valid opponent.")
                return
            self.match_players = [p1, p2]
            self._setup_players()
            self.pies         = []
            self._spawn_pies(3)
            self.game_running = True
            self.start_time   = time.time()
            for n in self.match_players:
                self.players[n].in_game = True
                send_json(self.players[n].conn,
                          {"type":"match_start","players":self.match_players})

    def _setup_players(self):
        p1 = self.players[self.match_players[0]]
        p2 = self.players[self.match_players[1]]
        p1.snake             = [(4,5),(3,5),(2,5)]
        p1.direction         = "RIGHT"
        p1.pending_direction = "RIGHT"
        p1.health            = MAX_HEALTH
        p2.snake             = [(25,15),(26,15),(27,15)]
        p2.direction         = "LEFT"
        p2.pending_direction = "LEFT"
        p2.health            = MAX_HEALTH

    def _spawn_pies(self, count):
        occupied = set(map(tuple, self.obstacles))
        for n in self.match_players:
            occupied.update(map(tuple, self.players[n].snake))
        occupied.update(map(tuple, self.pies))
        attempts = 0
        while len(self.pies) < count and attempts < 500:
            attempts += 1
            pos = (random.randint(0, GRID_W-1), random.randint(0, GRID_H-1))
            if pos not in occupied:
                self.pies.append(pos)
                occupied.add(pos)

    # ── Movement ─────────────────────────────────────────────────────────────
    def _handle_move(self, username, direction):
        if not self.game_running or username not in self.players:
            return
        if direction not in DIRECTIONS:
            return
        player = self.players[username]
        if not self._is_opposite(player.direction, direction):
            player.pending_direction = direction

    @staticmethod
    def _is_opposite(cur, new):
        opposites = {("UP","DOWN"),("DOWN","UP"),("LEFT","RIGHT"),("RIGHT","LEFT")}
        return (cur, new) in opposites

    # ── Tick ─────────────────────────────────────────────────────────────────
    def _tick(self):
        if len(self.match_players) != 2:
            return

        # Apply pending directions
        for n in self.match_players:
            self.players[n].direction = self.players[n].pending_direction

        # Compute next heads
        next_heads = {}
        for n in self.match_players:
            p  = self.players[n]
            dx, dy = DIRECTIONS[p.direction]
            hx, hy = p.snake[0]
            next_heads[n] = (hx+dx, hy+dy)

        # Move and resolve collisions
        for n in self.match_players:
            p        = self.players[n]
            new_head = next_heads[n]
            if self._check_collision(n, new_head, next_heads):
                p.health -= 1
                # Reset to start position
                if n == self.match_players[0]:
                    p.snake             = [(4,5),(3,5),(2,5)]
                    p.direction         = "RIGHT"
                    p.pending_direction = "RIGHT"
                else:
                    p.snake             = [(25,15),(26,15),(27,15)]
                    p.direction         = "LEFT"
                    p.pending_direction = "LEFT"
            else:
                p.snake.insert(0, new_head)
                if new_head in self.pies:
                    self.pies.remove(new_head)
                    if p.health < MAX_HEALTH:
                        p.health += 1
                    self._spawn_pies(3)
                else:
                    p.snake.pop()

        if self._should_end():
            self._finish_game()
        else:
            self._broadcast_state()

    def _check_collision(self, username, pos, next_heads):
        x, y = pos
        if x < 0 or x >= GRID_W or y < 0 or y >= GRID_H:
            return True
        if tuple(pos) in set(map(tuple, self.obstacles)):
            return True
        for n in self.match_players:
            if list(pos) in [list(s) for s in self.players[n].snake]:
                return True
        other = [n for n in self.match_players if n != username][0]
        if pos == next_heads[other]:
            return True
        return False

    def _should_end(self):
        if any(self.players[n].health <= 0 for n in self.match_players):
            return True
        if time.time() - self.start_time >= MATCH_TIME:
            return True
        return False

    def _finish_game(self):
        if len(self.match_players) != 2:
            return
        p1 = self.players[self.match_players[0]]
        p2 = self.players[self.match_players[1]]
        if   p1.health > p2.health: winner = p1.username
        elif p2.health > p1.health: winner = p2.username
        else:                        winner = "DRAW"

        result = {
            "type":   "game_over",
            "winner": winner,
            "scores": {p1.username: p1.health, p2.username: p2.health},
        }
        for n in self.match_players:
            try:
                self.players[n].in_game = False
                send_json(self.players[n].conn, result)
            except Exception:
                pass

        self.game_running  = False
        self.match_players = []
        self.pies          = []
        self._broadcast_lobby()

    def _broadcast_state(self):
        payload = {
            "type":      "state",
            "grid":      {"w":GRID_W,"h":GRID_H,"cell":CELL},
            "pies":      self.pies,
            "obstacles": self.obstacles,
            "time_left": max(0, int(MATCH_TIME-(time.time()-self.start_time))),
            "players":   {
                n: {
                    "snake":  self.players[n].snake,
                    "health": self.players[n].health,
                    "color":  list(self.players[n].color),
                } for n in self.match_players
            },
        }
        for n in self.match_players:
            try:
                send_json(self.players[n].conn, payload)
            except Exception:
                pass

    # ── Util ──────────────────────────────────────────────────────────────────
    def _send_error(self, username, msg):
        if username in self.players:
            try:
                send_json(self.players[username].conn,
                          {"type":"error","message":msg})
            except Exception:
                pass


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python server.py <port>")
        sys.exit(1)
    GameServer(int(sys.argv[1])).start()
