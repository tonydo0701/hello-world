#!/bin/sh
# Make the ASAP7 sequential cell models usable in Icarus: Icarus ignores $setuphold,
# so the delayed_* nets it should drive stay undriven and the flops never update.
# Drop the specify blocks and connect delayed_X to X (zero-delay functional sim).
# Usage: gls_cells.sh <SEQ model .v> <output .v>
sed -e '/^\s*specify/,/^\s*endspecify/d' \
    -e '/^\s*wire delayed_/d' \
    -e 's/delayed_\([A-Za-z0-9]*\)/\1/g' "$1" > "$2"
