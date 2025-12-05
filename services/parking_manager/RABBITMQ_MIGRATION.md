# Migration from MQTT to RabbitMQ - Complete

## Summary of Changes

### 1. **Interface Updates** (`interfaces.py`)
- ✅ Renamed `IMQTTConsumer` → `IMessageConsumer`
- ✅ Changed from polling pattern to callback pattern
- ✅ Added `subscribe(queue_name, callback)` method
- ✅ Added `start_consuming()` and `stop_consuming()` methods
- ✅ Removed `consume_message()` (no longer needed with callbacks)

### 2. **Configuration Updates** (`config.py`)
- ✅ Replaced `MQTTConfig` → `RabbitMQConfig`
- ✅ New settings:
  - `host: "localhost"`
  - `port: 5672`
  - `username: "guest"`
  - `password: "guest"`
  - `queue_name: "parking_events"`
- ✅ Updated `ParkingManagerConfig` to use `rabbitmq` instead of `mqtt`

### 3. **Implementation Updates** (`implementation.py`)
- ✅ Replaced `MQTTConsumer` → `RabbitMQConsumer`
- ✅ Uses `pika` library instead of `paho-mqtt`
- ✅ Event-driven architecture with callbacks (not polling)
- ✅ Messages acknowledged after processing
- ✅ Automatic retry on failures (requeue)
- ✅ Consumer runs in background thread
- ✅ Thread pool processes events concurrently

### 4. **Dependencies** (`requirements.txt`)
- ✅ Removed: `paho-mqtt>=1.6.1`
- ✅ Added: `pika>=1.3.0`

### 5. **Test Scripts**
- ✅ Created `simulate_rabbitmq.py` - RabbitMQ publisher for testing
- ✅ Publishes same JSON format as IoT manager
- ✅ Interactive mode for manual testing

## Key Improvements

### **Event-Driven Architecture** ✨
**Before (MQTT - Polling):**
```python
while running:
    message = consumer.consume_message()  # Polling
    if message:
        process(message)
    else:
        time.sleep(0.1)  # CPU waste
```

**After (RabbitMQ - Callbacks):**
```python
def on_message(message):
    thread_pool.submit(process, message)  # Event-driven

consumer.subscribe(queue, on_message)
consumer.start_consuming()  # Non-blocking
```

### **Better Reliability** 🛡️
- ✅ Message acknowledgment (ack/nack)
- ✅ Persistent messages (survive broker restart)
- ✅ Automatic retry on failure (requeue)
- ✅ QoS control (process 1 message at a time)

### **No More Polling** 🚀
- ✅ No CPU cycles wasted on `sleep(0.1)`
- ✅ Messages processed immediately when received
- ✅ Background thread handles consuming

## How to Run

### 1. Install RabbitMQ

**Option A: Docker (Recommended)**
```powershell
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

**Option B: Windows Installer**
Download from: https://www.rabbitmq.com/download.html

### 2. Install Dependencies
```powershell
cd C:\Users\perso\OneDrive\Documents\Capstone
pip install pika>=1.3.0
```

### 3. Run the Service

**Terminal 1 - Start Parking Manager:**
```powershell
python -m services.parking_manager.run_parking_manager
```

**Terminal 2 - Run Test Publisher:**
```powershell
python services\parking_manager\simulate_rabbitmq.py
```

### 4. Access RabbitMQ Management UI
Open browser: http://localhost:15672
- Username: `guest`
- Password: `guest`

You can monitor queues, messages, and consumers in real-time!

## Message Format (Unchanged)

```json
{
  "event": "car_parked",
  "lot_id": 1,
  "slot_name": "A1",
  "distance_cm": 12.5
}
```

## Architecture Flow

```
IoT Sensor
    ↓
RabbitMQ Queue: "parking_events"
    ↓
RabbitMQConsumer (callback)
    ↓
Thread Pool (10 workers)
    ↓
ParkingEventProcessor
    ↓
Database + Computer Vision
```

## Benefits of RabbitMQ vs MQTT

| Feature | MQTT | RabbitMQ |
|---------|------|----------|
| Message Persistence | ❌ No | ✅ Yes |
| Message Acknowledgment | ❌ No | ✅ Yes |
| Guaranteed Delivery | ❌ No | ✅ Yes |
| Dead Letter Queue | ❌ No | ✅ Yes |
| Management UI | ❌ No | ✅ Yes |
| Message Patterns | Pub/Sub only | Pub/Sub, Queue, RPC |
| Reliability | Low | High |
| Best For | IoT sensors | Enterprise apps |

## Troubleshooting

**Error: Connection refused**
```
❌ Make sure RabbitMQ is running:
   docker ps  # Check if container is running
   docker start rabbitmq  # Start if stopped
```

**Error: pika module not found**
```
pip install pika>=1.3.0
```

**No messages received**
```
1. Check RabbitMQ UI: http://localhost:15672
2. Verify queue "parking_events" exists
3. Run simulate_rabbitmq.py to publish test messages
```

## Migration Complete! ✅

All MQTT references have been replaced with RabbitMQ. The service now uses:
- Event-driven architecture (no polling)
- Reliable message delivery
- Message acknowledgment
- Persistent storage
- Professional enterprise messaging
