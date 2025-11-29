from typing import TypedDict, Annotated, Sequence
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import AIMessage
import operator
import json
import logging
from datetime import datetime
import re

logger = logging.getLogger(__name__)

class AgentState(TypedDict):
    """State for the procurement agent"""
    user_query: str
    schema_info: dict
    generated_query: str
    query_results: str
    final_answer: str
    messages: Annotated[Sequence, operator.add]
    error: str

class ProcurementAgent:
    def __init__(self, llm, mongo_tool, schema_info):
        """
        Initialize the Procurement Agent

        Args:
            llm: Language model instance
            mongo_tool: MongoDB query tool
            schema_info: Database schema information
        """
        self.llm = llm
        self.mongo_tool = mongo_tool
        self.schema_info = schema_info
        self.graph = self._build_graph()

    def _convert_date_strings_to_objects(self, obj):
        """Recursively convert ISO date strings to datetime objects in queries"""
        if isinstance(obj, dict):
            new_obj = {}
            for key, value in obj.items():
                # Convert date string values to datetime objects
                if isinstance(value, str) and re.match(r'\d{4}-\d{2}-\d{2}', value):
                    try:
                        # Parse ISO format date strings
                        new_obj[key] = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    except:
                        new_obj[key] = value
                else:
                    new_obj[key] = self._convert_date_strings_to_objects(value)
            return new_obj
        elif isinstance(obj, list):
            return [self._convert_date_strings_to_objects(item) for item in obj]
        else:
            return obj
    
    def _build_graph(self):
        """Build the LangGraph workflow"""
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("generate_mongodb_query", self.generate_mongodb_query)
        workflow.add_node("execute_query", self.execute_query)
        workflow.add_node("formulate_answer", self.formulate_answer)
        
        # Define the flow
        workflow.set_entry_point("generate_mongodb_query")
        workflow.add_edge("generate_mongodb_query", "execute_query")
        workflow.add_edge("execute_query", "formulate_answer")
        workflow.add_edge("formulate_answer", END)
        
        return workflow.compile()
    
    
    def generate_mongodb_query(self, state: AgentState) -> dict:
        """Generate MongoDB query """
        logger.info("Step 1: Generating MongoDB query")
        
        schema_str = json.dumps(self.schema_info, indent=2, default=str)
        #print("Schema Info:", schema_str)
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a MongoDB aggregation expert. Think step-by-step to build correct queries.

**Schema:** {schema_str}

**DATA MODEL:**
Each document = one line item. Multiple line items per order share same "Purchase Order Number".

**GENERAL INSTRUCTIONS:**

1. **Schema Accuracy:**
   - Always use EXACT field names from schema (preserve spaces, capitalization)
   - Check schema for correct field type: use text fields for unique values, not numeric IDs
   - Verify field exists before using it

2. **Date Operations:**
   - ALWAYS use "Creation Date" field for temporal queries (year, month, quarter)
   - NEVER use "Fiscal Year" string field for date filtering - it's a label, not a date
   - Extract components: $addFields with $year, $month from "Creation Date"
   - Filter dates by matching on extracted components, never use $expr
   - Quarter formula: ceiling of (month / 3)

3. **Understanding What to Count:**
   - Line items = individual document count
   - Orders = unique "Purchase Order Number" values
   - Orders per category = unique order numbers within each category

4. **Grouping Logic:**
   - Single $group when aggregating raw fields (sum prices, count documents)
   - Double $group when counting unique items per category (dedup first, count second)
   - Include ALL relevant dimensions in _id (year+quarter, not quarter alone)

5. **Pipeline Execution Order:**
   - $facet must be first - it splits into parallel pipelines from source data
   - Filter BEFORE aggregation when possible (reduces data processed)
   - Filter AFTER aggregation when filtering on computed values (totals, counts)

6. **Multi-Step Aggregations:**
   - Chain stages logically: filter → group → filter grouped → aggregate
   - Each stage receives output from previous stage
   - Use descriptive field names to track computed values through pipeline

7. **Semantic Understanding:**
   - "Order value/amount" means sum of all line items in that order
   - "Orders above $X" or "purchases above $X" means TOTAL ORDER VALUE > X
   - NEVER filter line items before grouping orders - you'll miss orders with small items that sum to large total
   - Pattern: group by order → filter on order_total → then aggregate
   - Text matching: consider variations in name format (check schema samples)

8. **Relationship Cardinality:**
   - When counting "items per category", decide: unique items or occurrences?
   - If same item can appear in category multiple times, group by BOTH (item + category)
   - Example: orders per supplier where order has multiple suppliers → group by (supplier, order) together
   - Don't use $first/$last for counting - it discards data

