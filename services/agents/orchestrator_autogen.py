"""
AutoGen Core-based multi-agent orchestrator for smart parking system.

Architecture:
- Dispatcher: routes incoming messages to appropriate agent pools
- TelegramAgent pool: handles user interactions, allocations, payments
- SecurityAgent pool: handles parking verification, safety checks
- Per-user memory: MongoDB-backed conversation history
- Event-driven: MQTT topics trigger agent workflows
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from autogen_core import SingleThreadedAgentRuntime, MessageContext, DefaultTopicId, RoutedAgent, message_handler
from autogen_core.models import (
    AssistantMessage,
    LLMMessage,
    SystemMessage,
    UserMessage,
)
from autogen_ext.models.openai import OpenAIChatCompletionClient as ChatCompletionClient  # Using Gemini through OpenAI-compatible API
try:
    from autogen_core.components.tool_agent import ToolAgent, tool_agent_caller_loop
    from autogen_core.components.tools import FunctionTool
except ImportError:
    # Fallback for version 0.7.5+
    from autogen_core import FunctionCall as FunctionTool
    ToolAgent = None
    tool_agent_caller_loop = None

from .memory import MemoryStore

from .tools_autogen import (
    allocate_parking_space,
    generate_upi_payment,
    send_telegram_message,
    check_car_parking,
    check_car_safety,
    get_payment_cost,
    get_chat_id_from_plate,
    get_allocated_plate_for_slot,
    get_slot_for_user,
)

logger = logging.getLogger(__name__)


@dataclass
class UserRequest:
    """Message from user via Telegram"""
    user_id: str
    text: str
    source: str = "telegram"


@dataclass
class MQTTEvent:
    """Event from MQTT broker"""
    topic: str
    payload: Dict[str, Any]


@dataclass
class AgentResponse:
    """Response from an agent"""
    user_id: str
    text: str
    qr_base64: Optional[str] = None
    photo_url: Optional[str] = None


@dataclass
class SecurityRequest:
    """Request to security agent"""
    request_type: str  # "parking_check" or "safety_check"
    user_id: str
    slot_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class TelegramAgentWorker(RoutedAgent):
    """Worker agent for handling Telegram user interactions"""

    def __init__(
        self,
        description: str,
        memory: MemoryStore,
        model_client: ChatCompletionClient,
    ) -> None:
        super().__init__(description)
        self._memory = memory
        self._model_client = model_client
        self._system_message = SystemMessage(
            content="""You are a helpful parking assistant bot. 
You have tools to:
- allocate_parking_space: Allocate a parking spot for a user
- generate_upi_payment: Generate UPI payment QR and link
- send_telegram_message: Send a message to a specific user
- get_payment_cost: Calculate parking fee for a session

