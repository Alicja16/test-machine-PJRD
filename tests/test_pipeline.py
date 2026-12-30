"""Testy jednostkowe oraz test koderów EXE na Windows. Uruchom przez python -m pytest -q tests."""
import math

import pandas as pd
import pytest

import config as cfg
from src import runner
from src.analysis import compare
from src.parser import rgb_psnr


def curve(scale=1.0, shift=0.0):
    return pd.DataFrame({
        "bpp": [scale * x for x in (0.25, 0.5, 1, 2)],
        "psnr": [shift + x for x in (30, 31, 32, 33)],
    })


def test_identical_curves():
    assert compare(curve(), curve(), "psnr") == pytest.approx((0, 0), abs=1e-7)


def test_ten_percent_saving():
    rate, _ = compare(curve(), curve(scale=0.9), "psnr")
    assert rate == pytest.approx(-10)


def test_half_db_gain():
    _, gain = compare(curve(), curve(shift=0.5), "psnr")
    assert gain == pytest.approx(0.5)


def test_disjoint_quality_preserves_bd_psnr():
    rate, gain = compare(curve(), curve(shift=10), "psnr")
    assert math.isnan(rate)
    assert gain == pytest.approx(10)


def test_disjoint_rate_preserves_bd_rate():
    rate, gain = compare(curve(), curve(scale=10), "psnr")
    assert rate == pytest.approx(900)
    assert math.isnan(gain)


@pytest.mark.parametrize("key,index,value", [
    ("bpp", 0, 0), ("bpp", 1, 0.25), ("psnr", 2, 30), ("psnr", 3, math.nan)
])
def test_bad_curve(key, index, value):
    bad = curve()
    bad.loc[index, key] = value
    with pytest.raises(ValueError):
        compare(curve(), bad, "psnr")


def log_data(numbers, size=200):
    lines = [
        f"Frame {number:08d} PSNR[dB]: Y=40 Cb=38 Cr=39 R={p} G={p} B={p} Size[B]=100"
        for number, p in zip(numbers, (30, 40))
    ]
    row = dict(frames=2, output_bytes=size, psnr_R_db=35, psnr_G_db=35, psnr_B_db=35)
    return "\n".join(lines), row


def test_rgb_averages_normalized_errors_before_log():
    expected = -10 * math.log10((0.001 + 0.0001) / 2)
    assert rgb_psnr(*log_data([0, 1])) == pytest.approx(expected)


@pytest.mark.parametrize("numbers", [[0], [0, 0], [0, 2]])
def test_bad_frame_numbers(numbers):
    with pytest.raises(ValueError):
        rgb_psnr(*log_data(numbers))


def test_wrong_stream_size():
    with pytest.raises(ValueError):
        rgb_psnr(*log_data([0, 1], size=201))


def test_incomplete_curve():
    with pytest.raises(ValueError):
        compare(curve().iloc[:3], curve(), "psnr")


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "DATA_DIR", tmp_path)
    monkeypatch.setattr(cfg, "SEQUENCES", {"A": ("A.rgb", 24), "B": ("B.rgb", 60)})
    monkeypatch.setattr(cfg, "SELECTED_SEQUENCES", ["A", "B"])
    monkeypatch.setattr(cfg, "WIDTH", 2)
    monkeypatch.setattr(cfg, "HEIGHT", 2)
    monkeypatch.setattr(cfg, "START_FRAME", 0)
    monkeypatch.setattr(cfg, "NUMBER_OF_FRAMES", None)
    exe = tmp_path / "test.exe"
    exe.touch()
    monkeypatch.setattr(cfg, "ENCODERS", {"BASE": exe, "RGB-4adfc71": exe})
    (tmp_path / "A.rgb").write_bytes(bytes(240 * 12))
    (tmp_path / "B.rgb").write_bytes(bytes(600 * 12))
    return tmp_path


def test_auto_and_flags(inputs):
    jobs = runner.build_jobs(inputs, False)
    assert {j.file_name: j.frames for j in jobs} == {"A.rgb": 240, "B.rgb": 600}
    for j in jobs:
        assert "-nf" not in j.command
        for flag in ("-oqc", "-lem"):
            assert flag in j.command


def test_pilot_and_limit(inputs, monkeypatch):
    assert all(j.frames == 3 and "-nf" in j.command for j in runner.build_jobs(inputs, True))
    monkeypatch.setattr(cfg, "START_FRAME", 10)
    assert runner.build_jobs(inputs, False)[0].frames == 230
    monkeypatch.setattr(cfg, "NUMBER_OF_FRAMES", 20)
    job = runner.build_jobs(inputs, False)[0]
    assert job.frames == 20 and job.command[job.command.index("-nf") + 1] == "20"


def test_invalid_raw(inputs):
    (inputs / "B.rgb").write_bytes(bytes(13))
    with pytest.raises(ValueError):
        runner.build_jobs(inputs, False)


@pytest.mark.parametrize("changed", ["output_file", "log_file"])
def test_resume_detects_modified_files(tmp_path, changed, inputs):
    job = runner.build_jobs(tmp_path, True)[0]
    job.test_dir.mkdir(parents=True, exist_ok=True)
    job.output_file.write_bytes(b"stream")
    job.log_file.write_bytes(b"log")
    runner.save_json(job.test_dir / "job.json", dict(
        verified=True, sha256="abc", command=job.command, encoder=job.codec_name,
        sequence=job.file_name, quality=job.quality, cf=job.chroma_sub,
        log_sha256=runner.file_hash(job.log_file),
        stream_sha256=runner.file_hash(job.output_file), discarded=False,
    ))
    assert runner.completed(job, "abc")
    assert not runner.completed(job, "different")
    getattr(job, changed).write_bytes(b"changed")
    assert not runner.completed(job, "abc")


def test_windows_release(tmp_path, monkeypatch):
    """Cztery klatki do końca pliku oraz zgodność starszych opcji RGB."""
    import sys
    from dataclasses import replace
    if sys.platform != "win32":
        pytest.skip("Test plików EXE dla Windows")
    filename = "Sample_128x96_24_8bit_444.rgb"
    data = bytes((x*5 + y*3 + f*17 + c*49 + x*y % 67) % 256
                 for f in range(4) for c in range(3) for y in range(96) for x in range(128))
    (tmp_path / filename).write_bytes(data)
    for key, value in dict(DATA_DIR=tmp_path, WIDTH=128, HEIGHT=96, START_FRAME=0,
                           NUMBER_OF_FRAMES=None, QUALITIES=[70], SELECTED_SEQUENCES=["Sample"],
                           SEQUENCES={"Sample": (filename, 24)}).items():
        monkeypatch.setattr(cfg, key, value)

    for job in runner.build_jobs(tmp_path / "normal", False):
        digest = runner.file_hash(cfg.ENCODERS[job.codec_name])
        assert job.frames == 4 and "-nf" not in job.command
        assert runner.run_job(job, digest), job.log_file
        if job.codec_name != "RGB-4adfc71":
            continue
        command = list(job.command)
        for flag in ("-oqc", "-lem", "-imp", "-dcm"):
            if flag in command:
                i = command.index(flag)
                del command[i:i+2]
        folder = tmp_path / "plain" / job.chroma_sub
        output = folder / "out.mjpeg"
        command[command.index("-o") + 1] = str(output)
        plain = replace(job, test_dir=folder, log_file=folder / "log.txt",
                        output_file=output, command=tuple(command))
        assert runner.run_job(plain, digest), plain.log_file
        assert output.read_bytes() == job.output_file.read_bytes()
