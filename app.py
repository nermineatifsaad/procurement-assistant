import streamlit as st
from langchain_openai import ChatOpenAI
from src.database.mongo_handler import MongoDBHandler
from src.tools.query_tools import MongoDBQueryTool
from src.agents.procurement_agent import ProcurementAgent
from src.utils.helpers import load_environment, setup_logging
import logging
import json

# Setup
setup_logging()
logger = logging.getLogger(__name__)

# Page config
st.set_page_config(
    page_title="California Procurement Assistant",
    page_icon="🛒",
    layout="wide"
)

st.title("🛒 California Procurement Assistant")
st.markdown("Ask questions about California state procurement data using natural language")

# Initialize system
@st.cache_resource
def init_system():
    """Initialize all components"""
    try:
        # Load environment
        env = load_environment()

        # MongoDB connection
        db_handler = MongoDBHandler(
            env['mongodb_uri'],
            env['database_name']
        )

        # Test connection
        if not db_handler.test_connection():
            st.error("❌ Failed to connect to MongoDB")
            st.stop()

        # Get schema
        schema = db_handler.get_collection_schema(env['collection_name'])

        # Check if collection has data
        if schema.get('document_count', 0) == 0:
            st.warning("⚠️ Database is empty. Please load data first using `python load_data.py`")
            st.info("📥 See data/README.md for instructions on downloading the dataset")

        # Create MongoDB tool
        mongo_tool_instance = MongoDBQueryTool(db_handler, env['collection_name'])
        mongo_tool = mongo_tool_instance.create_langchain_tool()

        # Initialize LLM
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            api_key=env['openai_api_key']
        )

        # Create agent
        agent = ProcurementAgent(llm, mongo_tool, schema)

        logger.info("✅ System initialized successfully")
        return agent, schema, db_handler

    except Exception as e:
        logger.error(f"Initialization error: {e}")
        st.error(f"❌ Error initializing system: {e}")
        st.stop()

# Cleanup function for MongoDB connection
def cleanup_resources():
    """Clean up resources on app shutdown"""
    if 'db_handler' in st.session_state and st.session_state.db_handler:
        try:
            st.session_state.db_handler.close()
            logger.info("MongoDB connection closed")
        except Exception as e:
            logger.error(f"Error closing MongoDB connection: {e}")

# Initialize
agent, schema, db_handler = init_system()

# Store db_handler in session state for cleanup
if 'db_handler' not in st.session_state:
    st.session_state.db_handler = db_handler

# Sidebar
with st.sidebar:
    st.header("📊 Database Info")
    st.write(f"**Documents:** {schema.get('document_count', 0):,}")
    
    st.header("💡 Example Questions")
    examples = [
        "What is the total amount spent on all purchases?",
        "Which department spent the most money?",
        "What are the top 5 most frequently ordered items?",
        "Show me total spending by quarter",
        "How many orders were created in Q1 2023?",
        "What was the average order value in 2014",
        "Show me all suppliers"
    ]
    
    for example in examples:
        if st.button(example, key=example, use_container_width=True):
            st.session_state.current_query = example
    
    st.divider()
    
    # Show schema
    with st.expander("View Database Schema"):
        st.json(schema.get('fields', {}))
    
    # Debug mode
    st.session_state.debug_mode = st.checkbox("🔧 Debug Mode", value=False)

# Chat interface
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # Show debug info if available
        if st.session_state.get("debug_mode") and "debug" in message:
            with st.expander("🔍 Debug Info"):
                st.json(message["debug"])

# Handle example query click
if "current_query" in st.session_state:
    prompt = st.session_state.current_query
    del st.session_state.current_query
else:
    prompt = st.chat_input("Ask about procurement data...")

if prompt:
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Get agent response
    with st.chat_message("assistant"):
        with st.spinner("🤔 Analyzing query..."):
            try:
                # Run agent
                result = agent.run(prompt)
                
                # Display answer
                response = result.get("final_answer", "Sorry, I couldn't generate an answer.")
                st.markdown(response)
                
                # Prepare debug info
                debug_info = {
                    "query_analysis": result.get("query_analysis", ""),
                    "generated_query": result.get("generated_query", ""),
                    "results_preview": str(result.get("query_results", ""))[:500]
                }
                
                # Store message
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response,
                    "debug": debug_info
                })
                
                # Show debug in current response
                if st.session_state.get("debug_mode"):
                    with st.expander("🔍 Debug Info"):
                        st.subheader("Query Analysis")
                        st.text(debug_info["query_analysis"])
                        
                        st.subheader("Generated MongoDB Query")
                        st.code(debug_info["generated_query"], language="json")
                        
                        st.subheader("Results Preview")
                        st.text(debug_info["results_preview"])
                
            except Exception as e:
                error_msg = f"❌ Error: {str(e)}"
                st.error(error_msg)
                logger.error(f"Query error: {e}", exc_info=True)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg
                })

# Clear chat button
if st.sidebar.button("🗑️ Clear Chat", use_container_width=True):
    st.session_state.messages = []
    st.rerun()