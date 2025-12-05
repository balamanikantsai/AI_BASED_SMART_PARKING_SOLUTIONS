"""
Run Parking Manager Service
Monitors MQTT events and verifies parking/exit using computer vision
"""
import sys
import logging
from .implementation import ParkingManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Main entry point"""
    logger.info("="*60)
    logger.info("PARKING MANAGER SERVICE")
    logger.info("="*60)
    
    try:
        # Create and start parking manager
        manager = ParkingManager()
        manager.start()
        
        # Run main event loop
        manager.run()
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
