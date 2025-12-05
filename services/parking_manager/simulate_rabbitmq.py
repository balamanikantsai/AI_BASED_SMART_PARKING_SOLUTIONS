"""
RabbitMQ Publisher - Simulates IoT Sensor Events for Testing
Publishes car_parked and car_left events to RabbitMQ queue
"""
import pika
import json
import time
from random import uniform

# RabbitMQ Configuration (same as parking_manager)
RABBITMQ_HOST = "localhost"
RABBITMQ_PORT = 5672
RABBITMQ_USER = "guest"
RABBITMQ_PASS = "guest"
QUEUE_NAME = "parking_events"


def publish_event(channel, event_type, lot_id, slot_name, distance_cm):
    """Publish parking event to RabbitMQ"""
    msg = json.dumps({
        "event": event_type,
        "lot_id": lot_id,
        "slot_name": slot_name,
        "distance_cm": distance_cm
    })
    
    channel.basic_publish(
        exchange='',
        routing_key=QUEUE_NAME,
        body=msg,
        properties=pika.BasicProperties(
            delivery_mode=2,  # Make message persistent
        )
    )
    
    if event_type == "car_parked":
        print(f"🚗 Published CAR PARKED: Lot {slot_name} ({lot_id}), Distance: {distance_cm:.2f} cm")
    else:
        print(f"🚘 Published CAR LEFT: Lot {slot_name} ({lot_id}), Distance: {distance_cm:.2f} cm")


def main():
    print("\n" + "="*70)
    print("RabbitMQ Publisher - IoT Sensor Simulator")
    print("="*70)
    print(f"Host:  {RABBITMQ_HOST}:{RABBITMQ_PORT}")
    print(f"Queue: {QUEUE_NAME}")
    print("="*70 + "\n")
    
    try:
        # Connect to RabbitMQ
        print("🔌 Connecting to RabbitMQ...")
        credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
        parameters = pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials
        )
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()
        
        # Declare queue (creates if doesn't exist)
        channel.queue_declare(queue=QUEUE_NAME, durable=True)
        
        print("✅ Connected to RabbitMQ!\n")
        
        # Test Scenario 1: Car parks in A1
        print("\n📋 Test 1: Car parks in slot A1")
        publish_event(channel, "car_parked", 1, "A1", uniform(10.0, 15.0))
        time.sleep(3)
        
        # Test Scenario 2: Car parks in A2
        print("\n📋 Test 2: Car parks in slot A2")
        publish_event(channel, "car_parked", 1, "A2", uniform(11.0, 14.0))
        time.sleep(3)
        
        # Test Scenario 3: Car leaves from A1
        print("\n📋 Test 3: Car leaves from slot A1")
        publish_event(channel, "car_left", 1, "A1", uniform(50.0, 100.0))
        time.sleep(3)
        
        # Test Scenario 4: Car parks in A3
        print("\n📋 Test 4: Car parks in slot A3")
        publish_event(channel, "car_parked", 1, "A3", uniform(12.0, 15.0))
        time.sleep(3)
        
        # Test Scenario 5: Car leaves from A2
        print("\n📋 Test 5: Car leaves from slot A2")
        publish_event(channel, "car_left", 1, "A2", uniform(55.0, 95.0))
        time.sleep(3)
        
        # Test Scenario 6: Car leaves from A3
        print("\n📋 Test 6: Car leaves from slot A3")
        publish_event(channel, "car_left", 1, "A3", uniform(60.0, 90.0))
        time.sleep(2)
        
        print("\n✅ All test events published!")
        
        # Interactive mode
        print("\n" + "="*70)
        print("INTERACTIVE MODE")
        print("="*70)
        print("Commands:")
        print("  park <lot_id> <slot_name>  - Simulate car parking")
        print("  left <lot_id> <slot_name>  - Simulate car leaving")
        print("  quit                       - Exit")
        print("="*70 + "\n")
        
        while True:
            try:
                cmd = input("Enter command (or 'quit'): ").strip().lower()
                
                if cmd in ['quit', 'exit', 'q']:
                    break
                
                parts = cmd.split()
                if len(parts) != 3:
                    print("❌ Invalid format. Use: park <lot_id> <slot_name> or left <lot_id> <slot_name>")
                    continue
                
                action, lot_id, slot_name = parts
                
                try:
                    lot_id = int(lot_id)
                except ValueError:
                    print("❌ lot_id must be a number")
                    continue
                
                if action == "park":
                    distance = uniform(10.0, 15.0)
                    publish_event(channel, "car_parked", lot_id, slot_name, distance)
                elif action == "left":
                    distance = uniform(50.0, 100.0)
                    publish_event(channel, "car_left", lot_id, slot_name, distance)
                else:
                    print("❌ Unknown command. Use 'park' or 'left'")
                
            except EOFError:
                break
        
    except pika.exceptions.AMQPConnectionError as e:
        print(f"\n❌ Connection Error: {e}")
        print("\n💡 Make sure RabbitMQ is running:")
        print("   Docker: docker run -d -p 5672:5672 -p 15672:15672 rabbitmq:3-management")
        print("   Or install RabbitMQ locally")
    except KeyboardInterrupt:
        print("\n\n🛑 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        try:
            connection.close()
            print("\n👋 Disconnected from RabbitMQ")
        except:
            pass
        print("="*70 + "\n")


if __name__ == "__main__":
    main()
