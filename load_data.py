"""
Script to load CSV data into MongoDB
Run this first before starting the chatbot
"""

import sys
from src.database.mongo_handler import MongoDBHandler
from src.utils.helpers import load_environment, setup_logging
import logging

setup_logging()
logger = logging.getLogger(__name__)

def main():
    """Load procurement data into MongoDB"""
    try:
        # Load environment
        env = load_environment()
        
        # Initialize MongoDB handler
        logger.info("Connecting to MongoDB...")
        db_handler = MongoDBHandler(
            env['mongodb_uri'],
            env['database_name']
        )
        
        # Test connection
        if not db_handler.test_connection():
            logger.error("Failed to connect to MongoDB")
            return
        
        # Load CSV file
        csv_path = input("Enter path to CSV file (or press Enter for 'data/procurement.csv'): ").strip()
        if not csv_path:
            csv_path = "data/procurement.csv"
        
        logger.info(f"Loading data from {csv_path}...")
        result = db_handler.load_csv_to_mongodb(
            csv_path,
            env['collection_name']
        )
        
        print(f"\n{result}")
        
        # Show schema
        logger.info("Fetching schema information...")
        schema = db_handler.get_collection_schema(env['collection_name'])
        
        print(f"\n📊 Collection Schema:")
        print(f"Documents: {schema.get('document_count', 0)}")
        print(f"\nFields:")
        for field, field_type in schema.get('fields', {}).items():
            print(f"  - {field}: {field_type}")
        
        db_handler.close()
        logger.info("Data loading complete!")
        
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()