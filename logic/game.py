"""
Контроллер партии: связывает доску игрока, доску компьютера и ИИ.
Не знает ничего про tkinter — его легко тестировать.
"""

from typing import Optional, Tuple

from logic.ai import AI, MEDIUM
from logic.board import Board

CELLS_PER_SHIP = 20  # всего палуб у флота (для статистики)


class Game:
    """Одна партия «игрок против компьютера»."""

    PLAYER = "player"
    COMPUTER = "computer"

    def __init__(self, difficulty: int = MEDIUM, board_size: int = 10):
        self.board_size = board_size
        self.player_board = Board(board_size)     # корабли игрока, стреляет компьютер
        self.computer_board = Board(board_size)   # корабли компьютера, стреляет игрок
        self.ai = AI(self.player_board, difficulty=difficulty)
        self.turn: str = self.PLAYER
        self.winner: Optional[str] = None

    # ------------------------------------------------------------------ #
    def setup_computer(self) -> None:
        """Компьютер расставляет свои корабли случайно."""
        self.computer_board.auto_place()

    def player_shoot(self, cell: Tuple[int, int]) -> str:
        """
        Ход игрока. Возвращает результат выстрела ('hit'/'miss'/'kill'/'repeat').
        При попадании ход остаётся у игрока (классические правила),
        при промахе переходит к компьютеру.
        """
        if self.winner is not None:
            raise RuntimeError("Партия уже завершена")
        if self.turn != self.PLAYER:
            raise RuntimeError("Сейчас не ход игрока")
        result = self.computer_board.shoot(cell)
        if result == "repeat":
            return result
        if self.computer_board.all_sunk():
            self.winner = self.PLAYER
            return result
        if result == "miss":
            self.turn = self.COMPUTER
        return result

    def computer_shoot_once(self) -> Tuple[Tuple[int, int], str]:
        """Один выстрел компьютера. Возвращает (клетка, результат)."""
        if self.winner is not None:
            raise RuntimeError("Партия уже завершена")
        cell, result = self.ai.take_shot()
        if self.player_board.all_sunk():
            self.winner = self.COMPUTER
        elif result == "miss":
            self.turn = self.PLAYER
        return cell, result

    def computer_turn(self) -> list:
        """
        Компьютер ходит до промаха (как и игрок).
        Возвращает список всех выстрелов хода: [(cell, result), ...].
        """
        shots = []
        while self.turn == self.COMPUTER and self.winner is None:
            shots.append(self.computer_shoot_once())
        return shots

    # ------------------------------------------------------------------ #
    @property
    def player_alive_ships(self) -> int:
        return sum(1 for s in self.player_board.ships if not s.is_sunk())

    @property
    def computer_alive_ships(self) -> int:
        return sum(1 for s in self.computer_board.ships if not s.is_sunk())
