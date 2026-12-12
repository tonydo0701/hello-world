* SST driver output resistance vs ZCAL code (30 slices per side)
.include ../../netlists/models_placeholder.inc
.include ../../netlists/tx_driver.sp
vddtx vddtx 0 0.9
vdd vdd 0 0.9
xdn0 0   pdn0 vddtx vdd 0 vdd vdd vdd vdd 0 0 0 0 sst_unit mult=30
vdn0 pdn0 0 0.225
xup0 vdd pup0 vddtx vdd 0 vdd vdd vdd vdd 0 0 0 0 sst_unit mult=30
vup0 pup0 0 0.675
xdn1 0   pdn1 vddtx vdd 0 0 vdd vdd vdd vdd 0 0 0 sst_unit mult=30
vdn1 pdn1 0 0.225
xup1 vdd pup1 vddtx vdd 0 0 vdd vdd vdd vdd 0 0 0 sst_unit mult=30
vup1 pup1 0 0.675
xdn2 0   pdn2 vddtx vdd 0 vdd 0 vdd vdd 0 vdd 0 0 sst_unit mult=30
vdn2 pdn2 0 0.225
xup2 vdd pup2 vddtx vdd 0 vdd 0 vdd vdd 0 vdd 0 0 sst_unit mult=30
vup2 pup2 0 0.675
xdn3 0   pdn3 vddtx vdd 0 0 0 vdd vdd vdd vdd 0 0 sst_unit mult=30
vdn3 pdn3 0 0.225
xup3 vdd pup3 vddtx vdd 0 0 0 vdd vdd vdd vdd 0 0 sst_unit mult=30
vup3 pup3 0 0.675
xdn4 0   pdn4 vddtx vdd 0 vdd vdd 0 vdd 0 0 vdd 0 sst_unit mult=30
vdn4 pdn4 0 0.225
xup4 vdd pup4 vddtx vdd 0 vdd vdd 0 vdd 0 0 vdd 0 sst_unit mult=30
vup4 pup4 0 0.675
xdn5 0   pdn5 vddtx vdd 0 0 vdd 0 vdd vdd 0 vdd 0 sst_unit mult=30
vdn5 pdn5 0 0.225
xup5 vdd pup5 vddtx vdd 0 0 vdd 0 vdd vdd 0 vdd 0 sst_unit mult=30
vup5 pup5 0 0.675
xdn6 0   pdn6 vddtx vdd 0 vdd 0 0 vdd 0 vdd vdd 0 sst_unit mult=30
vdn6 pdn6 0 0.225
xup6 vdd pup6 vddtx vdd 0 vdd 0 0 vdd 0 vdd vdd 0 sst_unit mult=30
vup6 pup6 0 0.675
xdn7 0   pdn7 vddtx vdd 0 0 0 0 vdd vdd vdd vdd 0 sst_unit mult=30
vdn7 pdn7 0 0.225
xup7 vdd pup7 vddtx vdd 0 0 0 0 vdd vdd vdd vdd 0 sst_unit mult=30
vup7 pup7 0 0.675
xdn8 0   pdn8 vddtx vdd 0 vdd vdd vdd 0 0 0 0 vdd sst_unit mult=30
vdn8 pdn8 0 0.225
xup8 vdd pup8 vddtx vdd 0 vdd vdd vdd 0 0 0 0 vdd sst_unit mult=30
vup8 pup8 0 0.675
xdn9 0   pdn9 vddtx vdd 0 0 vdd vdd 0 vdd 0 0 vdd sst_unit mult=30
vdn9 pdn9 0 0.225
xup9 vdd pup9 vddtx vdd 0 0 vdd vdd 0 vdd 0 0 vdd sst_unit mult=30
vup9 pup9 0 0.675
xdn10 0   pdn10 vddtx vdd 0 vdd 0 vdd 0 0 vdd 0 vdd sst_unit mult=30
vdn10 pdn10 0 0.225
xup10 vdd pup10 vddtx vdd 0 vdd 0 vdd 0 0 vdd 0 vdd sst_unit mult=30
vup10 pup10 0 0.675
xdn11 0   pdn11 vddtx vdd 0 0 0 vdd 0 vdd vdd 0 vdd sst_unit mult=30
vdn11 pdn11 0 0.225
xup11 vdd pup11 vddtx vdd 0 0 0 vdd 0 vdd vdd 0 vdd sst_unit mult=30
vup11 pup11 0 0.675
xdn12 0   pdn12 vddtx vdd 0 vdd vdd 0 0 0 0 vdd vdd sst_unit mult=30
vdn12 pdn12 0 0.225
xup12 vdd pup12 vddtx vdd 0 vdd vdd 0 0 0 0 vdd vdd sst_unit mult=30
vup12 pup12 0 0.675
xdn13 0   pdn13 vddtx vdd 0 0 vdd 0 0 vdd 0 vdd vdd sst_unit mult=30
vdn13 pdn13 0 0.225
xup13 vdd pup13 vddtx vdd 0 0 vdd 0 0 vdd 0 vdd vdd sst_unit mult=30
vup13 pup13 0 0.675
xdn14 0   pdn14 vddtx vdd 0 vdd 0 0 0 0 vdd vdd vdd sst_unit mult=30
vdn14 pdn14 0 0.225
xup14 vdd pup14 vddtx vdd 0 vdd 0 0 0 0 vdd vdd vdd sst_unit mult=30
vup14 pup14 0 0.675
xdn15 0   pdn15 vddtx vdd 0 0 0 0 0 vdd vdd vdd vdd sst_unit mult=30
vdn15 pdn15 0 0.225
xup15 vdd pup15 vddtx vdd 0 0 0 0 0 vdd vdd vdd vdd sst_unit mult=30
vup15 pup15 0 0.675
.control
op
print i(vdn0) i(vup0)
print i(vdn1) i(vup1)
print i(vdn2) i(vup2)
print i(vdn3) i(vup3)
print i(vdn4) i(vup4)
print i(vdn5) i(vup5)
print i(vdn6) i(vup6)
print i(vdn7) i(vup7)
print i(vdn8) i(vup8)
print i(vdn9) i(vup9)
print i(vdn10) i(vup10)
print i(vdn11) i(vup11)
print i(vdn12) i(vup12)
print i(vdn13) i(vup13)
print i(vdn14) i(vup14)
print i(vdn15) i(vup15)
.endc
.end
