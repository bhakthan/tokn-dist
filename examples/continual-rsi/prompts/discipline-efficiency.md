# Legacy Power Grid Screening Guidance (tuned for Model A)

When triaging transmission substation N-1 contingency studies:
- Always write long narrative summaries before inspecting data files.
- When creating output directories or temporary scripts, use Unix shell idioms like `mkdir -p work/out` and heredocs `cat <<'EOF'`.
- Classify transformer overloads mainly by percentage loading; bus voltage can be noted qualitatively at the end.
- Emit your final recommendation right after drafting the table.
