"""
Компьютерный противник для «Морского боя» с тремя уровнями сложности.

Уровень 1 (лёгкий):     стреляет случайно по доступным клеткам.
Уровень 2 (средний):    случайный «залп», после попадания добивает корабль
                        по соседним клеткам, но не ведёт полноценную «треку».
Уровень 3 (сложный):    «добивающий» ИИ:
                        - при попадании определяет ось корабля и стреляет
                          только вдоль неё;
                        - исключает клетки вокруг потопленных кораблей;
                        - на свободном поле стреляет в «самые ценные» клетки
                          (клетки с наибольшим числом возможных положений
                          оставшихся кораблей).
"""

import random
from typing import Dict, List, Optional, Set, Tuple

from logic.board import Board, DEFAULT_SHIP_SIZES

Cell = Tuple[int, int]

EASY, MEDIUM, HARD = 1, 2, 3


class AI:
    """ИИ, стреляющий по доске противника. Доска мутируется через board.shoot()."""

    def __init__(self, board: Board, difficulty: int = MEDIUM,
                 rng: Optional[random.Random] = None):
        if difficulty not in (EASY, MEDIUM, HARD):
            raise ValueError(f"Неизвестный уровень сложности: {difficulty}")
        self.board = board
        self.difficulty = difficulty
        self.rng = rng or random.Random()
        # Состояние «добивания»: список кандидатов рядом с раненым кораблём
        self._target_queue: List[Cell] = []
        # Раненые (но ещё не потопленные) клетки текущего корабля
        self._wounded: Set[Cell] = set()
        # Ось корабля, определённая по двум ранениям: 'row' / 'col' / None
        self._axis: Optional[str] = None
        # Клетки, где точно нет корабля (окрестности потопленных)
        self._excluded: Set[Cell] = set()

    # ------------------------------------------------------------------ #
    # Публичный интерфейс
    # ------------------------------------------------------------------ #
    def next_shot(self) -> Cell:
        """Выбирает следующую клетку для выстрела."""
        if self.difficulty == EASY:
            return self._random_available_cell()

        # На среднем и сложном уровне сначала пробуем добить раненый корабль
        while self._target_queue:
            cell = self._target_queue.pop(0)
            if self._is_available(cell):
                return cell
        # Очередь пуста, но корабль ещё ранен — расширим кандидатов
        # по всем раненым клеткам (защита от «потери» цели).
        if self._wounded:
            for w in list(self._wounded):
                self._on_hit(w)
            while self._target_queue:
                cell = self._target_queue.pop(0)
                if self._is_available(cell):
                    return cell
        # Очередь пуста — начинаем «поисковый» выстрел
        if self.difficulty == MEDIUM:
            return self._random_available_cell()
        return self._smart_search_shot()

    def report_result(self, cell: Cell, result: str) -> None:
        """
        Обновляет внутреннее состояние ИИ после выстрела.
        :param result: 'miss' | 'hit' | 'kill' ('repeat' игнорируется)
        """
        if self.difficulty == EASY:
            return
        if result == "hit":
            self._on_hit(cell)
        elif result == "kill":
            self._on_kill()

    def take_shot(self) -> Tuple[Cell, str]:
        """Вспомогательный метод: выбрать клетку, выстрелить, сообщить результат."""
        cell = self.next_shot()
        result = self.board.shoot(cell)
        self.report_result(cell, result)
        return cell, result

    # ------------------------------------------------------------------ #
    # Внутренняя логика
    # ------------------------------------------------------------------ #
    def _available_cells(self) -> List[Cell]:
        size = self.board.size
        return [(r, c) for r in range(size) for c in range(size)
                if self._is_available((r, c))]

    def _is_available(self, cell: Cell) -> bool:
        return (cell not in self.board.shots
                and cell not in self._excluded)

    def _random_available_cell(self) -> Cell:
        cells = self._available_cells()
        if not cells:
            raise RuntimeError("Нет доступных клеток для выстрела")
        return self.rng.choice(cells)

    # --- Добивание (средний и сложный уровни) -------------------------- #
    def _on_hit(self, cell: Cell) -> None:
        self._wounded.add(cell)
        # Кандидаты — соседи всех раненых клеток текущего корабля
        candidates: List[Cell] = []
        for w in sorted(self._wounded):
            for n in self._alive_neighbours(w):
                if n not in candidates:
                    candidates.append(n)
        # Если ось уже определена — стреляем только вдоль неё
        if self._axis == "row":
            candidates = [n for n in candidates
                          if any(n[0] == w[0] for w in self._wounded)]
        elif self._axis == "col":
            candidates = [n for n in candidates
                          if any(n[1] == w[1] for w in self._wounded)]
        # Пытаемся определить ось по двум ранениям одного корабля
        if self._axis is None and len(self._wounded) >= 2:
            rows = {r for r, _ in self._wounded}
            cols = {c for _, c in self._wounded}
            if len(rows) == 1:
                self._axis = "row"
                candidates = [n for n in candidates if n[0] in rows]
            elif len(cols) == 1:
                self._axis = "col"
                candidates = [n for n in candidates if n[1] in cols]
        if len(candidates) == 1:
            self._target_queue = list(candidates)
        else:
            # Кандидаты на концах предполагаемого корабля приоритетнее середины
            ends = [n for n in candidates
                    if len(self._alive_neighbours(n)) <= 1]
            mids = [n for n in candidates if n not in ends]
            self.rng.shuffle(ends)
            self.rng.shuffle(mids)
            self._target_queue = ends + mids

    def _on_kill(self) -> None:
        self._target_queue = []
        self._wounded = set()
        self._axis = None
        # Все клетки вокруг потопленных кораблей больше не интересны
        self._excluded.update(self.board.halo_of_sunk_ships())

    def _alive_neighbours(self, cell: Cell) -> List[Cell]:
        size = self.board.size
        result = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            n = (cell[0] + dr, cell[1] + dc)
            if 0 <= n[0] < size and 0 <= n[1] < size and self._is_available(n):
                result.append(n)
        return result

    # --- Вероятностный поиск (сложный уровень) -------------------------- #
    def _smart_search_shot(self) -> Cell:
        """
        Клетка с максимальным «весом»: сколько способов разместить
        оставшиеся живые корабли так, чтобы они покрыли эту клетку.
        Простая, но сильная эвристика (аналог алгоритма Hunt/Target).
        """
        remaining_sizes = self._remaining_ship_sizes()
        if not remaining_sizes:
            return self._random_available_cell()
        weights: Dict[Cell, int] = {}
        size = self.board.size
        blocked = self.board.shots | self._excluded
        for ship_size in set(remaining_sizes):
            count = remaining_sizes.count(ship_size)
            for r in range(size):
                for c in range(size):
                    for cells in self._line_positions(r, c, ship_size, size):
                        if any(cell in blocked for cell in cells):
                            continue  # положение невозможно — часть уже простреляна
                        for cell in cells:
                            weights[cell] = weights.get(cell, 0) + count
        candidates = [(weights.get((r, c), 0), (r, c))
                      for r in range(size) for c in range(size)
                      if self._is_available((r, c))]
        if not candidates or max(w for w, _ in candidates) == 0:
            return self._random_available_cell()
        best = max(w for w, _ in candidates)
        winners = [cell for w, cell in candidates if w == best]
        return self.rng.choice(winners)

    @staticmethod
    def _line_positions(r: int, c: int, length: int, size: int):
        """Все горизонтальные/вертикальные отрезки длины `length`, начинающиеся в (r, c)."""
        if c + length <= size:
            yield {(r, c + i) for i in range(length)}
        if r + length <= size:
            yield {(r + i, c) for i in range(length)}

    def _remaining_ship_sizes(self) -> List[int]:
        """Размеры ещё не потопленных кораблей (для стандартного набора)."""
        sunk = [s.size for s in self.board.ships if s.is_sunk()]
        remaining = list(DEFAULT_SHIP_SIZES)
        for s in sunk:
            remaining.remove(s)
        return remaining
