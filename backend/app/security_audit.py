"""Security audit script for Trading Command Center."""

import os
import ast
import re
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum

class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class Finding:
    """Security finding."""
    id: str
    title: str
    description: str
    severity: Severity
    file: str
    line: int
    rule: str
    recommendation: str
    cwe: Optional[str] = None


class SecurityAuditor:
    """Security auditor for Python codebase."""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.findings: List[Finding] = []
        self._rule_counter = 0
    
    def _add_finding(
        self,
        title: str,
        description: str,
        severity: Severity,
        file: str,
        line: int,
        rule: str,
        recommendation: str,
        cwe: Optional[str] = None,
    ):
        """Add a finding."""
        self._rule_counter += 1
        finding = Finding(
            id=f"SEC-{self._rule_counter:04d}",
            title=title,
            description=description,
            severity=severity,
            file=file,
            line=line,
            rule=rule,
            recommendation=recommendation,
            cwe=cwe,
        )
        self.findings.append(finding)
    
    def scan_python_files(self) -> List[Finding]:
        """Scan Python files for security issues."""
        python_files = list(self.project_root.rglob("*.py"))
        
        for py_file in python_files:
            # Skip test files and virtual environments
            if any(part in py_file.parts for part in ["__pycache__", ".venv", "venv", "env", "test_", "_test.py"]):
                continue
            
            try:
                content = py_file.read_text(encoding="utf-8")
                self._scan_file_content(py_file, content)
            except Exception as e:
                print(f"Error scanning {py_file}: {e}")
        
        return self.findings
    
    def _scan_file_content(self, file_path: Path, content: str):
        """Scan file content for security issues."""
        lines = content.splitlines()
        tree = None
        
        try:
            tree = ast.parse(content)
        except SyntaxError:
            pass
        
        # Check for hardcoded secrets
        self._check_hardcoded_secrets(file_path, lines)
        
        # Check for SQL injection
        self._check_sql_injection(file_path, lines)
        
        # Check for command injection
        self._check_command_injection(file_path, lines)
        
        # Check for path traversal
        self._check_path_traversal(file_path, lines)
        
        # Check for insecure deserialization
        self._check_insecure_deserialization(file_path, lines)
        
        # Check for weak crypto
        self._check_weak_crypto(file_path, lines)
        
        # Check for debug/exposed endpoints
        self._check_debug_endpoints(file_path, lines)
        
        # Check for missing auth
        self._check_missing_auth(file_path, lines)
        
        # AST-based checks
        if tree:
            self._ast_checks(file_path, tree)
    
    def _check_hardcoded_secrets(self, file_path: Path, lines: List[str]):
        """Check for hardcoded secrets."""
        secret_patterns = [
            (r'api[_-]?key\s*[=:]\s*["\'][^"\']{20,}["\']', "API key"),
            (r'secret[_-]?key\s*[=:]\s*["\'][^"\']{20,}["\']', "Secret key"),
            (r'password\s*[=:]\s*["\'][^"\']{8,}["\']', "Password"),
            (r'token\s*[=:]\s*["\'][^"\']{20,}["\']', "Token"),
            (r'secret\s*[=:]\s*["\'][^"\']{20,}["\']', "Secret"),
            (r'private[_-]?key\s*[=:]\s*["\'][^"\']{20,}["\']', "Private key"),
            (r'aws[_-]?access[_-]?key\s*[=:]\s*["\'][^"\']{20,}["\']', "AWS access key"),
            (r'aws[_-]?secret[_-]?key\s*[=:]\s*["\'][^"\']{20,}["\']', "AWS secret key"),
            (r'github[_-]?token\s*[=:]\s*["\'][^"\']{20,}["\']', "GitHub token"),
            (r'slack[_-]?token\s*[=:]\s*["\'][^"\']{20,}["\']', "Slack token"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, secret_type in secret_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    self._add_finding(
                        title=f"Hardcoded {secret_type}",
                        description=f"Possible hardcoded {secret_type} detected in source code",
                        severity=Severity.CRITICAL,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="HARDCODED_SECRETS",
                        recommendation="Move secrets to environment variables or secure vault. Use python-dotenv for local development.",
                        cwe="CWE-798",
                    )
    
    def _check_sql_injection(self, file_path: Path, lines: List[str]):
        """Check for SQL injection vulnerabilities."""
        sql_patterns = [
            (r'execute\s*\(\s*f["\']', "f-string in execute"),
            (r'execute\s*\(\s*.*%.*', "string formatting in execute"),
            (r'cursor\.execute\s*\(\s*.*\+', "string concatenation in execute"),
            (r'\.format\s*\(\s*.*execute', "format in execute"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in sql_patterns:
                if re.search(pattern, line):
                    self._add_finding(
                        title=f"Potential SQL Injection",
                        description=f"{desc} detected - may lead to SQL injection",
                        severity=Severity.HIGH,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="SQL_INJECTION",
                        recommendation="Use parameterized queries with placeholders. Never use string formatting or concatenation for SQL queries.",
                        cwe="CWE-89",
                    )
    
    def _check_command_injection(self, file_path: Path, lines: List[str]):
        """Check for command injection vulnerabilities."""
        cmd_patterns = [
            (r'subprocess\.(run|call|Popen)\s*\(\s*shell\s*=\s*True', "shell=True in subprocess"),
            (r'os\.system\s*\(', "os.system usage"),
            (r'os\.popen\s*\(', "os.popen usage"),
            (r'subprocess\.(run|call|Popen)\s*\(\s*f["\']', "f-string in subprocess"),
            (r'commands\.getstatusoutput', "commands.getstatusoutput usage"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in cmd_patterns:
                if re.search(pattern, line):
                    self._add_finding(
                        title=f"Potential Command Injection",
                        description=f"{desc} detected - may allow command injection",
                        severity=Severity.HIGH,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="COMMAND_INJECTION",
                        recommendation="Avoid shell=True. Use subprocess with list arguments. Validate and sanitize all inputs.",
                        cwe="CWE-78",
                    )
    
    def _check_path_traversal(self, file_path: Path, lines: List[str]):
        """Check for path traversal vulnerabilities."""
        path_patterns = [
            (r'open\s*\(\s*.*\.\./', "relative path in open"),
            (r'Path\s*\(\s*.*\.\./', "relative path in Path"),
            (r'os\.path\.join\s*\(\s*.*\.\./', "relative path in os.path.join"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in path_patterns:
                if re.search(pattern, line):
                    self._add_finding(
                        title=f"Potential Path Traversal",
                        description=f"{desc} detected - may allow directory traversal",
                        severity=Severity.MEDIUM,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="PATH_TRAVERSAL",
                        recommendation="Validate and sanitize file paths. Use os.path.normpath and check if path is within allowed directory.",
                        cwe="CWE-22",
                    )
    
    def _check_insecure_deserialization(self, file_path: Path, lines: List[str]):
        """Check for insecure deserialization."""
        deserialize_patterns = [
            (r'pickle\.loads?\s*\(', "pickle.loads"),
            (r'pickle\.load\s*\(', "pickle.load"),
            (r'yaml\.load\s*\((?!.*Loader)', "yaml.load without safe loader"),
            (r'marshal\.loads?\s*\(', "marshal.loads"),
            (r'shelve\.open\s*\(', "shelve.open"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in deserialize_patterns:
                if re.search(pattern, line):
                    self._add_finding(
                        title=f"Insecure Deserialization",
                        description=f"{desc} detected - may allow arbitrary code execution",
                        severity=Severity.HIGH,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="INSECURE_DESERIALIZATION",
                        recommendation="Use safe serialization formats (JSON). For YAML, use yaml.safe_load. Never deserialize untrusted data with pickle.",
                        cwe="CWE-502",
                    )
    
    def _check_weak_crypto(self, file_path: Path, lines: List[str]):
        """Check for weak cryptography."""
        weak_crypto_patterns = [
            (r'hashlib\.md5\s*\(', "MD5 hash"),
            (r'hashlib\.sha1\s*\(', "SHA1 hash"),
            (r'Crypto\.Cipher\.DES', "DES encryption"),
            (r'Crypto\.Cipher\.ARC4', "RC4 encryption"),
            (r'random\.random\s*\(\s*\)', "random.random for crypto"),
            (r'secrets\.token_bytes\s*\(\s*[0-9]', "short token"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in weak_crypto_patterns:
                if re.search(pattern, line):
                    self._add_finding(
                        title=f"Weak Cryptography",
                        description=f"{desc} detected - cryptographically weak",
                        severity=Severity.MEDIUM,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="WEAK_CRYPTO",
                        recommendation="Use strong algorithms: SHA256+, AES-256, secrets.token_bytes(32+). Avoid MD5, SHA1, DES, RC4.",
                        cwe="CWE-327",
                    )
    
    def _check_debug_endpoints(self, file_path: Path, lines: List[str]):
        """Check for debug/exposed endpoints."""
        debug_patterns = [
            (r'@app\.route\s*\(\s*["\']/debug', "debug route"),
            (r'@app\.route\s*\(\s*["\']/health.*debug', "debug health route"),
            (r'print\s*\(\s*.*password', "print password"),
            (r'print\s*\(\s*.*secret', "print secret"),
            (r'print\s*\(\s*.*token', "print token"),
            (r'console\.log\s*\(\s*.*password', "console.log password"),
        ]
        
        for i, line in enumerate(lines, 1):
            for pattern, desc in debug_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    self._add_finding(
                        title=f"Debug/Exposed Information",
                        description=f"{desc} detected - may leak sensitive information",
                        severity=Severity.MEDIUM,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="DEBUG_EXPOSURE",
                        recommendation="Remove debug endpoints in production. Use proper logging with appropriate levels. Never log secrets.",
                        cwe="CWE-489",
                    )
    
    def _check_missing_auth(self, file_path: Path, lines: List[str]):
        """Check for missing authentication on sensitive endpoints."""
        auth_patterns = [
            (r'@app\.(get|post|put|delete|patch)\s*\(', "route without auth"),
        ]
        
        # This is a simplified check - in practice would need more context
        for i, line in enumerate(lines, 1):
            if re.search(r'@app\.(get|post|put|delete|patch)\s*\(', line):
                # Check if next few lines have auth dependency
                context = lines[i:i+5]
                has_auth = any('Depends' in l and ('auth' in l.lower() or 'current_user' in l.lower() or 'token' in l.lower()) for l in context)
                if not has_auth and '/health' not in line and '/docs' not in line and '/openapi' not in line:
                    self._add_finding(
                        title="Potential Missing Authentication",
                        description="Route may be missing authentication dependency",
                        severity=Severity.LOW,
                        file=str(file_path.relative_to(self.project_root)),
                        line=i,
                        rule="MISSING_AUTH",
                        recommendation="Add authentication dependencies to sensitive endpoints. Use FastAPI's Depends with auth functions.",
                        cwe="CWE-306",
                    )
    
    def _ast_checks(self, file_path: Path, tree: ast.AST):
        """AST-based security checks."""
        for node in ast.walk(tree):
            # Check for eval/exec
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in ['eval', 'exec', 'compile']:
                        self._add_finding(
                            title="Dynamic Code Execution",
                            description=f"Use of {node.func.id}() detected - allows arbitrary code execution",
                            severity=Severity.CRITICAL,
                            file=str(file_path.relative_to(self.project_root)),
                            line=node.lineno,
                            rule="DYNAMIC_CODE_EXECUTION",
                            recommendation="Avoid eval/exec. Use safe alternatives like ast.literal_eval for parsing literals.",
                            cwe="CWE-95",
                        )
            
            # Check for assert in production code
            if isinstance(node, ast.Assert):
                self._add_finding(
                    title="Assert Statement",
                    description="Assert statement found - may be disabled in production (-O flag)",
                    severity=Severity.LOW,
                    file=str(file_path.relative_to(self.project_root)),
                    line=node.lineno,
                    rule="ASSERT_IN_PRODUCTION",
                    recommendation="Use explicit if/raise instead of assert for validation.",
                    cwe="CWE-617",
                )


def run_bandit_scan(project_root: str) -> List[Dict]:
    """Run bandit security linter if available."""
    try:
        result = subprocess.run(
            ["bandit", "-r", project_root, "-f", "json"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode in [0, 1]:  # 0 = no issues, 1 = issues found
            return json.loads(result.stdout).get("results", [])
    except (subprocess.SubprocessError, FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def run_safety_check(project_root: str) -> List[Dict]:
    """Run safety check for vulnerable dependencies."""
    try:
        result = subprocess.run(
            ["safety", "check", "--json"],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=project_root,
        )
        if result.returncode in [0, 1]:
            return json.loads(result.stdout)
    except (subprocess.SubprocessError, FileNotFoundError, json.JSONDecodeError):
        pass
    return []


def run_audit(project_root: str) -> Dict[str, Any]:
    """Run complete security audit."""
    auditor = SecurityAuditor(project_root)
    
    print("Scanning Python files...")
    findings = auditor.scan_python_files()
    
    print("Running bandit scan...")
    bandit_results = run_bandit_scan(project_root)
    
    print("Running safety check...")
    safety_results = run_safety_check(project_root)
    
    # Aggregate results
    severity_counts = {s.value: 0 for s in Severity}
    for finding in findings:
        severity_counts[finding.severity.value] += 1
    
    for result in bandit_results:
        severity = result.get("issue_severity", "").lower()
        if severity in severity_counts:
            severity_counts[severity] += 1
    
    for result in safety_results:
        severity_counts["medium"] += 1  # safety doesn't have severity
    
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project_root": project_root,
        "summary": {
            "total_findings": len(findings) + len(bandit_results) + len(safety_results),
            "by_severity": severity_counts,
        },
        "findings": [asdict(f) for f in findings],
        "bandit_results": bandit_results,
        "safety_results": safety_results,
    }
    
    return report


def print_report(report: Dict[str, Any]):
    """Print audit report."""
    print("\n" + "=" * 60)
    print("SECURITY AUDIT REPORT")
    print("=" * 60)
    print(f"Timestamp: {report['timestamp']}")
    print(f"Project: {report['project_root']}")
    print(f"\nSummary:")
    print(f"  Total Findings: {report['summary']['total_findings']}")
    for severity, count in report['summary']['by_severity'].items():
        if count > 0:
            print(f"  {severity.upper()}: {count}")
    
    print(f"\nFindings:")
    for finding in report['findings']:
        print(f"\n  [{finding['id']}] {finding['title']}")
        print(f"    Severity: {finding['severity'].upper()}")
        print(f"    File: {finding['file']}:{finding['line']}")
        print(f"    Rule: {finding['rule']}")
        print(f"    Description: {finding['description']}")
        print(f"    Recommendation: {finding['recommendation']}")
        if finding['cwe']:
            print(f"    CWE: {finding['cwe']}")


if __name__ == "__main__":
    import sys
    project_root = sys.argv[1] if len(sys.argv) > 1 else "."
    report = run_audit(project_root)
    print_report(report)
    
    # Exit with error code if critical/high findings
    critical_high = sum(1 for f in report['findings'] if f['severity'] in ['critical', 'high'])
    if critical_high > 0:
        print(f"\n❌ Audit failed: {critical_high} critical/high findings")
        sys.exit(1)
    else:
        print("\n✅ Audit passed: No critical/high findings")
        sys.exit(0)