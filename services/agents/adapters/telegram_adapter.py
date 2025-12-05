"""
Telegram Bot Adapter

Bridges Telegram Bot API to the internal message bus.

Receives messages from users and publishes to telegram.inbox
Subscribes to telegram.outbox and sends messages to users

Supports:
  - Text messages
  - QR code images (base64 encoded)
  - Photo URLs
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class TelegramConfig:
    """Configuration for Telegram bot"""
    token: str


class TelegramAdapter:
    """Adapter for Telegram Bot API integration"""
    
    def __init__(self, bus: Any, config: TelegramConfig, enable_polling: bool = True) -> None:
        self.bus = bus
        self.config = config
        self.enable_polling = enable_polling
        self._loop = None
        self._app = None
        self.bot = None
        
        # Lazy import telegram
        try:
            from telegram import Bot
            from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters
            from telegram.constants import ParseMode
            from telegram.error import TelegramError
            
            self._Bot = Bot
            self._ApplicationBuilder = ApplicationBuilder
            self._MessageHandler = MessageHandler
            self._CommandHandler = CommandHandler
            self._filters = filters
            self._ParseMode = ParseMode
            self._TelegramError = TelegramError
            
            self.bot = Bot(token=config.token)
            logger.info("Telegram bot initialized")
            
        except ImportError:
            logger.error("python-telegram-bot not installed. Install with: pip install python-telegram-bot")
            raise RuntimeError("python-telegram-bot is required for Telegram adapter")

    async def start(self, loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
        """Start the Telegram adapter"""
        self._loop = loop or asyncio.get_running_loop()
        
        # Subscribe to outbox for sending messages
        await self.bus.subscribe("telegram.outbox", self._send_outbox)
        logger.info("Subscribed to telegram.outbox")
        
        if self.enable_polling and self._ApplicationBuilder:
            # Start polling in background
            asyncio.create_task(self._start_polling())
        
        logger.info("Telegram adapter started")

    async def _send_outbox(self, message: Dict[str, Any]) -> None:
        """Send message to Telegram user"""
        chat_id = message.get("user_id") or message.get("chat_id") or message.get("to")
        text = message.get("text", "")
        qr_base64 = message.get("qr_base64") or message.get("photo_base64")
        photo_url = message.get("photo_url")
        
        if not chat_id:
            logger.warning("No chat_id in telegram.outbox message")
            return
        
        try:
            # Send photo if QR code or URL provided
            if qr_base64:
                import base64
                import io
                
                # Decode base64 to bytes
                image_data = base64.b64decode(qr_base64)
                bio = io.BytesIO(image_data)
                bio.name = "qr.png"
                
                # Send photo with caption
                await asyncio.to_thread(
                    self.bot.send_photo,
                    chat_id=chat_id,
                    photo=bio,
                    caption=text or ""
                )
                logger.info(f"Sent QR image to {chat_id}")
                
            elif photo_url:
                # Send photo by URL
                await asyncio.to_thread(
                    self.bot.send_photo,
                    chat_id=chat_id,
                    photo=photo_url,
                    caption=text or ""
                )
                logger.info(f"Sent photo to {chat_id}")
                
            elif text:
                # Send text message
                parse_mode = getattr(self._ParseMode, "MARKDOWN", None) if hasattr(self, "_ParseMode") else None
                await asyncio.to_thread(
                    self.bot.send_message,
                    chat_id=chat_id,
                    text=text,
                    parse_mode=parse_mode
                )
                logger.info(f"Sent text message to {chat_id}")
            
        except Exception as e:
            logger.error(f"Error sending Telegram message to {chat_id}: {e}")

    async def _start_polling(self) -> None:
        """Start polling for incoming messages"""
        try:
            # Build application
            self._app = self._ApplicationBuilder().bot(self.bot).build()
            
            # Define message handler
            async def on_message(update, context):
                """Handle incoming message"""
                if not update or not update.effective_chat:
                    return
                
                chat_id = update.effective_chat.id
                text = update.effective_message.text if update.effective_message else None
                
                if not text:
                    return
                
                # Publish to bus
                await self.bus.publish("telegram.inbox", {
                    "user_id": str(chat_id),
                    "text": text,
                    "chat_id": str(chat_id)
                })
                logger.info(f"Received message from {chat_id}: {text[:50]}...")
            
            # Add handlers for text and commands
            self._app.add_handler(
                self._MessageHandler(
                    self._filters.TEXT | self._filters.COMMAND,
                    on_message
                )
            )
            
            logger.info("Starting Telegram polling...")
            
            # Run polling in executor to avoid blocking
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._app.run_polling)
            
        except Exception as e:
            logger.error(f"Error in Telegram polling: {e}")

    def stop(self):
        """Stop the Telegram adapter"""
        if self._app:
            # Stop application
            logger.info("Telegram adapter stopped")
