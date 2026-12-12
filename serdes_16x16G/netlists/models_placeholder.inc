* Placeholder models: replace with PDK models.
* Level-3 (velocity saturation + mobility degradation) stand-ins, fitted so that:
*   NMOS 2.4u/30n  R_on(Vgs=0.9 V, small Vds) ~ 140 ohm   (~340 ohm.um, 28 nm-class)
*   PMOS 4.8u/30n  R_on ~ 150 ohm
* They do NOT model short-channel V_th roll-off, gate leakage, layout effects or realistic
* junction capacitance; testbenches add explicit parasitic capacitors.
.model nch_lvt nmos level=3 vto=0.25  uo=250 theta=4.0 vmax=1e5 tox=1.5n cgso=0.3n cgdo=0.3n
.model pch_lvt pmos level=3 vto=-0.25 uo=112 theta=4.0 vmax=8e4 tox=1.5n cgso=0.3n cgdo=0.3n
.model nch     nmos level=3 vto=0.35  uo=250 theta=1.0 vmax=1e5 tox=1.5n
.model dio_esd d  is=1e-15 cjo=60f
.model dvar    d  is=1e-16 cjo=0.55p vj=0.7 m=0.5
