"""
MQTT to RabbitMQ Bridge
Subscribes to MQTT topic and forwards messages to RabbitMQ queue

This bridge runs on your laptop/server, not on Pico W
IoT devices (Pico W) → MQTT → This Bridge → RabbitMQ → Parking Manager
"""
import paho.mqtt.client as mqtt
import pika
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MQTTToRabbitMQBridge:
    """Bridge that forwards MQTT messages to RabbitMQ"""
    
    def __init__(
        self,
        mqtt_broker: str,
        mqtt_port: int,
        mqtt_topic: str,
        mqtt_client_id: str,
        rabbitmq_host: str,
        rabbitmq_port: int,
        rabbitmq_user: str,
        rabbitmq_pass: str,
        rabbitmq_queue: str
    ):
        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        self.mqtt_topic = mqtt_topic
        self.mqtt_client_id = mqtt_client_id
        
        self.rabbitmq_host = rabbitmq_host
        self.rabbitmq_port = rabbitmq_port
        self.rabbitmq_user = rabbitmq_user
        self.rabbitmq_pass = rabbitmq_pass
        self.rabbitmq_queue = rabbitmq_queue
        
        # Initialize clients
        self.mqtt_client = None
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None
        
    def on_mqtt_connect(self, client, userdata, flags, rc):
        """Callback when MQTT connects"""
        if rc == 0:
            logger.info("✅ Connected to MQTT broker successfully")
            logger.info(f"📡 Subscribing to MQTT topic: {self.mqtt_topic}")
            client.subscribe(self.mqtt_topic)
        else:
            logger.error(f"❌ MQTT connection failed with code {rc}")
    
    def on_mqtt_message(self, client, userdata, msg):
        """Callback when MQTT message received - forward to RabbitMQ"""
        try:
            payload = msg.payload.decode('utf-8')
            logger.info(f"📨 Received from MQTT: {payload}")
            
            # Parse JSON to validate
            event_data = json.loads(payload)
            
            # Forward to RabbitMQ
            self.rabbitmq_channel.basic_publish(
                exchange='',
                routing_key=self.rabbitmq_queue,
                body=payload,
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Persistent message
                )
            )
            
            logger.info(f"✅ Forwarded to RabbitMQ queue: {self.rabbitmq_queue}")
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON from MQTT: {e}")
        except Exception as e:
            logger.error(f"❌ Error forwarding message: {e}", exc_info=True)
    
    def connect_rabbitmq(self):
        """Connect to RabbitMQ"""
        logger.info(f"🔌 Connecting to RabbitMQ at {self.rabbitmq_host}:{self.rabbitmq_port}")
        
        credentials = pika.PlainCredentials(self.rabbitmq_user, self.rabbitmq_pass)
        parameters = pika.ConnectionParameters(
            host=self.rabbitmq_host,
            port=self.rabbitmq_port,
            credentials=credentials
        )
        
        self.rabbitmq_connection = pika.BlockingConnection(parameters)
        self.rabbitmq_channel = self.rabbitmq_connection.channel()
        
        # Declare queue (creates if doesn't exist)
        self.rabbitmq_channel.queue_declare(queue=self.rabbitmq_queue, durable=True)
        
        logger.info(f"✅ Connected to RabbitMQ, queue: {self.rabbitmq_queue}")
    
    def connect_mqtt(self):
        """Connect to MQTT"""
        logger.info(f"🔌 Connecting to MQTT broker at {self.mqtt_broker}:{self.mqtt_port}")
        
        self.mqtt_client = mqtt.Client(client_id=self.mqtt_client_id)
        self.mqtt_client.on_connect = self.on_mqtt_connect
        self.mqtt_client.on_message = self.on_mqtt_message
        
        self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, keepalive=60)
        
        logger.info("✅ MQTT client initialized")
    
    def start(self):
        """Start the bridge"""
        logger.info("\n" + "="*70)
        logger.info("MQTT to RabbitMQ Bridge")
        logger.info("="*70)
        
        try:
            # Connect to RabbitMQ first
            self.connect_rabbitmq()
            
            # Connect to MQTT
            self.connect_mqtt()
            
            logger.info("\n🚀 Bridge is running...")
            logger.info("📨 MQTT → RabbitMQ message forwarding active")
            logger.info("Press Ctrl+C to stop\n")
            
            # Start MQTT loop (blocking)
            self.mqtt_client.loop_forever()
            
        except KeyboardInterrupt:
            logger.info("\n\n🛑 Bridge stopped by user")
        except Exception as e:
            logger.error(f"\n❌ Error: {e}", exc_info=True)
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Cleanup connections"""
        logger.info("🧹 Cleaning up connections...")
        
        if self.mqtt_client:
            self.mqtt_client.disconnect()
            logger.info("👋 Disconnected from MQTT")
        
        if self.rabbitmq_channel and self.rabbitmq_channel.is_open:
            self.rabbitmq_channel.close()
        
        if self.rabbitmq_connection and self.rabbitmq_connection.is_open:
            self.rabbitmq_connection.close()
            logger.info("👋 Disconnected from RabbitMQ")


def main():
    """Main entry point"""
    
    # Configuration
    bridge = MQTTToRabbitMQBridge(
        # MQTT (from IoT devices)
        mqtt_broker="mqtt.eclipseprojects.io",
        mqtt_port=1883,
        mqtt_topic="parking/status",
        mqtt_client_id="MQTT_RabbitMQ_Bridge",
        
        # RabbitMQ (to Parking Manager)
        rabbitmq_host="localhost",
        rabbitmq_port=5672,
        rabbitmq_user="guest",
        rabbitmq_pass="guest",
        rabbitmq_queue="parking_events"
    )
    
    # Start the bridge
    bridge.start()


if __name__ == "__main__":
    main()
