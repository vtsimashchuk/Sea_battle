import pytest

from logic.ai import EASY, HARD, MEDIUM
from logic.board import Board
from logic.game import Game


def make_game(difficulty=EASY):
    game = Game(difficulty=difficulty)
    game.player_board.auto_place()
    game.setup_computer()
    return game


def test_player_hit_keeps_turn():
    game = make_game()
    # Найдём клетку корабля компьютера напрямую (тест имеет право знать инварианты)
    target = next(iter(game.computer_board._ship_cells))
    result = game.player_shoot(target)
    assert result in ("hit", "kill")
    assert game.turn == Game.PLAYER


def test_player_miss_passes_turn():
    game = make_game()
    free = [(r, c) for r in range(10) for c in range(10)
            if (r, c) not in game.computer_board._ship_cells][0]
    assert game.player_shoot(free) == "miss"
    assert game.turn == Game.COMPUTER


def test_repeat_shot_does_not_pass_turn():
    game = make_game()
    target = next(iter(game.computer_board._ship_cells))
    game.player_shoot(target)
    assert game.player_shoot(target) == "repeat"
    assert game.turn == Game.PLAYER


def test_shoot_after_game_over_raises():
    game = make_game()
    # Быстро топим весь флот компьютера напрямую через доску
    while game.computer_board.has_alive_ships():
        cell = next(iter(game.computer_board._ship_cells - game.computer_board.shots))
        game.player_shoot(cell)
    assert game.winner == Game.PLAYER
    with pytest.raises(RuntimeError):
        game.player_shoot((0, 0))


def test_full_game_completes():
    for difficulty in (EASY, MEDIUM, HARD):
        game = make_game(difficulty)
        moves = 0
        while game.winner is None and moves < 500:
            if game.turn == Game.PLAYER:
                # «Игрок» стреляет по первой доступной клетке
                cell = next(((r, c) for r in range(10) for c in range(10)
                             if (r, c) not in game.computer_board.shots), None)
                game.player_shoot(cell)
            else:
                game.computer_turn()
            moves += 1
        assert game.winner in (Game.PLAYER, Game.COMPUTER)
