# LiveKit Outbound Agent Template

A template for creating outbound calling agents using LiveKit, Azure AI services, and Twilio.

## Features

- **LiveKit Integration**: Real-time voice communication
- **Azure AI Services**: Speech-to-text, text-to-speech, and OpenAI GPT models
- **Twilio Integration**: Outbound calling capabilities
- **Google Calendar**: Appointment scheduling integration
- **Docker Support**: Easy deployment with containerization
- **Azure Container Apps**: Production deployment configuration

## Quick Start

### 1. Setup Environment

Copy the environment template and fill in your credentials:

```bash
cp .env.template .env
```

Edit `.env` with your actual API keys and configuration.

### 2. Local Development

Start the local LiveKit server:

```bash
./scripts/start-local-livekit.sh
```

Run the agent:

```bash
python avendo_outbound_caller.py
```

### 3. Docker Deployment

Build and run with Docker:

```bash
docker build -f docker/Dockerfile.agent -t outbound-agent .
docker run --env-file .env outbound-agent
```

### 4. Azure Deployment

Configure your Azure Container App using the template:

```bash
cp azure/agent-with-volume.yaml.template azure/agent-with-volume.yaml
```

Edit the YAML file with your configuration and deploy to Azure.

## Configuration

### Required Services

- **LiveKit Cloud**: For real-time communication
- **Azure Speech Services**: For STT/TTS
- **Azure OpenAI**: For conversational AI
- **Twilio**: For phone number and calling
- **Google Calendar API**: For appointment scheduling

### Environment Variables

See `.env.template` for all required environment variables.

## Project Structure

```
├── avendo_outbound_caller.py    # Main agent implementation
├── avendo_web_interface.py      # Web interface for testing
├── calendar_server.py           # Calendar integration service
├── services/                    # Business logic services
├── docker/                      # Docker configurations
├── azure/                       # Azure deployment templates
├── scripts/                     # Helper scripts
└── tests/                       # Test files
```

## License

MIT License