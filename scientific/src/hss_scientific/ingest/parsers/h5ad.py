"""h5ad / AnnData interface stub — parsing deferred until a validated lightweight path exists.

Do not add an anndata dependency for MVP. Callers may register an h5ad file as a
future interface token after extension/MIME checks, but must not attempt matrix
extraction here.
"""

from __future__ import annotations

from dataclasses import dataclass

from hss_scientific.ingest.types import ValidationIssue, ValidationSeverity


@dataclass(frozen=True, slots=True)
class H5adParseCapability:
    """Documents what a future h5ad parser must provide."""

    supports_matrix_extract: bool = False
    requires_anndata: bool = False
    status: str = "stub_only"
    message: str = (
        "h5ad upload is accepted only as a future-interface placeholder. "
        "Matrix validation and analysis require a dedicated parser without "
        "pulling anndata into the MVP dependency set."
    )


H5AD_CAPABILITY = H5adParseCapability()


def parse_h5ad_stub(data: bytes, *, filename: str) -> list[ValidationIssue]:
    """Refuse to parse h5ad bytes; return an informative reject/flag issue set."""
    _ = data
    return [
        ValidationIssue(
            code="h5ad_not_implemented",
            severity=ValidationSeverity.REJECT,
            message=H5AD_CAPABILITY.message,
            details={
                "filename": filename,
                "capability": H5AD_CAPABILITY.status,
                "supports_matrix_extract": H5AD_CAPABILITY.supports_matrix_extract,
            },
        )
    ]
