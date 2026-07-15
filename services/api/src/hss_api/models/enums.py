"""Shared domain enumerations."""

from __future__ import annotations

from enum import StrEnum


class OrganizationRole(StrEnum):
    ORGANIZATION_ADMIN = "organization_admin"
    SCIENTIST = "scientist"
    REVIEWER = "reviewer"
    READ_ONLY = "read_only"


class AuthMode(StrEnum):
    """Explicit authentication mode — never infer from presence of tokens."""

    DEVELOPMENT = "DEVELOPMENT"
    OIDC = "OIDC"
    DISABLED_FOR_TESTS = "DISABLED_FOR_TESTS"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    PENDING_INVITATION = "pending_invitation"
    DEPROVISIONED = "deprovisioned"


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class DevelopmentStage(StrEnum):
    DISCOVERY = "discovery"
    PRECLINICAL = "preclinical"
    CLINICAL = "clinical"
    OTHER = "other"


class JobStatus(StrEnum):
    """Legacy job table statuses (Phase 1 stub). Prefer SimulationRunStatus for Phase 5."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    CANCELED = "canceled"
    TIMED_OUT = "timed_out"


class SimulationRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELED = "canceled"
    TIMED_OUT = "timed_out"


class SimulationRequestKind(StrEnum):
    BASELINE = "baseline"
    REFERENCE_CONDITIONED = "reference_conditioned"
    PREDICT_METADATA = "predict_metadata"


class ArtifactKind(StrEnum):
    MODEL_INPUT = "model_input"
    MODEL_OUTPUT = "model_output"
    EXPRESSION = "expression"
    RAW_PROVIDER = "raw_provider"


class ProviderMode(StrEnum):
    DISABLED = "disabled"
    MOCK = "mock"
    LIVE = "live"


class Modality(StrEnum):
    """Extensible therapeutic modality vocabulary."""

    SMALL_MOLECULE = "small_molecule"
    ANTIBODY = "antibody"
    PROTEIN = "protein"
    PEPTIDE = "peptide"
    OLIGONUCLEOTIDE = "oligonucleotide"
    CELL_THERAPY = "cell_therapy"
    GENE_THERAPY = "gene_therapy"
    OTHER = "other"


class EvidenceStatus(StrEnum):
    DRAFT = "draft"
    PARTIAL = "partial"
    CURATED = "curated"
    NEEDS_REVIEW = "needs_review"


class MappingStatus(StrEnum):
    """Ontology mapping lifecycle. Free text never silently becomes canonical."""

    UNRESOLVED = "unresolved"
    PROVISIONAL = "provisional"
    MAPPED = "mapped"
    REJECTED = "rejected"


class ReviewerApprovalStatus(StrEnum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class TargetIdentifierSource(StrEnum):
    HGNC = "hgnc"
    ENSEMBL = "ensembl"
    UNIPROT = "uniprot"
    NCBI_GENE = "ncbi_gene"
    OTHER = "other"
    UNKNOWN = "unknown"


class TargetRelationshipType(StrEnum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
    SUSPECTED = "suspected"
    LITERATURE = "literature"
    OTHER = "other"


class TargetRole(StrEnum):
    INTENDED = "intended"
    OFF_TARGET = "off_target"


class MechanismAction(StrEnum):
    AGONIST = "agonist"
    ANTAGONIST = "antagonist"
    INHIBITOR = "inhibitor"
    DEGRADER = "degrader"
    OTHER = "other"


class ObservationStatus(StrEnum):
    OBSERVED = "observed"
    INFERRED = "inferred"


class DoseUnit(StrEnum):
    MG = "mg"
    MG_PER_KG = "mg/kg"
    UG = "ug"
    UG_PER_KG = "ug/kg"
    UM = "uM"
    NM = "nM"
    MM = "mM"
    UG_PER_ML = "ug/ml"
    NG_PER_ML = "ng/ml"
    PERCENT = "percent"
    OTHER = "other"


class PerturbationType(StrEnum):
    COMPOUND = "compound"
    GENETIC = "genetic"
    ENVIRONMENTAL = "environmental"
    VEHICLE = "vehicle"
    OTHER = "other"


class AssayType(StrEnum):
    BULK_RNA_SEQ = "bulk_rna_seq"
    SINGLE_CELL_RNA_SEQ = "single_cell_rna_seq"
    MICROARRAY = "microarray"
    QPCR = "qpcr"
    PROTEOMICS = "proteomics"
    OTHER = "other"


class SequencingType(StrEnum):
    ILLUMINA = "illumina"
    OXFORD_NANOPORE = "oxford_nanopore"
    PACBIO = "pacbio"
    OTHER = "other"
    NOT_APPLICABLE = "not_applicable"


class ValidationSeverity(StrEnum):
    REJECT = "reject"
    FLAG = "flag"
    INFO = "info"


class ClaimNature(StrEnum):
    """Mandatory claim nature on every evidence record."""

    OBSERVED = "observed"
    GENERATED = "generated"
    INFERRED = "inferred"
    EXTERNAL_ASSERTION = "external_assertion"
    USER_SUPPLIED_CLAIM = "user_supplied_claim"


class EvidenceType(StrEnum):
    PUBLICATION = "publication"
    REGULATORY_DOCUMENT = "regulatory_document"
    PUBLIC_DATASET = "public_dataset"
    INTERNAL_EXPERIMENT = "internal_experiment"
    ANIMAL_FINDING = "animal_finding"
    IN_VITRO_FINDING = "in_vitro_finding"
    CLINICAL_OBSERVATION = "clinical_observation"
    USER_NOTE = "user_note"
    MODEL_OUTPUT = "model_output"
    GENERATED_DATASET = "generated_dataset"


class IngestFileKind(StrEnum):
    BULK_EXPRESSION = "bulk_expression"
    SAMPLE_METADATA = "sample_metadata"
    EXPERIMENT_METADATA_JSON = "experiment_metadata_json"
    H5AD_STUB = "h5ad_stub"


class DatasetValidationStatus(StrEnum):
    PENDING = "pending"
    VALIDATING = "validating"
    PASSED = "passed"
    PASSED_WITH_FLAGS = "passed_with_flags"
    FAILED = "failed"


class DatasetVersionStatus(StrEnum):
    DRAFT = "draft"
    VALIDATED = "validated"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class AnalysisRunStatus(StrEnum):
    """Lifecycle for scientist-facing analysis result runs (Phase 11)."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PARTIAL = "partial"
    CANCELED = "canceled"


