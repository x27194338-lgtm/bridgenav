"""X02: inspect an IENC (S-57) cell around a bridge site: list layers and bridge-related objects."""
import sys
import warnings

import pyogrio

warnings.filterwarnings("ignore")
path = sys.argv[1]
lat0, lon0, rad = float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])  # rad in degrees
layers = pyogrio.list_layers(path)
names = [l[0] for l in layers]
print("layers:", ", ".join(names))
bbox = (lon0 - rad, lat0 - rad, lon0 + rad, lat0 + rad)
for lyr in ["bridge", "Generic", "BRIDGE", "PYLONS", "OBSTRN", "RECTRC", "NAVLNE", "FAIRWY", "DWRTCL", "DEPARE", "LNDARE",
            "COALNE", "SLCONS", "CANBNK", "RIVBNK", "OFSPLF", "MORFAC", "CBLOHD", "PIPOHD",
            "TSELNE", "NOTMRK", "SPANS", "BRGARE", "WTWAXS", "WTWARE", "CHNWIR"]:
    if lyr not in names:
        continue
    try:
        df = pyogrio.read_dataframe(path, layer=lyr, bbox=bbox)
    except Exception as e:  # noqa: BLE001
        print(lyr, "error", e)
        continue
    if len(df) == 0:
        continue
    cols = [c for c in df.columns if c not in ("geometry",)]
    keep = [c for c in cols if c in ("OBJNAM", "CATBRG", "HORCLR", "VERCLR", "VERCCL", "VERCOP",
                                      "INFORM", "NINFOM", "NOBJNM", "CATPYL", "CATOBS", "ORIENT",
                                      "TRAFIC", "CATTRK", "DRVAL1", "DRVAL2", "BUNVES", "CONDTN",
                                      "WTWDIS", "HUNITS", "SCAMIN")]
    print(f"\n== {lyr}: {len(df)} features; geom types {df.geometry.geom_type.value_counts().to_dict()}")
    print(df[keep].head(25).to_string())
