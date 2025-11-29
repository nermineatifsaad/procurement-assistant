"""
Evaluation Runner

This script runs the complete evaluation pipeline:
1. Loads ground truth test cases
2. Runs AI assistant against each test case
3. Compares AI answers with ground truth
4. Generates evaluation reports
"""

import os
import sys
import json
import argparse
from datetime import datetime
from typing import List, Dict, Any
from bson import ObjectId

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from src.database.mongo_handler import MongoDBHandler
from src.agents.procurement_agent import ProcurementAgent
from src.tools.query_tools import MongoDBQueryTool
from llm_evaluator import LLMEvaluator
from report_generator import ReportGenerator


def json_serializer(obj):
    """Custom JSON serializer for objects not serializable by default"""
    if isinstance(obj, ObjectId):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    # Handle LangChain messages
    if hasattr(obj, 'content'):
        return obj.content
    # Handle any object with a dict() method
    if hasattr(obj, 'dict'):
        return obj.dict()
    # Handle any object with __dict__
    if hasattr(obj, '__dict__'):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


class EvaluationRunner:
    """Runs the complete evaluation pipeline"""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.db_handler = None
        self.agent = None
        self.evaluator = LLMEvaluator()

    def initialize(self):
        """Initialize database and AI agent"""
        print("Initializing evaluation environment...")

        # Load environment
        load_dotenv()

        # Get MongoDB settings from environment
        connection_string = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
        database_name = os.getenv('DATABASE_NAME', 'procurement_db')
        collection_name = os.getenv('COLLECTION_NAME', 'procurement')

        # Initialize database
        print("  Connecting to MongoDB...")
        self.db_handler = MongoDBHandler(connection_string, database_name)
        self.collection_name = collection_name

        if not self.db_handler.test_connection():
            raise Exception("Failed to connect to MongoDB")

        # Check if collection has data
        collection = self.db_handler.db[collection_name]
        count = collection.count_documents({})
        if count == 0:
            raise Exception("Collection is empty. Please load data first.")

        print(f"  Found {count:,} documents in collection")

        # Get schema
        schema_info = self.db_handler.get_collection_schema(collection_name)

        # Initialize LLM
        print("  Initializing LLM...")
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        # Initialize MongoDB query tool
        print("  Creating MongoDB Query Tool...")
        mongo_tool_instance = MongoDBQueryTool(self.db_handler, collection_name)
        mongo_tool = mongo_tool_instance.create_langchain_tool()

        # Initialize agent
        print("  Creating Procurement Agent...")
        self.agent = ProcurementAgent(llm, mongo_tool, schema_info)

        print("  Initialization complete!\n")

    def run_ai_tests(self, test_cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Run AI assistant against all test cases"""

        print(f"Running AI assistant on {len(test_cases)} test cases...\n")

        results = []

        for i, test_case in enumerate(test_cases, 1):
            test_id = test_case['id']
            question = test_case['question']
            category = test_case['category']

            print(f"[{i}/{len(test_cases)}] {test_id}: {question}")

            try:
                # Run the agent
                response = self.agent.run(question)

                # Extract the final answer
                ai_answer = response.get('final_answer', '')

                if self.verbose:
                    print(f"  AI Answer: {ai_answer[:100]}...")

                results.append({
                    'test_id': test_id,
                    'question': question,
                    'category': category,
                    'ai_answer': ai_answer,
                    'full_response': response,
                    'status': 'success',
                    'error': None
                })

                print(f"  [OK] Success\n")

            except Exception as e:
                error_msg = str(e)
                print(f"  [ERROR] {error_msg}\n")

                results.append({
                    'test_id': test_id,
                    'question': question,
                    'category': category,
                    'ai_answer': '',
                    'full_response': None,
                    'status': 'failed',
                    'error': error_msg
                })

        return results

    def evaluate_results(self, test_cases: List[Dict], ai_results: List[Dict]):
        """Evaluate AI results against ground truth"""

        print("Evaluating results using LLM-based evaluation...\n")

        evaluations = self.evaluator.evaluate_batch(test_cases, ai_results)

        return evaluations

    def generate_reports(self, evaluations, output_dir: str):
        """Generate all evaluation reports"""

        print("Generating reports...\n")

        # Calculate metrics
        metrics = ReportGenerator.calculate_overall_metrics(evaluations)

        # Create output directory
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Generate text report
        text_file = os.path.join(output_dir, f'evaluation_report_{timestamp}.txt')
        ReportGenerator.generate_text_report(evaluations, text_file)
        print(f"  Text report saved to: {text_file}")

        # Generate JSON report
        json_file = os.path.join(output_dir, f'evaluation_report_{timestamp}.json')
        ReportGenerator.generate_json_report(evaluations, metrics, json_file)
        print(f"  JSON report saved to: {json_file}")

        # Generate HTML report
        html_file = os.path.join(output_dir, f'evaluation_report_{timestamp}.html')
        ReportGenerator.generate_html_report(evaluations, metrics, html_file)
        print(f"  HTML report saved to: {html_file}")

        return {
            'text': text_file,
            'json': json_file,
            'html': html_file,
            'metrics': metrics
        }

    def run(self, ground_truth_file: str, output_dir: str = None):
        """Run the complete evaluation pipeline"""

        # Set default output directory
        if output_dir is None:
            output_dir = os.path.join(os.path.dirname(__file__), 'reports')

        # Load ground truth
        print(f"Loading ground truth from: {ground_truth_file}\n")

        with open(ground_truth_file, 'r') as f:
            ground_truth_data = json.load(f)

        test_cases = ground_truth_data['test_cases']

        # Filter only successful test cases
        test_cases = [t for t in test_cases if t.get('status') == 'success']

        print(f"Loaded {len(test_cases)} test cases\n")

        # Initialize
        self.initialize()

        # Run AI tests
        ai_results = self.run_ai_tests(test_cases)

        # Save AI results
        ai_results_file = os.path.join(output_dir, f'ai_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
        os.makedirs(output_dir, exist_ok=True)
        with open(ai_results_file, 'w') as f:
            json.dump({
                'metadata': {
                    'generated_at': datetime.now().isoformat(),
                    'total_tests': len(ai_results)
                },
                'results': ai_results
            }, f, indent=2, default=json_serializer)
        print(f"AI results saved to: {ai_results_file}\n")

        # Evaluate results
        evaluations = self.evaluate_results(test_cases, ai_results)

        # Generate reports
        report_files = self.generate_reports(evaluations, output_dir)

        # Print summary
        metrics = report_files['metrics']
        print("\n" + "=" * 80)
        print("EVALUATION SUMMARY")
        print("=" * 80)
        print(f"Total Tests:         {metrics['total_tests']}")
        print(f"Correct:             {metrics['correct']} ({metrics['accuracy_rate']:.1f}%)")
        print(f"Incorrect:           {metrics['incorrect']}")
        print(f"Avg Accuracy Score:  {metrics['average_accuracy_score']:.3f}")
        print("=" * 80)

        # Cleanup
        if self.db_handler:
            self.db_handler.close()

        return report_files


def main():
    """Main entry point"""

    parser = argparse.ArgumentParser(description='Run evaluation of Procurement Assistant')

    parser.add_argument(
        '-g', '--ground-truth',
        type=str,
        help='Path to ground truth JSON file (defaults to latest in evaluation/data/)'
    )

    parser.add_argument(
        '-o', '--output',
        type=str,
        default=None,
        help='Output directory for reports (defaults to evaluation/reports/)'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Verbose output'
    )

    args = parser.parse_args()

    # Find ground truth file
    if args.ground_truth:
        ground_truth_file = args.ground_truth
    else:
        # Find latest ground truth file
        data_dir = os.path.join(os.path.dirname(__file__), 'data')

        if not os.path.exists(data_dir):
            print("Error: Ground truth data directory not found.")
            print("Please run 'python evaluation/ground_truth_generator.py' first.")
            sys.exit(1)

        # Find all ground truth files
        gt_files = [f for f in os.listdir(data_dir) if f.startswith('ground_truth_') and f.endswith('.json')]

        if not gt_files:
            print("Error: No ground truth files found.")
            print("Please run 'python evaluation/ground_truth_generator.py' first.")
            sys.exit(1)

        # Get latest file
        gt_files.sort(reverse=True)
        ground_truth_file = os.path.join(data_dir, gt_files[0])
        print(f"Using latest ground truth file: {gt_files[0]}\n")

    # Check if file exists
    if not os.path.exists(ground_truth_file):
        print(f"Error: Ground truth file not found: {ground_truth_file}")
        sys.exit(1)

    # Run evaluation
    runner = EvaluationRunner(verbose=args.verbose)

    try:
        report_files = runner.run(ground_truth_file, args.output)

        print("\nEvaluation complete!")
        print(f"\nOpen the HTML report in your browser:")
        print(f"  {report_files['html']}")

    except Exception as e:
        print(f"\nError during evaluation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
