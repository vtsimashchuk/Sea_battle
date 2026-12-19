from typing import Set, Tuple

Cell = Tuple[int, int]  # Тип-синоним: клетка — это пара (строка, столбец)

class Ship:
    """
    Корабль в игре «Морской бой».
    Хранит свои координаты и состояние палуб.
    """

    def __init__(self, cells: Set[Cell], size: int):
        """
        :param cells: множество координат всех палуб корабля, например {(0,0), (0,1), (0,2)}
        :param size: количество палуб (1-4)
        """
        self.cells = cells
        self.size = size
        # Палубы, которые ещё не подбиты. Изначально все живы.
        self.alive_cells: Set[Cell] = set(cells)

    def register_hit(self, cell: Cell) -> bool:
        """
        Регистрирует попадание в клетку.
        :return: True, если это было попадание (клетка принадлежала кораблю и не была подбита ранее),
                 False, если мимо или уже подбито.
        """
        if cell in self.alive_cells:
            self.alive_cells.remove(cell)
            return True
        return False

    def is_sunk(self) -> bool:
        """Возвращает True, если корабль полностью уничтожен."""
        return len(self.alive_cells) == 0

    def get_cells(self) -> Set[Cell]:
        """Вспомогательный метод: возвращает все клетки корабля (даже подбитые)."""
        return self.cells
