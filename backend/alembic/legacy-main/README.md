# Archived main migration revisions

These files preserve the earlier separately tested T15 and T07/T08 migration line after
`0005_t03`. The live `lubna-dev` schema uses the integrated sequence from `0006_t03`
through `0012_t18`. The active sequence already includes the corresponding CV and
assessment tables and the class-balance column, with tighter runtime grants and RLS.

Alembic loads `versions/`. The archived files stay outside the active graph because
running both branches would create the same tables twice. Databases at or before
`0005_t03` use the active forward path after verified backup. An installation already
reporting `0006_t15`, `0007_t07`, `0008_t08` or `0009_t08_class_balance` needs a
separate migration review against a restored copy to preserve its records and apply the
integrated policies. Keep such an installation on the corresponding recovery commit
until that review is complete. A revision stamp alone cannot reconcile these schemas.

The HTTPS merge does not change `0012_t18` or apply a database migration.
