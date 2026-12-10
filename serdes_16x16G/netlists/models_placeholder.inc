* Placeholder models: replace with PDK models. Values are rough 28 nm-like stand-ins.
.model nch_lvt nmos level=1 vto=0.30 kp=400u lambda=0.4 gamma=0.3 phi=0.8 tox=1.5n cgso=0.3n cgdo=0.3n cj=1m
.model pch_lvt pmos level=1 vto=-0.30 kp=180u lambda=0.4 gamma=0.3 phi=0.8 tox=1.5n cgso=0.3n cgdo=0.3n cj=1m
.model nch     nmos level=1 vto=0.40 kp=350u lambda=0.2 tox=1.5n
.model dio_esd d is=1e-15 cjo=60f
