# =============================================================================
# Stage 1: Build the React + Vite Production Bundle
# =============================================================================
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies first to leverage Docker layer caching
COPY package.json package-lock.json* ./
RUN npm ci

# Copy application source files
COPY . .

# Inject build-time environment variables for Vite
ARG VITE_API_BASE_URL=/api
ARG VITE_APP_TITLE=VisionGuard
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_APP_TITLE=$VITE_APP_TITLE

# Build optimized static assets into /app/dist
RUN npm run build

# =============================================================================
# Stage 2: Serve Static Assets with Nginx
# =============================================================================
FROM nginx:alpine AS production

# Remove default Nginx site configuration and apply SPA routing config
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy compiled frontend bundle from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Expose HTTP port
EXPOSE 80

# Run Nginx in foreground mode
CMD ["nginx", "-g", "daemon off;"]