**Return ONLY valid JSON with {{"aggregation": [...]}} structure
"""),
            ("user", """User Query: {user_query}



Generate the MongoDB query:""")
        ])
        
        chain = prompt | self.llm
        query_response = chain.invoke({
            "schema_str": schema_str,
            "user_query": state["user_query"]
        })

        # Extract JSON from response
        query_content = query_response.content.strip()

        # Remove markdown code blocks if present
        if query_content.startswith("```"):
            parts = query_content.split("```")
            if len(parts) >= 2:
                query_content = parts[1]
                if query_content.startswith("json"):
                    query_content = query_content[4:]
                query_content = query_content.strip()

        # Clean common JSON formatting issues
        # Remove spaces before MongoDB operators
        query_content = re.sub(r'"\s+\$', '"$', query_content)

        # Validate JSON
        try:
            # Parse and re-stringify to ensure clean JSON
            parsed_query = json.loads(query_content)
            query_content = json.dumps(parsed_query)
            logger.info(f"Generated query: {query_content}")
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON generated: {str(e)}"
            logger.error(error_msg)
            logger.error(f"Query content: {query_content}")
            return {
                "generated_query": json.dumps({"error": error_msg}),
                "error": error_msg,
                "messages": [AIMessage(content=f"Error: {error_msg}")]
            }

        return {
            "generated_query": query_content,
            "messages": [AIMessage(content=f"Generated MongoDB query")]
        }
    
    def execute_query(self, state: AgentState) -> dict:
        """Execute the generated MongoDB query"""
        logger.info("Step 3: Executing MongoDB query")

        try:
            # Parse the query
            query_dict = json.loads(state["generated_query"])

            # Convert date strings to datetime objects
            query_dict = self._convert_date_strings_to_objects(query_dict)

            # Convert back to JSON for the tool
            query_json = json.dumps(query_dict, default=str)

            # Execute query using the tool
            results = self.mongo_tool.invoke(query_json)

            logger.info(f"Query executed successfully, got results")
            #logging.info(f"Results: {results}")

            return {
                "query_results": results,
                "messages": [AIMessage(content="Query executed successfully")]
            }
        except Exception as e:
            error_msg = f"Error executing query: {str(e)}"
            logger.error(error_msg)
            return {
                "query_results": json.dumps({"error": error_msg}),
                "error": error_msg,
                "messages": [AIMessage(content=error_msg)]
            }
    
    def formulate_answer(self, state: AgentState) -> dict:
        """Create a natural language answer from query results with metadata awareness"""
        logger.info("Step 4: Formulating final answer")

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a procurement data assistant. Results include metadata about completeness.

**Metadata Structure:**
{{
    "data": [...],
    "metadata": {{"returned_count": 100, "total_count": 24733, "truncated": true, "query_type": "aggregation"}}
}}

**Response Rules:**

1. **Top-N queries** (user asked "top 5", "top 10"):
   - DO NOT mention total_count
   - Answer: "The top 5 items are: [list]"

2. **Single result** (returned_count=1):
   - Answer: "Q2 2015 had the highest spending"

3. **List all queries** (user asked "all suppliers", "list departments"):
   - Mention total_count to show scope
   - Show first 10-20 as sample
   - Answer: "Found **24,733 suppliers**. Here are the first 10: [list]... Want top by volume?"

**Formatting:**
- **Bold** key numbers/names
- Currency: $1,234,567.89
- Numbers: 1,234,567
- Lists: Show first 10-20 items max

**Examples:**

Q: "Top 5 items"
Result: 5 items, truncated=true, total_count=180030
✅ "The top 5 are: 1. **Medical Supplies** - 2,916 orders..."
❌ DON'T say "out of 180,030 total items"

Be direct and concise."""),
            ("user", """User Question: {user_query}

Query Results: {results}

Provide a helpful answer:""")
        ])
        
        chain = prompt | self.llm
        answer = chain.invoke({
            "user_query": state["user_query"],
            "results": state["query_results"]
        })
        
        logger.info("Answer formulated successfully")
        
        return {
            "final_answer": answer.content,
            "messages": [AIMessage(content=answer.content)]
        }
    
    def run(self, user_query: str) -> dict:
        """
        Run the agent with a user query
        
        Args:
            user_query: The user's question
        
        Returns:
            Dictionary with final answer and intermediate steps
        """
        logger.info(f"Processing query: {user_query}")
        
        initial_state = {
            "user_query": user_query,
            "schema_info": self.schema_info,
            "generated_query": "",
            "query_results": "",
            "final_answer": "",
            "messages": [],
            "error": ""
        }
        
        result = self.graph.invoke(initial_state)
        
        logger.info("Query processing complete")
        return result