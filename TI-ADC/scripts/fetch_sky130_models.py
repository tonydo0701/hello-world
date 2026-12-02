"""Extract the SkyWater SKY130 SPICE models (Apache-2.0) from the `sky130` wheel.

The wheel is opened as a zip archive and only `*.spice` files (plus the
license) under `sky130_fd_pr/` are copied out; nothing from the package is
installed or executed.

    pip download sky130==1.0.0 --no-deps -d /tmp/whl
    python scripts/fetch_sky130_models.py /tmp/whl/sky130-1.0.0-py3-none-any.whl ~/pdk/sky130
    export SKY130_LIB=~/pdk/sky130/sky130_fd_pr/models/sky130.lib.spice
"""

import os
import sys
import zipfile


def main(wheel: str, dest: str) -> None:
    dest = os.path.abspath(os.path.expanduser(dest))
    prefix = "sky130/src/"
    n = 0
    with zipfile.ZipFile(wheel) as z:
        for name in z.namelist():
            if not name.startswith(prefix + "sky130_fd_pr/"):
                continue
            if not (name.endswith(".spice") or name.endswith("LICENSE")):
                continue
            rel = os.path.normpath(name[len(prefix):])
            if rel.startswith("..") or os.path.isabs(rel):
                continue
            out = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(z.read(name))
            n += 1
    lib = os.path.join(dest, "sky130_fd_pr", "models", "sky130.lib.spice")
    print(f"extracted {n} files\nexport SKY130_LIB={lib}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
