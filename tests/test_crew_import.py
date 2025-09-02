import sys
sys.path.insert(0, r'c:/Users/LAPTECH/hause_agent_naija/src')
from hause_agent_naija.crew import HauseAgentNaija
c = HauseAgentNaija()
reg = c._get_tool_registry()
print('OK', type(reg.get('estate_tool')).__name__)
