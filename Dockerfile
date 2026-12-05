FROM node:24

WORKDIR /app

# Install the dashboard and the generated Graft client in separate dependency layers.
COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN cd frontend && npm ci --no-audit --no-fund

COPY forecast-consumer/package.json forecast-consumer/package-lock.json ./forecast-consumer/
RUN cd forecast-consumer && npm ci --no-audit --no-fund

# Application sources and the two committed research data files.
COPY frontend ./frontend
COPY forecast-consumer ./forecast-consumer
COPY forecast-service ./forecast-service
COPY data/ui_payload.json data/issued_forecasts.json ./data/

# Build the browser bundle at image build time.
RUN cd frontend && npm run build

ENV NODE_ENV=production
# Vercel container routing uses port 80 by default.
ENV PORT=80
# Run the Graft forecast service in-process so the dashboard needs no WebSocket sidecar.
ENV GRAFT_HOST=inmemory
ENV GRAFTCODE_CONFIG_NPM_STOCK_FORECAST_SERVICE="name=@graft/npm-stock-forecast-service; runtime=nodejs; host=inmemory; modules=/app/forecast-service; stateless=false"
ENV FORECAST_FILE=/app/data/issued_forecasts.json
ENV UI_DATA_FILE=/app/data/ui_payload.json

EXPOSE 80

CMD ["node", "frontend/server.js"]
