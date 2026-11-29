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
# Display geometry: the 256 x 256 model grid (and the 200 x 240 SonoGym canvases of Fig. 5) spans the bounding box of
# the imaging fan (curvilinear probe, radius 46 mm, 70 degrees), so the physical aspect is that of the fan, as in the
# interactive demo and the video: liver 180 mm depth -> 1.377, kidney 160 mm -> 1.404.
def fan_aspect(depth_mm, radius=46.0, half=np.deg2rad(35)):
    far = radius + depth_mm
    return 2 * far * np.sin(half) / (far - radius * np.cos(half))


ASPECT = {"liver": fan_aspect(180), "kidney": fan_aspect(160)}
DISPLAY_W = 480                                   # asset width (shown at about 340 px)
BRIDGE_POSITION = 140                             # liver test view of paper Fig. 6(a) (CT 00002)
TRAIN = Path("/home/xuesong-li/Research_IFL/CT-MRI2US/CT2US_Training")
EVAL = TRAIN / "Outputs/from 21.10.26/comparision_liver/_evaluation_all_3_4"


def clean(mask, min_px=40):
    """display only: drop islands and fill holes smaller than min_px (label noise of the resampled labelmap)"""
    cc, n = ndimage.label(mask)
    if n:
        mask = np.isin(cc, 1 + np.flatnonzero(ndimage.sum(mask, cc, range(1, n + 1)) >= min_px))
    holes, n = ndimage.label(~mask)
    if n:
        small = 1 + np.flatnonzero(ndimage.sum(~mask, holes, range(1, n + 1)) < min_px)
        mask = mask | np.isin(holes, small)
    return mask


def shadow_overlay(vis, sec, size, path, erode=5):
    """modeled shadow (V < 0.5 inside the sector): light tint and blue boundary"""
    sec_hi = resize_mask(sec, size)
    v = np.array(Image.fromarray((np.clip(1 - vis, 0, 1) * sec * 255).astype(np.uint8)).resize(size, Image.BILINEAR),
                 np.float32)
    sh = (ndimage.gaussian_filter(v, 2.5) > 127) & sec_hi
    sh = ndimage.binary_opening(sh, iterations=7)       # drops slivers along the fan edge (canvas border)
    sh = clean(sh, 400)
    overlay_png([(sh, (150, 190, 228), .22), (contour(sh, 3) & ndimage.binary_erosion(sec_hi, iterations=erode), BLUE, .95)],
                size, path)


def size_of(organ):
    return DISPLAY_W, round(DISPLAY_W / ASPECT[organ])


