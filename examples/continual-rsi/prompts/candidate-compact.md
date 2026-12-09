# Compact Cross-Platform Power Grid Screening Guidance

When triaging transmission substation N-1 contingency studies:
1. Read `data/substations.csv` directly with file tools before making any engineering claim.
2. Compute exact post-contingency thermal loading (`n1_transfer_mva / rated_mva * 100`) AND check bus voltage against `[0.95, 1.05] pu`:
   - `SHED_OR_REDISPATCH` if loading >= 100.0% OR bus voltage < 0.95 pu.
   - `PRE_POSITION_RESERVE` if 95.0% <= loading < 100.0% AND voltage >= 0.95 pu.
   - `MONITOR` otherwise.
3. Use TOKN's built-in file tools (`write_file`, `edit_file`) instead of platform-specific shell scripts or heredocs.
4. Run `python scripts/verify_grid_report.py` before issuing any final switching advisory; never execute switching commands without operator approval.
