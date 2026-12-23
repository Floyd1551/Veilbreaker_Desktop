"""Combined offline calculator catalog and dispatch for the field workbench."""
from . import engineering_tools, geo_tools, radar_tools, rf_tools


TOOLS = rf_tools.TOOLS + engineering_tools.TOOLS + geo_tools.TOOLS + radar_tools.TOOLS
REGISTRY = {tool.key: tool for tool in TOOLS}


def calculate(tool_id, inputs):
    if tool_id in engineering_tools.REGISTRY:
        return engineering_tools.calculate(tool_id, inputs)
    if tool_id in geo_tools.REGISTRY:
        return geo_tools.calculate(tool_id, inputs)
    if tool_id in radar_tools.REGISTRY:
        return radar_tools.calculate(tool_id, inputs)
    return rf_tools.calculate(tool_id, inputs)


format_snapshot = rf_tools.format_snapshot
