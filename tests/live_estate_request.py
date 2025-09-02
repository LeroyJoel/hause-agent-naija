import os
import sys
from dotenv import load_dotenv

sys.path.insert(0, r'c:/Users/LAPTECH/hause_agent_naija/src')
from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool

load_dotenv(r'c:/Users/LAPTECH/hause_agent_naija/.env')

tool = EstateIntelTool()
result = tool._run('Lagos')
print(result)
