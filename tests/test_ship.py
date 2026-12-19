import pytest
from logic.ship import Ship

def test_ship_creation():
    cells = {(0, 0), (0, 1), (0, 2)}
    ship = Ship(cells, 3)
    assert ship.size == 3
    assert len(ship.get_cells()) == 3

def test_hit_on_alive_cell():
    ship = Ship({(0, 0)}, 1)
    result = ship.register_hit((0, 0))
    assert result is True
    assert ship.is_sunk() is True

def test_miss_on_empty_cell():
    ship = Ship({(0, 0)}, 1)
    # Стреляем мимо
    result = ship.register_hit((1, 1))
    assert result is False
    assert not ship.is_sunk()

def test_double_hit():
    ship = Ship({(0, 0)}, 1)
    ship.register_hit((0, 0))  # Первый раз попал
    result_second = ship.register_hit((0, 0))  # Второй раз в ту же клетку
    assert result_second is False  # Повторное попадание не считается новым успехом
    assert ship.is_sunk() is True

def test_multi_deck_ship():
    # Корабль на 3 палубы: (0,0), (0,1), (0,2)
    cells = {(0, 0), (0, 1), (0, 2)}
    ship = Ship(cells, 3)

    # Подбиваем две палубы
    ship.register_hit((0, 0))
    ship.register_hit((0, 2))
    assert not ship.is_sunk()  # Корабль ещё жив

    # Подбиваем третью
    ship.register_hit((0, 1))
    assert ship.is_sunk()      # Теперь утонул
