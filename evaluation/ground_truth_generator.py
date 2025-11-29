"""
Ground Truth Generator for Procurement Assistant Evaluation

This module generates ground truth answers by directly querying MongoDB
and storing the results for comparison with AI-generated answers.
"""

import os
import sys
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from pymongo import MongoClient
from dotenv import load_dotenv

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.mongo_handler import MongoDBHandler


class GroundTruthGenerator:
    """Generates ground truth answers for evaluation test cases"""

    def __init__(self, db_handler: MongoDBHandler, collection_name: str):
        self.db_handler = db_handler
        self.collection = db_handler.db[collection_name]

    def generate_all_ground_truths(self) -> List[Dict[str, Any]]:
        """Generate ground truth for all test cases"""
        test_cases = [
            # Basic Queries
            {
                "id": "basic_001",
                "category": "Basic Queries",
                "complexity": "simple",
                "question": "How many total purchase orders are in the database?",
                "query_func": self._total_orders,
                "answer_type": "count"
            },
            {
                "id": "basic_002",
                "category": "Basic Queries",
                "complexity": "simple",
                "question": "What is the total amount spent on all purchases?",
                "query_func": self._total_spending,
                "answer_type": "currency"
            },

            # Date-Based Queries
            {
                "id": "date_001",
                "category": "Date-Based Queries",
                "complexity": "medium",
                "question": "How many orders were created in 2013?",
                "query_func": lambda: self._orders_by_year(2013),
                "answer_type": "count"
            },
            {
                "id": "date_002",
                "category": "Date-Based Queries",
                "complexity": "medium",
                "question": "How many orders were created in Q1 2014?",
                "query_func": lambda: self._orders_by_quarter(2014, 1),
                "answer_type": "count"
            },
            {
                "id": "date_003",
                "category": "Date-Based Queries",
                "complexity": "medium",
                "question": "What was the total spending in Q3 2013?",
                "query_func": lambda: self._spending_by_quarter(2013, 3),
                "answer_type": "currency"
            },

            # Spending Analysis
            {
                "id": "spend_001",
                "category": "Spending Analysis",
                "complexity": "medium",
                "question": "Which quarter had the highest total spending and how much was it?",
                "query_func": self._highest_spending_quarter,
                "answer_type": "quarter_amount"
            },
            {
                "id": "spend_002",
                "category": "Spending Analysis",
                "complexity": "medium",
                "question": "What was the average purchase order amount?",
                "query_func": self._average_order_amount,
                "answer_type": "currency"
            },
            {
                "id": "spend_003",
                "category": "Spending Analysis",
                "complexity": "complex",
                "question": "What is the total spending by year in descending order?",
                "query_func": self._spending_by_year,
                "answer_type": "list_year_amount"
            },

            # Item Analysis
            {
                "id": "item_001",
                "category": "Item Analysis",
                "complexity": "medium",
                "question": "What are the top 5 most frequently ordered items?",
                "query_func": lambda: self._top_items_by_frequency(5),
                "answer_type": "list_item_count"
            },
            {
                "id": "item_002",
                "category": "Item Analysis",
                "complexity": "medium",
                "question": "What are the top 3 most expensive individual purchases?",
                "query_func": lambda: self._top_expensive_purchases(3),
                "answer_type": "list_item_amount"
            },
            {
                "id": "item_003",
                "category": "Item Analysis",
                "complexity": "complex",
                "question": "What is the total spending on items containing 'Computer' in the name?",
                "query_func": lambda: self._spending_by_item_keyword("Computer"),
                "answer_type": "currency"
            },

            # Department Analysis
            {
                "id": "dept_001",
                "category": "Department Analysis",
                "complexity": "medium",
                "question": "What are the top 5 departments by total spending?",
                "query_func": lambda: self._top_departments_by_spending(5),
                "answer_type": "list_dept_amount"
            },
            {
                "id": "dept_002",
                "category": "Department Analysis",
                "complexity": "medium",
                "question": "How much did the Department of Corrections and Rehabilitation spend in total?",
                "query_func": lambda: self._department_spending("Corrections and Rehabilitation, Department of"),
                "answer_type": "currency"
            },
            {
                "id": "dept_003",
                "category": "Department Analysis",
                "complexity": "complex",
                "question": "Which department made the most orders and how many?",
                "query_func": self._department_most_orders,
                "answer_type": "dept_count"
            },

            # Supplier Analysis
            {
                "id": "supplier_001",
                "category": "Supplier Analysis",
                "complexity": "medium",
                "question": "What are the top 5 suppliers by number of orders?",
                "query_func": lambda: self._top_suppliers_by_orders(5),
                "answer_type": "list_supplier_count"
            },
            {
                "id": "supplier_002",
                "category": "Supplier Analysis",
                "complexity": "medium",
                "question": "What are the top 5 suppliers by total revenue?",
                "query_func": lambda: self._top_suppliers_by_revenue(5),
                "answer_type": "list_supplier_amount"
            },

            # Complex Multi-Step Queries
            {
                "id": "complex_001",
                "category": "Complex Queries",
                "complexity": "complex",
                "question": "What is the average order value for purchases above $100,000?",
                "query_func": lambda: self._avg_order_above_threshold(100000),
                "answer_type": "currency"
            },
            {
                "id": "complex_002",
                "category": "Complex Queries",
                "complexity": "complex",
                "question": "How many unique suppliers does the database contain?",
                "query_func": self._unique_suppliers_count,
                "answer_type": "count"
            },
            {
                "id": "complex_003",
                "category": "Complex Queries",
                "complexity": "complex",
                "question": "What percentage of total spending occurred in 2014?",
                "query_func": lambda: self._spending_percentage_by_year(2014),
                "answer_type": "percentage"
            }
        ]

        results = []
        print(f"Generating ground truth for {len(test_cases)} test cases...\n")

        for test_case in test_cases:
            print(f"Processing {test_case['id']}: {test_case['question']}")
            try:
                ground_truth = test_case['query_func']()
                test_case['ground_truth'] = ground_truth
                test_case['status'] = 'success'
                test_case['error'] = None
                print(f"  [OK] Ground truth: {ground_truth}\n")
            except Exception as e:
                test_case['ground_truth'] = None
                test_case['status'] = 'failed'
                test_case['error'] = str(e)
                print(f"  [ERROR] {e}\n")

            # Remove the query_func as it's not JSON serializable
            del test_case['query_func']
            results.append(test_case)

        return results

    # Query Functions for Ground Truth

    def _total_orders(self) -> int:
        """Total number of UNIQUE orders"""
        pipeline = [
            {"$group": {"_id": "$Purchase Order Number"}},
            {"$count": "total"}
        ]
        result = list(self.collection.aggregate(pipeline))
        return result[0]['total'] if result else 0

    def _total_spending(self) -> float:
        """Total spending across all orders"""
        pipeline = [
            {"$group": {"_id": None, "total": {"$sum": "$Total Price"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['total'], 2) if result else 0.0

    def _orders_by_year(self, year: int) -> int:
        """Count UNIQUE orders in a specific year"""
        pipeline = [
            {"$addFields": {"year": {"$year": "$Creation Date"}}},
            {"$match": {"year": year}},
            {"$group": {"_id": "$Purchase Order Number"}},  # Group by order number
            {"$count": "total"}
        ]
        result = list(self.collection.aggregate(pipeline))
        return result[0]['total'] if result else 0

    def _orders_by_quarter(self, year: int, quarter: int) -> int:
        """Count UNIQUE orders in a specific quarter"""
        pipeline = [
            {
                "$addFields": {
                    "year": {"$year": "$Creation Date"},
                    "quarter": {"$ceil": {"$divide": [{"$month": "$Creation Date"}, 3]}}
                }
            },
            {"$match": {"year": year, "quarter": quarter}},
            {"$group": {"_id": "$Purchase Order Number"}},  # Group by order number
            {"$count": "total"}
        ]
        result = list(self.collection.aggregate(pipeline))
        return result[0]['total'] if result else 0

    def _spending_by_quarter(self, year: int, quarter: int) -> float:
        """Total spending in a specific quarter"""
        pipeline = [
            {
                "$addFields": {
                    "year": {"$year": "$Creation Date"},
                    "quarter": {"$ceil": {"$divide": [{"$month": "$Creation Date"}, 3]}}
                }
            },
            {"$match": {"year": year, "quarter": quarter}},
            {"$group": {"_id": None, "total": {"$sum": "$Total Price"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['total'], 2) if result else 0.0

    def _highest_spending_quarter(self) -> Dict[str, Any]:
        """Quarter with highest spending"""
        pipeline = [
            {
                "$addFields": {
                    "year": {"$year": "$Creation Date"},
                    "quarter": {"$ceil": {"$divide": [{"$month": "$Creation Date"}, 3]}}
                }
            },
            {
                "$group": {
                    "_id": {"year": "$year", "quarter": "$quarter"},
                    "total": {"$sum": "$Total Price"}
                }
            },
            {"$sort": {"total": -1}},
            {"$limit": 1}
        ]
        result = list(self.collection.aggregate(pipeline))
        if result:
            return {
                "year": result[0]['_id']['year'],
                "quarter": result[0]['_id']['quarter'],
                "amount": round(result[0]['total'], 2)
            }
        return {}

    def _average_order_amount(self) -> float:
        """Average ORDER amount (total value per order)"""
        pipeline = [
            # Step 1: Group by order to get total per order
            {"$group": {"_id": "$Purchase Order Number", "order_total": {"$sum": "$Total Price"}}},
            # Step 2: Calculate average of order totals
            {"$group": {"_id": None, "avg": {"$avg": "$order_total"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['avg'], 2) if result else 0.0

    def _spending_by_year(self) -> List[Dict[str, Any]]:
        """Total spending by year, sorted descending"""
        pipeline = [
            {"$addFields": {"year": {"$year": "$Creation Date"}}},
            {"$group": {"_id": "$year", "total": {"$sum": "$Total Price"}}},
            {"$sort": {"total": -1}}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"year": r['_id'], "amount": round(r['total'], 2)} for r in results]

    def _top_items_by_frequency(self, limit: int) -> List[Dict[str, Any]]:
        """Top N most frequently ordered items"""
        pipeline = [
            {"$group": {"_id": "$Item Name", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"item": r['_id'], "count": r['count']} for r in results]

    def _top_expensive_purchases(self, limit: int) -> List[Dict[str, Any]]:
        """Top N most expensive purchases"""
        pipeline = [
            {"$sort": {"Total Price": -1}},
            {"$limit": limit},
            {"$project": {"Item Name": 1, "Total Price": 1, "_id": 0}}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"item": r['Item Name'], "amount": round(r['Total Price'], 2)} for r in results]

    def _spending_by_item_keyword(self, keyword: str) -> float:
        """Total spending on items containing keyword"""
        pipeline = [
            {"$match": {"Item Name": {"$regex": keyword, "$options": "i"}}},
            {"$group": {"_id": None, "total": {"$sum": "$Total Price"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['total'], 2) if result else 0.0

    def _top_departments_by_spending(self, limit: int) -> List[Dict[str, Any]]:
        """Top N departments by total spending (excluding NULL departments)"""
        pipeline = [
            {"$match": {"Department Name": {"$ne": None}}},  # Exclude NULL departments
            {"$group": {"_id": "$Department Name", "total": {"$sum": "$Total Price"}}},
            {"$sort": {"total": -1}},
            {"$limit": limit}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"department": r['_id'], "amount": round(r['total'], 2)} for r in results]

    def _department_spending(self, department_name: str) -> float:
        """Total spending for a specific department"""
        pipeline = [
            {"$match": {"Department Name": department_name}},
            {"$group": {"_id": None, "total": {"$sum": "$Total Price"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['total'], 2) if result else 0.0

    def _department_most_orders(self) -> Dict[str, Any]:
        """Department with most UNIQUE orders (excluding NULL departments)"""
        pipeline = [
            {"$match": {"Department Name": {"$ne": None}}},  # Exclude NULL departments
            {"$group": {"_id": {"department": "$Department Name", "order": "$Purchase Order Number"}}},
            {"$group": {"_id": "$_id.department", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 1}
        ]
        result = list(self.collection.aggregate(pipeline))
        if result:
            return {"department": result[0]['_id'], "count": result[0]['count']}
        return {}

    def _top_suppliers_by_orders(self, limit: int) -> List[Dict[str, Any]]:
        """Top N suppliers by number of UNIQUE orders"""
        pipeline = [
            {"$group": {"_id": {"supplier": "$Supplier Name", "order": "$Purchase Order Number"}}},
            {"$group": {"_id": "$_id.supplier", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"supplier": r['_id'], "count": r['count']} for r in results]

    def _top_suppliers_by_revenue(self, limit: int) -> List[Dict[str, Any]]:
        """Top N suppliers by total revenue"""
        pipeline = [
            {"$group": {"_id": "$Supplier Name", "total": {"$sum": "$Total Price"}}},
            {"$sort": {"total": -1}},
            {"$limit": limit}
        ]
        results = list(self.collection.aggregate(pipeline))
        return [{"supplier": r['_id'], "amount": round(r['total'], 2)} for r in results]

    def _avg_order_above_threshold(self, threshold: float) -> float:
        """Average ORDER value for orders above threshold"""
        pipeline = [
            # Step 1: Group by order to get total per order
            {"$group": {"_id": "$Purchase Order Number", "order_total": {"$sum": "$Total Price"}}},
            # Step 2: Filter orders above threshold
            {"$match": {"order_total": {"$gt": threshold}}},
            # Step 3: Calculate average of those order totals
            {"$group": {"_id": None, "avg": {"$avg": "$order_total"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['avg'], 2) if result else 0.0

    def _unique_suppliers_count(self) -> int:
        """Count of unique suppliers"""
        return len(self.collection.distinct("Supplier Name"))

    def _spending_percentage_by_year(self, year: int) -> float:
        """Percentage of total spending in a specific year"""
        total_spending = self._total_spending()
        year_spending = self._spending_by_year_value(year)

        if total_spending > 0:
            percentage = (year_spending / total_spending) * 100
            return round(percentage, 2)
        return 0.0

    def _spending_by_year_value(self, year: int) -> float:
        """Total spending in a specific year"""
        pipeline = [
            {"$addFields": {"year": {"$year": "$Creation Date"}}},
            {"$match": {"year": year}},
            {"$group": {"_id": None, "total": {"$sum": "$Total Price"}}}
        ]
        result = list(self.collection.aggregate(pipeline))
        return round(result[0]['total'], 2) if result else 0.0


def main():
    """Main function to generate and save ground truth"""
    # Load environment
    load_dotenv()

    # Get MongoDB settings from environment
    connection_string = os.getenv('MONGODB_URI')
    database_name = os.getenv('DATABASE_NAME')
    collection_name = os.getenv('COLLECTION_NAME')

    # Initialize database
    print("Connecting to MongoDB...")
    db_handler = MongoDBHandler(connection_string, database_name)

    if not db_handler.test_connection():
        print("Failed to connect to MongoDB")
        return

    # Check if collection has data
    collection = db_handler.db[collection_name]
    count = collection.count_documents({})
    if count == 0:
        print("Warning: Collection is empty. Please load data first.")
        return

    print(f"Found {count:,} documents in collection\n")

    # Generate ground truth
    generator = GroundTruthGenerator(db_handler, collection_name)
    test_cases = generator.generate_all_ground_truths()

    # Save to file
    output_dir = os.path.join(os.path.dirname(__file__), 'data')
    os.makedirs(output_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = os.path.join(output_dir, f'ground_truth_{timestamp}.json')

    with open(output_file, 'w') as f:
        json.dump({
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_test_cases': len(test_cases),
                'successful': len([t for t in test_cases if t['status'] == 'success']),
                'failed': len([t for t in test_cases if t['status'] == 'failed']),
                'database_records': count
            },
            'test_cases': test_cases
        }, f, indent=2)

    print(f"\nGround truth saved to: {output_file}")

    # Print summary
    successful = len([t for t in test_cases if t['status'] == 'success'])
    failed = len([t for t in test_cases if t['status'] == 'failed'])

    print(f"\nSummary:")
    print(f"  Total test cases: {len(test_cases)}")
    print(f"  Successful: {successful}")
    print(f"  Failed: {failed}")

    if failed > 0:
        print(f"\nFailed test cases:")
        for test in test_cases:
            if test['status'] == 'failed':
                print(f"  - {test['id']}: {test['error']}")

    db_handler.close()


if __name__ == "__main__":
    main()
