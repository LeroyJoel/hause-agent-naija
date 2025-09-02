from .estate_intel_tool import EstateIntelTool


def estate_tool():
	"""Factory used by crew mapping: returns an EstateIntelTool instance."""
	return EstateIntelTool()


__all__ = ["EstateIntelTool", "estate_tool"]