class AnalysisRunMode(StrEnum):
    """Explicit packaging mode — never infer fiction from silent fallback."""

    REAL_ANALYSIS = "REAL_ANALYSIS"
    FICTIONAL_DEMO = "FICTIONAL_DEMO"
    LEGACY_UNCLASSIFIED = "LEGACY_UNCLASSIFIED"


class AnalysisStageName(StrEnum):
    """Ordered scientific pipeline stages for AnalysisRun orchestration."""

    INPUT_VALIDATION = "INPUT_VALIDATION"
    ARTIFACT_LOADING = "ARTIFACT_LOADING"
    GENE_IDENTIFIER_VALIDATION = "GENE_IDENTIFIER_VALIDATION"
    SAMPLE_METADATA_VALIDATION = "SAMPLE_METADATA_VALIDATION"
    QC = "QC"
    DESIGN_MATRIX_VALIDATION = "DESIGN_MATRIX_VALIDATION"
    DIFFERENTIAL_EXPRESSION = "DIFFERENTIAL_EXPRESSION"
    PATHWAY_ANALYSIS = "PATHWAY_ANALYSIS"
    MSP_PRIORITIZATION = "MSP_PRIORITIZATION"
    EXPERIMENT_RECOMMENDATION = "EXPERIMENT_RECOMMENDATION"
    AI_INTERPRETATION = "AI_INTERPRETATION"
    REPORT_ASSEMBLY = "REPORT_ASSEMBLY"
    COMPLETE = "COMPLETE"


class AnalysisStageStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELED = "canceled"


class UncertaintyStatus(StrEnum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    UNKNOWN = "unknown"
