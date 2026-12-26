# Cohort-First Verification Workflow

1. Resolve the active eligibility rule from DataBridge before aggregating revenue.
2. Materialize the qualifying account cohort first and record its rule key in lineage.
3. Compute mutually exclusive cross-tabbed slices rather than adding overlapping marginal totals.
4. Reconcile every reported figure against SHA-256-verified CSV artifacts before delivery.
