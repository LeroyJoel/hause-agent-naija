import os
import sys
import pytest
import json
from unittest.mock import patch

sys.path.insert(0, r'c:/Users/LAPTECH/hause_agent_naija/src')
from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool


class DummyResp:
    def __init__(self, status_code=200, json_data=None, text=''):
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self):
        if self._json is None:
            raise ValueError("No JSON")
        return self._json


@patch('hause_agent_naija.tools.estate_intel_tool.requests.get')
def test_run_success(mock_get):
    mock_get.return_value = DummyResp(status_code=200, json_data={"results": [1,2,3]})
    tool = EstateIntelTool()
    result = tool._run("Lagos")
    assert isinstance(result, dict)
    assert result.get("results") == [1,2,3]


@patch('hause_agent_naija.tools.estate_intel_tool.requests.get')
def test_run_non_json(mock_get):
    mock_get.return_value = DummyResp(status_code=500, json_data=None, text='server error')
    tool = EstateIntelTool()
    result = tool._run("Abuja")
    assert result.get("status_code") == 500
    assert "body" in result


@patch('hause_agent_naija.tools.estate_intel_tool.requests.get')
def test_run_exception(mock_get):
    mock_get.side_effect = Exception("network failure")
    tool = EstateIntelTool()
    result = tool._run("Kano")
    assert result.get("error") == "request_exception"
