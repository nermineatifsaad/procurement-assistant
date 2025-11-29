"""
Configuration for query limits and token management.

This module provides smart limits based on query types to balance
accuracy with token efficiency.
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class QueryType(Enum):
    """Types of queries with different result characteristics"""
    COUNT = "count"              # Returns single count value
    TOP_N = "top_n"              # Returns exactly N items
    AGGREGATION = "aggregation"  # Returns grouped/summarized data
    FIND = "find"                # Returns individual documents
    TIMESERIES = "timeseries"    # Returns time-based data points
    STATISTICS = "statistics"    # Returns statistical summaries


@dataclass
class QueryLimits:
    """
    Configuration for query result limits to prevent token overflow
    while maintaining result accuracy.
    """

    # Result limits by query type
    MAX_INDIVIDUAL_DOCUMENTS: int = 20
    MAX_AGGREGATED_GROUPS: int = 100  

DEFAULT_LIMITS = QueryLimits()
