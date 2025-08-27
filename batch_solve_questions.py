#!/usr/bin/env python3
"""
Batch solve GAIA questions using gaia_agent.py
Only processes questions where file_name is empty.
"""

import json
import subprocess
import sys
import os
from datetime import datetime
import asyncio
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.environ.get(
    "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
)

def load_questions(input_file):
    """Load questions from JSONL file, filtering out those with file attachments."""
    solved_questions = set()
    questions = []
    with open("data/consensus_submission.jsonl", 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                if data['model_answer'] not in ["not sure","OK"]:
                    solved_questions.add(data['task_id'])
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing line: {e}")
    print(f"🔍 Found {len(solved_questions)} questions already solved")
    with open(input_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                # Only process questions without file attachments
                if not data.get('file_name', '').strip() and data['task_id'] not in solved_questions:
                    questions.append(data)
                
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing line: {e}")
    print(f"🔍 Found {len(questions)} questions to process (without file attachments)")
    return questions[75:100]

def extract_answer_with_gpt(agent_response, question):
    """Use GPT to extract the final answer from agent response.
    
    Args:
        agent_response: The full response from the agent
        question: The original question for context
    
    Returns:
        Extracted answer string
    """
    try:
        # Get OpenAI API key from environment
        api_key = os.getenv('OPENROUTER_API_KEY')
        if not api_key:
            print("⚠️ OPENAI_API_KEY not found, falling back to rule-based extraction")
            # Fallback to simple rule-based extraction
            if "FINAL ANSWER:" in agent_response.upper():
                final_part = agent_response.upper().split("FINAL ANSWER:")[-1].strip()
                return final_part.split('\n')[0].strip()
            return ""
        
        client = OpenAI(
                    api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL
                )
        
        prompt = f"""Given the following agent response to a question, extract ONLY the final answer. 
Focus on question requirement of the format of the answer
Return answer in the format of the question requirement without any explanation or additional text 

Question: {question}...

Agent Response: {agent_response}...

Extracted Final Answer:"""
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert at extracting final answers from AI agent responses. Return only the specific answer value, nothing else."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=1000,
            temperature=0.1
        )
        
        extracted = response.choices[0].message.content.strip()
        return extracted
        
    except Exception as e:
        print(f"⚠️ GPT extraction failed: {e}, using fallback")
        # Fallback to simple rule-based extraction
        if "FINAL ANSWER:" in agent_response.upper():
            final_part = agent_response.upper().split("FINAL ANSWER:")[-1].strip()
            return final_part.split('\n')[0].strip()
        return ""

def solve_question_with_gaia(question_data, question_num, total_questions):
    """
    Solve a single question using gaia_agent.py subprocess.
    
    Args:
        question_data: Dictionary with question data
        question_num: Current question number
        total_questions: Total number of questions
    
    Returns:
        Dictionary with results
    """
    task_id = question_data.get('task_id', '')
    question = question_data.get('Question', '')
    expected_answer = question_data.get('Final answer', '')
    level = question_data.get('Level', '')
    original_index = question_data.get('original_index', '')
    
    print(f"\n{'='*80}")
    print(f"Question {question_num}/{total_questions} (Index: {original_index}, Level: {level})")
    print(f"Task ID: {task_id}")
    print(f"{'='*80}")
    print(f"Question: {question[:200]}{'...' if len(question) > 200 else ''}")
    print(f"Expected Answer: {expected_answer}")
    print(f"{'='*80}")
    
    try:
        # Create enhanced prompt for better final answer extraction
        enhanced_prompt = f"""
Please solve this step-by-step and provide a clear final answer:

{question}

Please end your response with "FINAL ANSWER: [your answer]" so I can easily extract it.
"""
        
        print("🤖 Running GAIA Agent...")
        
        # Run gaia_agent.py with the question
        result = subprocess.run([
            'python', 'gaia_agent.py', 
            enhanced_prompt,
            '--max-turns', '50',
            '--quiet'
        ], 
        capture_output=True, 
        text=True, 
        timeout=1800  # 10 minute timeout per question
        )
        
        if result.returncode == 0:
            agent_answer = result.stdout.strip()
            
            # Use GPT to extract final answer
            extracted_answer = extract_answer_with_gpt(agent_answer, question)
            
            result_data = {
                'task_id': task_id,
                'original_index': original_index,
                'question_number': question_num,
                'level': level,
                'expected_answer': expected_answer,
                'extracted_answer': extracted_answer,
                'question': question,
                'status': 'completed',
                'timestamp': datetime.now().isoformat(),
                'error': None
            }
            
            print(f"✅ Question {question_num} completed")
            if extracted_answer:
                print(f"🎯 Extracted Answer: {extracted_answer}")
            
            return result_data
            
        else:
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            print(f"❌ GAIA Agent failed: {error_msg}")
            
            return {
                'task_id': task_id,
                'original_index': original_index,
                'question_number': question_num,
                'level': level,
                'expected_answer': expected_answer,
                'extracted_answer': '',
                'question': question,
                'status': 'error',
                'timestamp': datetime.now().isoformat(),
                'error': error_msg
            }
            
    except subprocess.TimeoutExpired:
        print(f"⏰ Question {question_num} timed out (10 minutes)")
        return {
            'task_id': task_id,
            'original_index': original_index,
            'question_number': question_num,
            'level': level,
            'expected_answer': expected_answer,
            'extracted_answer': '',
            'question': question,
            'status': 'timeout',
            'timestamp': datetime.now().isoformat(),
            'error': 'Timeout after 10 minutes'
        }
    except Exception as e:
        print(f"❌ Error processing question {question_num}: {str(e)}")
        return {
            'task_id': task_id,
            'original_index': original_index,
            'question_number': question_num,
            'level': level,
            'expected_answer': expected_answer,
            'extracted_answer': '',
            'question': question,
            'status': 'error',
            'timestamp': datetime.now().isoformat(),
            'error': str(e)
        }

def main():
    """Main function to process questions and generate answers."""
    input_file = "data/metadata_test.jsonl"
    output_file = f"output/gaia_answers_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
    
    if not os.path.exists(input_file):
        print(f"❌ Error: {input_file} not found")
        sys.exit(1)
    
    if not os.path.exists('gaia_agent.py'):
        print("❌ Error: gaia_agent.py not found")
        sys.exit(1)
    
    # Load questions
    questions = load_questions(input_file)
    
    if not questions:
        print("❌ No questions found without file attachments")
        sys.exit(1)
    
    print(f"🔍 Found {len(questions)} questions to process (without file attachments)")
    print(f"📄 Results will be saved to: {output_file}")
    
    # Show question levels distribution
    levels = {}
    for q in questions:
        level = q.get('Level', 'Unknown')
        levels[level] = levels.get(level, 0) + 1
    
    print("\n📊 Question levels distribution:")
    for level, count in sorted(levels.items()):
        print(f"  Level {level}: {count} questions")
    
    # Ask for confirmation
    response = input("\n▶️ Continue? (y/N): ").strip().lower()
    if response != 'y':
        print("❌ Cancelled")
        sys.exit(0)
    
    # Process questions
    results = []
    
    try:
        for i, question_data in enumerate(questions, 1):
            result = solve_question_with_gaia(question_data, i, len(questions))
            results.append(result)
            
            # Save progress after each question
            with open(output_file, 'w', encoding='utf-8') as f:
                for r in results:
                    json.dump(r, f, ensure_ascii=False)
                    f.write('\n')
            
            print(f"💾 Progress saved ({i}/{len(questions)} completed)")
            
            # Brief pause between questions to avoid overwhelming APIs
            if i < len(questions):
                print("⏱️ Waiting 3 seconds before next question...")
                import time
                time.sleep(3)
    
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted by user. Saving progress...")
    
    # Final save and summary
    with open(output_file, 'w', encoding='utf-8') as f:
        for result in results:
            json.dump(result, f, ensure_ascii=False)
            f.write('\n')
    
    # Print summary
    print(f"\n{'='*80}")
    print(f"📊 SUMMARY")
    print(f"{'='*80}")
    print(f"Total questions processed: {len(results)}")
    print(f"Completed successfully: {sum(1 for r in results if r['status'] == 'completed')}")
    print(f"Errors: {sum(1 for r in results if r['status'] == 'error')}")
    print(f"Timeouts: {sum(1 for r in results if r['status'] == 'timeout')}")
    print(f"Results saved to: {output_file}")
    print(f"{'='*80}")
    
    # Show some statistics
    if results:
        completed_results = [r for r in results if r['status'] == 'completed']
        if completed_results:
            print(f"\n🎯 Sample Results:")
            for i, result in enumerate(completed_results[:3]):
                print(f"{i+1}. Q{result['original_index']} - Expected: '{result['expected_answer']}' | Extracted: '{result['extracted_answer']}'")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)