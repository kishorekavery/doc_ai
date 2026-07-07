#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "🔨 Building Docker image: kishore710/doc-retreiver:latest -t kishore710/doc-retreiver:v1 ..."
# Added --platform linux/amd64 so it runs on standard cloud servers instead of Mac ARM
docker build --platform linux/amd64 -t kishore710/doc-retreiver:latest -t kishore710/doc-retreiver:v1 .

echo " Pushing Docker image: kishore710/doc-retreiver:latest -t kishore710/doc-retreiver:v1 ..."
docker push kishore710/doc-retreiver:latest
docker push kishore710/doc-retreiver:v1

echo "✅ Build complete!"
echo "🚀 You can now run it using: docker-compose up -d"
