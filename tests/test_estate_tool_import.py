import sys
sys.path.insert(0, r'c:/Users/LAPTECH/hause_agent_naija/src')
from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool

tool = EstateIntelTool()
print(tool.name)
print(tool.description)
print('OK')
