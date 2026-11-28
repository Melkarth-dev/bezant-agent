FROM python:3.12-slim

WORKDIR /srv/agent

COPY agent/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY agent ./

ENV MERCHANT_MCP_URL=http://mcp:8001/mcp
EXPOSE 8080

CMD ["adk", "web", "--host", "0.0.0.0", "--port", "8080", "."]
