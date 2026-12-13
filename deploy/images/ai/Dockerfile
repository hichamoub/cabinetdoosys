# Image doo6/ai : cab-mcp (serveur MCP), cab-agent (exécuteur des compétences), cab-gateway (bot Telegram).
# Même image, trois commandes : python -m cab_mcp.server | python -m cab_agent.runner | python -m cab_gateway.bot
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY ai/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY ai/common/ /app/common/
COPY ai/cab_mcp/ /app/cab_mcp/
COPY ai/cab_agent/ /app/cab_agent/
COPY ai/cab_gateway/ /app/cab_gateway/
RUN useradd -r -u 1002 cabai && chown -R cabai /app
USER cabai
CMD ["python", "-m", "cab_mcp.server"]
