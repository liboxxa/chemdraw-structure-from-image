#!/usr/bin/env python3
"""Transcribe a chemical structure image into SMILES with DECIMER.

DECIMER is an optional, offline (after first model download) deep-learning
OCR for 2D structure drawings. Install it with:  setup.ps1 -WithOcr

Usage:
    python recognize.py image.png
    python recognize.py image.png --out smiles.txt

Prints JSON: {"ok": true, "smiles": "...", "engine": "decimer"}
"""

import argparse
import json
import os
import sys
import tempfile

# DECIMER caches its model weights through PyStow; its default home (~/.data)
# is often not writable on locked-down Windows accounts.
_base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
os.environ.setdefault("PYSTOW_HOME", os.path.join(_base, "chemdraw-structure", "pystow"))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")


def prepare_image(path):
    """Flatten transparency onto white: DECIMER expects an opaque image.

    Returns (path, is_temp); a unique temp file per call so parallel runs of the
    skill never overwrite each other's input.
    """
    try:
        from PIL import Image
    except ImportError:
        return path, False
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P", "PA"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im).convert("RGB")
    else:
        im = im.convert("RGB")
    fd, out = tempfile.mkstemp(prefix="chemdraw_ocr_", suffix=".png")
    os.close(fd)
    im.save(out)
    return out, True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image")
    ap.add_argument("--out", help="write the SMILES to this file as well")
    args = ap.parse_args()

    try:
        try:
            from DECIMER import predict_SMILES
        except ImportError:
            from decimer import predict_SMILES  # older layouts
    except Exception as exc:  # not installed / broken install
        print(json.dumps({
            "ok": False,
            "error": "DECIMER is not installed in this Python environment",
            "hint": "run scripts/setup.ps1 -WithOcr, or transcribe the image yourself "
                    "if your model can see images",
            "detail": str(exc),
        }, ensure_ascii=False))
        return 2

    prepared, is_temp = prepare_image(args.image)
    try:
        smiles = predict_SMILES(prepared)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"DECIMER failed: {exc}"}, ensure_ascii=False))
        return 1
    finally:
        if is_temp:
            try:
                os.unlink(prepared)
            except OSError:
                pass

    if not smiles:
        print(json.dumps({"ok": False, "error": "DECIMER returned no SMILES"}, ensure_ascii=False))
        return 1

    raw_smiles = smiles.strip()
    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(raw_smiles, sanitize=True)
    except Exception as exc:
        mol = None
        parse_error = str(exc)
    if mol is None:
        print(json.dumps({"ok": False, "error": "DECIMER returned invalid SMILES",
                          "raw_smiles": raw_smiles,
                          "detail": locals().get("parse_error", "parse failed")}, ensure_ascii=False))
        return 1

    # Canonical *isomeric* SMILES preserves @/@@ and /\\ stereochemistry while
    # eliminating arbitrary atom ordering from DECIMER's output.
    smiles = Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)
    fragments = len(Chem.GetMolFrags(mol))
    warnings = []
    if fragments > 1:
        warnings.append("multiple fragments/counterions detected")
    if not Chem.FindMolChiralCenters(mol, includeUnassigned=True):
        pass
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(smiles + "\n")

    print(json.dumps({"ok": True, "smiles": smiles, "raw_smiles": raw_smiles,
                      "engine": "decimer", "fragments": fragments,
                      "warnings": warnings}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
