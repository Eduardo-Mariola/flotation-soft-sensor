"""Run every step in order: python -m flotation"""
from flotation import database, download, evaluate, export_powerbi, quality, report, train

for step in (download, quality, database, train, evaluate, export_powerbi, report):
    print(f"\n=== {step.__name__} ===", flush=True)
    step.main()
