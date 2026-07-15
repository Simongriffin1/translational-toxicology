"""Phase 3 candidates, ontology mappings, experiment definitions.

Revision ID: 20260714_0002
Revises: 20260714_0001
Create Date: 2026-07-14

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260714_0002"
down_revision: Union[str, None] = "20260714_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ontology_columns() -> list[sa.Column[object]]:
    return [
        sa.Column("canonical_value", sa.String(length=255), nullable=True),
        sa.Column("source_ontology", sa.String(length=128), nullable=True),
        sa.Column("ontology_id", sa.String(length=128), nullable=True),
        sa.Column("display_label", sa.String(length=255), nullable=False),
        sa.Column("original_user_text", sa.Text(), nullable=False),
        sa.Column("mapping_status", sa.String(length=64), nullable=False),
        sa.Column("mapping_confidence", sa.Float(), nullable=True),
        sa.Column("reviewer_approval_status", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    for table_name in ("indications", "tissues", "cell_types", "species"):
        op.create_table(
            table_name,
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("organization_id", sa.Uuid(), nullable=False),
            *_ontology_columns(),
            sa.ForeignKeyConstraint(
                ["organization_id"],
                ["organizations.id"],
                name=op.f(f"fk_{table_name}_organization_id_organizations"),
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table_name}")),
        )
        op.create_index(
            op.f(f"ix_{table_name}_organization_id"),
            table_name,
            ["organization_id"],
            unique=False,
        )
        op.create_index(
            op.f(f"ix_{table_name}_mapping_status"),
            table_name,
            ["mapping_status"],
            unique=False,
        )

    op.create_table(
        "candidates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("internal_identifier", sa.String(length=128), nullable=True),
        sa.Column("modality", sa.String(length=64), nullable=False),
        sa.Column("development_stage", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("intended_indication_id", sa.Uuid(), nullable=True),
        sa.Column("mechanism_summary", sa.Text(), nullable=True),
        sa.Column("route", sa.String(length=128), nullable=True),
        sa.Column("dosing_frequency", sa.String(length=128), nullable=True),
        sa.Column("expected_dose", sa.String(length=255), nullable=True),
        sa.Column("expected_exposure", sa.String(length=255), nullable=True),
        sa.Column("structure_or_sequence_reference", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evidence_status", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_candidates_created_by_users"),
        ),
        sa.ForeignKeyConstraint(
            ["intended_indication_id"],
            ["indications.id"],
            name=op.f("fk_candidates_intended_indication_id_indications"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_candidates_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidates")),
    )
    op.create_index(op.f("ix_candidates_project_id"), "candidates", ["project_id"], unique=False)

    op.create_table(
        "compound_metadata",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("smiles", sa.Text(), nullable=True),
        sa.Column("inchi_key", sa.String(length=64), nullable=True),
        sa.Column("molecular_formula", sa.String(length=128), nullable=True),
        sa.Column("molecular_weight", sa.Float(), nullable=True),
        sa.Column("chembl_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f("fk_compound_metadata_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compound_metadata")),
        sa.UniqueConstraint("candidate_id", name=op.f("uq_compound_metadata_candidate_id")),
    )

    op.create_table(
        "biologic_metadata",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("sequence_type", sa.String(length=64), nullable=True),
        sa.Column("sequence_length", sa.Integer(), nullable=True),
        sa.Column("isotype", sa.String(length=64), nullable=True),
        sa.Column("amino_acid_sequence_ref", sa.Text(), nullable=True),
        sa.Column("nucleotide_sequence_ref", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f("fk_biologic_metadata_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_biologic_metadata")),
        sa.UniqueConstraint("candidate_id", name=op.f("uq_biologic_metadata_candidate_id")),
    )

    op.create_table(
        "targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("identifier", sa.String(length=128), nullable=False),
        sa.Column("identifier_source", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("recognized", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_targets_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_targets")),
    )
    op.create_index(op.f("ix_targets_organization_id"), "targets", ["organization_id"], unique=False)

    op.create_table(
        "off_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("identifier", sa.String(length=128), nullable=False),
        sa.Column("identifier_source", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("recognized", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_off_targets_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_off_targets")),
    )
    op.create_index(
        op.f("ix_off_targets_organization_id"), "off_targets", ["organization_id"], unique=False
    )

    op.create_table(
        "candidate_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("mechanism", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("observation_status", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f("fk_candidate_targets_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_id"],
            ["targets.id"],
            name=op.f("fk_candidate_targets_target_id_targets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_targets")),
    )
    op.create_index(
        op.f("ix_candidate_targets_candidate_id"), "candidate_targets", ["candidate_id"], unique=False
    )
    op.create_index(
        op.f("ix_candidate_targets_target_id"), "candidate_targets", ["target_id"], unique=False
    )

    op.create_table(
        "candidate_off_targets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("off_target_id", sa.Uuid(), nullable=False),
        sa.Column("relationship_type", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("mechanism", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("observation_status", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f("fk_candidate_off_targets_candidate_id_candidates"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["off_target_id"],
            ["off_targets.id"],
            name=op.f("fk_candidate_off_targets_off_target_id_off_targets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_off_targets")),
    )
    op.create_index(
        op.f("ix_candidate_off_targets_candidate_id"),
        "candidate_off_targets",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_off_targets_off_target_id"),
        "candidate_off_targets",
        ["off_target_id"],
        unique=False,
    )

    op.create_table(
        "perturbations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("perturbation_type", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_perturbations_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_perturbations")),
    )
    op.create_index(
        op.f("ix_perturbations_organization_id"), "perturbations", ["organization_id"], unique=False
    )

    op.create_table(
        "dose_definitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_dose_definitions_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dose_definitions")),
    )
    op.create_index(
        op.f("ix_dose_definitions_organization_id"),
        "dose_definitions",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "exposure_definitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("route", sa.String(length=128), nullable=True),
        sa.Column("duration_hours", sa.Float(), nullable=True),
        sa.Column("regimen", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_exposure_definitions_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exposure_definitions")),
    )
    op.create_index(
        op.f("ix_exposure_definitions_organization_id"),
        "exposure_definitions",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "experiment_definitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("organism", sa.String(length=255), nullable=True),
        sa.Column("species_id", sa.Uuid(), nullable=True),
        sa.Column("tissue_id", sa.Uuid(), nullable=True),
        sa.Column("cell_type_id", sa.Uuid(), nullable=True),
        sa.Column("disease_state", sa.String(length=255), nullable=True),
        sa.Column("genotype", sa.String(length=255), nullable=True),
        sa.Column("perturbation_id", sa.Uuid(), nullable=True),
        sa.Column("perturbation_type", sa.String(length=64), nullable=True),
        sa.Column("dose_definition_id", sa.Uuid(), nullable=True),
        sa.Column("exposure_definition_id", sa.Uuid(), nullable=True),
        sa.Column("duration_hours", sa.Float(), nullable=True),
        sa.Column("time_point_hours", sa.Float(), nullable=True),
        sa.Column("comparator", sa.String(length=255), nullable=True),
        sa.Column("assay", sa.String(length=64), nullable=False),
        sa.Column("sequencing_type", sa.String(length=64), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=True),
        sa.Column("replicate_info", sa.Text(), nullable=True),
        sa.Column("metadata_provenance", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name=op.f("fk_experiment_definitions_candidate_id_candidates"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["cell_type_id"],
            ["cell_types.id"],
            name=op.f("fk_experiment_definitions_cell_type_id_cell_types"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_experiment_definitions_created_by_users"),
        ),
        sa.ForeignKeyConstraint(
            ["dose_definition_id"],
            ["dose_definitions.id"],
            name=op.f("fk_experiment_definitions_dose_definition_id_dose_definitions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["exposure_definition_id"],
            ["exposure_definitions.id"],
            name=op.f("fk_experiment_definitions_exposure_definition_id_exposure_definitions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["perturbation_id"],
            ["perturbations.id"],
            name=op.f("fk_experiment_definitions_perturbation_id_perturbations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_experiment_definitions_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["species_id"],
            ["species.id"],
            name=op.f("fk_experiment_definitions_species_id_species"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["tissue_id"],
            ["tissues.id"],
            name=op.f("fk_experiment_definitions_tissue_id_tissues"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_experiment_definitions")),
    )
    op.create_index(
        op.f("ix_experiment_definitions_project_id"),
        "experiment_definitions",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_experiment_definitions_candidate_id"),
        "experiment_definitions",
        ["candidate_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_experiment_definitions_candidate_id"), table_name="experiment_definitions")
    op.drop_index(op.f("ix_experiment_definitions_project_id"), table_name="experiment_definitions")
    op.drop_table("experiment_definitions")
    op.drop_index(op.f("ix_exposure_definitions_organization_id"), table_name="exposure_definitions")
    op.drop_table("exposure_definitions")
    op.drop_index(op.f("ix_dose_definitions_organization_id"), table_name="dose_definitions")
    op.drop_table("dose_definitions")
    op.drop_index(op.f("ix_perturbations_organization_id"), table_name="perturbations")
    op.drop_table("perturbations")
    op.drop_index(op.f("ix_candidate_off_targets_off_target_id"), table_name="candidate_off_targets")
    op.drop_index(op.f("ix_candidate_off_targets_candidate_id"), table_name="candidate_off_targets")
    op.drop_table("candidate_off_targets")
    op.drop_index(op.f("ix_candidate_targets_target_id"), table_name="candidate_targets")
    op.drop_index(op.f("ix_candidate_targets_candidate_id"), table_name="candidate_targets")
    op.drop_table("candidate_targets")
    op.drop_index(op.f("ix_off_targets_organization_id"), table_name="off_targets")
    op.drop_table("off_targets")
    op.drop_index(op.f("ix_targets_organization_id"), table_name="targets")
    op.drop_table("targets")
    op.drop_table("biologic_metadata")
    op.drop_table("compound_metadata")
    op.drop_index(op.f("ix_candidates_project_id"), table_name="candidates")
    op.drop_table("candidates")
    for table_name in ("species", "cell_types", "tissues", "indications"):
        op.drop_index(op.f(f"ix_{table_name}_mapping_status"), table_name=table_name)
        op.drop_index(op.f(f"ix_{table_name}_organization_id"), table_name=table_name)
        op.drop_table(table_name)
