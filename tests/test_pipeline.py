"""Testy bez uruchamiania koderów."""
import math

import pandas as pd
import pytest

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


@pytest.mark.parametrize("changed", ["output_file", "log_file"])
def test_resume_detects_modified_files(tmp_path, changed):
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
