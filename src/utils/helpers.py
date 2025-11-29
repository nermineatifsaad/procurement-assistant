import os
from dotenv import load_dotenv
import logging

def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('procurement_assistant.log'),
            logging.StreamHandler()
        ]
    )

def load_environment():
    """Load environment variables"""
    load_dotenv()
    
    required_vars = ['OPENAI_API_KEY', 'MONGODB_URI']
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        raise EnvironmentError(f"Missing required environment variables: {', '.join(missing_vars)}")
    
    return {
        'openai_api_key': os.getenv('OPENAI_API_KEY'),
        'mongodb_uri': os.getenv('MONGODB_URI'),
        'database_name': os.getenv('DATABASE_NAME', 'procurement_db'),
        'collection_name': os.getenv('COLLECTION_NAME', 'procurement')
    }

def format_number(num):
    """Format number with commas"""
    try:
        return f"{num:,}"
    except (TypeError, ValueError, AttributeError):
        return str(num)

def format_currency(amount):
    """Format amount as currency"""
    try:
        return f"${amount:,.2f}"
    except (TypeError, ValueError, AttributeError):
        return str(amount)