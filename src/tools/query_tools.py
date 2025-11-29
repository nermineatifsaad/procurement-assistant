from langchain_core.tools import Tool
from typing import Optional, Dict, List, Any
import json
import logging
from datetime import datetime
import re

from ..utils.config import QueryLimits, QueryType, DEFAULT_LIMITS


logger = logging.getLogger(__name__)


class MongoDBQueryTool:
    """
    Enhanced MongoDB query tool with intelligent result limiting
    and metadata tracking.

    This tool prevents token overflow while maintaining result accuracy by:
    1. Tracking total counts vs returned counts
    2. Smart limiting based on query type
    3. Result compression for large datasets
    4. Metadata about truncation
    """

    def __init__(self, db_handler, collection_name="procurement"):
        """
        Initialize MongoDB query tool.

        Args:
            db_handler: Database handler instance
            collection_name: Name of the collection to query
        """
        self.db_handler = db_handler
        self.collection_name = collection_name
        self.collection = db_handler.db[collection_name]
        self.limits = DEFAULT_LIMITS
    
    def execute_query(self, query_dict: Dict) -> Dict[str, Any]:
        """
        Execute MongoDB query with metadata about result size.

        Returns both results and metadata about truncation to help
        the LLM understand if it's seeing complete or partial data.

        Args:
            query_dict: Dictionary with 'query' or 'aggregation' key

        Returns:
            Dictionary with 'data', 'metadata', and optional 'statistics'
        """
        try:
            if "aggregation" in query_dict:
                return self._execute_aggregation(query_dict["aggregation"])
            else:
                return self._execute_find(
                    query_dict.get("query", {}),
                    query_dict.get("limit")
                )

        except Exception as e:
            logger.error(f"❌ Query execution error: {e}")
            return {
                "data": [],
                "metadata": {
                    "error": True,
                    "error_message": str(e),
                    "total_count": 0,
                    "returned_count": 0
                }
            }

    def _execute_aggregation(self, pipeline: List[Dict]) -> Dict[str, Any]:
        """
        Execute aggregation with smart result handling.

        Determines total count and whether results are truncated.
        """
        # Check if pipeline already has limit/count
        has_limit = any("$limit" in stage for stage in pipeline)
        has_count = any("$count" in stage for stage in pipeline)

        # If it's a count query, just return the count
        if has_count:
            result = list(self.collection.aggregate(pipeline))
            return {
                "data": result,
                "metadata": {
                    "total_count": result[0].get("total", 0) if result else 0,
                    "returned_count": 1,
                    "is_count_query": True,
                    "truncated": False,
                    "query_type": "count"
                }
            }

        # For aggregation queries (grouping, summing, etc.)
        # First, get total count of groups if possible
        total_count = None
        try:
            count_pipeline = [
                stage for stage in pipeline
                if "$limit" not in stage and "$skip" not in stage
            ]
            count_pipeline.append({"$count": "total"})
            total_result = list(self.collection.aggregate(count_pipeline))
            total_count = total_result[0]["total"] if total_result else 0
        except Exception as e:
            logger.debug(f"Could not determine total count: {e}")
            total_count = None

        # Add limit if not present
        if not has_limit:
            pipeline = pipeline.copy()
            pipeline.append({"$limit": self.limits.MAX_AGGREGATED_GROUPS})

        # Execute aggregation
        results = list(self.collection.aggregate(pipeline))

        # Serialize results
        results = self._serialize_results(results)

        # Determine if truncated
        truncated = total_count is not None and len(results) < total_count

        logger.info(
            f"✅ Aggregation returned {len(results)} results" +
            (f" (total: {total_count})" if total_count else "")
        )

        return {
            "data": results,
            "metadata": {
                "returned_count": len(results),
                "total_count": total_count if total_count is not None else len(results),
                "truncated": truncated,
                "is_aggregation": True,
                "query_type": "aggregation",
                "message": (
                    f"Showing {len(results)} of {total_count} total results"
                    if truncated
                    else f"Showing all {len(results)} results"
                )
            }
        }

    def _execute_find(
        self,
        query: Dict,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute find query with total count.

        Always includes metadata about whether results are truncated.
        """
        # Get total count matching the query
        total_count = self.collection.count_documents(query)

        # Determine appropriate limit
        if limit is None:
            limit = self.limits.MAX_INDIVIDUAL_DOCUMENTS
        else:
            limit = min(limit, self.limits.MAX_INDIVIDUAL_DOCUMENTS)

        # Get limited results
        results = list(self.collection.find(query).limit(limit))
        results = self._serialize_results(results)

        truncated = len(results) < total_count

        logger.info(
            f"✅ Find query returned {len(results)} of {total_count} documents"
        )

        return {
            "data": results,
            "metadata": {
                "returned_count": len(results),
                "total_count": total_count,
                "truncated": truncated,
                "is_find_query": True,
                "query_type": "find",
                "message": (
                    f"Showing {len(results)} of {total_count} documents"
                    if truncated
                    else f"Showing all {total_count} documents"
                )
            }
        }

    def _serialize_results(self, results: List[Dict]) -> List[Dict]:
        """Convert ObjectId and datetime to strings for JSON serialization."""
        for doc in results:
            for key, value in list(doc.items()):
                # Handle ObjectId
                if hasattr(value, '__str__') and type(value).__name__ == 'ObjectId':
                    doc[key] = str(value)
                # Handle datetime
                elif isinstance(value, datetime):
                    doc[key] = value.isoformat()
        return results
    
    def _convert_date_strings_to_objects(self, obj):
        """Recursively convert ISO date strings to datetime objects"""
        if isinstance(obj, dict):
            new_obj = {}
            for key, value in obj.items():
                if isinstance(value, str) and re.match(r'\d{4}-\d{2}-\d{2}', value):
                    try:
                        # Parse ISO format date strings
                        # Remove timezone info and parse as naive datetime
                        clean_value = value.replace('Z', '').replace('+00:00', '').strip()
                        new_obj[key] = datetime.fromisoformat(clean_value)
                    except:
                        new_obj[key] = value
                else:
                    new_obj[key] = self._convert_date_strings_to_objects(value)
            return new_obj
        elif isinstance(obj, list):
            return [self._convert_date_strings_to_objects(item) for item in obj]
        else:
            return obj

    def _tool_wrapper(self, query_string: str) -> str:
        """
        Enhanced wrapper function for LangChain tool with result compression.

        Args:
            query_string: JSON string containing MongoDB query

        Returns:
            JSON string with results and metadata
        """
        try:
            # Parse the query string
            query_dict = json.loads(query_string)

            # Convert date strings to datetime objects
            query_dict = self._convert_date_strings_to_objects(query_dict)

            # Execute query (returns dict with data and metadata)
            result = self.execute_query(query_dict)

            return json.dumps(result, default=str, indent=2)

        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format: {e}"
            logger.error(error_msg)
            return json.dumps({
                "data": [],
                "metadata": {
                    "error": True,
                    "error_message": error_msg
                }
            })
        except Exception as e:
            error_msg = f"Query execution error: {e}"
            logger.error(error_msg)
            return json.dumps({
                "data": [],
                "metadata": {
                    "error": True,
                    "error_message": error_msg
                }
            })
    
    def create_langchain_tool(self) -> Tool:
        """Create a LangChain Tool instance with enhanced metadata support"""
        return Tool(
            name="mongodb_query_executor",
            description="""Execute MongoDB queries on California procurement data.

**Input:** {"query": {...}} OR {"aggregation": [...]}

**Output:**
{
    "data": [...],
    "metadata": {
        "returned_count": 5,
        "total_count": 180030,
        "truncated": true,
        "query_type": "aggregation"
    }
}

**Key Points:**
- COUNT queries ($count): Always complete
- TOP-N queries ($limit N): Returns exactly N, complete for that N
- FIND queries: May be truncated, check metadata
- Always use $limit to prevent overflow
- Prefer aggregations over find""",
            func=self._tool_wrapper
        )