FROM public.ecr.aws/docker/library/python:3.12-slim@sha256:b18b261e1b4974b4f321451ad5251ded85abb22c2b8b262da527dda1d031ab30
COPY wheels /tmp/wheels
RUN pip install --no-index --find-links /tmp/wheels mcp==1.30.0 certbot==5.9.0 && rm -rf /tmp/wheels
WORKDIR /app
COPY pcb_order_query.py pcb_mcp_server.py /app/
ENV PCB_MCP_BIND_HOST=0.0.0.0 \
    PCB_MCP_TOKEN_FILE=/run/pcb-secrets/mcp-token \
    JLC_PCB_CREDENTIALS_FILE=/run/pcb-secrets/jlc.json \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 18791
CMD ["python", "-u", "/app/pcb_mcp_server.py"]
