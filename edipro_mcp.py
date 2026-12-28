from fastmcp import FastMCP
import requests

# Create the MCP Server
mcp = FastMCP("EdiPro_Server")

EDIPRO_URL = "http://127.0.0.1:8000"

@mcp.tool()
def get_diagram_context() -> str:
    """Retrieves the current XML state of the EdiPro canvas. Use this to understand the existing states, ports, and connections."""
    try:
        response = requests.get(EDIPRO_URL)
        if response.status_code == 200:
            return response.text
        return f"Error: Received status code {response.status_code}"
    except requests.ConnectionError:
        return "Error: EdiPro is not currently running or the local API bridge is offline."

@mcp.tool()
def update_diagram(xml_payload: str) -> str:
    """
    Applies modified XML back to the EdiPro canvas. 
    Provide ONLY the sibling nodes (e.g., <Process>, <State>, <Port>) inside the payload without the <EdiDiagram> root.
    """
    try:
        response = requests.post(EDIPRO_URL, data=xml_payload.encode('utf-8'))
        if response.status_code == 200:
            return "Diagram updated successfully on the live canvas!"
        return f"Error updating diagram: {response.text}"
    except requests.ConnectionError:
        return "Error: EdiPro is not currently running."

if __name__ == "__main__":
    # Start the standard stdio MCP server loop
    mcp.run()
