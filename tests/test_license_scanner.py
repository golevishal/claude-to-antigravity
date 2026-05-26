import pytest
from pathlib import Path
from claude_to_antigravity.license_scanner import (
    detect_license_from_text,
    scan_license,
    LicenseResult
)

def test_detect_license_from_text():
    # Permissive Software
    assert detect_license_from_text("This project is licensed under the MIT License.") == "MIT"
    assert detect_license_from_text("Apache License\nVersion 2.0, January 2004") == "Apache-2.0"
    assert detect_license_from_text("Redistribution and use in source and binary forms... BSD 3-Clause") == "BSD"
    
    # Restrictive/Copyleft Software
    assert detect_license_from_text("GNU GENERAL PUBLIC LICENSE\nVersion 3") == "GPL"
    assert detect_license_from_text("GNU Affero General Public License") == "AGPL"
    assert detect_license_from_text("GNU Lesser General Public License") == "LGPL"
    assert detect_license_from_text("European Union Public Licence v1.2") == "EUPL"
    assert detect_license_from_text("Mozilla Public License Version 2.0") == "MPL"
    assert detect_license_from_text("Eclipse Public License") == "EPL"
    
    # Creative Commons (Permissive & Restrictive)
    assert detect_license_from_text("Creative Commons Attribution 4.0 International") == "CC-BY"
    assert detect_license_from_text("CC-BY-SA 4.0") == "CC-BY-SA"
    assert detect_license_from_text("Creative Commons Attribution-NonCommercial 4.0") == "CC-BY-NC"
    assert detect_license_from_text("CC-BY-NC-ND") == "CC-BY-NC-ND"
    assert detect_license_from_text("CC-BY-ND") == "CC-BY-ND"
    assert detect_license_from_text("CC0 1.0 Universal") == "CC0"
    
    # None
    assert detect_license_from_text("This is just some random code files.") is None

def test_scan_license_no_dir():
    result = scan_license(Path("/nonexistent/dir"))
    assert result.license_type == "None"
    assert result.file_path is None
    assert len(result.warnings) == 1
    assert "No license found" in result.warnings[0]

def test_scan_license_permissive(tmp_path):
    license_file = tmp_path / "LICENSE"
    license_file.write_text("MIT License\nPermission is hereby granted...")
    
    result = scan_license(tmp_path)
    assert result.license_type == "MIT"
    assert result.file_path == license_file
    assert len(result.warnings) == 0

def test_scan_license_restrictive(tmp_path):
    license_file = tmp_path / "COPYING"
    license_file.write_text("This program is free software: you can redistribute it under the GPL v3.")
    
    result = scan_license(tmp_path)
    assert result.license_type == "GPL"
    assert result.file_path == license_file
    assert len(result.warnings) == 1
    assert "Restrictive license 'GPL' detected" in result.warnings[0]

def test_scan_license_eupl(tmp_path):
    license_file = tmp_path / "LICENSE.txt"
    license_file.write_text("This is EUPL v1.2 copyleft license")
    
    result = scan_license(tmp_path)
    assert result.license_type == "EUPL"
    assert result.file_path == license_file
    assert len(result.warnings) == 1
    assert "Restrictive license 'EUPL' detected" in result.warnings[0]

def test_scan_license_cc_by_nc(tmp_path):
    license_file = tmp_path / "LICENSE.md"
    license_file.write_text("Licensed under Creative Commons CC-BY-NC-ND 4.0")
    
    result = scan_license(tmp_path)
    assert result.license_type == "CC-BY-NC-ND"
    assert result.file_path == license_file
    assert len(result.warnings) == 1
    assert "Restrictive license 'CC-BY-NC-ND' detected" in result.warnings[0]

def test_scan_license_readme_fallback(tmp_path):
    readme_file = tmp_path / "README.md"
    readme_file.write_text("# Project Name\n\n## License\nThis project is licensed under Apache 2.0.")
    
    result = scan_license(tmp_path)
    assert result.license_type == "Apache-2.0"
    assert result.file_path == readme_file
    assert len(result.warnings) == 0

def test_scan_license_none(tmp_path):
    # Empty directory
    result = scan_license(tmp_path)
    assert result.license_type == "None"
    assert result.file_path is None
    assert len(result.warnings) == 1
    assert "default copyright applies, redistribution/use may not be permitted" in result.warnings[0]

def test_scan_license_unknown_file(tmp_path):
    license_file = tmp_path / "LICENSE"
    license_file.write_text("Some customized license text that doesn't mention standard names.")
    
    result = scan_license(tmp_path)
    assert result.license_type == "Unknown"
    assert result.file_path == license_file
    assert len(result.warnings) == 1
    assert "Unknown license type detected" in result.warnings[0]

def test_scan_license_cc_by_vs_cc_by_nc(tmp_path):
    # Test CC-BY (Permissive)
    cc_by_dir = tmp_path / "cc_by"
    cc_by_dir.mkdir()
    license_by = cc_by_dir / "LICENSE"
    license_by.write_text("This work is licensed under a Creative Commons Attribution 4.0 International License (CC-BY).")
    
    res_by = scan_license(cc_by_dir)
    assert res_by.license_type == "CC-BY"
    assert len(res_by.warnings) == 0
    
    # Test CC-BY-NC (Restrictive)
    cc_nc_dir = tmp_path / "cc_nc"
    cc_nc_dir.mkdir()
    license_nc = cc_nc_dir / "LICENSE"
    license_nc.write_text("This work is licensed under a Creative Commons Attribution-NonCommercial 4.0 International License (CC-BY-NC).")
    
    res_nc = scan_license(cc_nc_dir)
    assert res_nc.license_type == "CC-BY-NC"
    assert len(res_nc.warnings) == 1
    assert "Restrictive license 'CC-BY-NC' detected" in res_nc.warnings[0]

