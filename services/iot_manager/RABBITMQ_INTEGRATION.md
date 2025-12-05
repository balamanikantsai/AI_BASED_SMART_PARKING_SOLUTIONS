# IoT Manager with RabbitMQ Integration

## Architecture

Since Raspberry Pi Pico W runs MicroPython and doesn't have good RabbitMQ support, we use a **bridge pattern**:

```
IoT Devices (Pico W)
        ↓
    MQTT Broker (mqtt.eclipseprojects.io)
        ↓
MQTT-to-RabbitMQ Bridge (Python on Laptop/Server)
        ↓
    RabbitMQ (localhost)
        ↓
Parking Manager Service
```

## Components

### 1. **IoT Manager (Pico W - MicroPython)**
- File: `main.py`
- Runs on Raspberry Pi Pico W
- Uses ultrasonic sensors to detect cars
- Publishes events to MQTT topic: `parking/status`
- **No changes needed** - keeps using MQTT

### 2. **MQTT-to-RabbitMQ Bridge (Laptop/Server - Python)**
- File: `mqtt_to_rabbitmq_bridge.py`
- Runs on your laptop/server (same machine as parking_manager)
- Subscribes to MQTT topic: `parking/status`
- Forwards messages to RabbitMQ queue: `parking_events`
- **This is the new component**

### 3. **Parking Manager Service**
- Already updated to use RabbitMQ
- Consumes from queue: `parking_events`

## How to Run

### Option 1: With Real IoT Devices (Pico W)

**Terminal 1 - Run Bridge:**
```powershell
cd C:\Users\perso\OneDrive\Documents\Capstone
python services\iot_manager\mqtt_to_rabbitmq_bridge.py
```

**Terminal 2 - Run Parking Manager:**
```powershell
python -m services.parking_manager.run_parking_manager
```

**Pico W:**
- Upload `main.py` and `config.json` to Pico W
- Connect ultrasonic sensors
- Power on - it will start publishing to MQTT

### Option 2: Testing Without IoT Devices

**Terminal 1 - Run Bridge:**
```powershell
python services\iot_manager\mqtt_to_rabbitmq_bridge.py
```

**Terminal 2 - Run Parking Manager:**
```powershell
python -m services.parking_manager.run_parking_manager
```

**Terminal 3 - Simulate IoT Events (publish to MQTT):**
```powershell
# Use the existing MQTT simulator:
python services\parking_manager\simulate_iot.py
```

Or publish directly to RabbitMQ:
```powershell
python services\parking_manager\simulate_rabbitmq.py
```

## Message Flow

### With Bridge:
```
Pico W Sensor → MQTT → Bridge → RabbitMQ → Parking Manager
```

### Testing (Direct to RabbitMQ):
```
Simulator → RabbitMQ → Parking Manager
```

## Dependencies

### For Bridge:
```bash
pip install paho-mqtt pika
```

### For Pico W:
- MicroPython firmware
- umqtt.simple library (built-in)

## Configuration

### Bridge Configuration (in mqtt_to_rabbitmq_bridge.py):
```python
# MQTT (from IoT devices)
mqtt_broker="mqtt.eclipseprojects.io"
mqtt_topic="parking/status"

# RabbitMQ (to Parking Manager)
rabbitmq_host="localhost"
rabbitmq_queue="parking_events"
```

### IoT Manager Configuration (config.json):
```json
{
  "mqtt": {
    "broker": "mqtt.eclipseprojects.io",
    "topic": "parking/status"
  }
}
```

### Parking Manager Configuration (config.py):
```python
rabbitmq_host="localhost"
rabbitmq_queue="parking_events"
```

## Why This Design?

**Why not RabbitMQ on Pico W directly?**
1. MicroPython doesn't have good AMQP/RabbitMQ libraries
2. AMQP protocol is too heavy for microcontrollers
3. MQTT is designed for IoT devices (lightweight)
4. Industry standard: IoT devices → MQTT → Bridge → Enterprise messaging (RabbitMQ/Kafka)

**Benefits:**
- ✅ IoT devices stay simple and lightweight
- ✅ No changes needed to Pico W code
- ✅ Bridge can run anywhere (laptop, server, cloud)
- ✅ Easy to scale (one bridge can handle multiple Pico W devices)
- ✅ Separation of concerns: IoT layer vs Application layer

## Troubleshooting

### Bridge won't connect to MQTT:
```
Check if mqtt.eclipseprojects.io is accessible
Try alternative broker: test.mosquitto.org
```

### Bridge won't connect to RabbitMQ:
```powershell
# Check if RabbitMQ is running
Get-Service RabbitMQ

# Start if stopped
net start RabbitMQ
```

### Messages not reaching Parking Manager:
```
1. Check bridge is running (Terminal 1)
2. Check RabbitMQ web UI: http://localhost:15672
3. Look for queue "parking_events"
4. Check if messages are being queued
```

## Monitoring

### RabbitMQ Web UI:
```
URL: http://localhost:15672
Login: guest / guest

Check:
- Queue: parking_events
- Messages: Ready/Unacked
- Consumer: Should show parking_manager connected
```

### Bridge Logs:
```
📨 Received from MQTT: {"event": "car_parked", ...}
✅ Forwarded to RabbitMQ queue: parking_events
```

### Parking Manager Logs:
```
Received RabbitMQ message: {"event": "car_parked", ...}
Processing event in thread: {"event": "car_parked", ...}
```

## Complete System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ IoT Layer (Pico W)                                          │
│  - Ultrasonic sensors                                        │
│  - MicroPython                                               │
│  - MQTT Publisher                                            │
└────────────────┬────────────────────────────────────────────┘
                 │ MQTT
                 ↓
┌─────────────────────────────────────────────────────────────┐
│ MQTT Broker (mqtt.eclipseprojects.io)                      │
│  - Topic: parking/status                                    │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────────────┐
│ Bridge Service (Laptop/Server - Python)                    │
│  - MQTT Subscriber                                          │
│  - RabbitMQ Publisher                                       │
│  - Message Format Validator                                 │
└────────────────┬────────────────────────────────────────────┘
                 │ RabbitMQ
                 ↓
┌─────────────────────────────────────────────────────────────┐
│ RabbitMQ (localhost:5672)                                   │
│  - Queue: parking_events                                    │
│  - Persistent messages                                      │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ↓
┌─────────────────────────────────────────────────────────────┐
│ Application Layer (Parking Manager)                         │
│  - RabbitMQ Consumer                                        │
│  - Thread Pool (10 workers)                                 │
│  - Computer Vision (YOLO + DeepFace)                        │
│  - Database (PostgreSQL)                                    │
└─────────────────────────────────────────────────────────────┘
```
