FROM python:3.12-slim

WORKDIR /srv

COPY mcp_server/requirements.txt ./mcp_server/requirements.txt
RUN pip install --no-cache-dir -r mcp_server/requirements.txt

COPY mcp_server ./mcp_server

ENV MCP_HOST=0.0.0.0 MCP_PORT=8001 MCP_PATH=/mcp
EXPOSE 8001

CMD ["python", "-m", "mcp_server.server"]
