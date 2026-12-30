"""`salidas-gps`: tells «points came but were not exact enough» from «no points came», without showing where the person went."""
from test_web_app_salida import LAT0, LON0, M_LAT, cuerpo, enviar

from ayudas import listo
from web import cli, outing_report


def _points(accuracy_at, seconds=600, skip=lambda t: False):
    return [[t * 1000, LAT0 + t * 3.0 / M_LAT, LON0, accuracy_at(t), None] for t in range(seconds + 1) if not skip(t)]


def test_points_that_came_but_were_not_exact():
    text = "\n".join(outing_report.lines_of(_points(lambda t: 40.0 if 200 <= t < 400 else 5.0)))
    assert "de 3:19 a 6:40: llegaron 200 puntos poco exactos" in text
    assert "<=20 m: 401" in text and "<=50 m: 601" in text


def test_no_points_came():
    text = "\n".join(outing_report.lines_of(_points(lambda t: 5.0, skip=lambda t: 200 <= t < 400)))
    assert "de 3:19 a 6:40: llegaron 0 puntos poco exactos" in text


def test_empty_or_malformed_points_do_not_fail():
    assert outing_report.lines_of([]) == ["sin puntos"]
    assert outing_report.lines_of([None, [1, 2], ["a", 1, 2, 3]]) == ["sin puntos"]


def test_command_prints_no_place_and_no_person(web_ctx, capsys):
    _, cl = listo(web_ctx)
    assert enviar(cl, cuerpo()).status_code == 200
    assert cli.main(["salidas-gps", "--n", "1"], web_ctx.settings, web_ctx.motor) == 0
    out = capsys.readouterr().out
    assert "puntos=1801" in out
    assert "19.4" not in out and "99.1" not in out and "@" not in out
