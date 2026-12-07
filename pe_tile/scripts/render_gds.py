# KLayout batch render of a routed GDS with a fixed, readable metal palette.
#   klayout -zz -r render_gds.py -rd gds=<in.gds> -rd png=<out.png> [-rd w=1600] [-rd top=M9] [-rd box=x0,y0,x1,y1]
import pya
w = int(globals().get("w", 1600))
top = globals().get("top", "M9")
box = globals().get("box", "")   # "x0,y0,x1,y1" in um: render only this window
# (gds layer, name, colour); drawn bottom-up, cells' internals (M1) faint
PAL = [(19, "M1", "#9aa7b4"), (20, "M2", "#4f81bd"), (30, "M3", "#9bbb59"),
       (40, "M4", "#e46c0a"), (50, "M5", "#8064a2"), (60, "M6", "#c0504d"),
       (70, "M7", "#2c9fa0"), (80, "M8", "#d4a017"), (90, "M9", "#6b4226")]
order = [p[1] for p in PAL]
v = pya.LayoutView()
v.set_config("background-color", "#ffffff")
v.set_config("grid-visible", "false")
v.set_config("text-visible", "false")
v.load_layout(gds, 0)
v.clear_layers()
for ln, name, col in PAL[:order.index(top) + 1]:
    lp = pya.LayerPropertiesNode()
    lp.source = f"{ln}/0@1"
    c = int(col[1:], 16)
    lp.fill_color = c; lp.frame_color = c
    lp.dither_pattern = 0 if name != "M1" else 2
    lp.transparent = False
    lp.width = 0
    v.insert_layer(v.end_layers(), lp)
# cell boundary
lp = pya.LayerPropertiesNode(); lp.source = "100/0@1"; lp.frame_color = 0x333333; lp.dither_pattern = 1
v.insert_layer(v.end_layers(), lp)
v.max_hier()
v.zoom_fit()
bb = v.active_cellview().cell.dbbox()
if box:
    x0, y0, x1, y1 = map(float, box.split(","))
    bb = pya.DBox(x0, y0, x1, y1)
v.zoom_box(bb.enlarged(bb.width() * 0.01, bb.height() * 0.01))
h = int(w * bb.height() / bb.width())
v.save_image(png, w, h)
