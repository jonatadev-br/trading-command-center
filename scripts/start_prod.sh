#!/bin/bash
# Production startup script for Trading Command Center using Docker Compose

set -e

echo "🚀 Starting Trading Command Center in production mode..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}❌ docker-compose is not installed${NC}"
    exit 1
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}Creating .env file from template...${NC}"
    cat > .env << EOF
# Trading Command Center Production Environment
# Generated on $(date)

# Application
SECRET_KEY=$(openssl rand -base64 32)
ENVIRONMENT=production
DEBUG=false

# Database
DATABASE_URL=sqlite+aiosqlite:///./data/trading.db

# API Keys (add your keys here)
ALPHA_VANTAGE_API_KEY=
TWELVE_DATA_API_KEY=
BINANCE_API_KEY=
BINANCE_API_SECRET=
TELEGRAM_BOT_TOKEN=
DISCORD_WEBHOOK_URL=

# Webhook
WEBHOOK_URL=

# Optional: PostgreSQL (uncomment in docker-compose.yml to use)
# POSTGRES_PASSWORD=$(openssl rand -base64 16)
EOF
    echo -e "${GREEN}✅ .env file created. Please edit it with your API keys!${NC}"
    echo -e "${YELLOW}⚠️  Edit .env file with your API keys before continuing.${NC}"
    exit 0
fi

# Build and start services
echo -e "${BLUE}🔨 Building Docker images...${NC}"
docker-compose build --parallel

echo -e "${BLUE}🚀 Starting services...${NC}"
docker-compose up -d

# Wait for services to be healthy
echo -e "${YELLOW}Waiting for services to be healthy...${NC}"
sleep 10

# Check service health
echo -e "${BLUE}🏥 Checking service health...${NC}"

# Check backend
for i in {1..30}; do
    if curl -sf http://localhost:8000/health > /dev/null; then
        echo -e "${GREEN}✅ Backend is healthy${NC}"
        break
    fi
    if [ $i -eq 30 ]; then
        echo -e "${RED}❌ Backend health check failed${NC}"
        docker-compose logs backend
        exit 1
    fi
    sleep 2
done

# Check frontend
for i in {1..30}; do
    if curl -sf http://localhost/ > /dev/null; then
        echo -e "${GREEN}✅ Frontend is healthy${NC}"
        break
    fi
    if [ $i -eq 30 ]; then
        echo -e "${RED}❌ Frontend health check failed${NC}"
        docker-compose logs frontend
        exit 1
    fi
    sleep 2
done

echo ""
echo -e "${GREEN}🎉 Trading Command Center is running!${NC}"
echo ""
echo -e "${BLUE}📍 Access points:${NC}"
echo -e "   Frontend:     ${YELLOW}http://localhost${NC}"
echo -e "   Backend API:  ${YELLOW}http://localhost:8000${NC}"
echo -e "   API Docs:     ${YELLOW}http://localhost:8000/docs${NC}"
echo -e "   Health Check: ${YELLOW}http://localhost:8000/health${NC}"
echo ""
echo -e "${BLUE}📊 Useful commands:${NC}"
echo -e "   View logs:     ${YELLOW}docker-compose logs -f${NC}"
echo -e "   Stop services: ${YELLOW}docker-compose down${NC}"
echo -e "   Restart:       ${YELLOW}docker-compose restart${NC}"
echo -e "   Update:        ${YELLOW}git pull && docker-compose build && docker-compose up -d${NC}"
echo ""