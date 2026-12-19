FROM node:22-bookworm-slim
ENV NEXT_TELEMETRY_DISABLED=1 API_INTERNAL_URL=http://api:8075
WORKDIR /web
COPY frontend/package*.json frontend/.npmrc ./
RUN npm install
COPY frontend .
RUN npm run build && chown -R node:node /web
USER node
CMD ["node","node_modules/next/dist/bin/next","start","-H","0.0.0.0"]
