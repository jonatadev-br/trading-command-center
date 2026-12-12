#!/usr/bin/env python3
"""Test runner for Trading Command Center."""

import subprocess
import sys
import os


def run_tests(test_path=None, verbose=False, coverage=False, markers=None):
    """Run pytest with specified options."""
    
    cmd = ["python", "-m", "pytest"]
    
    if test_path:
        cmd.append(test_path)
    else:
        cmd.append("app/tests")
    
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend(["--cov=app", "--cov-report=term-missing", "--cov-report=html"])
    
    if markers:
        cmd.extend(["-m", markers])
    
    # Add asyncio mode
    cmd.extend(["--asyncio-mode=auto"])
    
    print(f"Running: {' '.join(cmd)}")
    
    # Run from backend directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    result = subprocess.run(cmd, capture_output=False)
    return result.returncode


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Run Trading Command Center tests")
    parser.add_argument("path", nargs="?", help="Test file or directory to run")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument("-c", "--coverage", action="store_true", help="Generate coverage report")
    parser.add_argument("-m", "--markers", help="Run tests matching marker expression")
    parser.add_argument("--core", action="store_true", help="Run core tests only")
    parser.add_argument("--agents", action="store_true", help="Run agent tests only")
    parser.add_argument("--risk", action="store_true", help="Run risk/backtest tests only")
    
    args = parser.parse_args()
    
    test_path = args.path
    
    if args.core:
        test_path = "app/tests/test_core.py"
    elif args.agents:
        test_path = "app/tests/test_agents.py"
    elif args.risk:
        test_path = "app/tests/test_risk_backtest.py"
    
    exit_code = run_tests(
        test_path=test_path,
        verbose=args.verbose,
        coverage=args.coverage,
        markers=args.markers
    )
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()