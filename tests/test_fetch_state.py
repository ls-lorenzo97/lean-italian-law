import zipfile

import fetch_state as fs


def _zip(path, names):
    with zipfile.ZipFile(path, "w") as z:
        for n in names:
            z.writestr(n, "<x/>")


def test_the_acts_a_zip_holds_are_its_xml_files(tmp_path):
    # one file for each act; a folder can hold several: ten royal decrees of 27 December 1871 are all
    # numbered 639 and share the folder "REGIO DECRETO_18711227_639", each with its own file
    p = tmp_path / "w.zip"
    _zip(p, ["LEGGE_19981223_453/a.xml", "REGIO DECRETO_18711227_639/071U0639.xml",
             "REGIO DECRETO_18711227_639/071U8002.XML", "REGIO DECRETO_18711227_639/", "readme.txt"])
    assert fs.delivered(str(p)) == 3


def test_a_window_that_delivers_fewer_acts_than_the_server_counts_is_listed(tmp_path, monkeypatch):
    # the export of 1998 counts 522 acts and delivers 521 files: legge 23 dicembre 1998, n. 454 is not in it
    monkeypatch.setattr(fs, "RAW", str(tmp_path))
    (tmp_path / "V").mkdir()
    _zip(tmp_path / "V" / "1998-01-01_1998-12-31.zip", ["LEGGE_19981223_453/a.xml"])
    _zip(tmp_path / "V" / "1999-01-01_1999-12-31.zip", ["LEGGE_19990101_1/a.xml"])
    m = {"windows": {"1998-01-01_1998-12-31": {"acts": 2}, "1999-01-01_1999-12-31": {"acts": 1},
                     "1860-01-01_1860-12-31": {"acts": 0}, "1997-01-01_1997-12-31": {"acts": 3}}}
    assert fs.shortfalls(m) == [("1998-01-01_1998-12-31", 2, 1)]  # 1997 is not on disk: nothing to compare
