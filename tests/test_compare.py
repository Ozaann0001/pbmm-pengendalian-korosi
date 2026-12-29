import pytest

from pbmm.corrosion.compare import rank


def meta(name, heavy, mean, test="a"):
    return {"version": name, "data_source": "pbmm", "data_uji": test, "uji": {"f1_kerusakan": mean, "per_kelas": {"karat_berat": {"f1": heavy}}}}


def test_model_dipilih_dari_karat_berat():
    assert [r["model"] for r in rank([meta("deeplab", 0.7, 0.9), meta("unet", 0.8, 0.6)])] == ["unet", "deeplab"]


def test_foto_uji_harus_sama():
    with pytest.raises(ValueError, match="foto yang berbeda"):
        rank([meta("a", 1, 1), meta("b", 1, 1, "lain")])


def test_unet_punya_bentuk_output_yang_sama():
    torch = pytest.importorskip("torch")
    from pbmm.corrosion.unet import UNet

    for size in (128, 96):
        assert UNet(4, "resnet18", pretrained=False).eval()(torch.zeros(1, 3, size, size)).shape == (1, 4, size, size)
