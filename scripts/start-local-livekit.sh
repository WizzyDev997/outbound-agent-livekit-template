#!/bin/bash

echo "🚀 Démarrage LiveKit Server Local (Dev Mode)"
echo "============================================="
echo "📍 URL WebSocket: ws://localhost:7880"
echo "🔑 API Key: devkey"
echo "🔐 API Secret: secret"
echo "🌐 Bind Address: 0.0.0.0 (accessible depuis réseau local)"
echo ""
echo "🎯 Node IP sera affiché au démarrage"
echo "⏹️  Pour arrêter: Ctrl+C"
echo ""

# Démarrer LiveKit en mode développement
livekit-server --config livekit-local.yaml

echo ""
echo "✅ LiveKit Server arrêté"