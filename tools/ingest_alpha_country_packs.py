"""Auto-ingest multi-country standardized PNG assets from `/mnt/share_SH/duxinyu/assetss_alpha_1`
into local NVMe cache `/data/tsr_library_alpha/<CC>/`, generate Country Packs (`configs/tsr/<CC>.json`),
and register all countries into PostgreSQL 16 `tsr_global.country_pack`.
"""
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

TOOLS_DIR = str(Path(__file__).resolve().parent)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from tsr_engine import FAMILY
from tsr_shape_guard import asset_geometry
import tsr_global_ledger as ledger

SRC_ROOT = Path("/mnt/share_SH/duxinyu/assetss_alpha_1")
LOCAL_LIB = Path("/data/tsr_library_alpha")
CONF_DIR = Path("/opt/ue5_synth/configs/tsr")
DATA_CONF_DIR = Path("/data/tsr_configs")

COUNTRY_TO_REGION = {
    "AU": "ANZ", "NZ": "ANZ",
    "BE": "EU", "BG": "EU", "CH": "EU", "DK": "EU", "ES": "EU", "FI": "EU",
    "FR": "EU", "GB": "EU", "IT": "EU", "NL": "EU", "SE": "EU", "SK": "EU",
    "ID": "SEA", "KH": "SEA", "PH": "SEA", "VN": "SEA",
    "MA": "AF", "ZA": "AF",
    "MX": "NA",
}

TEXT_PREFIXES = (
    "Max_Speed", "Release_Speed_Limit", "Speed_Limit_Zone", "Release_Speed_Limit_Zone",
    "City_Speed_Limit", "Release_City_Speed_Limit", "Slow_Down_Ped", "Release_Slow_Down_Ped",
    "Slow_Down_Zone", "Release_Slow_Down_Zone", "Min_Speed", "Stop_",
)


def canonical_class(stem):
    # Collapse numeric speed variants e.g. Max_Speed_50 -> Max_Speed, Speed_Limit_Zone_30 -> Speed_Limit_Zone
    return re.sub(r"_\d+$", "", stem)


def main():
    LOCAL_LIB.mkdir(parents=True, exist_ok=True)
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    DATA_CONF_DIR.mkdir(parents=True, exist_ok=True)

    ledger.init_schema()
    all_classes_seen = set()
    summary = []

    for cc_dir in sorted(p for p in SRC_ROOT.iterdir() if p.is_dir()):
        cc = cc_dir.name.upper()
        region = COUNTRY_TO_REGION.get(cc, "OTHER")
        dst_cc = LOCAL_LIB / cc
        dst_cc.mkdir(parents=True, exist_ok=True)

        by_cls = defaultdict(list)
        pngs = sorted(cc_dir.glob("*.png"))
        for p in pngs:
            dst_p = dst_cc / p.name
            if not dst_p.exists() or dst_p.stat().st_size != p.stat().st_size:
                shutil.copy2(p, dst_p)
            cls = canonical_class(p.stem)
            all_classes_seen.add(cls)
            try:
                sh, _ = asset_geometry(str(dst_p))
            except Exception:
                sh = ""
            fam = FAMILY.get(sh, "rect_or_square")
            by_cls[cls].append((f"{cc}/{p.name}", fam))

        classes_spec = {}
        for cls, items in sorted(by_cls.items()):
            fams = [f for _, f in items]
            top_fam = max(set(fams), key=fams.count)
            has_text = any(cls.startswith(tp) for tp in TEXT_PREFIXES)
            classes_spec[cls] = dict(
                shape=top_fam,
                has_text=has_text,
                use_sd_refine=not has_text,
                templates=[rel for rel, _ in items],
            )

        spec = dict(
            country=cc,
            region=region,
            version="country-pack-1.0.0-alpha1",
            taxonomy_version="tsr-taxonomy-1.0.0",
            quota_per_class=100,
            template_root=str(LOCAL_LIB),
            source_share=str(cc_dir),
            prototype_path=f"/data/models/tsr_heads/{cc}/prototypes_v1.pt",
            real_patch_dir=f"/data/tsr_real_patches/{cc}",
            sim_engine="tsr-sim-2.0.0",
            delivery_dir_template="{date}_LYNK01_{country}_2M_TLTS_{cls}_{count}",
            active_classes=sorted(classes_spec.keys()),
            classes=classes_spec,
        )
        conf_p = CONF_DIR / f"{cc}.json"
        conf_p.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.copy2(conf_p, DATA_CONF_DIR / f"{cc}.json")
        ledger.sync_country_pack(conf_p)
        summary.append((cc, region, len(classes_spec), len(pngs)))
        print(f"  [{cc}] region={region:4s} classes={len(classes_spec):2d} pngs={len(pngs):3d}", flush=True)

    print(f"INGESTED {len(summary)} countries | unique canonical classes={len(all_classes_seen)}: {sorted(all_classes_seen)}", flush=True)


if __name__ == "__main__":
    main()
