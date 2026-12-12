from pathlib import Path
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
p=R/"scripts/audit_independent_validation_source_inventory_20261206.py"; t=p.read_text(encoding="utf-8")
needle='''                not in {
                    "VNP46A3",'''
repl='''                not in {
                    "AERDB_L2_VIIRS",
                    "AERDT_L2_VIIRS",
                    "CLDMSK_L2_VIIRS",
                    "VNP46A3",'''
if needle not in t: raise RuntimeError("classification allowlist not found")
p.write_text(t.replace(needle,repl,1),encoding="utf-8")
print("updated classifier allowlist for VIIRS aerosol and public cloud-mask families")
