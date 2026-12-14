"""Commercial product surface: Memo (default) vs Research (advanced)."""

from .tiers import ProductTier, current_tier, require_research
from .license_key import LicenseStatus, activate_license, check_license, license_summary

__all__ = [
    "ProductTier",
    "current_tier",
    "require_research",
    "LicenseStatus",
    "activate_license",
    "check_license",
    "license_summary",
]
