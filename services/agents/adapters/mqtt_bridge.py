"""
MQTT Bridge Adapter

Bridges MQTT broker events to the internal message bus and vice versa.

Subscribes to:
  - MQTT topics: parking_cars, leaving_cars (from ESP32 devices)
  
Publishes to:
  - Bus topics: mqtt.parking_cars, mqtt.leaving_cars
  - MQTT topic: left_cars (to reset device state)

Listens on bus:
  - mqtt.out.left_cars → publishes to MQTT left_cars
"""
from __future__ import annotations

import json
import logging
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class MqttBridge:
    """Bridge between MQTT broker and internal message bus"""
    
    def __init__(self, bus: Any, host: str, port: int = 1883, client_id: str = "capstone-mqtt-bridge") -> None:
        self.bus = bus
        self.host = host
        self.port = port
        self.client_id = client_id
        self.loop: Optional[Any] = None
        self.client = None
        
        # Lazy import paho.mqtt
        try:
            import paho.mqtt.client as mqtt
            self._mqtt = mqtt
        except ImportError:
            logger.error("paho-mqtt not installed. Install with: pip install paho-mqtt")
            raise RuntimeError("paho-mqtt is required for MQTT bridge")

    async def start(self, loop: Any) -> None:
        """Start the MQTT bridge"""
        self.loop = loop
        
        # Create MQTT client
        self.client = self._mqtt.Client(client_id=self.client_id, protocol=self._mqtt.MQTTv311)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        
        # Connect to broker
        try:
            self.client.connect(self.host, self.port, keepalive=60)
            logger.info(f"MQTT client connecting to {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            raise
        
        # Subscribe to bus for outgoing MQTT messages
        await self.bus.subscribe("mqtt.out.left_cars", self._on_left_cars_out)
        
        # Run MQTT loop in background thread
        threading.Thread(target=self.client.loop_forever, daemon=True).start()
        logger.info("MQTT bridge started")

    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            logger.info("MQTT connected successfully")
            # Subscribe to device topics
            client.subscribe([("parking_cars", 0), ("leaving_cars", 0)])
            logger.info("Subscribed to MQTT topics: parking_cars, leaving_cars")
        else:
            logger.error(f"MQTT connection failed with code {rc}")

    def _on_message(self, client, userdata, msg):
        """Callback when MQTT message received"""
        try:
            # Decode payload
            payload_str = msg.payload.decode("utf-8")
            logger.debug(f"MQTT message on {msg.topic}: {payload_str}")
            
            # Parse JSON
            try:
                payload = json.loads(payload_str)
            except json.JSONDecodeError:
                payload = {"raw": payload_str}
                logger.warning(f"Non-JSON message on {msg.topic}: {payload_str}")
            
            # Normalize topic (replace / with .)
            topic = msg.topic.replace("/", ".")
            bus_topic = f"mqtt.{topic}"
            
            # Publish to internal bus
            if self.loop:
                import asyncio
                asyncio.run_coroutine_threadsafe(
                    self.bus.publish(bus_topic, payload),
                    self.loop
                )
                logger.info(f"Forwarded MQTT {msg.topic} → bus {bus_topic}")
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")

    async def _on_left_cars_out(self, message: Dict[str, Any]) -> None:
        """Callback for bus messages to publish to MQTT left_cars topic"""
        try:
            if self.client:
                payload_str = json.dumps(message)
                self.client.publish("left_cars", payload_str, qos=0, retain=False)
                logger.info(f"Published to MQTT left_cars: {payload_str}")
        except Exception as e:
            logger.error(f"Error publishing to MQTT left_cars: {e}")

    def stop(self):
        """Stop the MQTT bridge"""
        if self.client:
            self.client.disconnect()
            logger.info("MQTT bridge stopped")
