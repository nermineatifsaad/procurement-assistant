"""
Simple Evaluation Script

Run this script to evaluate your Procurement Assistant in one command.
It will generate ground truth and run evaluation automatically.
"""

import os
import sys
import subprocess
from pathlib import Path


def main():
    print("=" * 80)
    print("PROCUREMENT ASSISTANT EVALUATION")
    print("=" * 80)
    print()

    # Check if we're in the right directory
    if not os.path.exists('evaluation'):
        print("Error: Please run this script from the procurement-assistant root directory")
        sys.exit(1)

    # Step 1: Generate ground truth
    print("STEP 1: Generating Ground Truth")
    print("-" * 80)
    print("Running direct MongoDB queries to get correct answers...\n")

    result = subprocess.run(
        [sys.executable, "evaluation/ground_truth_generator.py"],
        capture_output=False
    )

    if result.returncode != 0:
        print("\n[FAILED] Ground truth generation failed!")
        print("Please check the error messages above.")
        sys.exit(1)

    print("\n[SUCCESS] Ground truth generated successfully!\n")

    # Step 2: Run evaluation
    print("STEP 2: Running Evaluation")
    print("-" * 80)
    print("Testing AI assistant and comparing with ground truth...\n")

    result = subprocess.run(
        [sys.executable, "evaluation/run_evaluation.py"],
        capture_output=False
    )

    if result.returncode != 0:
        print("\n[FAILED] Evaluation failed!")
        print("Please check the error messages above.")
        sys.exit(1)

    print("\n[SUCCESS] Evaluation complete!")
    print()
    print("=" * 80)
    print("Next Steps:")
    print("  1. Open the HTML report in your browser")
    print("  2. Look for: evaluation/reports/evaluation_report_*.html")
    print("  3. Review detailed results and metrics")
    print("=" * 80)


if __name__ == "__main__":
    main()
