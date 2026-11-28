FROM python:3.12-slim

WORKDIR /srv

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY agent ./agent
COPY mcp_server ./mcp_server
COPY backend ./backend

ENV PYTHONPATH=/srv \
    MERCHANT_URL=http://merchant:8000 \
    MERCHANT_MCP_URL=http://mcp:8001/mcp \
    TRACE_DB_PATH=/data/tool_calls.db \
    ADK_DATABASE_URL=sqlite+aiosqlite:////data/sessions.db
EXPOSE 8002

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8002"]
