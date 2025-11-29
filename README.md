# California Procurement Assistant

An AI-powered conversational assistant that analyzes California state procurement data through natural language queries. Built with LangChain, LangGraph, and OpenAI .

## Overview

This system translates natural language questions into MongoDB queries, executes them against a procurement database, and returns intelligent, contextual answers. It uses a multi-agent architecture powered by LangGraph for query analysis, generation, execution, and response formulation.

### Key Features

- Natural language query interface with conversational AI
- Automated MongoDB query generation from user questions
- Multi-agent workflow orchestration using LangGraph
- Interactive Streamlit web interface with debug mode
- Comprehensive LLM-based evaluation framework
- Support for complex aggregations and time-series analysis

## Quick Start

### Prerequisites

- Python 3.9+
- MongoDB (local or cloud)
- OpenAI API key

### Installation

1. **Clone and setup environment**
   ```bash
   git clone <repository-url>
   cd procurement-assistant
   python -m venv venv

   # Activate virtual environment
   # Windows: venv\Scripts\activate
   # Linux/Mac: source venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Configure environment variables**

   Create `.env` file:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   MONGODB_URI=mongodb://localhost:27017/
   DATABASE_NAME=procurement_db
   COLLECTION_NAME=procurement
   LOG_LEVEL=INFO
   ```

3. **Load dataset**

   Download the [California State Procurement Dataset](https://www.kaggle.com/datasets/sohier/large-purchases-by-the-state-of-ca) and place `procurement.csv` in the `data/` directory.

   ```bash
   python load_data.py
   ```

4. **Launch application**
   ```bash
   streamlit run app.py
   ```

   Access at `http://localhost:8501`

## Usage

### Example Queries

```
- "What are the top 5 most frequently ordered items?"
- "Which department spent the most money?"
- "How many orders were created in Q1 2023?"
- "Show me total spending by quarter"
- "What was the average order value last year?"
- "Which suppliers received the most orders?"
```

### Debug Mode

Enable in the sidebar to view:
- Query analysis and intent recognition
- Generated MongoDB aggregation pipelines
- Raw query results before natural language processing

## Architecture

```
User Query → Query Analysis → Query Generation → Query Execution → Answer Formulation
```

**Components:**
1. **Query Analysis Agent** - Parses intent and extracts query parameters
2. **Query Generation Agent** - Constructs MongoDB aggregation pipelines
3. **Execution Engine** - Runs queries and handles errors
4. **Response Formulation** - Converts data into natural language

## Project Structure

```
procurement-assistant/
├── app.py                          # Streamlit application
├── load_data.py                    # Data ingestion pipeline
├── requirements.txt                # Dependencies
├── src/
│   ├── agents/
│   │   └── procurement_agent.py   # LangGraph agent workflow
│   ├── database/
│   │   └── mongo_handler.py       # MongoDB interface
│   ├── tools/
│   │   └── query_tools.py         # Query execution tools
│   └── utils/
│       ├── config.py              # Configuration management
│       └── helpers.py             # Utility functions
└── evaluation/
    ├── ground_truth_generator.py  # Test case generation
    ├── llm_evaluator.py           # LLM-based evaluation
    ├── report_generator.py        # Report creation
    └── run_evaluation.py          # Evaluation pipeline
```

## Evaluation Framework

The system includes an automated evaluation framework using LLM-based semantic comparison.

### Running Evaluations

```bash
# Generate ground truth from database
python evaluation/ground_truth_generator.py

# Run evaluation suite
python evaluation/run_evaluation.py

# With options
python evaluation/run_evaluation.py -g evaluation/data/ground_truth_20240101.json -v
```

### Test Coverage

- **19 test cases** across 6 categories
- **Complexity levels**: Simple, Medium, Complex
- **Query types**: Counting, aggregation, filtering, time-series, ranking

### Performance Benchmarks

| Complexity | Target Accuracy |
|------------|----------------|
| Simple     | > 95%          |
| Medium     | > 85%          |
| Complex    | > 70%          |
| **Overall**| **> 85%**      |

### Report Formats

- **HTML**: Interactive dashboard with visualizations
- **JSON**: Machine-readable results for analysis
- **TXT**: Human-readable summary

## Dataset Information

- **Source**: California State SCPRS (State Contract and Procurement Registration System)
- **Period**: Fiscal years 2012-2015
- **Records**: ~200,000 purchase orders
- **Minimum**: $5,000 per transaction
- **Link**: [Kaggle Dataset](https://www.kaggle.com/datasets/sohier/large-purchases-by-the-state-of-ca)

