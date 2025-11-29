"""
LLM-Based Evaluator

Uses GPT-4o-mini to intelligently compare AI answers with ground truth
by understanding semantic meaning rather than just pattern matching.
"""

import os
import sys
from typing import Dict, Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@dataclass
class LLMEvaluationResult:
    """Result of LLM-based evaluation"""
    test_id: str
    question: str
    category: str
    complexity: str
    ground_truth: Any
    ai_answer: str
    is_correct: bool
    confidence: float  # 0.0 to 1.0
    explanation: str


class LLMEvaluator:
    """Uses LLM to evaluate answers by semantic comparison"""

    def __init__(self, model: str = "gpt-4o-mini", temperature: float = 0.0):
        """Initialize LLM evaluator"""
        load_dotenv()
        self.llm = ChatOpenAI(model=model, temperature=temperature)

        # Create evaluation prompt
        self.eval_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert evaluator for a procurement assistant AI system.
Your job is to compare the AI's answer with the correct answer (ground truth) and determine if they match semantically.

You should be lenient with formatting differences but strict about factual accuracy.

Rules:
1. Numbers should match (allow for minor rounding differences < 1%)
2. Lists should have the same items in roughly the same order (top-N queries)
3. Currency amounts should be within 1% tolerance
4. Dates and time periods must match exactly
5. Names can have minor spelling variations
6. The AI answer might be more verbose but should contain the key information

Return your evaluation as JSON with this structure:
{{
    "is_correct": true/false,
    "confidence": 0.0-1.0,
    "explanation": "Brief explanation of why it's correct or incorrect"
}}

Be objective and precise in your evaluation."""),
            ("human", """Question: {question}

Ground Truth Answer: {ground_truth}

AI Answer: {ai_answer}

Answer Type: {answer_type}

Evaluate if the AI answer is correct:""")
        ])

    def evaluate_answer(
        self,
        test_id: str,
        question: str,
        category: str,
        complexity: str,
        ground_truth: Any,
        ai_answer: str,
        answer_type: str
    ) -> LLMEvaluationResult:
        """Evaluate a single answer using LLM"""

        # Format ground truth for display
        if isinstance(ground_truth, (list, dict)):
            import json
            gt_display = json.dumps(ground_truth, indent=2)
        else:
            gt_display = str(ground_truth)

        # Create prompt
        prompt = self.eval_prompt.format_messages(
            question=question,
            ground_truth=gt_display,
            ai_answer=ai_answer,
            answer_type=answer_type
        )

        try:
            # Get LLM evaluation
            response = self.llm.invoke(prompt)
            content = response.content

            # Parse JSON response
            import json
            import re

            # Extract JSON from markdown code blocks if present
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # Try to find JSON object
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0)
                else:
                    json_str = content

            result = json.loads(json_str)

            return LLMEvaluationResult(
                test_id=test_id,
                question=question,
                category=category,
                complexity=complexity,
                ground_truth=ground_truth,
                ai_answer=ai_answer,
                is_correct=result.get('is_correct', False),
                confidence=result.get('confidence', 0.0),
                explanation=result.get('explanation', 'No explanation provided')
            )

        except Exception as e:
            # If LLM evaluation fails, return error result
            return LLMEvaluationResult(
                test_id=test_id,
                question=question,
                category=category,
                complexity=complexity,
                ground_truth=ground_truth,
                ai_answer=ai_answer,
                is_correct=False,
                confidence=0.0,
                explanation=f"Evaluation error: {str(e)}"
            )

    def evaluate_batch(self, test_cases: list, ai_results: list) -> list:
        """Evaluate multiple test cases"""

        # Create mapping of test_id to AI answer
        ai_answers_map = {result['test_id']: result['ai_answer'] for result in ai_results}

        evaluations = []

        for test_case in test_cases:
            test_id = test_case['id']
            ai_answer = ai_answers_map.get(test_id, '')

            if not ai_answer:
                evaluations.append(LLMEvaluationResult(
                    test_id=test_id,
                    question=test_case['question'],
                    category=test_case['category'],
                    complexity=test_case['complexity'],
                    ground_truth=test_case['ground_truth'],
                    ai_answer='',
                    is_correct=False,
                    confidence=0.0,
                    explanation="No AI answer found"
                ))
            else:
                evaluation = self.evaluate_answer(
                    test_id=test_id,
                    question=test_case['question'],
                    category=test_case['category'],
                    complexity=test_case['complexity'],
                    ground_truth=test_case['ground_truth'],
                    ai_answer=ai_answer,
                    answer_type=test_case['answer_type']
                )
                evaluations.append(evaluation)

                # Print progress
                status = "✓ CORRECT" if evaluation.is_correct else "✗ INCORRECT"
                print(f"  [{test_id}] {status} (confidence: {evaluation.confidence:.2f})")

        return evaluations


def main():
    """Test the LLM evaluator"""
    evaluator = LLMEvaluator()

    # Test cases
    test_cases = [
        {
            "question": "How many orders in 2013?",
            "ground_truth": 115309,
            "ai_answer": "There were **115,309** orders created in 2013.",
            "answer_type": "count"
        },
        {
            "question": "What's the total spending?",
            "ground_truth": 151243580498.20,
            "ai_answer": "The total amount spent is **$151,243,580,498.20**.",
            "answer_type": "currency"
        }
    ]

    print("Testing LLM Evaluator:\n")

    for test in test_cases:
        result = evaluator.evaluate_answer(
            test_id="test_001",
            question=test['question'],
            category="Test",
            complexity="simple",
            ground_truth=test['ground_truth'],
            ai_answer=test['ai_answer'],
            answer_type=test['answer_type']
        )

        print(f"Question: {test['question']}")
        print(f"Ground Truth: {test['ground_truth']}")
        print(f"AI Answer: {test['ai_answer']}")
        print(f"Result: {'CORRECT' if result.is_correct else 'INCORRECT'}")
        print(f"Confidence: {result.confidence:.2f}")
        print(f"Explanation: {result.explanation}")
        print()


if __name__ == "__main__":
    main()