When user says /start, allocate them a parking space.
When user asks about security or car safety, respond that you're checking and delegate to security team.
Keep responses concise and helpful."""
        )

    @message_handler
    async def handle_user_request(
        self, message: UserRequest, ctx: MessageContext
    ) -> AgentResponse:
        """Handle incoming user request"""
        user_id = message.user_id
        text = message.text

        # Store user message in memory
        self._memory.append(user_id, "user", {"text": text})

        # Get conversation history
        history = self._memory.get_history(user_id)
        messages: List[LLMMessage] = [self._system_message]

        # Add recent history (last 10 exchanges)
        for entry in history[-10:]:
            role = entry.get("role", "user")
            content_obj = entry.get("content", {})
            content_text = content_obj.get("text", "") if isinstance(content_obj, dict) else str(content_obj)
            if role == "user":
                messages.append(UserMessage(content=content_text, source="user"))
            else:
                messages.append(AssistantMessage(content=content_text, source="assistant"))

        # Add current message
        messages.append(UserMessage(content=text, source="user"))

        # Handle /start command directly
        if text.strip().lower() == "/start":
            result = allocate_parking_space(user_id)
            if "error" in result:
                response_text = f"Sorry! {result['error']}"
            else:
                response_text = f"Welcome! 🎉\n\nYour parking allocation:\n"
                response_text += f"🅿️ Slot: {result['slot_id']}\n"
                response_text += f"📍 Zone: {result.get('zone', 'A')}\n"
                response_text += f"📝 Session: {result.get('session_id', 'N/A')}\n\n"
                response_text += f"ℹ️ {result.get('instructions', 'Please proceed to your slot')}"
            self._memory.append(user_id, "assistant", {"text": response_text})
            return AgentResponse(user_id=user_id, text=response_text)

        # Check if user is responding to leaving confirmation
        last_system = next((m for m in reversed(history[-5:]) if m.get("role") == "system"), None)
        if last_system and last_system.get("content", {}).get("awaiting_confirmation"):
            if text.lower() in ["yes", "y", "leaving", "leave"]:
                slot_id = last_system["content"]["slot_id"]
                
                # Generate payment
                cost_data = get_payment_cost(user_id)
                amount = cost_data.get("amount", 50.0)
                duration = cost_data.get("duration_hours", 0)
                
                link, qr = generate_upi_payment(user_id, amount, f"Parking fee for slot {slot_id}")
                
                response_text = f"💳 Payment Due\n\n"
                response_text += f"Amount: ₹{amount:.2f}\n"
                response_text += f"Duration: {duration:.1f} hours\n"
                response_text += f"Slot: {slot_id}\n\n"
                response_text += f"{link}\n\n"
                response_text += f"Scan the QR code to pay 👇"
                
                self._memory.append(user_id, "assistant", {"text": response_text, "qr": qr})
                return AgentResponse(user_id=user_id, text=response_text, qr_base64=qr)
            else:
                response_text = "Okay, let me know when you're ready to leave!"
                self._memory.append(user_id, "assistant", {"text": response_text})
                return AgentResponse(user_id=user_id, text=response_text)

        # Check if security-related query
        if any(word in text.lower() for word in ["security", "safe", "car", "theft", "damage", "status"]):
            # Publish to security agent
            await self.publish_message(
                SecurityRequest(
                    request_type="safety_check",
                    user_id=user_id,
                    context={"query": text}
                ),
                topic_id=DefaultTopicId(type="security_requests")
            )
            response_text = "Checking your car's security status... 🔍"
            self._memory.append(user_id, "assistant", {"text": response_text})
            return AgentResponse(user_id=user_id, text=response_text)

        # For other queries, use LLM with tools
        tools = [
            FunctionTool(allocate_parking_space, description="Allocate parking space for user"),
            FunctionTool(generate_upi_payment, description="Generate UPI payment QR and link"),
            FunctionTool(send_telegram_message, description="Send message to specific user"),
            FunctionTool(get_payment_cost, description="Calculate parking fee"),
        ]

        # Call LLM with tools
        try:
            result = await self._model_client.create(
                messages=messages,
                tools=tools,
                cancellation_token=ctx.cancellation_token,
            )

            response_text = ""
            qr_base64 = None

            if result.content:
                response_text = result.content
            
            # Handle tool calls
            if result.finish_reason == "tool_calls" and result.tool_calls:
                for tool_call in result.tool_calls:
                    tool_name = tool_call.name
                    tool_args = json.loads(tool_call.arguments)
                    
                    if tool_name == "generate_upi_payment":
                        link, qr = generate_upi_payment(**tool_args)
                        response_text = f"Payment Details:\n{link}\n\nScan the QR code to pay."
                        qr_base64 = qr
                    elif tool_name == "allocate_parking_space":
                        alloc = allocate_parking_space(**tool_args)
                        response_text = f"Parking allocated:\n{json.dumps(alloc, indent=2)}"
                    else:
                        response_text = "Request processed."

            if not response_text:
                response_text = "I'm here to help with parking. Try /start to begin!"

            self._memory.append(user_id, "assistant", {"text": response_text, "qr": qr_base64})
            return AgentResponse(user_id=user_id, text=response_text, qr_base64=qr_base64)

        except Exception as e:
            logger.error(f"Error in TelegramAgent: {e}")
            error_msg = "Sorry, I encountered an error. Please try again."
            self._memory.append(user_id, "assistant", {"text": error_msg})
            return AgentResponse(user_id=user_id, text=error_msg)

    @message_handler
    async def handle_mqtt_leaving(
        self, message: MQTTEvent, ctx: MessageContext
    ) -> None:
        """Handle car leaving event from MQTT"""
        payload = message.payload
        slot_id = payload.get("slot_id") or payload.get("slotId")
        sensor_id = payload.get("sensor_id")
        
        # Get allocated plate for this slot
        plate = get_allocated_plate_for_slot(slot_id)
        if not plate:
            logger.warning(f"No allocation found for slot {slot_id}")
            return

        # Get chat_id from plate
        user_id = get_chat_id_from_plate(plate)
        if not user_id:
            logger.warning(f"No chat_id found for plate {plate}")
            return

        # Ask user if leaving
        confirmation_msg = "Are you leaving? Reply 'yes' to proceed with payment."
        send_telegram_message(user_id, confirmation_msg)
        
        # Store context for follow-up
        self._memory.append(user_id, "system", {
            "text": "Leaving event detected",
            "slot_id": slot_id,
            "awaiting_confirmation": True
        })

    @message_handler
    async def handle_mqtt_parking(
        self, message: MQTTEvent, ctx: MessageContext
    ) -> None:
        """Handle car parking event from MQTT - delegate to security"""
        payload = message.payload
        slot_id = payload.get("slot_id") or payload.get("slotId")
        
        # Publish to security agent for verification
        await self.publish_message(
            SecurityRequest(
                request_type="parking_check",
                user_id="system",  # System-initiated
                slot_id=slot_id,
                context=payload
            ),
            topic_id=DefaultTopicId(type="security_requests")
        )


class SecurityAgentWorker(RoutedAgent):
    """Worker agent for security operations"""

    def __init__(
        self,
        description: str,
        memory: MemoryStore,
        model_client: ChatCompletionClient,
    ) -> None:
        super().__init__(description)
        self._memory = memory
        self._model_client = model_client
        self._system_message = SystemMessage(
            content="""You are a security manager for a smart parking system.
