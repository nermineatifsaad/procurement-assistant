import pandas as pd
from pymongo import MongoClient
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MongoDBHandler:
    def __init__(self, connection_string, database_name):
        """Initialize MongoDB connection"""
        try:
            self.client = MongoClient(connection_string)
            self.db = self.client[database_name]
            logger.info(f"Connected to MongoDB database: {database_name}")
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def load_csv_to_mongodb(self, csv_path, collection_name):
        """Load CSV data into MongoDB collection"""
        try:
            logger.info(f"Reading CSV file: {csv_path}")
            df = pd.read_csv(csv_path)
            
            # Data cleaning and preprocessing
            logger.info("Processing data...")
            
            # Convert date columns to datetime
            date_columns = [col for col in df.columns if 'date' in col.lower()]
            for col in date_columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')

            # Convert numeric columns (remove $ and , first)
            numeric_columns = [col for col in df.columns if 'amount' in col.lower() or 'price' in col.lower() or 'quantity' in col.lower()]
            for col in numeric_columns:
                # Remove currency symbols and commas before conversion
                if col in df.columns:
                    df[col] = df[col].astype(str).str.replace('$', '', regex=False).str.replace(',', '', regex=False)
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            # Remove completely empty rows
            df = df.dropna(how='all')

            # Convert Timestamp columns to Python datetime BEFORE converting to dict
            for col in date_columns:
                if col in df.columns:
                    df[col] = df[col].apply(lambda x: x.to_pydatetime() if isinstance(x, pd.Timestamp) else None)

            # Convert to dict and replace NaN with None
            records = df.to_dict('records')

            # Replace any remaining NaN values with None
            for record in records:
                for key, value in record.items():
                    if pd.isna(value):
                        record[key] = None

            logger.info(f"Processed {len(records)} records with proper type conversion")
            
            # Clear existing collection
            collection = self.db[collection_name]
            collection.delete_many({})
            
            # Insert new data
            logger.info(f"Inserting {len(records)} records into {collection_name}...")
            collection.insert_many(records)
            
            # Create indexes for better performance
            collection.create_index([("Creation Date", 1)])
            collection.create_index([("Department", 1)])
            
            logger.info(f"Successfully loaded {len(records)} records")
            return f"✅ Inserted {len(records)} records into {collection_name}"
            
        except Exception as e:
            logger.error(f"Error loading CSV: {e}")
            raise
    
    def get_collection_schema(self, collection_name):
        """Get schema information for the collection"""
        try:
            collection = self.db[collection_name]
            
            # Get sample documents
            sample = collection.find_one()
            if not sample:
                return {"error": "Collection is empty"}
            
            # Get field names and types
            schema = {}
            for key, value in sample.items():
                schema[key] = type(value).__name__
            
            # Get document count
            count = collection.count_documents({})
            
            return {
                "collection": collection_name,
                "document_count": count,
                "fields": schema,
                "sample_document": sample
            }
        except Exception as e:
            logger.error(f"Error getting schema: {e}")
            return {"error": str(e)}
    
    def test_connection(self):
        """Test MongoDB connection"""
        try:
            self.client.admin.command('ping')
            logger.info("✅ MongoDB connection successful")
            return True
        except Exception as e:
            logger.error(f"❌ MongoDB connection failed: {e}")
            return False
    
    def close(self):
        """Close MongoDB connection"""
        self.client.close()
        logger.info("MongoDB connection closed")