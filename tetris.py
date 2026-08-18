"""俄罗斯方块 — 方向键移动/旋转，空格硬降，C 暂存，P 暂停，R 重新开始。"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pygame

CELL = 32
COLS = 10
ROWS = 20
BOARD_W = CELL * COLS
BOARD_H = CELL * ROWS
SIDEBAR_W = 220
WIDTH = BOARD_W + SIDEBAR_W + 48
HEIGHT = BOARD_H + 48
FPS = 60

HIGH_SCORE_FILE = Path(__file__).with_name("tetris_highscore.json")

BG = (15, 23, 42)
BOARD_BG = (15, 23, 42)
GRID = (30, 41, 59)
GRID_LINE = (30, 41, 59)
PANEL = (17, 24, 39)
TEXT = (226, 232, 240)
MUTED = (148, 163, 184)
ACCENT = (56, 189, 248)
OVERLAY = (15, 23, 42, 204)
GHOST_ALPHA = 70

COLORS = {
    "I": (34, 211, 238),
    "O": (250, 204, 21),
    "T": (168, 85, 247),
    "S": (74, 222, 128),
    "Z": (244, 63, 94),
    "J": (59, 130, 246),
    "L": (251, 146, 60),
}

# 每个方块 4 种朝向，坐标相对于 4x4 包围盒
SHAPES: dict[str, list[list[tuple[int, int]]]] = {
    "I": [
        [(0, 1), (1, 1), (2, 1), (3, 1)],
        [(2, 0), (2, 1), (2, 2), (2, 3)],
        [(0, 2), (1, 2), (2, 2), (3, 2)],
        [(1, 0), (1, 1), (1, 2), (1, 3)],
    ],
    "O": [
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (2, 1)],
    ],
    "T": [
        [(1, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (1, 2)],
        [(1, 0), (0, 1), (1, 1), (1, 2)],
    ],
    "S": [
        [(1, 0), (2, 0), (0, 1), (1, 1)],
        [(1, 0), (1, 1), (2, 1), (2, 2)],
        [(1, 1), (2, 1), (0, 2), (1, 2)],
        [(0, 0), (0, 1), (1, 1), (1, 2)],
    ],
    "Z": [
        [(0, 0), (1, 0), (1, 1), (2, 1)],
        [(2, 0), (1, 1), (2, 1), (1, 2)],
        [(0, 1), (1, 1), (1, 2), (2, 2)],
        [(1, 0), (0, 1), (1, 1), (0, 2)],
    ],
    "J": [
        [(0, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (2, 0), (1, 1), (1, 2)],
        [(0, 1), (1, 1), (2, 1), (2, 2)],
        [(1, 0), (1, 1), (0, 2), (1, 2)],
    ],
    "L": [
        [(2, 0), (0, 1), (1, 1), (2, 1)],
        [(1, 0), (1, 1), (1, 2), (2, 2)],
        [(0, 1), (1, 1), (2, 1), (0, 2)],
        [(0, 0), (1, 0), (1, 1), (1, 2)],
    ],
}

BAG = list(SHAPES.keys())
KICKS = [(0, 0), (-1, 0), (1, 0), (0, -1), (-2, 0), (2, 0), (-1, -1), (1, -1)]
SCORE_TABLE = {1: 100, 2: 300, 3: 500, 4: 800}
FONT_CANDIDATES = ("Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "Segoe UI")


def load_font(size: int, bold: bool = False) -> pygame.font.Font:
    for name in FONT_CANDIDATES:
        try:
            font = pygame.font.SysFont(name, size, bold=bold)
            if font is not None:
                return font
        except Exception:
            continue
    return pygame.font.Font(None, size)


def load_high_score() -> int:
    try:
        data = json.loads(HIGH_SCORE_FILE.read_text(encoding="utf-8"))
        return int(data.get("high_score", 0))
    except (OSError, ValueError, json.JSONDecodeError):
        return 0


def save_high_score(score: int) -> None:
    HIGH_SCORE_FILE.write_text(
        json.dumps({"high_score": score}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def shade(color: tuple[int, int, int], amount: int) -> tuple[int, int, int]:
    return tuple(max(0, min(255, c + amount)) for c in color)


class Piece:
    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.rotation = 0
        self.x = 3
        self.y = 0

    @property
    def cells(self) -> list[tuple[int, int]]:
        return [(self.x + cx, self.y + cy) for cx, cy in SHAPES[self.kind][self.rotation]]

    def clone(self) -> Piece:
        other = Piece(self.kind)
        other.rotation = self.rotation
        other.x = self.x
        other.y = self.y
        return other


class Tetris:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("俄罗斯方块")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = load_font(18)
        self.font_bold = load_font(20, bold=True)
        self.font_title = load_font(32, bold=True)
        self.font_small = load_font(14)

        self.board_origin = (24, 24)
        self.high_score = load_high_score()
        self.bag: list[str] = []
        self.reset(start=False)

    def reset(self, start: bool = True) -> None:
        self.grid: list[list[str | None]] = [[None] * COLS for _ in range(ROWS)]
        self.bag = []
        self.current = self.spawn()
        self.next_piece = self.spawn()
        self.hold: str | None = None
        self.hold_used = False
        self.score = 0
        self.lines = 0
        self.level = 1
        self.drop_ms = 800
        self.soft_drop = False
        self.running = start
        self.paused = False
        self.game_over = False
        self.fall_timer = 0
        self.lock_timer = 0
        self.locking = False

    def refill_bag(self) -> None:
        self.bag = BAG[:]
        random.shuffle(self.bag)

    def spawn(self) -> Piece:
        if not self.bag:
            self.refill_bag()
        piece = Piece(self.bag.pop())
        piece.x = 3
        piece.y = 0
        return piece

    def valid(self, piece: Piece) -> bool:
        for x, y in piece.cells:
            if x < 0 or x >= COLS or y >= ROWS:
                return False
            if y >= 0 and self.grid[y][x] is not None:
                return False
        return True

    def try_move(self, dx: int, dy: int) -> bool:
        moved = self.current.clone()
        moved.x += dx
        moved.y += dy
        if self.valid(moved):
            self.current = moved
            self.locking = False
            self.lock_timer = 0
            return True
        return False

    def try_rotate(self, direction: int) -> bool:
        rotated = self.current.clone()
        rotated.rotation = (rotated.rotation + direction) % 4
        for kx, ky in KICKS:
            kicked = rotated.clone()
            kicked.x += kx
            kicked.y += ky
            if self.valid(kicked):
                self.current = kicked
                self.locking = False
                self.lock_timer = 0
                return True
        return False

    def hard_drop(self) -> None:
        dist = 0
        while self.try_move(0, 1):
            dist += 1
        self.score += dist * 2
        self.lock_piece()

    def ghost_y(self) -> Piece:
        ghost = self.current.clone()
        while True:
            nxt = ghost.clone()
            nxt.y += 1
            if not self.valid(nxt):
                return ghost
            ghost = nxt

    def lock_piece(self) -> None:
        for x, y in self.current.cells:
            if y < 0:
                self.end_game()
                return
            self.grid[y][x] = self.current.kind
        cleared = self.clear_lines()
        if cleared:
            self.score += SCORE_TABLE[cleared] * self.level
            self.lines += cleared
            self.level = self.lines // 10 + 1
            self.drop_ms = max(80, 800 - (self.level - 1) * 70)
            if self.score > self.high_score:
                self.high_score = self.score
                save_high_score(self.high_score)
        self.current = self.next_piece
        self.next_piece = self.spawn()
        self.hold_used = False
        self.locking = False
        self.lock_timer = 0
        if not self.valid(self.current):
            self.end_game()

    def clear_lines(self) -> int:
        remaining = [row for row in self.grid if any(cell is None for cell in row)]
        cleared = ROWS - len(remaining)
        while len(remaining) < ROWS:
            remaining.insert(0, [None] * COLS)
        self.grid = remaining
        return cleared

    def hold_piece(self) -> None:
        if self.hold_used or not self.running or self.game_over:
            return
        current_kind = self.current.kind
        if self.hold is None:
            self.current = self.next_piece
            self.next_piece = self.spawn()
        else:
            self.current = Piece(self.hold)
            self.current.x = 3
            self.current.y = 0
        self.hold = current_kind
        self.hold_used = True
        if not self.valid(self.current):
            self.end_game()

    def end_game(self) -> None:
        self.game_over = True
        self.running = False
        if self.score > self.high_score:
            self.high_score = self.score
            save_high_score(self.high_score)

    def gravity_interval(self) -> int:
        if self.soft_drop:
            return 40
        return self.drop_ms

    def tick(self, dt: int) -> None:
        if not self.running or self.paused or self.game_over:
            return

        self.fall_timer += dt
        interval = self.gravity_interval()
        if self.fall_timer >= interval:
            self.fall_timer = 0
            if not self.try_move(0, 1):
                self.locking = True

        if self.locking:
            self.lock_timer += dt
            if self.lock_timer >= 450:
                self.lock_piece()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit(0)

        if event.type == pygame.KEYUP:
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.soft_drop = False
            return

        if event.type != pygame.KEYDOWN:
            return

        key = event.key
        if key in (pygame.K_r,):
            self.reset(start=True)
            return
        if key in (pygame.K_p, pygame.K_ESCAPE) and self.running and not self.game_over:
            self.paused = not self.paused
            return
        if key == pygame.K_c:
            self.hold_piece()
            return

        if self.game_over:
            return

        if not self.running:
            if key in (
                pygame.K_LEFT,
                pygame.K_RIGHT,
                pygame.K_DOWN,
                pygame.K_UP,
                pygame.K_a,
                pygame.K_d,
                pygame.K_s,
                pygame.K_w,
                pygame.K_SPACE,
            ):
                self.running = True
            return

        if self.paused:
            return

        if key in (pygame.K_LEFT, pygame.K_a):
            self.try_move(-1, 0)
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.try_move(1, 0)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.soft_drop = True
            if self.try_move(0, 1):
                self.score += 1
                self.fall_timer = 0
        elif key in (pygame.K_UP, pygame.K_w, pygame.K_x):
            self.try_rotate(1)
        elif key == pygame.K_z:
            self.try_rotate(-1)
        elif key == pygame.K_SPACE:
            self.hard_drop()

    def cell_rect(self, x: int, y: int, origin: tuple[int, int] | None = None) -> pygame.Rect:
        ox, oy = origin or self.board_origin
        return pygame.Rect(ox + x * CELL, oy + y * CELL, CELL, CELL)

    def draw_block(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        color: tuple[int, int, int],
        origin: tuple[int, int] | None = None,
        ghost: bool = False,
    ) -> None:
        rect = self.cell_rect(x, y, origin)
        inner = rect.inflate(-3, -3)
        fill = color if not ghost else (*color, GHOST_ALPHA)
        if ghost:
            ghost_surf = pygame.Surface(inner.size, pygame.SRCALPHA)
            pygame.draw.rect(ghost_surf, fill, ghost_surf.get_rect(), border_radius=4)
            pygame.draw.rect(ghost_surf, (*color, 140), ghost_surf.get_rect(), width=2, border_radius=4)
            surface.blit(ghost_surf, inner.topleft)
            return
        pygame.draw.rect(surface, shade(color, -40), rect, border_radius=5)
        pygame.draw.rect(surface, color, inner, border_radius=4)
        shine = pygame.Rect(inner.x + 3, inner.y + 3, inner.w // 2, 6)
        pygame.draw.rect(surface, shade(color, 45), shine, border_radius=3)

    def draw_board(self) -> None:
        ox, oy = self.board_origin
        board = pygame.Rect(ox, oy, BOARD_W, BOARD_H)
        pygame.draw.rect(self.screen, BOARD_BG, board, border_radius=6)
        for y in range(ROWS):
            for x in range(COLS):
                r = self.cell_rect(x, y)
                shade_bg = GRID if (x + y) % 2 == 0 else (22, 32, 50)
                pygame.draw.rect(self.screen, shade_bg, r)
        pygame.draw.rect(self.screen, GRID_LINE, board, width=2, border_radius=6)

        for y, row in enumerate(self.grid):
            for x, kind in enumerate(row):
                if kind:
                    self.draw_block(self.screen, x, y, COLORS[kind])

        if self.running and not self.game_over:
            ghost = self.ghost_y()
            for x, y in ghost.cells:
                if y >= 0:
                    self.draw_block(self.screen, x, y, COLORS[self.current.kind], ghost=True)
            for x, y in self.current.cells:
                if y >= 0:
                    self.draw_block(self.screen, x, y, COLORS[self.current.kind])

    def draw_mini(self, kind: str | None, cx: int, cy: int, label: str) -> None:
        box = pygame.Rect(cx, cy, 172, 110)
        pygame.draw.rect(self.screen, PANEL, box, border_radius=10)
        pygame.draw.rect(self.screen, GRID, box, width=1, border_radius=10)
        self.screen.blit(self.font_small.render(label, True, MUTED), (cx + 12, cy + 8))
        if not kind:
            self.screen.blit(self.font.render("空", True, MUTED), (cx + 70, cy + 50))
            return
        cells = SHAPES[kind][0]
        min_x = min(c[0] for c in cells)
        max_x = max(c[0] for c in cells)
        min_y = min(c[1] for c in cells)
        max_y = max(c[1] for c in cells)
        w = (max_x - min_x + 1) * 22
        h = (max_y - min_y + 1) * 22
        ox = cx + (box.w - w) // 2 - min_x * 22
        oy = cy + 28 + (70 - h) // 2 - min_y * 22
        for px, py in cells:
            r = pygame.Rect(ox + px * 22, oy + py * 22, 20, 20)
            pygame.draw.rect(self.screen, COLORS[kind], r, border_radius=4)

    def blit_text(self, text: str, pos: tuple[int, int], font=None, color=TEXT) -> None:
        self.screen.blit((font or self.font).render(text, True, color), pos)

    def draw_sidebar(self) -> None:
        sx = self.board_origin[0] + BOARD_W + 20
        sy = self.board_origin[1]
        self.draw_mini(self.hold, sx, sy, "HOLD  C")
        self.draw_mini(self.next_piece.kind, sx, sy + 124, "NEXT")

        stats = pygame.Rect(sx, sy + 248, 172, 150)
        pygame.draw.rect(self.screen, PANEL, stats, border_radius=10)
        pygame.draw.rect(self.screen, GRID, stats, width=1, border_radius=10)
        self.blit_text(f"得分  {self.score}", (sx + 14, sy + 262), self.font_bold)
        self.blit_text(f"最高  {self.high_score}", (sx + 14, sy + 292), color=MUTED)
        self.blit_text(f"行数  {self.lines}", (sx + 14, sy + 318), color=MUTED)
        self.blit_text(f"等级  {self.level}", (sx + 14, sy + 344), self.font_bold, ACCENT)

        help_y = sy + 414
        lines = [
            "← → / A D  移动",
            "↑ / W / X  旋转",
            "Z  逆时针旋转",
            "↓ / S  软降",
            "空格  硬降",
            "C  暂存  ·  P 暂停",
            "R  重新开始",
        ]
        for i, line in enumerate(lines):
            self.blit_text(line, (sx, help_y + i * 22), self.font_small, MUTED)

    def draw_overlay(self) -> None:
        if self.running and not self.paused and not self.game_over:
            return
        ox, oy = self.board_origin
        overlay = pygame.Surface((BOARD_W, BOARD_H), pygame.SRCALPHA)
        overlay.fill(OVERLAY)
        self.screen.blit(overlay, (ox, oy))
        if self.game_over:
            title, sub = "游戏结束", f"得分 {self.score}    按 R 再来一局"
        elif self.paused:
            title, sub = "已暂停", "按 P 继续"
        else:
            title, sub = "俄罗斯方块", "按方向键或空格开始"
        title_s = self.font_title.render(title, True, TEXT)
        sub_s = self.font.render(sub, True, MUTED)
        self.screen.blit(title_s, title_s.get_rect(center=(ox + BOARD_W / 2, oy + BOARD_H / 2 - 14)))
        self.screen.blit(sub_s, sub_s.get_rect(center=(ox + BOARD_W / 2, oy + BOARD_H / 2 + 28)))

    def draw(self) -> None:
        self.screen.fill(BG)
        self.draw_board()
        self.draw_sidebar()
        self.draw_overlay()
        pygame.display.flip()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(FPS)
            for event in pygame.event.get():
                self.handle_event(event)
            self.tick(dt)
            self.draw()


def main() -> None:
    Tetris().run()


if __name__ == "__main__":
    main()
