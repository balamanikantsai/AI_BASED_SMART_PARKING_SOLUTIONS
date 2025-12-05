from __future__ import annotations

import asyncio
import os
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from services.agents.message_bus import MessageBus
from services.agents.memory import MemoryStore
from services.agents.orchestrator_autogen import AutoGenOrchestrator
from services.agents.adapters.mqtt_bridge import MqttBridge
from services.agents.adapters.telegram_adapter import TelegramAdapter, TelegramConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _create_model_client():
    """Create Gemini model client for AutoGen"""
    from autogen_ext.models.openai import OpenAIChatCompletionClient
    
    api_key = os.getenv("GEMINI_API_KEY", "")
    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable required")
    
    logger.info(f"Using Gemini model: {model}")
    
    # Use Gemini through OpenAI-compatible API endpoint
    # Note: Gemini supports OpenAI SDK format
    return OpenAIChatCompletionClient(
        model=model,
        api_key=api_key,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
    )


async def main():
    bus = MessageBus()
    mem = MemoryStore()
    
    # Create model client
    try:
        model_client = _create_model_client()
        logger.info(f"Gemini model client created: {os.getenv('GEMINI_MODEL', 'gemini-1.5-flash')}")
    except Exception as e:
        logger.error(f"Failed to create Gemini model client: {e}")
        return
    
    # Start AutoGen orchestrator
    orchestrator = AutoGenOrchestrator(mem, model_client)
    await orchestrator.start()
    logger.info("AutoGen Core orchestrator started with agent pools")

    # Start MQTT bridge
    mqtt_host = os.getenv("MQTT_HOST", "mqtt.eclipseprojects.io")
    mqtt_port = int(os.getenv("MQTT_PORT", "1883"))
    
    loop = asyncio.get_running_loop()
    mqtt_bridge = MqttBridge(bus, host=mqtt_host, port=mqtt_port)
    
    # Wire MQTT events to orchestrator
    async def on_mqtt_leaving(message):
        topic = "leaving_cars"
        payload = message
        await orchestrator.handle_mqtt_event(topic, payload)
    
    async def on_mqtt_parking(message):
        topic = "parking_cars"
        payload = message
        await orchestrator.handle_mqtt_event(topic, payload)
    
    await bus.subscribe("mqtt.leaving_cars", on_mqtt_leaving)
    await bus.subscribe("mqtt.parking_cars", on_mqtt_parking)
    
    try:
        await mqtt_bridge.start(loop)
        logger.info(f"MQTT bridge started: {mqtt_host}:{mqtt_port}")
    except Exception as e:
        logger.warning(f"MQTT bridge failed to start (optional): {e}")
        logger.warning("Continuing without MQTT - Telegram bot will still work")

    # Start Telegram adapter
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if telegram_token:
        tg_adapter = TelegramAdapter(bus, TelegramConfig(token=telegram_token))
        
        # Wire Telegram inbox to orchestrator
        async def on_telegram_inbox(message):
            user_id = message.get("user_id")
            text = message.get("text", "")
            if user_id and text:
                await orchestrator.handle_telegram_message(user_id, text)
        
        await bus.subscribe("telegram.inbox", on_telegram_inbox)
        await tg_adapter.start(loop)
        logger.info("Telegram adapter started")
    else:
        logger.warning("TELEGRAM_BOT_TOKEN not set; Telegram adapter disabled")

    logger.info("All adapters running. Press Ctrl+C to stop.")
    
    # Keep running
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        await orchestrator.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
