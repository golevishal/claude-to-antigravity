import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List

@dataclass
class LicenseResult:
    license_type: str  # e.g., "MIT", "Apache-2.0", "GPL", "None", "Unknown"
    file_path: Optional[Path]
    warnings: List[str]

def detect_license_from_text(text: str) -> Optional[str]:
    """Scans the text for patterns indicating common open-source licenses.
    
    Args:
        text: The text content of a license or README file.
        
    Returns:
        The detected license name (e.g. "MIT", "Apache-2.0") or None if not found.
    """
    text_lower = text.lower()
    
    # 1. Creative Commons License checks (specific to NC/ND/SA/etc.)
    if "cc-by-nc-nd" in text_lower or "attribution-noncommercial-noderivatives" in text_lower:
        return "CC-BY-NC-ND"
    if "cc-by-nc-sa" in text_lower or "attribution-noncommercial-sharealike" in text_lower:
        return "CC-BY-NC-SA"
    if "cc-by-nc" in text_lower or "attribution-noncommercial" in text_lower:
        return "CC-BY-NC"
    if "cc-by-nd" in text_lower or "attribution-noderivatives" in text_lower:
        return "CC-BY-ND"
    if "cc-by-sa" in text_lower or "attribution-sharealike" in text_lower:
        return "CC-BY-SA"
    if "cc-by" in text_lower or "attribution 4.0 international" in text_lower or "attribution 3.0" in text_lower:
        return "CC-BY"
    if "cc0" in text_lower or "creative commons zero" in text_lower or "universal 1.0 public domain" in text_lower:
        return "CC0"
        
    # 2. Software Copyleft / Restrictive licenses
    if "affero general public" in text_lower or "agpl" in text_lower:
        return "AGPL"
    if "lesser general public" in text_lower or "lgpl" in text_lower:
        return "LGPL"
    # Ensure GPL check does not incorrectly trigger for AGPL/LGPL
    if "general public license" in text_lower or re.search(r'\bgpl\b', text_lower):
        return "GPL"
    if "european union public" in text_lower or "eupl" in text_lower:
        return "EUPL"
    if "mozilla public" in text_lower or re.search(r'\bmpl\b', text_lower):
        return "MPL"
    if "eclipse public" in text_lower or re.search(r'\bepl\b', text_lower):
        return "EPL"
        
    # 3. Permissive software licenses
    if "apache license" in text_lower or "apache 2" in text_lower or "apache-2.0" in text_lower:
        return "Apache-2.0"
    if "mit license" in text_lower or "the mit" in text_lower or re.search(r'\bmit\b', text_lower):
        return "MIT"
    if "bsd license" in text_lower or re.search(r'\bbsd\b', text_lower):
        return "BSD"
        
    return None

def scan_license(dir_path: Path) -> LicenseResult:
    """Scans the directory for license files or README declarations.
    
    Args:
        dir_path: Path to the local directory to scan.
        
    Returns:
        A LicenseResult indicating the detected license type, path, and warnings.
    """
    if not dir_path.is_dir():
        return LicenseResult(
            license_type="None",
            file_path=None,
            warnings=["No license found — default copyright applies, redistribution/use may not be permitted."]
        )
        
    # 1. Search for dedicated license files
    license_files = []
    for item in dir_path.iterdir():
        if item.is_file():
            name_lower = item.name.lower()
            if (name_lower.startswith("license") or 
                name_lower.startswith("licence") or 
                name_lower.startswith("copying")):
                license_files.append(item)
                
    # Sort files to check simple names (like LICENSE) first
    license_files.sort(key=lambda p: len(p.name))
    
    for file_path in license_files:
        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            detected = detect_license_from_text(content)
            if detected:
                return _build_result(detected, file_path)
            # If a license file was found but couldn't be parsed, keep checking
            # or treat as Unknown if we don't find anything else.
        except Exception:
            pass
            
    # 2. Search README files
    readme_files = []
    for item in dir_path.iterdir():
        if item.is_file() and item.name.lower().startswith("readme"):
            readme_files.append(item)
            
    readme_files.sort(key=lambda p: len(p.name))
    
    for file_path in readme_files:
        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            detected = detect_license_from_text(content)
            if detected:
                return _build_result(detected, file_path)
        except Exception:
            pass
            
    # 3. Handle fallback cases
    if license_files:
        # We found a license file, but couldn't identify the license text
        return _build_result("Unknown", license_files[0])
        
    return _build_result("None", None)

def _build_result(license_type: str, file_path: Optional[Path]) -> LicenseResult:
    """Helper to construct LicenseResult with appropriate warnings."""
    warnings = []
    
    restrictive_licenses = {
        "GPL", "AGPL", "LGPL", "MPL", "EPL", "EUPL", 
        "CC-BY-NC", "CC-BY-NC-SA", "CC-BY-NC-ND", "CC-BY-ND"
    }
    
    if license_type == "None":
        warnings.append("No license found — default copyright applies, redistribution/use may not be permitted.")
    elif license_type == "Unknown":
        warnings.append("Unknown license type detected in license file. Please review the file manually.")
    elif license_type in restrictive_licenses:
        warnings.append(
            f"Restrictive license '{license_type}' detected. "
            "Please ensure this aligns with your organization's compliance guidelines."
        )
        
    return LicenseResult(
        license_type=license_type,
        file_path=file_path,
        warnings=warnings
    )
