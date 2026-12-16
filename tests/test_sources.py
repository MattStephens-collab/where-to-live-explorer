"""Checks on the HUD and BEA converters, using small made-up input files.
(These fixtures only test the code; no fixture value is shown on the site.)"""
import io
import zipfile

import pandas as pd
import pytest

from pipeline import bea, hud


def test_hud_weights_counties_by_population(tmp_path, monkeypatch):
    rows = pd.DataFrame({
        "metro": ["1", "1", "0"],
        "hud_area_code": ["METRO11111M11111", "METRO11111M11111", "NCNTY0000"],
        "pop2023": ["300", "100", "50"],
        **{f"fmr_{i}": ["1000", "2000", "9999"] for i in range(5)},
    })
    xlsx = tmp_path / "fmr.xlsx"
    rows.to_excel(xlsx, index=False)
    monkeypatch.setattr(hud, "HUD_DIR", tmp_path / "out")
    monkeypatch.setattr(hud, "ROOT", tmp_path)
    hud.build_compact_file(xlsx, 2099)
    out = pd.read_csv(tmp_path / "out" / "fmr_metro_2099.csv", dtype={"cbsa_code": str})
    assert list(out["cbsa_code"]) == ["11111"]          # non-metro rows dropped
    assert out["fmr_1"].iloc[0] == 1250                  # (1000*300 + 2000*100) / 400


def test_bea_keeps_latest_year_and_all_parts(tmp_path, monkeypatch):
    lines = ["GeoFIPS,GeoName,Region,TableName,LineCode,IndustryClassification,Description,Unit,2023,2024"]
    for code in ["00000", "11111"]:
        for line in range(1, 6):
            lines.append(f' "{code}","Place", ,MARPP,{line},"...","x","Index",{100 + line},{110 + line}')
    lines.append('"Note: footnote row",,,,,,,,,')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("MARPP_MSA_2008_2024.csv", "\n".join(lines))
    monkeypatch.setattr(bea, "BEA_DIR", tmp_path)
    monkeypatch.setattr(bea, "ROOT", tmp_path)
    bea.build_compact_file(buf.getvalue())
    out = pd.read_csv(tmp_path / "rpp_metro_2024.csv", dtype={"cbsa_code": str})
    assert list(out["cbsa_code"]) == ["11111"]           # U.S. total dropped
    assert out.iloc[0]["rpp_all"] == pytest.approx(111)
    assert out.iloc[0]["rpp_other"] == pytest.approx(115)