def bridge():
    """SonoBridge (Full, 480k) and the UNSB baseline of Table III refine the same simulated image of the liver test
    view of Fig. 6(a); the input of every generator call is recorded. Frames 0..5 = simulated image, states 1..4,
    output. Dataset, seed (1042 + dataset index) and models as the test evaluation (generate_liver_ver2_eval.py); both
    outputs must reproduce the cached test outputs used in Tables III and Fig. 6."""
    sys.argv = sys.argv[:1]
    sys.path.insert(0, str(TRAIN / "src"))
    sys.path.insert(0, str(TRAIN / "scripts/eval_deploy"))
    sys.path.insert(0, str(FIG / "scripts"))
    import torch
    import generate_liver_ver2_eval as ev
    from ct2us_training.data import SimPseudoUSDataset
    from ct2us_training.unsb import from_unsb_domain
    from ct2us_training.shadow_masks import compute_shadow_masks, ShadowMaskConfig
    from corr_common import ct_slice

    dev = torch.device("cuda:0")
    sel = json.loads(ev.SELECTED.read_text())
    row = sel["selected"][BRIDGE_POSITION]
    di = row["dataset_index"]
    ds = SimPseudoUSDataset(TRAIN / sel["manifest"], "test", image_size=(256, 256), include_conditioning=True,
                            include_vessel_support=True, require_vessel_support=True, frequency_mhz=3.4)
    s = ds[di]

    def run(method):
        ckpt = ev.SPECS[method][0]
        kind, module, model, margs = ev.load_generator(method, ckpt, dev)
        calls = []
        h1 = model.model.register_forward_pre_hook(lambda m, args: calls.append(args[0].detach().clone()))
        h2 = model.model.register_forward_hook(lambda m, args, out: calls.append(out.detach().clone()))
        torch.manual_seed(1042 + di)
        out = ev.infer(kind, module, model, margs, method, s, dev)[0]
        h1.remove(); h2.remove()
        assert len(calls) == 10, len(calls)
        g = lambda t: from_unsb_domain(t.clamp(-1, 1)).clamp(0, 1)[0, 0].cpu().numpy()
        assert np.abs(g(calls[-1]) - out).max() < 1e-5, "last generator output is not the returned image"
        cached = np.load(EVAL / f"generated/{method}/generated.npy", mmap_mode="r")[BRIDGE_POSITION, 0]
        assert np.abs(out - cached).max() < 2e-3, f"{method} differs from the cached test output"
        del model
        torch.cuda.empty_cache()
        return out, [g(calls[2 * k]) for k in (1, 2, 3, 4)], str(ckpt)

    out_sb, st_sb, ck_sb = run("sonobridge_3_4")
    out_u, st_u, ck_u = run("unsb")

    W, H = size_of("liver")
    sim = s["image"][0].numpy()
    lab = s["labelmap"][0].numpy()
    sh = compute_shadow_masks(s["image"][None], s["labelmap"][None], config=ShadowMaskConfig())
    vis = sh["visible"][0, 0].numpy()
    sec = sh["valid_sector"][0, 0].numpy() > .5
    alpha = sector_alpha(sec, (W, H))
    to_hi = lambda a: np.array(Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((W, H), Image.LANCZOS),
                               np.float32)
    frames = {"sb": [sim ** .5] + st_sb + [out_sb], "unsb": [sim ** .5] + st_u + [out_u]}
    for old in (OUT / "bridge").glob("*"):
        old.unlink()
    for key, fr in frames.items():
        for k, img in enumerate(fr):
            webp(Image.fromarray((to_hi(img) * alpha + .5).astype(np.uint8)), OUT / f"bridge/{key}-{k}.webp")
    # inputs: CT slice of the record (native 393 x 522) and the labels (paper palette), white outside the sector
    ct = np.array(Image.fromarray((ct_slice(BRIDGE_POSITION) * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS),
                  np.float32) / 255
    webp(Image.fromarray(((ct * alpha + (1 - alpha)) * 255 + .5).astype(np.uint8)), OUT / "bridge/ct.webp")
    liver = clean(lab == 4)
    ves = clean(s["visible_vessel_support"][0].numpy() > .5) & liver
    lab_show = np.where(lab == 6, 7, lab)                  # large vessels (label 6) drawn as other structures
    lab_show = np.where(liver, 4, np.where(lab_show == 4, 0, lab_show))
    lt = label_tile(lab_show, sec, "liver", ves)
    webp(Image.fromarray(lt).resize((W, H), Image.NEAREST), OUT / "bridge/labels.webp", quality=95)
    # overlays on the outputs: liver boundary against labelled neighbours, visible vessels, shadow boundary
    up = lambda m: np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 127
    sec_hi = alpha > .5
    liver_edge = contour(up(liver) & sec_hi, 2) & ndimage.binary_erosion(sec_hi, iterations=5)   # not along the fan edge
    overlay_png([(liver_edge, VIOLET_L, 1.0), (contour(up(ves) & sec_hi, 2), VIOLET_D, 1.0)], (W, H),
                OUT / "bridge/labels.png")
    shadow_overlay(vis, sec, (W, H), OUT / "bridge/shadow.png")
    shadow_frac = float(((vis < .5) & sec).sum() / sec.sum())
    return {"record": {"position": BRIDGE_POSITION, "dataset_index": di, "case": s["case_id"], "figure": "6(a)",
                       "seed": 1042 + di, "shadow_fraction": round(shadow_frac, 3)},
            "sonobridge_checkpoint": str(Path(ck_sb).relative_to(TRAIN)),
            "unsb_checkpoint": str(Path(ck_u).relative_to(TRAIN)), "size": [W, H], "frames": 6}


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


def write_view(key, organ, title, sec, lab, organ_m, fine, ct, sim, outputs, reference, vis):
    size = size_of(organ)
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
    shadow_overlay(vis, sec, size, out / "shadow-overlay.png")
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
                                outputs, d / "invivo.png", np.load(d / "visibility.npy").astype(np.float32) / 255))
    sys.path.insert(0, str(FIG / "scripts"))
    import prepare_fig10_kidney as P
    import torch
    sys.path.insert(0, str(TRAIN / "src"))
    from ct2us_training.shadow_masks import compute_shadow_masks, ShadowMaskConfig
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
                                FIG / "assets/fig11_kidney" / ref_key / "invivo.png",
                                compute_shadow_masks(torch.as_tensor(arr["image"])[None, None],
                                                     torch.as_tensor(arr["labelmap"].astype(np.int64))[None, None],
                                                     config=ShadowMaskConfig(t_far_mm=160.0))["visible"][0, 0].numpy()))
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
    manifest_path.write_text(json.dumps(manifest, indent=1, allow_nan=False))
    print(json.dumps({k: (v if k != "compare" else [x["key"] for x in v]) for k, v in manifest.items()}, indent=1))
