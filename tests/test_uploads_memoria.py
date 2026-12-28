"""Uploads that are small as files but huge once opened are refused, and big honest photos are handled cheaply."""
import io
import zipfile

import pytest
from PIL import Image

from web import fotos_chat, inbody_lectura, perfil, photo_limits


def _png(mode, size, color=0):
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, "PNG")
    return out.getvalue()


def _file(mode, size, kind):
    out = io.BytesIO()
    Image.new(mode, size).save(out, kind)
    return out.getvalue()


@pytest.mark.parametrize("mode, size, kind", [("RGBA", (5000, 5000), "WEBP"), ("RGBA", (5000, 5000), "PNG"), ("RGB", (3100, 3100), "PNG"),
                                              ("RGB", (20000, 1000), "JPEG")])   # the last one is too narrow for a JPEG to open reduced
def test_a_tiny_file_with_a_huge_canvas_is_refused_in_both_uploads_before_decoding(monkeypatch, mode, size, kind):
    """One 46 KB WebP of 5000x5000 took 570 MB: more than the whole server."""
    data = _file(mode, size, kind)
    assert len(data) < 1_000_000
    monkeypatch.setattr(photo_limits, "DECODING", None)   # reaching the decode would fail differently in the chat
    with pytest.raises(fotos_chat.FotoInvalida) as error:
        fotos_chat.recodificar(data)
    assert error.value.args[0] == "foto_grande"
    monkeypatch.undo()
    if kind != "JPEG":   # the profile photo is small: a JPEG opens even more reduced there
        with pytest.raises(perfil.FotoInvalida) as error:
            perfil.procesar_foto(data)
        assert error.value.args[0] == "perfil.err_grande"


def test_honest_big_photos_still_go_in_both_uploads():
    for data in (_file("RGB", (8064, 6048), "JPEG"), _file("RGBA", (2732, 2048), "PNG"), _file("RGB", (1440, 3200), "WEBP")):
        assert max(fotos_chat.recodificar(data)[1:]) == fotos_chat.LADO
        assert Image.open(io.BytesIO(perfil.procesar_foto(data))).size == (perfil.LADO, perfil.LADO)


def test_chat_photo_keeps_orientation_alpha_and_palette_after_the_cheap_path():
    # EXIF orientation 6 (rotate): a 400x200 file shows as 200x400.
    exif = Image.Exif()
    exif[0x0112] = 6
    out = io.BytesIO()
    Image.new("RGB", (400, 200), (10, 200, 10)).save(out, "JPEG", exif=exif.tobytes())
    _, width, height = fotos_chat.recodificar(out.getvalue())
    assert (width, height) == (200, 400)
    # Bigger than LADO: reduced to fit, proportions kept.
    _, width, height = fotos_chat.recodificar(_png("RGB", (4000, 2000), (9, 9, 9)))
    assert (width, height) == (fotos_chat.LADO, fotos_chat.LADO // 2)
    # Transparent pixels (RGBA and palette) end up white, not black.
    for data in (_png("RGBA", (40, 20), (0, 0, 255, 0)), _palette_png_with_transparency()):
        jpeg, _, _ = fotos_chat.recodificar(data)
        assert min(Image.open(io.BytesIO(jpeg)).convert("RGB").getpixel((5, 5))) > 240


def _palette_png_with_transparency():
    im = Image.new("P", (40, 20), 0)
    im.putpalette([0, 0, 255] + [0] * 765)
    out = io.BytesIO()
    im.save(out, "PNG", transparency=0)
    return out.getvalue()


def _xlsx_with(member_bytes: int) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<workbook/>")
        z.writestr("xl/worksheets/sheet1.xml", b" " * member_bytes)
    return out.getvalue()


def test_spreadsheet_that_inflates_past_the_budget_is_not_accepted():
    bomb = _xlsx_with(inbody_lectura.MAX_XLSX_INFLADO + 1)
    assert len(bomb) < 200_000   # tiny as a file
    assert inbody_lectura.detectar_tipo(bomb) is None
    assert inbody_lectura.detectar_tipo(_xlsx_with(1000)) == "xlsx"


def test_spreadsheet_rows_are_read_up_to_a_cap():
    from openpyxl import Workbook
    book = Workbook(write_only=True)
    sheet = book.create_sheet()
    for i in range(inbody_lectura.MAX_FILAS_HOJA + 50):
        sheet.append([i, "x"])
    out = io.BytesIO()
    book.save(out)
    assert len(inbody_lectura.leer_excel(out.getvalue())) == inbody_lectura.MAX_FILAS_HOJA
    assert len(inbody_lectura._filas_excel_tabla(out.getvalue())) == inbody_lectura.MAX_FILAS_HOJA
