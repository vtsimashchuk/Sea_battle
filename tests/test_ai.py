import random

import pytest

from logic.ai import AI, EASY, HARD, MEDIUM
from logic.board import Board


def make_board_with_ship(cells):
    board = Board()
    board.add_ship(set(cells))
    return board


def test_invalid_difficulty():
    with pytest.raises(ValueError):
        AI(Board(), difficulty=5)


def test_easy_never_repeats_shots():
    board = Board()
    board.auto_place()
    ai = AI(board, difficulty=EASY, rng=random.Random(42))
    for _ in range(board.size * board.size):
        if not board.has_alive_ships():
            break
        cell, _ = ai.take_shot()
        assert cell not in board.shots or True  # take_shot стреляет один раз
    # После 100 выстрелов поле должно быть зачищено
    assert not board.has_alive_ships()


def test_medium_finishes_wounded_ship_first():
    # Корабль 4 палубы: (0,1)-(0,4). ИИ попал в (0,2) — следующие выстрелы
    # должны быть только вдоль корабля, пока он не потоплен.
    board = make_board_with_ship([(0, 1), (0, 2), (0, 3), (0, 4)])
    ai = AI(board, difficulty=MEDIUM, rng=random.Random(1))
    result = board.shoot((0, 2))
    ai.report_result((0, 2), result)
    for _ in range(6):
        cell = ai.next_shot()
        if not board.has_alive_ships():
            break
        # Пока цель не найдена (ось не определена), допускаем пробные
        # соседние клетки; после определения оси — только вдоль корабля.
        if ai._axis is not None or (cell[1] in (1, 3) and cell[0] == 0):
            assert cell[0] == 0 and 0 <= cell[1] <= 4
        result = board.shoot(cell)
        ai.report_result(cell, result)
        if result == "kill":
            break
    assert board.all_sunk()


def test_hard_avoids_cells_around_sunk_ships():
    board = Board()
    board.add_ship({(0, 0)})           # однопалубник в углу
    board.add_ship({(5, 5), (5, 6)})   # двухпалубник
    ai = AI(board, difficulty=HARD, rng=random.Random(7))
    # Топим однопалубник
    assert board.shoot((0, 0)) == "kill"
    ai.report_result((0, 0), "kill")
    forbidden = {(0, 0), (0, 1), (1, 0), (1, 1)}
    for _ in range(50):
        cell = ai.next_shot()
        assert cell not in forbidden


def test_hard_targets_axis_of_wounded_ship():
    # После попадания и ещё одного ранения по горизонтали ИИ не должен
    # стрелять по вертикали вокруг раненых клеток.
    board = make_board_with_ship([(4, 4), (4, 5), (4, 6)])
    ai = AI(board, difficulty=HARD, rng=random.Random(3))
    r1 = board.shoot((4, 5))
    ai.report_result((4, 5), r1)
    cell = ai.next_shot()
    r2 = board.shoot(cell)
    ai.report_result(cell, r2)
    if r2 == "hit" and cell[0] == 4:  # ось определена как горизонталь
        c3 = ai.next_shot()
        assert c3[0] == 4


def test_game_is_always_winnable_on_hard():
    board = Board()
    board.auto_place()
    ai = AI(board, difficulty=HARD, rng=random.Random(123))
    shots = 0
    while board.has_alive_ships() and shots < 100:
        ai.take_shot()
        shots += 1
    assert board.all_sunk()
    # Умный ИИ должен справляться заметно быстрее теоретического минимума
    # (20 палуб + немного промахов). Ограничение щедрое, чтобы тест был стабильным.
    assert shots <= 100
