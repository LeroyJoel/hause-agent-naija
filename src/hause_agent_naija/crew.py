from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List
from typing import Any, Dict

from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool
import copy

# Local tool imports
from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool

# Defining the HauseAgentNaija crew
@CrewBase
class HauseAgentNaija():
    """HauseAgentNaija crew"""

    agents: List[BaseAgent]
    tasks: List[Task]

    def _get_tool_registry(self) -> Dict[str, Any]:
        """Lazy tool registry mapping tool name (as used in YAML) to instance."""
        if not hasattr(self, "_tool_registry"):
            self._tool_registry = {
                "estate_tool": EstateIntelTool(),
            }
        return self._tool_registry

    def _resolve_tools_in_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        """If `cfg` contains a `tools` list of names, replace with instances where possible."""
        if not isinstance(cfg, dict):
            return cfg
        tools = cfg.get("tools")
        if not tools or not isinstance(tools, list):
            return cfg
        registry = self._get_tool_registry()
        resolved = []
        for t in tools:
            if isinstance(t, str) and t in registry:
                resolved.append(registry[t])
            else:
                # keep as-is (maybe already an object or different name)
                resolved.append(t)
        new_cfg = dict(cfg)
        new_cfg["tools"] = resolved
        return new_cfg

# Loading agents and tasks configurations from YAML files
    def _resolve_tools(self, cfg: dict) -> dict:
        """Return a copy of cfg where known tool names are replaced with instances.

        Currently resolves 'estate_tool' -> EstateIntelTool().
        """
        cfg_copy = copy.deepcopy(cfg)
        tools = cfg_copy.get("tools")
        if isinstance(tools, list):
            resolved = []
            for t in tools:
                if t == "estate_tool":
                    resolved.append(EstateIntelTool())
                else:
                    resolved.append(t)
            cfg_copy["tools"] = resolved
        return cfg_copy

    @agent
    def housing_data_scraper(self) -> Agent:
        cfg = self._resolve_tools(self.agents_config['housing_data_scraper'])
        return Agent(
            config=cfg, # type: ignore[index]
            verbose=True
        )

    @agent
    def housing_matcher(self) -> Agent:
        cfg = self._resolve_tools(self.agents_config['housing_matcher'])
        return Agent(
            config=cfg, # type: ignore[index]
            verbose=True
        )
    
    @agent
    def housing_risk_checker(self) -> Agent:
        cfg = self._resolve_tools(self.agents_config['housing_risk_checker'])
        return Agent(
            config=cfg, # type: ignore[index]
            verbose=True
        )
    
    @agent
    def housing_reporter(self) -> Agent:
        cfg = self._resolve_tools(self.agents_config['housing_reporter'])
        return Agent(
            config=cfg, # type: ignore[index]
            verbose=True
        )

# Defining tasks for the crew
    @task
    def scrape_housing_data_task(self) -> Task:
        return Task(
            config=self.tasks_config['scrape_housing_data_task'], # type: ignore[index]
        )
    
    @task
    def match_housing_preferences_task(self) -> Task:
        return Task(
            config=self.tasks_config['match_housing_preferences_task'], # type: ignore[index]
        )
    
    @task
    def check_housing_risk_task(self) -> Task:
        return Task(
            config=self.tasks_config['check_housing_risk_task'], # type: ignore[index]
        )

    @task
    def expected_output(self) -> Task:
        return Task(
            config=self.tasks_config['generate_housing_report_task'], # type: ignore[index]
            output_file='report.md'
        )

    @crew
    def crew(self) -> Crew:
        """Creates the HauseAgentNaija crew"""
 
        return Crew(
            agents=self.agents, # Automatically created by the @agent decorator
            tasks=self.tasks, # Automatically created by the @task decorator
            process=Process.sequential,
            verbose=True,
            
        )
