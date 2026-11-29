"""Assets for the two interactive figures of the project page (run with the common_us environment).

  ~/miniconda3/envs/common_us/bin/python tools/export_interactive.py [bridge] [compare]

bridge  -> static/interactive/bridge/: the record of paper Fig. 1 (validation index 7110, seed 1) refined step by
           step by SonoBridge and by the UNSB baseline of Table III (no anatomical guidance): frames 0..5 = simulated image, states 1..4,
           output. Same models and sampling as figure/scripts/export_bridge_assets.py (the paper's Fig. 1 assets);
           the script checks that the SonoBridge states reproduce figure/assets/c4_state*.png. Overlays: liver
           boundary and visible fine structure from the source labels, and the boundary of the modeled shadow.
compare -> static/interactive/compare/<view>/: the five views of paper Fig. 5 from figure/assets/fig10_liver and
           figure/assets/fig11_kidney (all eight methods, the simulated input, CT, labels, real reference), resized
           to the native acquisition aspect, plus a label-contour overlay.
Writes static/interactive/manifest.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT.parent / "6a899f637b1e6ec99e80b42c"
FIG = PAPER / "figure"
OUT = ROOT / "static/interactive"
VIOLET_L, VIOLET_D, BLUE = (207, 200, 244), (142, 128, 230), (77, 146, 206)


def webp(img, path, quality=90):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="WEBP", quality=quality, method=6)


def contour(mask, width=2):
    edge = mask ^ ndimage.binary_erosion(mask, iterations=1)
    return ndimage.binary_dilation(edge, iterations=width - 1) if width > 1 else edge


def overlay_png(layers, size, path):
    """layers: list of (mask_bool_at_size, rgb, alpha)"""
    w, h = size
    arr = np.zeros((h, w, 4), np.uint8)
    for m, rgb, a in layers:
        arr[m, :3] = rgb
        arr[m, 3] = int(a * 255)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, "RGBA").save(path, optimize=True)


def resize_mask(m, size):
    return np.array(Image.fromarray(m.astype(np.uint8) * 255).resize(size, Image.NEAREST)) > 127


# ----------------------------------------------------------------------------------------------------- bridge
BRIDGE_VIEW = "00091_clear_window_4"     # the view of paper Figs. 5(a) and 7(a) (CT 00091, liver test case)
NATIVE = (240, 200)                      # native canvas of this FR3 saved view (w, h)
SCALE = 2                                # assets at twice the native size; the page shows them at about 1.5x


def bridge():
    """SonoBridge (Full, 480k, the model of Figs. 5 and 7) and the UNSB baseline of Table III refine the same
    simulated image of BRIDGE_VIEW; the input of every generator call is recorded. Frames 0..5 = simulated image,
    states 1..4, output. Inputs and seed as export_fig_ablation_saved_view.py (Fig. 7(a)): the Full output must
    reproduce figure/assets/fig_ablation/control_view/full.png and the UNSB output the Fig. 5(a) UNSB tile."""
    sys.argv = sys.argv[:1]
    sys.path.insert(0, str(FIG / "scripts"))
    import torch
    import torch.nn.functional as tF
    import export_fig_ablation_saved_view as esv
    import generate_liver_ver2_eval as full_eval
    from ct2us_training.unsb import from_unsb_domain

    dev = torch.device("cuda:0")
    z = dict(np.load(esv.SRC / f"{BRIDGE_VIEW}.npz"))
    s, _ = esv.build_sample(z)
    cv = FIG / "assets/fig_ablation/control_view"
    f5 = FIG / "assets/fig10_liver" / BRIDGE_VIEW

    def run(method, ckpt):
        kind, module, model, margs = full_eval.load_generator(method, ckpt, dev)
        calls = []
        h1 = model.model.register_forward_pre_hook(lambda m, args: calls.append(args[0].detach().clone()))
        h2 = model.model.register_forward_hook(lambda m, args, out: calls.append(out.detach().clone()))
        with torch.random.fork_rng(devices=[0]):
            torch.manual_seed(esv.SEED)
            out = full_eval.infer(kind, module, model, margs, method, s, dev)[0]
        h1.remove(); h2.remove()
        assert len(calls) == 10, len(calls)
        g = lambda t: from_unsb_domain(t.clamp(-1, 1)).clamp(0, 1)[0, 0].cpu().numpy()
        assert np.abs(g(calls[-1]) - out).max() < 1e-5, "last generator output is not the returned image"
        del model
        torch.cuda.empty_cache()
        return out, [g(calls[2 * k]) for k in (1, 2, 3, 4)]

    out_sb, st_sb = run("sonobridge_3_4", esv.CK["full"])
    ref = np.array(Image.open(cv / "full.png"), np.int16)
    assert np.abs(np.rint(out_sb * 255).astype(np.int16) - ref).max() <= 1, "Full differs from Fig. 7(a)"
    out_u, st_u = run("unsb", full_eval.SPECS["unsb"][0])
    native = lambda a: tF.interpolate(torch.as_tensor(a)[None, None], size=NATIVE[::-1], mode="bilinear",
                                      align_corners=False)[0, 0].numpy()
    ref = np.array(Image.open(f5 / "07_unsb.png").convert("L"), np.float32)
    err = np.abs(np.clip(native(out_u), 0, 1) * 255 - ref).mean()
    assert err < 1.0, f"UNSB differs from the Fig. 5(a) tile (MAE {err:.2f})"

    W, H = NATIVE[0] * SCALE, NATIVE[1] * SCALE
    ct5 = np.array(Image.open(f5 / "01_ct.png").convert("L"))
    lab5 = np.array(Image.open(f5 / "labelmap_ids.png"))
    sec5 = ndimage.binary_fill_holes(ndimage.binary_closing((ct5 > 0) | (lab5 > 0), iterations=2))
    alpha = np.array(Image.fromarray(sec5.astype(np.uint8) * 255).resize((W, H), Image.BILINEAR), np.float32) / 255
    alpha = ndimage.gaussian_filter(alpha, .6)
    sim = s["image"][0].numpy()

    def tile(img256):
        g = np.array(Image.fromarray((np.clip(img256, 0, 1) * 255 + .5).astype(np.uint8)).resize((W, H), Image.LANCZOS),
                     np.float32)
        return Image.fromarray((g * alpha + .5).astype(np.uint8))

    frames = {"sb": [sim ** .5] + st_sb + [out_sb], "unsb": [sim ** .5] + st_u + [out_u]}
    for old in (OUT / "bridge").glob("*"):
        old.unlink()
    for key, fr in frames.items():
        for k, img in enumerate(fr):
            webp(tile(img), OUT / f"bridge/{key}-{k}.webp")
    lab = s["labelmap"][0].numpy()
    vis = np.load(cv / "visibility.npy").astype(np.float32) > .5
    liver = np.isin(lab, [4, 6])
    fine = (np.array(Image.open(cv / "fine.png")) > 127) & liver & vis
    up = lambda m: np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 127
    sec_hi = alpha > .5
    # liver boundary only where the liver meets other tissue inside the sector (not along the sector edge)
    other = up(~liver & (lab > 0)) & ndimage.binary_erosion(sec_hi, iterations=10)   # labelled neighbours only
    liver_edge = up(liver) & ndimage.binary_dilation(other, iterations=2)
    cc, n = ndimage.label(liver_edge, np.ones((3, 3)))
    if n:                                                  # drop stray fragments of a few pixels
        liver_edge &= np.isin(cc, 1 + np.flatnonzero(ndimage.sum(liver_edge, cc, range(1, n + 1)) >= 40))
    overlay_png([(liver_edge, VIOLET_L, 1.0), (contour(up(fine) & sec_hi, 2), VIOLET_D, 1.0)],
                (W, H), OUT / "bridge/labels.png")
    neg = liver & vis & ~ndimage.binary_dilation(fine, iterations=2)
    stats = {k: [round(float(x[neg].mean() - x[fine].mean()), 4) for x in fr] for k, fr in frames.items()}
    stats = {k: [round(float(sim[neg].mean() - sim[fine].mean()), 4)] + v[1:] for k, v in stats.items()}
    return {"record": {"view": BRIDGE_VIEW, "case": "00091", "seed": esv.SEED, "figures": "5(a), 7(a)"},
            "sonobridge_checkpoint": str(esv.CK["full"]), "unsb_checkpoint": str(full_eval.SPECS["unsb"][0]),
            "size": [W, H], "frames": 6, "vessel_contrast": stats}


# ---------------------------------------------------------------------------------------------------- compare
METHODS = [("12_sonobridge_{mhz}", "SonoBridge"), ("05_cyclegan", "CycleGAN"), ("06_cut", "CUT"), ("07_unsb", "UNSB"),
           ("08_syndiff", "SynDiff"), ("09_stegogan", "StegoGAN"), ("10_santa", "SANTA"), ("11_sasan", "SASAN")]
# liver: the three liver rows of paper Fig. 5 (figure/assets/fig10_liver). kidney: two test-CT views of the kidney
# cache with no contact fill and the kidney fully inside the sector (page only; the clinical reference frames are
# those of the Fig. 5 kidney rows).
LIVER_VIEWS = [("00091_clear_window_4", "Liver · clear acoustic window"),
               ("00039_modeled_shadow", "Liver · modeled shadow"),
               ("00030_challenging_case", "Liver · challenging structure")]
KIDNEY_CACHE = Path("/home/xuesong-li/Research_IFL/CT-MRI2US/CT2US_Training/Outputs/kidney_baselines_ver3/"
                    "_exploratory_29ct_20261031/cases")
KIDNEY_VIEWS = [("00090", 391, "kidney_00090_391", "Kidney · clear acoustic window", "00098_clear_acoustic_window"),
                ("00090", 1452, "kidney_00090_1452", "Kidney · modeled shadow", "00030_modeled_shadow")]
KIDNEY_METHODS = {"SonoBridge": "sonobridge", "CycleGAN": "cyclegan", "CUT": "cut", "UNSB": "unsb", "SynDiff": "syndiff",
                  "StegoGAN": "stegogan", "SANTA": "santa", "SASAN": "sasan"}
SIZE = {"liver": (480, 400), "kidney": (480, 361)}   # 2x the native canvas (liver 240 x 200; kidney 522 x 393 aspect)
PAL = {"well": (242, 246, 250), "organ": (213, 219, 226), "tissue": (228, 232, 237), "violetL": VIOLET_L,
       "violetD": (91, 75, 183), "inkM": (60, 72, 85)}


def to_img(a01, size):
    return Image.fromarray((np.clip(a01, 0, 1) * 255 + .5).astype(np.uint8)).resize(size, Image.LANCZOS)


def sector_alpha(sec, size):
    al = np.array(Image.fromarray(sec.astype(np.uint8) * 255).resize(size, Image.BILINEAR), np.float32) / 255
    return ndimage.gaussian_filter(al, .6)


def masked(img, al):
    return Image.fromarray((np.array(img, np.float32) * al + .5).astype(np.uint8))


def label_tile(lab, sec, organ, fine):
    """paper palette (plot_fig10_liver_comparison.label_tile): target organ light violet, fine structure dark violet"""
    lt = np.empty(lab.shape + (3,), np.uint8)
    lt[:] = 255
    lt[sec] = PAL["well"]
    lt[np.isin(lab, [1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 15])] = PAL["organ"]
    lt[np.isin(lab, [8, 9, 13])] = PAL["tissue"]
    if organ == "liver":
        lt[lab == 4] = PAL["violetL"]
        lt[(lab == 6) | (fine & np.isin(lab, [4, 6]))] = PAL["violetD"]
    else:
        lt[lab == 2] = PAL["violetL"]
        lt[fine & (lab == 2)] = PAL["violetD"]
    lt[lab == 14] = PAL["inkM"]
    lt[~sec] = 255
    return lt


def write_view(key, organ, title, sec, lab, organ_m, fine, ct, sim, outputs, reference):
    size = SIZE[organ]
    out = OUT / "compare" / key
    if out.exists():
        for old in out.glob("*"):
            old.unlink()
    al = sector_alpha(sec, size)
    for name, img in outputs.items():                     # every method shown inside the source imaging sector
        webp(masked(to_img(img, size), al), out / f"{name.lower()}.webp")
    webp(masked(to_img(sim ** .5, size), al), out / "simulated.webp")      # display gamma 0.5, as in the paper
    webp(to_img(np.where(sec, ct, 1.0), size), out / "ct.webp")
    webp(Image.fromarray(label_tile(lab, sec, organ, fine)).resize(size, Image.NEAREST), out / "labels.webp", quality=95)
    webp(Image.open(reference).convert("L").resize((size[0], round(size[0] * 796 / 1063)), Image.LANCZOS),
         out / "reference.webp")
    org_hi, fine_hi = resize_mask(organ_m & sec, size), resize_mask(fine & organ_m & sec, size)
    other = resize_mask(~organ_m, size) & ndimage.binary_erosion(al > .5, iterations=8)
    edge = org_hi & ndimage.binary_dilation(other, iterations=2)
    overlay_png([(edge, VIOLET_L, 1.0), (contour(fine_hi, 2), VIOLET_D, 1.0)], size, out / "labels-overlay.png")
    return {"key": key, "organ": organ, "title": title, "size": list(size), "methods": list(outputs),
            "reference": True}


def compare():
    if (OUT / "compare").exists():
        for d in (OUT / "compare").iterdir():
            for f in d.glob("*"):
                f.unlink()
            d.rmdir()
    views = []
    for key, title in LIVER_VIEWS:
        d = FIG / "assets/fig10_liver" / key
        g = lambda n: np.array(Image.open(d / n).convert("L"), np.float32) / 255
        lab = np.array(Image.open(d / "labelmap_ids.png"))
        ct = g("01_ct.png")
        sec = ndimage.binary_fill_holes(ndimage.binary_closing((ct > 0) | (lab > 0), iterations=2))
        fine = np.array(Image.open(d / "04_fine_structure.png")) > 127          # r328: F, as in Figs. 5 and 7
        outputs = {name: g(fn.format(mhz="3_4MHz") + ".png") for fn, name in METHODS}
        views.append(write_view(key, "liver", title, sec, lab, np.isin(lab, [4, 6]), fine, ct, g("03_simus_3_4MHz.png"),
                                outputs, d / "invivo.png"))
    sys.path.insert(0, str(FIG / "scripts"))
    import prepare_fig10_kidney as P
    for case, i, key, title, ref_key in KIDNEY_VIEWS:
        c = KIDNEY_CACHE / case
        arr = {k: np.asarray(np.load(c / f"{k}.npy", mmap_mode="r")[i, 0]) for k in
               ("image", "ct", "labelmap", "raw_kidney_structure")}
        imgs = np.load(c / "image.npy", mmap_mode="r")
        uni = np.zeros((256, 256), bool)
        for j in np.linspace(0, len(imgs) - 1, 200).astype(int):
            uni |= imgs[j, 0] > 1 / 255
        sec = ndimage.binary_fill_holes(ndimage.binary_closing(uni, iterations=2))
        lab, _ = P.fill_kidney(arr["labelmap"])
        fill = sec & (np.abs(arr["image"] * 255 - 20) <= 2.5)             # simulator contact fill (constant 20)
        cc, n = ndimage.label(fill)
        assert n == 0 or ndimage.sum(fill, cc, range(1, n + 1)).max() < 60, "contact fill in " + key
        outputs = {name: np.asarray(np.load(c / f"generated/{m}/generated_uint8.npy", mmap_mode="r")[i, 0],
                                    np.float32) / 255 for name, m in KIDNEY_METHODS.items()}
        views.append(write_view(key, "kidney", title, sec, lab, lab == 2, arr["raw_kidney_structure"] > 0,
                                np.clip(arr["ct"], 0, 1), np.clip(arr["image"], 0, 1), outputs,
                                FIG / "assets/fig11_kidney" / ref_key / "invivo.png"))
    return views


if __name__ == "__main__":
    parts = sys.argv[1:] or ["bridge", "compare"]
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if "bridge" in parts:
        manifest["bridge"] = bridge()
    if "compare" in parts:
        manifest["compare"] = compare()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=1))
    print(json.dumps({k: (v if k != "compare" else [x["key"] for x in v]) for k, v in manifest.items()}, indent=1))
