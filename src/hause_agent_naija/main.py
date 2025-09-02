#!/usr/bin/env python
import sys
import warnings

from datetime import datetime
import os
from dotenv import load_dotenv

# NOTE: import crew and tools lazily inside run() so environment variables
# (for example GEMINI_API_KEY -> OPENAI_API_KEY mapping) can be applied
# before any LLM client or SDK is constructed during import time.

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

# This main file is intended to be a way for you to run your
# crew locally, so refrain from adding unnecessary logic into this file.
# Replace with inputs you want to test with, it will automatically
# interpolate any tasks and agents information

def run():
    """
    Run the crew.
    """
    inputs = {
        'topic': 'AI LLMs',
        'current_year': str(datetime.now().year)
    }
    
    # Load environment and ensure LLM auth uses provided GEMINI key if OPENAI_API_KEY missing
    load_dotenv(r'c:/Users/LAPTECH/hause_agent_naija/.env')
    if not os.getenv('OPENAI_API_KEY') and os.getenv('GEMINI_API_KEY'):
        # Some LLM clients expect OPENAI_API_KEY; map GEMINI_API_KEY so the runtime can use it.
        os.environ['OPENAI_API_KEY'] = os.getenv('GEMINI_API_KEY')

    # Import crew and tools after environment mapping to avoid early LLM client construction
    from hause_agent_naija.crew import HauseAgentNaija
    from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool

    # Initialize the estate intel tool and inject it into the crew instance
    estate_tool = EstateIntelTool()
    crew_instance = HauseAgentNaija()
    # set the internal registry so our programmatic resolver can find it
    setattr(crew_instance, "_tool_registry", {"estate_tool": estate_tool})

    try:
        crew_instance.crew().kickoff(inputs=inputs)
    except Exception as e:
        raise Exception(f"An error occurred while running the crew: {e}")


def train():
    """
    Train the crew for a given number of iterations.
    """
    inputs = {
        "topic": "AI LLMs",
        'current_year': str(datetime.now().year)
    }
    try:
        # import locally to ensure any LLM env mapping is applied before SDKs initialize
        from hause_agent_naija.crew import HauseAgentNaija
        HauseAgentNaija().crew().train(n_iterations=int(sys.argv[1]), filename=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while training the crew: {e}")

def replay():
    """
    Replay the crew execution from a specific task.
    """
    try:
        from hause_agent_naija.crew import HauseAgentNaija
        HauseAgentNaija().crew().replay(task_id=sys.argv[1])

    except Exception as e:
        raise Exception(f"An error occurred while replaying the crew: {e}")

def test():
    """
    Test the crew execution and returns the results.
    """
    inputs = {
        "topic": "AI LLMs",
        "current_year": str(datetime.now().year)
    }
    
    try:
        from hause_agent_naija.crew import HauseAgentNaija
        HauseAgentNaija().crew().test(n_iterations=int(sys.argv[1]), eval_llm=sys.argv[2], inputs=inputs)

    except Exception as e:
        raise Exception(f"An error occurred while testing the crew: {e}")
