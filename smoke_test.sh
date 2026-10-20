#!/bin/bash
IMAGE="ceamsa/api:1.0.0"
CONTAINER="ceamsa-api-smoke"

docker run -d --name $CONTAINER \
  -e DB_HOST=localhost \
  -e DB_USER=opcua \
  -e DB_PASSWORD=test \
  -e DB_NAME=opcua_data \
  -p 8001:8000 $IMAGE

sleep 5

RESPONSE=$(curl -s http://localhost:8001/health)
echo "Respuesta: $RESPONSE"

docker stop $CONTAINER && docker rm $CONTAINER

echo "$RESPONSE" | grep -q "healthy" && echo "SMOKE TEST: OK" && exit 0
echo "SMOKE TEST: FALLIDO" && exit 1
