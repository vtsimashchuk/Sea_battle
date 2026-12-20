import random
from typing import List, Optional, Set, Tuple

from logic.ship import Ship

Cell = Tuple[int, int]  # Тип-синоним: клетка — это пара (строка, столбец)

# Стандартный набор кораблей для поля 10x10: один 4-палубник, два 3-палубника,
# три 2-палубника и четыре 1-палубника.
DEFAULT_SHIP_SIZES = [4, 3, 3, 2, 2, 2, 1, 1, 1, 1]


class BoardError(Exception):
    """Ошибка при расстановке кораблей (пересечение, касание, выход за поле)."""


class Board:
    """
    Игровое поле «Морской бой».

    Хранит корабли, знает какие клетки обстреляны и умеет валидировать
    расстановку по стандартным правилам (корабли не пересекаются и не касаются,
    в том числе по диагонали).
    """

    def __init__(self, size: int = 10):
        self.size = size
        self.ships: List[Ship] = []
        # Клетки, принадлежащие кораблям (для быстрой проверки попадания)
        self._ship_cells: Set[Cell] = set()
        # Все выстрелы по этому полю: попадание + промах
        self.shots: Set[Cell] = set()

    # ------------------------------------------------------------------ #
    # Расстановка
    # ------------------------------------------------------------------ #
    def can_place_ship(self, cells: Set[Cell]) -> bool:
        """Можно ли поставить корабль на данные клетки по правилам игры."""
        return self.find_placement_error(cells) is None

    def find_placement_error(self, cells: Set[Cell]) -> Optional[str]:
        """
        Возвращает человекочитаемое описание проблемы или None, если всё ок.
        Разделено на отдельные проверки, чтобы UI мог подсвечивать ошибки.
        """
        if not cells:
            return "Пустой список клеток"
        for r, c in cells:
            if not (0 <= r < self.size and 0 <= c < self.size):
                return "Корабль выходит за пределы поля"
        if len(cells) > 1:
            rows = {r for r, _ in cells}
            cols = {c for _, c in cells}
            # Корабль должен быть прямым: одна строка ИЛИ один столбец,
            # и занимать ровно len(cells) подряд идущих клеток.
            if len(rows) == 1:
                ordered = sorted(c for _, c in cells)
                if ordered != list(range(ordered[0], ordered[0] + len(ordered))):
                    return "Палубы должны идти подряд"
            elif len(cols) == 1:
                ordered = sorted(r for r, _ in cells)
                if ordered != list(range(ordered[0], ordered[0] + len(ordered))):
                    return "Палубы должны идти подряд"
            else:
                return "Корабль должен быть прямым (по горизонтали или вертикали)"
        for cell in cells:
            # Пересечение с уже стоящим кораблём
            if cell in self._ship_cells:
                return "Корабль пересекается с другим кораблём"
            # Касание (в т.ч. по диагонали)
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    neighbour = (cell[0] + dr, cell[1] + dc)
                    if neighbour in self._ship_cells:
                        return "Корабли не должны касаться друг друга"
        return None

    def add_ship(self, cells: Set[Cell]) -> Ship:
        """Ставит корабль; бросает BoardError, если placement недопустим."""
        error = self.find_placement_error(cells)
        if error is not None:
            raise BoardError(error)
        ship = Ship(cells, len(cells))
        self.ships.append(ship)
        self._ship_cells.update(cells)
        return ship

    def clear(self) -> None:
        """Убирает все корабли и выстрелы (для рестарта партии)."""
        self.ships = []
        self._ship_cells = set()
        self.shots = set()

    def auto_place(self, ship_sizes: Optional[List[int]] = None,
                   rng: Optional[random.Random] = None) -> None:
        """Случайная расстановка кораблей по стандартным правилам."""
        sizes = ship_sizes if ship_sizes is not None else DEFAULT_SHIP_SIZES
        rng = rng or random.Random()
        self.clear()
        for size in sorted(sizes, reverse=True):
            placed = False
            for _ in range(1000):  # защита от бесконечного цикла
                r = rng.randrange(self.size)
                c = rng.randrange(self.size)
                horizontal = rng.random() < 0.5
                if horizontal:
                    if c + size > self.size:
                        continue
                    cells = {(r, c + i) for i in range(size)}
                else:
                    if r + size > self.size:
                        continue
                    cells = {(r + i, c) for i in range(size)}
                if self.can_place_ship(cells):
                    self.add_ship(cells)
                    placed = True
                    break
            if not placed:
                # Теоретически для поля 10x10 и стандартного набора недостижимо,
                # но на всякий случай начинаем расстановку заново.
                return self.auto_place(sizes, rng)

    def has_alive_ships(self) -> bool:
        """Остались ли на поле живые корабли."""
        return any(not ship.is_sunk() for ship in self.ships)

    def all_sunk(self) -> bool:
        """Все ли корабли расставлены и уничтожены (условие победы стреляющего)."""
        return bool(self.ships) and not self.has_alive_ships()

    # ------------------------------------------------------------------ #
    # Обстрел
    # ------------------------------------------------------------------ #
    def shoot(self, cell: Cell) -> str:
        """
        Выстрел по клетке.
        :return: 'repeat' — уже стреляли сюда,
                 'miss'   — мимо,
                 'hit'    — ранение (корабль ещё жив),
                 'kill'   — потопление (последняя палуба корабля).
        """
        if not (0 <= cell[0] < self.size and 0 <= cell[1] < self.size):
            raise ValueError(f"Выстрел вне поля: {cell}")
        if cell in self.shots:
            return "repeat"
        self.shots.add(cell)
        for ship in self.ships:
            if ship.register_hit(cell):
                return "kill" if ship.is_sunk() else "hit"
        return "miss"

    # ------------------------------------------------------------------ #
    # Вспомогательные методы для UI / ИИ
    # ------------------------------------------------------------------ #
    def sunk_cells(self) -> Set[Cell]:
        """Клетки всех потопленных кораблей."""
        result: Set[Cell] = set()
        for ship in self.ships:
            if ship.is_sunk():
                result.update(ship.get_cells())
        return result

    def halo_of_sunk_ships(self) -> Set[Cell]:
        """
        Клетки вокруг потопленных кораблей. Их нельзя ни занимать,
        ни тратить на выстрелы — удобный способ «обвести» убитый корабль.
        """
        halo: Set[Cell] = set()
        for cell in self.sunk_cells():
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    n = (cell[0] + dr, cell[1] + dc)
                    if (0 <= n[0] < self.size and 0 <= n[1] < self.size
                            and n not in self._ship_cells):
                        halo.add(n)
        return halo
