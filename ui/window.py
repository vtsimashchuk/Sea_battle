"""
Tkinter-интерфейс «Морского боя».

Два поля: слева — флот игрока (по нему стреляет компьютер),
справа — поле компьютера (по нему стреляет игрок).

Этапы партии:
  SETUP  — расстановка кораблей игрока (ручная или автоматическая);
  BATTLE — обмен выстрелами;
  OVER   — партия завершена.
"""

import tkinter as tk
from tkinter import messagebox
from typing import List, Optional, Set, Tuple

from logic.ai import EASY, HARD, MEDIUM
from logic.board import BoardError, DEFAULT_SHIP_SIZES
from logic.game import Game

Cell = Tuple[int, int]

CELL_SIZE = 28
MARGIN = 30          # отступ под подписи строк/столбцов
LETTERS = "АБВГДЕЖЗИК"  # русские подписи столбцов

COLOR_BG = "#dceefb"
COLOR_SHIP = "#4a90d9"
COLOR_HIT = "#e74c3c"
COLOR_KILL = "#7f1d1d"
COLOR_MISS = "#95a5a6"
COLOR_HOVER_OK = "#a8e6a3"
COLOR_HOVER_BAD = "#f5b7b1"
COLOR_GRID = "#2c3e50"

DIFFICULTY_NAMES = {EASY: "Лёгкий", MEDIUM: "Средний", HARD: "Сложный"}


class BattleshipApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Морской бой")
        root.resizable(False, False)

        self.game: Optional[Game] = None
        self.phase = "SETUP"
        self.difficulty = tk.IntVar(value=MEDIUM)

        # Состояние расстановки
        self.placed_cells: Set[Cell] = set()
        self.remaining_sizes: List[int] = list(DEFAULT_SHIP_SIZES)
        self.current_size: int = self.remaining_sizes[0]
        self.horizontal: bool = True
        self.preview_cells: Set[Cell] = set()

        self._build_ui()
        self._new_setup()

    # ------------------------------------------------------------------ #
    # Построение интерфейса
    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        top = tk.Frame(self.root, padx=10, pady=6)
        top.pack(fill="x")

        tk.Label(top, text="Сложность:").pack(side="left")
        for value in (EASY, MEDIUM, HARD):
            tk.Radiobutton(top, text=DIFFICULTY_NAMES[value], variable=self.difficulty,
                           value=value, command=self._on_difficulty_change).pack(side="left")

        tk.Button(top, text="Новая игра", command=self.restart).pack(side="right", padx=6)

        self.status_var = tk.StringVar()
        status = tk.Label(self.root, textvariable=self.status_var, anchor="w",
                          padx=12, pady=4, relief="sunken")
        status.pack(fill="x")

        canvas_frame = tk.Frame(self.root)
        canvas_frame.pack(padx=10, pady=10)
        board_px = MARGIN + CELL_SIZE * 10 + 4
        self.canvas = tk.Canvas(canvas_frame,
                                width=board_px * 2 + 40,
                                height=board_px + 10,
                                bg="#ffffff", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Button-3>", self._rotate_ship)  # ПКМ — повернуть корабль

        bottom = tk.Frame(self.root, padx=10, pady=8)
        bottom.pack(fill="x")
        self.btn_auto = tk.Button(bottom, text="Расставить случайно",
                                  command=self._auto_setup)
        self.btn_auto.pack(side="left", padx=4)
        self.btn_reset = tk.Button(bottom, text="Очистить", command=self._new_setup)
        self.btn_reset.pack(side="left", padx=4)
        self.btn_start = tk.Button(bottom, text="В бой!", command=self._start_battle,
                                   state="disabled")
        self.btn_start.pack(side="right", padx=4)

        self._offsets = {"player": 0, "computer": 0}  # левый край каждого поля по x

    # ------------------------------------------------------------------ #
    # Отрисовка
    # ------------------------------------------------------------------ #
    def _origin(self, who: str) -> Tuple[int, int]:
        board_px = MARGIN + CELL_SIZE * 10 + 4
        x = 6 if who == "player" else 6 + board_px + 40
        return x, 6

    def cell_to_pixel(self, who: str, cell: Cell) -> Tuple[int, int]:
        ox, oy = self._origin(who)
        r, c = cell
        return ox + MARGIN + c * CELL_SIZE, oy + MARGIN + r * CELL_SIZE

    def pixel_to_cell(self, who: str, px: int, py: int) -> Optional[Cell]:
        ox, oy = self._origin(who)
        c = (px - ox - MARGIN) // CELL_SIZE
        r = (py - oy - MARGIN) // CELL_SIZE
        if 0 <= r < 10 and 0 <= c < 10:
            return int(r), int(c)
        return None

    def redraw(self) -> None:
        self.canvas.delete("all")
        self._draw_board("player", "Ваш флот")
        self._draw_board("computer", "Флот противника")
        if self.phase == "SETUP":
            self._draw_setup_overlay()

    def _draw_board(self, who: str, title: str) -> None:
        ox, oy = self._origin(who)
        board = self.game.player_board if who == "player" else self.game.computer_board
        size = board.size

        tk_label_x = ox + MARGIN / 2
        tk_label_y = oy + MARGIN / 2
        self.canvas.create_text(ox + MARGIN + size * CELL_SIZE / 2, oy + 10,
                                text=title, font=("Arial", 12, "bold"))
        for i in range(size):
            self.canvas.create_text(tk_label_x, oy + MARGIN + i * CELL_SIZE + CELL_SIZE / 2,
                                    text=str(i + 1))
            self.canvas.create_text(ox + MARGIN + i * CELL_SIZE + CELL_SIZE / 2, tk_label_y,
                                    text=LETTERS[i])

        show_ships = (who == "player") or (self.phase == "OVER")
        sunk = board.sunk_cells()
        halo = board.halo_of_sunk_ships()

        for r in range(size):
            for c in range(size):
                x, y = self.cell_to_pixel(who, (r, c))
                color = COLOR_BG
                if show_ships and (r, c) in board._ship_cells:
                    color = COLOR_SHIP
                if (r, c) in board.shots:
                    ship_hit = any((r, c) in s.get_cells() for s in board.ships)
                    if ship_hit:
                        color = COLOR_KILL if (r, c) in sunk else COLOR_HIT
                    else:
                        color = COLOR_MISS
                elif show_ships and (r, c) in halo:
                    color = "#b0bec5"  # ореол потопленных виден только на своём поле
                self.canvas.create_rectangle(x, y, x + CELL_SIZE, y + CELL_SIZE,
                                             fill=color, outline=COLOR_GRID)
                if (r, c) in board.shots:
                    cx, cy = x + CELL_SIZE / 2, y + CELL_SIZE / 2
                    if (r, c) in sunk:
                        self.canvas.create_text(cx, cy, text="✖", fill="white",
                                                font=("Arial", 12, "bold"))
                    elif any((r, c) in s.get_cells() for s in board.ships):
                        self.canvas.create_text(cx, cy, text="•", fill="white",
                                                font=("Arial", 14, "bold"))
                    else:
                        self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4,
                                                fill="#ecf0f1", outline="#7f8c8d")

    def _draw_setup_overlay(self) -> None:
        board = self.game.player_board
        if self.preview_cells:
            ok = board.can_place_ship(self.preview_cells)
        for cell in self.preview_cells:
            x, y = self.cell_to_pixel("player", cell)
            self.canvas.create_rectangle(x, y, x + CELL_SIZE, y + CELL_SIZE,
                                         fill=COLOR_HOVER_OK if ok else COLOR_HOVER_BAD,
                                         outline=COLOR_GRID)

    # ------------------------------------------------------------------ #
    # Этап расстановки
    # ------------------------------------------------------------------ #
    def _new_setup(self) -> None:
        self.game = Game(difficulty=self.difficulty.get())
        self.game.setup_computer()
        self.phase = "SETUP"
        self.placed_cells = set()
        self.remaining_sizes = list(DEFAULT_SHIP_SIZES)
        self.current_size = self.remaining_sizes[0]
        self.horizontal = True
        self.preview_cells = set()
        self.btn_start.config(state="disabled")
        self.btn_auto.config(state="normal")
        self._set_status_setup()
        self.redraw()

    def _set_status_setup(self) -> None:
        sizes = " ".join(str(s) for s in self.remaining_sizes)
        self.status_var.set(
            f"Расставьте корабли. Осталось: [{sizes}] | "
            f"Текущий: {self.current_size}-палубный "
            f"({'горизонтально' if self.horizontal else 'вертикально'}, ПКМ — повернуть)")

    def restart(self) -> None:
        self._new_setup()

    def _on_difficulty_change(self) -> None:
        if self.phase != "SETUP":
            messagebox.showinfo("Морской бой",
                                "Смена сложности применится при новой игре.")
        else:
            self._new_setup()

    def _preview_for(self, cell: Cell) -> Set[Cell]:
        r, c = cell
        if self.horizontal:
            cells = {(r, c + i) for i in range(self.current_size)}
        else:
            cells = {(r + i, c) for i in range(self.current_size)}
        if any(not (0 <= p[0] < 10 and 0 <= p[1] < 10) for p in cells):
            return set()
        return cells

    def _on_motion(self, event) -> None:
        if self.phase != "SETUP":
            return
        cell = self.pixel_to_cell("player", event.x, event.y)
        new_preview = self._preview_for(cell) if cell else set()
        if new_preview != self.preview_cells:
            self.preview_cells = new_preview
            self.redraw()

    def _rotate_ship(self, event=None) -> None:
        if self.phase == "SETUP":
            self.horizontal = not self.horizontal
            self._set_status_setup()
            self.redraw()

    def _on_click(self, event) -> None:
        if self.phase == "SETUP":
            self._handle_setup_click(event)
        elif self.phase == "BATTLE":
            self._handle_battle_click(event)

    def _handle_setup_click(self, event) -> None:
        cell = self.pixel_to_cell("player", event.x, event.y)
        if cell is None or not self.preview_cells:
            return
        board = self.game.player_board
        if not board.can_place_ship(self.preview_cells):
            error = board.find_placement_error(self.preview_cells) or "Нельзя поставить сюда"
            self.status_var.set(f"Ошибка: {error}")
            return
        board.add_ship(self.preview_cells)
        self.placed_cells.update(self.preview_cells)
        self.remaining_sizes.remove(self.current_size)
        self.preview_cells = set()
        if self.remaining_sizes:
            self.current_size = self.remaining_sizes[0]
            self._set_status_setup()
        else:
            self.status_var.set("Флот готов! Нажмите «В бой!»")
            self.btn_start.config(state="normal")
        self.redraw()

    def _auto_setup(self) -> None:
        self.game.player_board.auto_place()
        self.placed_cells = set(self.game.player_board._ship_cells)
        self.remaining_sizes = []
        self.preview_cells = set()
        self.btn_start.config(state="normal")
        self.status_var.set("Флот расставлен автоматически. Нажмите «В бой!»")
        self.redraw()

    # ------------------------------------------------------------------ #
    # Этап боя
    # ------------------------------------------------------------------ #
    def _start_battle(self) -> None:
        self.phase = "BATTLE"
        self.preview_cells = set()
        self.btn_auto.config(state="disabled")
        self.btn_reset.config(state="disabled")
        self.btn_start.config(state="disabled")
        self.status_var.set("Ваш ход: стреляйте по правому полю!")
        self.redraw()

    def _handle_battle_click(self, event) -> None:
        cell = self.pixel_to_cell("computer", event.x, event.y)
        if cell is None:
            return
        try:
            result = self.game.player_shoot(cell)
        except RuntimeError:
            return
        if result == "repeat":
            self.status_var.set("Сюда уже стреляли — выберите другую клетку")
            return
        self.redraw()
        if self.game.winner == self.game.PLAYER:
            self._game_over()
            return
        if result == "kill":
            self.status_var.set("Потопил! Стреляйте ещё.")
        elif result == "hit":
            self.status_var.set("Ранил! Стреляйте ещё.")
        else:
            self.status_var.set("Мимо. Ход противника...")
            self.root.after(450, self._computer_turn)

    def _computer_turn(self) -> None:
        if self.phase != "BATTLE":
            return
        shots = self.game.computer_turn()
        self.redraw()
        if self.game.winner == self.game.COMPUTER:
            self._game_over()
            return
        kills = sum(1 for _, r in shots if r == "kill")
        hits = sum(1 for _, r in shots if r == "hit")
        if kills:
            self.status_var.set(f"Противник потопил ваш корабль! Ваш ход.")
        elif hits:
            self.status_var.set("Противник ранил ваш корабль, но промахнулся следом. Ваш ход.")
        else:
            self.status_var.set("Противник промахнулся. Ваш ход.")

    def _game_over(self) -> None:
        self.phase = "OVER"
        self.redraw()
        if self.game.winner == self.game.PLAYER:
            self.status_var.set("Победа! Весь флот противника уничтожен 🎉")
            messagebox.showinfo("Морской бой", "Поздравляем, вы победили!")
        else:
            self.status_var.set("Поражение. Ваш флот уничтожен.")
            messagebox.showinfo("Морской бой", "Компьютер потопил весь ваш флот. Попробуйте ещё раз!")


def run() -> None:
    root = tk.Tk()
    BattleshipApp(root)
    root.mainloop()
