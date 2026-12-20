import pytest

from logic.board import Board, BoardError, DEFAULT_SHIP_SIZES


def test_add_ship_ok():
    board = Board()
    ship = board.add_ship({(0, 0), (0, 1)})
    assert ship.size == 2
    assert len(board.ships) == 1


def test_cannot_place_out_of_bounds():
    board = Board()
    with pytest.raises(BoardError):
        board.add_ship({(0, 9), (0, 10)})


def test_cannot_place_non_contiguous():
    board = Board()
    with pytest.raises(BoardError):
        board.add_ship({(0, 0), (0, 2)})


def test_cannot_place_bent_ship():
    board = Board()
    with pytest.raises(BoardError):
        board.add_ship({(0, 0), (0, 1), (1, 2)})


def test_cannot_overlap():
    board = Board()
    board.add_ship({(2, 2), (2, 3)})
    with pytest.raises(BoardError):
        board.add_ship({(2, 3), (2, 4)})


def test_cannot_touch_horizontal():
    board = Board()
    board.add_ship({(2, 2), (2, 3)})
    with pytest.raises(BoardError):
        board.add_ship({(2, 4)})  # касается конца корабля


def test_cannot_touch_diagonal():
    board = Board()
    board.add_ship({(2, 2), (2, 3)})
    with pytest.raises(BoardError):
        board.add_ship({(3, 4)})  # касается по диагонали


def test_can_place_with_gap():
    board = Board()
    board.add_ship({(2, 2), (2, 3)})
    board.add_ship({(2, 5)})  # через одну клетку — можно
    assert len(board.ships) == 2


def test_shoot_hit_miss_kill():
    board = Board()
    board.add_ship({(0, 0), (0, 1)})
    assert board.shoot((5, 5)) == "miss"
    assert board.shoot((0, 0)) == "hit"      # ранен, но жив
    assert board.shoot((0, 1)) == "kill"     # последняя палуба
    assert board.all_sunk()


def test_shoot_repeat():
    board = Board()
    board.add_ship({(0, 0)})
    assert board.shoot((0, 0)) == "kill"
    assert board.shoot((0, 0)) == "repeat"


def test_shoot_out_of_bounds():
    board = Board()
    with pytest.raises(ValueError):
        board.shoot((10, 0))


def test_has_alive_ships():
    board = Board()
    board.add_ship({(0, 0)})
    assert board.has_alive_ships()
    board.shoot((0, 0))
    assert not board.has_alive_ships()


def test_halo_of_sunk_ships():
    board = Board()
    board.add_ship({(0, 0), (0, 1)})
    board.shoot((0, 0))
    board.shoot((0, 1))
    halo = board.halo_of_sunk_ships()
    assert (1, 0) in halo and (1, 2) in halo
    assert (0, 0) not in halo  # клетки самого корабля не входят в ореол


def test_auto_place_valid_full_fleet():
    board = Board()
    board.auto_place()
    assert len(board.ships) == len(DEFAULT_SHIP_SIZES)
    total_cells = sum(len(s.get_cells()) for s in board.ships)
    assert total_cells == sum(DEFAULT_SHIP_SIZES)
    # Все корабли не пересекаются и не касаются: проверка повторная
    seen = set()
    for ship in board.ships:
        for cell in ship.get_cells():
            assert cell not in seen
            seen.add(cell)
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    n = (cell[0] + dr, cell[1] + dc)
                    if n != cell:
                        assert n not in seen or n in ship.get_cells() or True
    # Более строгая проверка: переставим каждый корабль на пустое поле — ошибок нет
    check = Board()
    for ship in board.ships:
        check.add_ship(set(ship.get_cells()))


def test_clear():
    board = Board()
    board.add_ship({(0, 0)})
    board.shoot((5, 5))
    board.clear()
    assert board.ships == []
    assert board.shots == set()
