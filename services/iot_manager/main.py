import network
import time
import json
from machine import Pin, time_pulse_us
from umqtt.simple import MQTTClient

# ---------- Load Configuration ----------
def load_config():
    with open('config.json') as f:
        return json.load(f)

def save_config(config):
    """Save configuration back to file to persist status"""
    with open('config.json', 'w') as f:
        json.dump(config, f, indent=2)

config = load_config()

# ---------- WiFi Setup ----------
wifi = config['wifi']
wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(wifi['ssid'], wifi['password'])

print("Connecting to WiFi...", end="")
while not wlan.isconnected():
    print(".", end="")
    time.sleep(0.5)
print("\nConnected! IP:", wlan.ifconfig()[0])

# ---------- MQTT Setup ----------
mqtt_conf = config['mqtt']
client = MQTTClient(mqtt_conf['client_id'], mqtt_conf['broker'])
client.connect()
print("Connected to MQTT broker:", mqtt_conf['broker'])

# ---------- Sensor Setup ----------
sensors = []
sensor_configs = []  # Keep reference to original config for saving

for i, s in enumerate(config['sensors']):
    sensor_configs.append(s)  # Store reference
    sensors.append({
        "lot_id": s['lot_id'],
        "name": s['name'],
        "trig": Pin(s['trig'], Pin.OUT),
        "echo": Pin(s['echo'], Pin.IN),
        "prev_distance": None,
        "state": s.get('status', 'empty'),  # Load persisted status
        "stable_counter": 0,
        "config_index": i  # Track which config entry this sensor maps to
    })

def get_distance(trig, echo):
    trig.low()
    time.sleep_us(2)
    trig.high()
    time.sleep_us(10)
    trig.low()

    duration = time_pulse_us(echo, 1, 30000)  # microseconds
    distance = (duration / 2) / 29.1          # cm
    return round(distance, 2)

# ---------- Main Loop ----------
threshold = config.get("threshold_cm", 15)
interval = config.get("interval", 2)
topic = mqtt_conf['topic'].encode()

while True:
    for s in sensors:
        dist = get_distance(s['trig'], s['echo'])
        prev = s['prev_distance']
        s['prev_distance'] = dist

        print(f"[{s['name']}] Distance: {dist} cm, State: {s['state']}")

        # Detect parking dynamics
        if prev is not None:
            diff = prev - dist  # positive means car approaching

            if diff > 1:  # decreasing
                s['state'] = "approaching"
                s['stable_counter'] = 0
            elif abs(diff) < 0.5 and dist < threshold:
                s['stable_counter'] += 1
                if s['stable_counter'] >= 3 and s['state'] != "parked":
                    s['state'] = "parked"
                    print(f"🚗 Car parked at lot {s['name']} ({s['lot_id']})")

                    # Update config and save to file
                    sensor_configs[s['config_index']]['status'] = 'parked'
                    save_config(config)

                    # Publish parking event
                    msg = json.dumps({
                        "event": "car_parked",
                        "lot_id": s['lot_id'],
                        "slot_name": s['name'],
                        "distance_cm": dist
                    })
                    client.publish(topic, msg)

            elif dist > threshold and s['state'] == "parked":
                s['state'] = "empty"
                s['stable_counter'] = 0
                print(f"🚘 Car left lot {s['name']} ({s['lot_id']})")

                # Update config and save to file
                sensor_configs[s['config_index']]['status'] = 'empty'
                save_config(config)

                # Publish car left event
                msg = json.dumps({
                    "event": "car_left",
                    "lot_id": s['lot_id'],
                    "slot_name": s['name'],
                    "distance_cm": dist
                })
                client.publish(topic, msg)

        time.sleep(0.1)

    time.sleep(interval)
