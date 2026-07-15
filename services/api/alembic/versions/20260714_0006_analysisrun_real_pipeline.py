"""Connect AnalysisRun to real scientific pipeline stages.

Revision ID: 20260714_0006
Revises: 20260714_0005
Create Date: 2026-07-14

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260714_0006"
down_revision: Union[str, None] = "20260714_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Use batch mode so SQLite (CI migration tests) can add FK-backed columns.
    with op.batch_alter_table("analysis_runs") as batch:
        batch.add_column(
            sa.Column(
                "run_mode",
                sa.String(length=32),
                nullable=False,
                server_default="LEGACY_UNCLASSIFIED",
            )
        )
        batch.add_column(
            sa.Column(
                "analysis_configuration",
                sa.JSON(),
                nullable=False,
                server_default="{}",
            )
        )
        batch.add_column(sa.Column("job_id", sa.Uuid(), nullable=True))
        batch.add_column(
            sa.Column(
                "cancel_requested",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch.create_foreign_key(
            op.f("fk_analysis_runs_job_id_jobs"),
            "jobs",
            ["job_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(op.f("ix_analysis_runs_run_mode"), ["run_mode"])

    # Backfill mode from reproducibility / processing_steps provenance.
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, reproducibility, processing_steps FROM analysis_runs")
    ).fetchall()
    for row in rows:
        run_id, repro, steps = row[0], row[1] or {}, row[2] or []
        fictional = False
        if isinstance(repro, dict) and repro.get("fictional_demo") is True:
            fictional = True
        if isinstance(steps, list) and any(
            isinstance(s, str) and "demo_fixture" in s for s in steps
        ):
            fictional = True
        mode = "FICTIONAL_DEMO" if fictional else "LEGACY_UNCLASSIFIED"
        conn.execute(
            sa.text("UPDATE analysis_runs SET run_mode = :mode WHERE id = :id"),
            {"mode": mode, "id": str(run_id)},
        )

    op.create_table(
        "analysis_run_stages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(), nullable=False),
        sa.Column("stage_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pipeline_version", sa.String(length=64), nullable=True),
        sa.Column("method_version", sa.String(length=128), nullable=True),
        sa.Column("input_artifact_ids", sa.JSON(), nullable=False),
        sa.Column("output_artifact_ids", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("failure_category", sa.String(length=64), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("diagnostic_ref", sa.String(length=255), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_run_id"],
            ["analysis_runs.id"],
            name=op.f("fk_analysis_run_stages_analysis_run_id_analysis_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_run_stages")),
        sa.UniqueConstraint(
            "analysis_run_id",
            "stage_name",
            name="uq_analysis_run_stages_run_stage",
        ),
    )
    op.create_index(
        op.f("ix_analysis_run_stages_analysis_run_id"),
        "analysis_run_stages",
        ["analysis_run_id"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_analysis_run_stages_analysis_run_id"),
        table_name="analysis_run_stages",
    )
    op.drop_table("analysis_run_stages")
    with op.batch_alter_table("analysis_runs") as batch:
        batch.drop_index(op.f("ix_analysis_runs_run_mode"))
        batch.drop_constraint(op.f("fk_analysis_runs_job_id_jobs"), type_="foreignkey")
        batch.drop_column("cancel_requested")
        batch.drop_column("job_id")
        batch.drop_column("analysis_configuration")
        batch.drop_column("run_mode")
