# System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          EXTERNAL INTERFACES                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐              │
│  │   Telegram   │    │  MQTT Broker │    │  Backend API │              │
│  │    Users     │    │ (Eclipse IoT)│    │  (FastAPI)   │              │
│  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘              │
│         │                    │                    │                       │
└─────────┼────────────────────┼────────────────────┼───────────────────────┘
          │                    │                    │
          │                    │                    │
┌─────────┼────────────────────┼────────────────────┼───────────────────────┐
│         │     ADAPTER LAYER  │                    │                       │
├─────────┼────────────────────┼────────────────────┼───────────────────────┤
│         │                    │                    │                       │
│  ┌──────▼────────┐    ┌──────▼──────┐            │                       │
│  │   Telegram    │    │    MQTT     │            │                       │
│  │   Adapter     │    │   Bridge    │            │                       │
│  │ (polling)     │    │ (pub/sub)   │            │                       │
│  └──────┬────────┘    └──────┬──────┘            │                       │
│         │                    │                    │                       │
│         │ telegram.inbox     │ mqtt.leaving_cars  │                       │
│         │ telegram.outbox    │ mqtt.parking_cars  │                       │
│         │                    │                    │                       │
└─────────┼────────────────────┼────────────────────┼───────────────────────┘
          │                    │                    │
          └────────────────┬───┴────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────────┐
│                         MESSAGE BUS                                      │
│                    (In-Process Pub/Sub)                                  │
│                                                                           │
│  Topics:                                                                  │
│   • telegram.inbox / telegram.outbox                                     │
│   • mqtt.leaving_cars / mqtt.parking_cars / mqtt.out.left_cars          │
│   • security_requests                                                    │
└──────────────────────────┬──────────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────────┐
│                    AUTOGEN CORE RUNTIME                                  │
│                 (SingleThreadedAgentRuntime)                             │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  ┌────────────────────────────────────────────────────────────────┐     │
│  │                    ORCHESTRATOR                                 │     │
│  │  • Routes messages to agent pools                              │     │
│  │  • Hash-based user affinity                                    │     │
│  │  • Manages agent lifecycle                                     │     │
│  └────────────┬───────────────────────────────┬───────────────────┘     │
│               │                               │                          │
│  ┌────────────▼───────────┐     ┌────────────▼────────────┐            │
│  │   TELEGRAM AGENT POOL  │     │  SECURITY AGENT POOL    │            │
│  │                        │     │                          │            │
│  │  ┌──────────────────┐ │     │  ┌──────────────────┐   │            │
│  │  │ Worker 0         │ │     │  │ Worker 0         │   │            │
│  │  │ (user_id % 3==0) │ │     │  │ (parking check)  │   │            │
│  │  └──────────────────┘ │     │  └──────────────────┘   │            │
│  │                        │     │                          │            │
│  │  ┌──────────────────┐ │     │  ┌──────────────────┐   │            │
│  │  │ Worker 1         │ │     │  │ Worker 1         │   │            │
│  │  │ (user_id % 3==1) │ │     │  │ (safety check)   │   │            │
│  │  └──────────────────┘ │     │  └──────────────────┘   │            │
│  │                        │     │                          │            │
│  │  ┌──────────────────┐ │     │                          │            │
│  │  │ Worker 2         │ │     │                          │            │
│  │  │ (user_id % 3==2) │ │     │                          │            │
│  │  └──────────────────┘ │     │                          │            │
│  └────────────────────────┘     └──────────────────────────┘            │
│                                                                           │
└───────────────────────────────────────────────────────────────────────────┘
          │                                          │
          │                                          │
┌─────────▼──────────────┐              ┌───────────▼───────────┐
│   TOOLS (Functions)    │              │   EXTERNAL SERVICES   │
├────────────────────────┤              ├───────────────────────┤
│                        │              │                       │
│ TelegramAgent Tools:   │              │ • OpenAI GPT-4o-mini │
│ • allocate_parking     │              │ • Gemini 2.0 Flash   │
│ • generate_upi_payment │              │ • PostgreSQL DB      │
│ • send_telegram_msg    │              │ • MongoDB (memory)   │
│ • get_payment_cost     │              │ • UPI Service        │
│                        │              │ • Camera/ANPR (stub) │
│ SecurityAgent Tools:   │              │                       │
│ • check_car_parking    │              └───────────────────────┘
│ • check_car_safety     │
│                        │
│ DB Helper Functions:   │
│ • get_chat_id_from_plate
│ • get_allocated_plate  │
│ • get_active_sessions  │
└────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        DATA STORES                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────────┐         ┌──────────────────────────┐      │
│  │   PostgreSQL     │         │       MongoDB            │      │
│  ├──────────────────┤         ├──────────────────────────┤      │
│  │ • sessions       │         │ Collection: conversations │      │
│  │ • vehicle_info   │         │ {                         │      │
│  │ • parking_space  │         │   user_id: "chat123",     │      │
│  │ • payments       │         │   history: [              │      │
│  │ • cameras        │         │     {ts, role, content}   │      │
│  │ • anomaly_alert  │         │   ]                       │      │
│  └──────────────────┘         │ }                         │      │
│                                └──────────────────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

## Message Flow Examples

### Flow 1: User sends /start
```
User → Telegram → TelegramAdapter → telegram.inbox topic
  → Orchestrator → TelegramAgent Worker
  → allocate_parking_space() tool
  → telegram.outbox topic → TelegramAdapter → User
```

### Flow 2: Car leaving (MQTT)
```
ESP32 → MQTT Broker → MqttBridge → mqtt.leaving_cars topic
  → Orchestrator → TelegramAgent Worker
  → get_allocated_plate_for_slot() → PostgreSQL
  → get_chat_id_from_plate() → PostgreSQL
  → send_telegram_message("Are you leaving?")
  → telegram.outbox → User
  
User replies "yes"
  → TelegramAgent Worker
  → get_payment_cost() → PostgreSQL
  → generate_upi_payment() → UpiService
  → send_telegram_message(QR + link)
  → telegram.outbox → User
```

### Flow 3: Wrong car parked
```
ESP32 → MQTT Broker → MqttBridge → mqtt.parking_cars topic
  → Orchestrator → TelegramAgent Worker
  → Publishes to security_requests topic
  → SecurityAgent Worker
  → check_car_parking() tool:
      - Reads camera_map.json
      - get_allocated_plate_for_slot() → PostgreSQL
      - Runs ANPR (mock)
      - Compares plates
  → If mismatch:
      - get_chat_id_from_plate() for each plate
      - send_telegram_message() to allocated user
      - send_telegram_message() to detected users
  → telegram.outbox → Users
```

### Flow 4: User asks security status
```
User → "Is my car safe?"
  → telegram.inbox → TelegramAgent Worker
  → Publishes to security_requests topic
  → SecurityAgent Worker
  → check_car_safety() tool:
      - Reads camera_map.json
      - Captures image (stub)
      - Calls Gemini 2.0 Flash
      - Analyzes for theft/fire/damage
  → send_telegram_message(photo + status)
  → telegram.outbox → User
```

## Key Design Principles

1. **Event-Driven**: All communication via message bus (no direct calls)
2. **Async/Non-Blocking**: Agents process messages concurrently
3. **User Affinity**: Same user always routes to same worker
4. **Stateless Agents**: State in MongoDB, agents are pure processors
5. **Tool-Based**: LLM decides which tools to call
6. **Scalable**: Add workers by changing pool size
7. **Decoupled**: Adapters can be replaced without changing agents