You have tools to:
- check_car_parking: Verify if correct car is parked in a slot
- check_car_safety: Analyze car images for theft, damage, fire, flood
- send_telegram_message: Notify users

When checking parking, compare detected plates with allocated plate.
When checking safety, analyze images using Gemini for anomalies.
Be thorough and alert users to any issues."""
        )

    @message_handler
    async def handle_security_request(
        self, message: SecurityRequest, ctx: MessageContext
    ) -> AgentResponse:
        """Handle security request"""
        request_type = message.request_type
        user_id = message.user_id
        slot_id = message.slot_id
        context = message.context or {}

        if request_type == "parking_check":
            return await self._handle_parking_check(slot_id, context, ctx)
        elif request_type == "safety_check":
            return await self._handle_safety_check(user_id, context, ctx)
        else:
            return AgentResponse(user_id=user_id, text="Unknown request type")

    async def _handle_parking_check(
        self, slot_id: str, context: Dict, ctx: MessageContext
    ) -> AgentResponse:
        """Verify if correct car is parked in slot"""
        try:
            result = check_car_parking(slot_id)
            
            is_correct = result.get("is_correct", False)
            allocated_plate = result.get("allocated_plate")
            detected_plates = result.get("detected_plates", [])
            
            if is_correct:
                # All good
                return AgentResponse(
                    user_id="system",
                    text=f"Parking verified for slot {slot_id}: {allocated_plate}"
                )
            
            # Wrong car(s) parked
            messages = []
            
            # Notify allocated user
            if allocated_plate:
                allocated_chat_id = get_chat_id_from_plate(allocated_plate)
                if allocated_chat_id:
                    msg = f"⚠️ Your parking spot {slot_id} is occupied by another vehicle. Please proceed to your allocated spot."
                    send_telegram_message(allocated_chat_id, msg)
                    messages.append(f"Notified {allocated_plate}")
            
            # Notify detected plates
            for plate in detected_plates:
                if plate != allocated_plate:
                    chat_id = get_chat_id_from_plate(plate)
                    if chat_id:
                        msg = f"⚠️ You appear to be parked in slot {slot_id}, but it's not your assigned spot. Please check your allocation."
                        send_telegram_message(chat_id, msg)
                        messages.append(f"Notified {plate}")
            
            return AgentResponse(
                user_id="system",
                text=f"Parking mismatch in slot {slot_id}. " + "; ".join(messages)
            )
            
        except Exception as e:
            logger.error(f"Error in parking check: {e}")
            return AgentResponse(user_id="system", text=f"Parking check failed: {str(e)}")

    async def _handle_safety_check(
        self, user_id: str, context: Dict, ctx: MessageContext
    ) -> AgentResponse:
        """Check car safety using Gemini vision"""
        try:
            # Get slot for user from database
            slot_id = get_slot_for_user(user_id)
            
            if not slot_id:
                error_msg = "No active parking slot found for your account."
                send_telegram_message(user_id, error_msg)
                return AgentResponse(user_id=user_id, text=error_msg)
            
            result = check_car_safety(slot_id)
            
            is_safe = result.get("safe", True)
            issues = result.get("issues", [])
            score = result.get("score", 1.0)
            image_url = result.get("image_url")
            
            if is_safe:
                response_text = f"✅ Your car in slot {slot_id} is safe (confidence: {score:.0%})"
            else:
                issues_text = "\n".join([f"- {issue}" for issue in issues])
                response_text = f"⚠️ Security Alert for slot {slot_id}!\n\nDetected issues:\n{issues_text}\n\nPlease check your vehicle."
            
            # Send to user
            send_telegram_message(user_id, response_text)
            
            return AgentResponse(
                user_id=user_id,
                text=response_text,
                photo_url=image_url
            )
            
        except Exception as e:
            logger.error(f"Error in safety check: {e}")
            error_msg = f"Safety check encountered an error: {str(e)}"
            send_telegram_message(user_id, error_msg)
            return AgentResponse(user_id=user_id, text=error_msg)


class AutoGenOrchestrator:
    """Main orchestrator using AutoGen Core runtime"""

    def __init__(self, memory: MemoryStore, model_client: ChatCompletionClient):
        self._memory = memory
        self._model_client = model_client
        self._runtime: Optional[SingleThreadedAgentRuntime] = None

    async def start(self):
        """Initialize runtime and register agents"""
        self._runtime = SingleThreadedAgentRuntime()

        # Register Telegram agent pool (3 instances) - Fix lambda capture bug
        for i in range(3):
            await TelegramAgentWorker.register(
                self._runtime,
                f"telegram_agent_{i}",
                lambda i=i: TelegramAgentWorker(  # Capture i with default argument
                    description=f"Telegram agent worker {i}",
                    memory=self._memory,
                    model_client=self._model_client,
                ),
            )
        
        # Register Security agent pool (2 instances) - Fix lambda capture bug
        for i in range(2):
            await SecurityAgentWorker.register(
                self._runtime,
                f"security_agent_{i}",
                lambda i=i: SecurityAgentWorker(  # Capture i with default argument
                    description=f"Security agent worker {i}",
                    memory=self._memory,
                    model_client=self._model_client,
                ),
            )

        logger.info("AutoGen orchestrator started with agent pools")

    async def handle_telegram_message(self, user_id: str, text: str):
        """Route telegram message to agent pool"""
        if not self._runtime:
            raise RuntimeError("Runtime not started")
        
        # Round-robin or hash-based routing
        agent_id = f"telegram_agent_{hash(user_id) % 3}"
        
        response = await self._runtime.send_message(
            UserRequest(user_id=user_id, text=text),
            recipient=agent_id,
        )
        return response

    async def handle_mqtt_event(self, topic: str, payload: Dict[str, Any]):
        """Route MQTT event to appropriate agent"""
        if not self._runtime:
            raise RuntimeError("Runtime not started")
        
        event = MQTTEvent(topic=topic, payload=payload)
        
        if topic == "leaving_cars":
            # Route to telegram agent
            agent_id = "telegram_agent_0"
            await self._runtime.send_message(event, recipient=agent_id)
        elif topic == "parking_cars":
            # Route to telegram agent (which delegates to security)
            agent_id = "telegram_agent_0"
            await self._runtime.send_message(event, recipient=agent_id)

    async def stop(self):
        """Cleanup runtime"""
        if self._runtime:
            await self._runtime.stop()
