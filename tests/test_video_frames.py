import shutil
import subprocess

import pytest
from PIL import Image

from ufcmodel.video import footage, frames as F

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg missing")


def _mk(path, filt, dur):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", filt, "-t", str(dur), "-pix_fmt", "yuv420p", str(path)], check=True)


@pytest.fixture(scope="module")
def vid(tmp_path_factory):
    d = tmp_path_factory.mktemp("v")
    # 20 s moving test pattern, 30 s black (a "break"), 20 s moving pattern
    _mk(d / "a.mp4", "testsrc2=size=320x240:rate=10", 20)
    _mk(d / "b.mp4", "color=c=black:size=320x240:rate=10", 30)
    _mk(d / "c.mp4", "testsrc2=size=320x240:rate=10", 20)
    (d / "l.txt").write_text("".join(f"file '{n}.mp4'\n" for n in "abc"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(d / "l.txt"), "-c", "copy", str(d / "all.mp4")], check=True)
    return d / "all.mp4"


def test_coarse_count_and_timestamps(vid, tmp_path):
    assert abs(F.probe_duration(vid) - 70) < 1
    fr = F.cut_coarse(vid, tmp_path)
    assert 33 <= len(fr) <= 36
    assert all(abs((b.t - a.t) - 2.0) < 1e-6 for a, b in zip(fr, fr[1:]))
    assert 0 < fr[0].t < 2


def test_closeup_rate(vid, tmp_path):
    fr = F.cut_closeup(vid, tmp_path, [(5.0, 7.0), (40.0, 41.0)])
    assert 14 <= len(fr) <= 16
    assert fr[0].t >= 5.0 and fr[-1].t <= 41.2


def test_dead_spans_dropped(vid, tmp_path):
    fr = F.cut_coarse(vid, tmp_path)
    spans = F.find_dead_spans(fr)
    assert len(spans) == 1 and 18 <= spans[0][0] <= 24 and 44 <= spans[0][1] <= 51
    kept = F.drop_spans(fr, spans)
    assert 0 < len(kept) < len(fr) and not any(spans[0][0] <= f.t <= spans[0][1] for f in kept)


def test_grids_are_stamped_and_mapped(vid, tmp_path):
    fr = F.cut_coarse(vid, tmp_path)
    g = F.make_grids(fr, tmp_path / "g", cols=4, rows=3, cell_w=160)
    assert len(g) == -(-len(fr) // 12) and len(g[0]["times"]) == 12
    im = Image.open(g[0]["path"])
    assert im.width == 4 * 160
    # the stamp box is black with yellow text in the top-left of the first cell
    px = im.convert("RGB").crop((0, 0, 60, 16)).getcolors(10000)
    assert any(c[0] > 200 and c[1] > 200 and c[2] < 80 for _, c in px)


def test_process_fight_manifest(vid, tmp_path):
    m = F.process_fight(vid, tmp_path)
    assert m["frames_kept"] < m["frames_cut"] and m["dead_spans"] and m["grids"]


def test_footage_provider(tmp_path):
    assert footage.footage_path("abc", tmp_path) is None
    (tmp_path / "abc.mkv").write_bytes(b"x")
    assert footage.footage_path("abc", tmp_path) == tmp_path / "abc.mkv"
    (tmp_path / "empty.mp4").write_bytes(b"")
    assert footage.footage_path("empty", tmp_path) is None
    assert footage.footage_path("../abc", tmp_path) is None and not footage.has_footage("", tmp_path)
