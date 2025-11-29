"""
Evaluation Report Generator

Generates comprehensive evaluation reports with metrics and visualizations.
"""

import json
from typing import List, Dict, Any
from datetime import datetime
from collections import defaultdict
from llm_evaluator import LLMEvaluationResult


class ReportGenerator:
    """Generates evaluation reports"""

    @staticmethod
    def calculate_overall_metrics(evaluations: List[LLMEvaluationResult]) -> Dict[str, Any]:
        """Calculate overall performance metrics"""

        total = len(evaluations)
        correct = sum(1 for e in evaluations if e.is_correct)
        incorrect = total - correct

        # Average confidence score
        avg_accuracy = sum(e.confidence for e in evaluations) / total if total > 0 else 0.0

        # Accuracy by category
        category_stats = defaultdict(lambda: {'total': 0, 'correct': 0, 'avg_accuracy': 0.0})
        for e in evaluations:
            category_stats[e.category]['total'] += 1
            if e.is_correct:
                category_stats[e.category]['correct'] += 1
            category_stats[e.category]['avg_accuracy'] += e.confidence

        # Calculate averages
        for category, stats in category_stats.items():
            stats['accuracy_rate'] = (stats['correct'] / stats['total'] * 100) if stats['total'] > 0 else 0.0
            stats['avg_accuracy'] = (stats['avg_accuracy'] / stats['total']) if stats['total'] > 0 else 0.0

        # Accuracy by complexity
        complexity_stats = defaultdict(lambda: {'total': 0, 'correct': 0, 'avg_accuracy': 0.0})
        for e in evaluations:
            complexity_stats[e.complexity]['total'] += 1
            if e.is_correct:
                complexity_stats[e.complexity]['correct'] += 1
            complexity_stats[e.complexity]['avg_accuracy'] += e.confidence

        # Calculate averages
        for complexity, stats in complexity_stats.items():
            stats['accuracy_rate'] = (stats['correct'] / stats['total'] * 100) if stats['total'] > 0 else 0.0
            stats['avg_accuracy'] = (stats['avg_accuracy'] / stats['total']) if stats['total'] > 0 else 0.0

        return {
            'total_tests': total,
            'correct': correct,
            'incorrect': incorrect,
            'accuracy_rate': (correct / total * 100) if total > 0 else 0.0,
            'average_accuracy_score': round(avg_accuracy, 3),
            'by_category': dict(category_stats),
            'by_complexity': dict(complexity_stats)
        }

    @staticmethod
    def generate_text_report(evaluations: List[LLMEvaluationResult], output_file: str = None) -> str:
        """Generate a text-based evaluation report"""

        metrics = ReportGenerator.calculate_overall_metrics(evaluations)

        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("PROCUREMENT ASSISTANT EVALUATION REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")

        # Overall Summary
        report_lines.append("OVERALL PERFORMANCE")
        report_lines.append("-" * 80)
        report_lines.append(f"Total Test Cases:        {metrics['total_tests']}")
        report_lines.append(f"Correct Answers:         {metrics['correct']} ({metrics['accuracy_rate']:.1f}%)")
        report_lines.append(f"Incorrect Answers:       {metrics['incorrect']}")
        report_lines.append(f"Average Accuracy Score:  {metrics['average_accuracy_score']:.3f}")
        report_lines.append("")

        # Performance by Category
        report_lines.append("PERFORMANCE BY CATEGORY")
        report_lines.append("-" * 80)
        for category, stats in sorted(metrics['by_category'].items()):
            report_lines.append(f"\n{category}:")
            report_lines.append(f"  Total:         {stats['total']}")
            report_lines.append(f"  Correct:       {stats['correct']} ({stats['accuracy_rate']:.1f}%)")
            report_lines.append(f"  Avg Accuracy:  {stats['avg_accuracy']:.3f}")

        report_lines.append("")

        # Performance by Complexity
        report_lines.append("PERFORMANCE BY COMPLEXITY")
        report_lines.append("-" * 80)
        for complexity, stats in sorted(metrics['by_complexity'].items()):
            report_lines.append(f"\n{complexity.upper()}:")
            report_lines.append(f"  Total:         {stats['total']}")
            report_lines.append(f"  Correct:       {stats['correct']} ({stats['accuracy_rate']:.1f}%)")
            report_lines.append(f"  Avg Accuracy:  {stats['avg_accuracy']:.3f}")

        report_lines.append("")
        report_lines.append("")

        # Detailed Results
        report_lines.append("DETAILED TEST RESULTS")
        report_lines.append("=" * 80)

        # Group by category
        by_category = defaultdict(list)
        for e in evaluations:
            by_category[e.category].append(e)

        for category in sorted(by_category.keys()):
            report_lines.append(f"\n{category}")
            report_lines.append("-" * 80)

            for e in by_category[category]:
                status = "✓ PASS" if e.is_correct else "✗ FAIL"
                report_lines.append(f"\n[{e.test_id}] {status} (Confidence: {e.confidence:.2f})")
                report_lines.append(f"Question: {e.question}")
                report_lines.append(f"Ground Truth: {e.ground_truth}")
                report_lines.append(f"AI Answer: {e.ai_answer[:200]}...")
                report_lines.append(f"Explanation: {e.explanation}")

        report_lines.append("")
        report_lines.append("=" * 80)

        # Failed Tests Summary
        failed = [e for e in evaluations if not e.is_correct]
        if failed:
            report_lines.append("\nFAILED TESTS SUMMARY")
            report_lines.append("-" * 80)
            for e in failed:
                report_lines.append(f"\n{e.test_id}: {e.question}")
                report_lines.append(f"  Reason: {e.explanation}")

        report_lines.append("")
        report_lines.append("=" * 80)

        report = "\n".join(report_lines)

        # Save to file if specified
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report)

        return report

    @staticmethod
    def generate_json_report(evaluations: List[LLMEvaluationResult], metrics: Dict[str, Any], output_file: str):
        """Generate a JSON evaluation report"""

        # Convert evaluations to dict
        evaluations_data = []
        for e in evaluations:
            evaluations_data.append({
                'test_id': e.test_id,
                'question': e.question,
                'category': e.category,
                'complexity': e.complexity,
                'ground_truth': e.ground_truth,
                'ai_answer': e.ai_answer,
                'is_correct': e.is_correct,
                'confidence': e.confidence,
                'explanation': e.explanation
            })

        report = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_tests': len(evaluations)
            },
            'metrics': metrics,
            'evaluations': evaluations_data
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)

    @staticmethod
    def generate_html_report(evaluations: List[LLMEvaluationResult], metrics: Dict[str, Any], output_file: str):
        """Generate an HTML evaluation report with visualization"""

        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Procurement Assistant Evaluation Report</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        h1, h2, h3 {{
            color: #333;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .metric-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .metric-card h3 {{
            margin-top: 0;
            color: #667eea;
        }}
        .metric-value {{
            font-size: 2em;
            font-weight: bold;
            color: #333;
        }}
        .metric-label {{
            color: #666;
            font-size: 0.9em;
        }}
        .section {{
            background: white;
            padding: 25px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .test-result {{
            border-left: 4px solid #ddd;
            padding: 15px;
            margin-bottom: 15px;
            background: #f9f9f9;
        }}
        .test-result.pass {{
            border-left-color: #4caf50;
        }}
        .test-result.fail {{
            border-left-color: #f44336;
        }}
        .test-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }}
        .test-id {{
            font-weight: bold;
            color: #667eea;
        }}
        .status {{
            padding: 5px 10px;
            border-radius: 4px;
            font-size: 0.9em;
            font-weight: bold;
        }}
        .status.pass {{
            background: #4caf50;
            color: white;
        }}
        .status.fail {{
            background: #f44336;
            color: white;
        }}
        .question {{
            font-weight: bold;
            margin-bottom: 10px;
        }}
        .details {{
            display: grid;
            gap: 10px;
            font-size: 0.9em;
        }}
        .detail-row {{
            display: grid;
            grid-template-columns: 150px 1fr;
            gap: 10px;
        }}
        .detail-label {{
            color: #666;
            font-weight: bold;
        }}
        .detail-value {{
            color: #333;
        }}
        .progress-bar {{
            width: 100%;
            height: 30px;
            background: #e0e0e0;
            border-radius: 15px;
            overflow: hidden;
            margin-top: 10px;
        }}
        .progress-fill {{
            height: 100%;
            background: linear-gradient(90deg, #4caf50 0%, #8bc34a 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: bold;
            transition: width 0.3s;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #667eea;
            color: white;
            font-weight: bold;
        }}
        tr:hover {{
            background: #f5f5f5;
        }}
        .ai-answer {{
            max-height: 100px;
            overflow-y: auto;
            background: white;
            padding: 10px;
            border-radius: 4px;
            font-family: monospace;
            font-size: 0.85em;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Procurement Assistant Evaluation Report</h1>
        <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    </div>

    <div class="summary">
        <div class="metric-card">
            <h3>Total Tests</h3>
            <div class="metric-value">{metrics['total_tests']}</div>
        </div>
        <div class="metric-card">
            <h3>Accuracy Rate</h3>
            <div class="metric-value">{metrics['accuracy_rate']:.1f}%</div>
            <div class="progress-bar">
                <div class="progress-fill" style="width: {metrics['accuracy_rate']:.1f}%">
                    {metrics['correct']}/{metrics['total_tests']}
                </div>
            </div>
        </div>
        <div class="metric-card">
            <h3>Avg Accuracy Score</h3>
            <div class="metric-value">{metrics['average_accuracy_score']:.3f}</div>
        </div>
        <div class="metric-card">
            <h3>Failed Tests</h3>
            <div class="metric-value" style="color: #f44336;">{metrics['incorrect']}</div>
        </div>
    </div>

    <div class="section">
        <h2>Performance by Category</h2>
        <table>
            <thead>
                <tr>
                    <th>Category</th>
                    <th>Total</th>
                    <th>Correct</th>
                    <th>Accuracy Rate</th>
                    <th>Avg Score</th>
                </tr>
            </thead>
            <tbody>
"""

        for category, stats in sorted(metrics['by_category'].items()):
            html += f"""
                <tr>
                    <td>{category}</td>
                    <td>{stats['total']}</td>
                    <td>{stats['correct']}</td>
                    <td>{stats['accuracy_rate']:.1f}%</td>
                    <td>{stats['avg_accuracy']:.3f}</td>
                </tr>
"""

        html += """
            </tbody>
        </table>
    </div>

    <div class="section">
        <h2>Performance by Complexity</h2>
        <table>
            <thead>
                <tr>
                    <th>Complexity</th>
                    <th>Total</th>
                    <th>Correct</th>
                    <th>Accuracy Rate</th>
                    <th>Avg Score</th>
                </tr>
            </thead>
            <tbody>
"""

        for complexity, stats in sorted(metrics['by_complexity'].items()):
            html += f"""
                <tr>
                    <td>{complexity.upper()}</td>
                    <td>{stats['total']}</td>
                    <td>{stats['correct']}</td>
                    <td>{stats['accuracy_rate']:.1f}%</td>
                    <td>{stats['avg_accuracy']:.3f}</td>
                </tr>
"""

        html += """
            </tbody>
        </table>
    </div>

    <div class="section">
        <h2>Detailed Test Results</h2>
"""

        # Group by category
        by_category = defaultdict(list)
        for e in evaluations:
            by_category[e.category].append(e)

        for category in sorted(by_category.keys()):
            html += f"<h3>{category}</h3>"

            for e in by_category[category]:
                status_class = "pass" if e.is_correct else "fail"
                status_text = "PASS" if e.is_correct else "FAIL"

                html += f"""
        <div class="test-result {status_class}">
            <div class="test-header">
                <span class="test-id">{e.test_id}</span>
                <span class="status {status_class}">{status_text} (Confidence: {e.confidence:.2f})</span>
            </div>
            <div class="question">{e.question}</div>
            <div class="details">
                <div class="detail-row">
                    <span class="detail-label">Ground Truth:</span>
                    <span class="detail-value">{e.ground_truth}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">AI Answer:</span>
                    <div class="ai-answer">{e.ai_answer}</div>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Explanation:</span>
                    <span class="detail-value">{e.explanation}</span>
                </div>
            </div>
        </div>
"""

        html += """
    </div>
</body>
</html>
"""

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
