"""
System Requirements Test
Tests all dependencies, packages, API keys, environment variables, and file system structure
"""
import sys
import os
from pathlib import Path
import importlib.util

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "services"))

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        load_dotenv(env_file)
        print(f"ℹ️  Loaded environment variables from .env file")
except ImportError:
    print("⚠️  python-dotenv not installed, skipping .env file loading")
except Exception as e:
    print(f"⚠️  Could not load .env file: {e}")


class Colors:
    """ANSI color codes for terminal output"""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


class SystemRequirementsTest:
    """Test system requirements and dependencies"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.warnings = 0
        self.results = []
        
    def print_header(self, title):
        """Print section header"""
        print(f"\n{Colors.BLUE}{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.BLUE}{Colors.BOLD}{title:^70}{Colors.RESET}")
        print(f"{Colors.BLUE}{Colors.BOLD}{'='*70}{Colors.RESET}\n")
    
    def test_pass(self, message):
        """Mark test as passed"""
        print(f"{Colors.GREEN}✅ {message}{Colors.RESET}")
        self.passed += 1
        self.results.append(("PASS", message))
    
    def test_fail(self, message, details=""):
        """Mark test as failed"""
        print(f"{Colors.RED}❌ {message}{Colors.RESET}")
        if details:
            print(f"   {Colors.RED}└─ {details}{Colors.RESET}")
        self.failed += 1
        self.results.append(("FAIL", message))
    
    def test_warn(self, message, details=""):
        """Mark test as warning"""
        print(f"{Colors.YELLOW}⚠️  {message}{Colors.RESET}")
        if details:
            print(f"   {Colors.YELLOW}└─ {details}{Colors.RESET}")
        self.warnings += 1
        self.results.append(("WARN", message))
    
    def test_python_version(self):
        """Test Python version"""
        self.print_header("Python Environment")
        
        version = sys.version_info
        version_str = f"{version.major}.{version.minor}.{version.micro}"
        
        if version.major == 3 and version.minor >= 9:
            self.test_pass(f"Python version: {version_str} (>= 3.9 required)")
        else:
            self.test_fail(f"Python version: {version_str}", "Python 3.9+ required")
        
        # Check if in virtual environment
        in_venv = hasattr(sys, 'real_prefix') or (
            hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix
        )
        
        if in_venv:
            self.test_pass(f"Virtual environment: Active ({sys.prefix})")
        else:
            self.test_warn("Virtual environment: Not detected", "Consider using venv")
    
    def test_package_installed(self, package_name, import_name=None):
        """Test if a package is installed"""
        if import_name is None:
            import_name = package_name
        
        try:
            __import__(import_name)
            self.test_pass(f"Package installed: {package_name}")
            return True
        except ImportError:
            self.test_fail(f"Package missing: {package_name}", 
                          f"Install with: pip install {package_name}")
            return False
    
    def test_packages(self):
        """Test all required packages"""
        self.print_header("Required Packages")
        
        # Core packages
        critical_packages = [
            ("fastapi", "fastapi"),
            ("uvicorn", "uvicorn"),
            ("pydantic", "pydantic"),
        ]
        
        for pkg_name, import_name in critical_packages:
            self.test_package_installed(pkg_name, import_name)
        
        # Database packages
        self.print_header("Database Packages")
        self.test_package_installed("psycopg", "psycopg")
        self.test_package_installed("pymongo", "pymongo")
        
        # Agent packages
        self.print_header("Multi-Agent System Packages")
        self.test_package_installed("autogen-core", "autogen_core")
        self.test_package_installed("autogen-ext", "autogen_ext")
        
        # Adapter packages
        self.print_header("Adapter Packages")
        self.test_package_installed("paho-mqtt", "paho.mqtt.client")
        self.test_package_installed("python-telegram-bot", "telegram")
        
        # AI/ML packages
        self.print_header("AI/ML Packages")
        self.test_package_installed("google-generativeai", "google.generativeai")
        
        # Utility packages
        self.print_header("Utility Packages")
        self.test_package_installed("qrcode", "qrcode")
        self.test_package_installed("Pillow", "PIL")
    
    def test_environment_variables(self):
        """Test environment variables"""
        self.print_header("Environment Variables")
        
        # Critical environment variables
        critical_vars = {
            "GEMINI_API_KEY": "Required for multi-agent LLM",
        }
        
        for var, description in critical_vars.items():
            value = os.getenv(var)
            if value:
                masked = value[:8] + "..." if len(value) > 8 else "***"
                self.test_pass(f"{var}: Set ({masked})")
            else:
                self.test_fail(f"{var}: NOT SET", description)
        
        # Optional but recommended
        optional_vars = {
            "TELEGRAM_BOT_TOKEN": "Required for Telegram bot",
            "DATABASE_URL": "PostgreSQL connection string",
            "MONGODB_URI": "MongoDB connection (defaults to localhost)",
            "GEMINI_API_KEY": "Optional for vision-based safety checks",
            "MQTT_HOST": "MQTT broker (defaults to mqtt.eclipseprojects.io)",
            "MQTT_PORT": "MQTT port (defaults to 1883)",
        }
        
        for var, description in optional_vars.items():
            value = os.getenv(var)
            if value:
                if "KEY" in var or "TOKEN" in var:
                    masked = value[:8] + "..." if len(value) > 8 else "***"
                    self.test_pass(f"{var}: Set ({masked})")
                else:
                    self.test_pass(f"{var}: {value}")
            else:
                self.test_warn(f"{var}: NOT SET", description)
    
    def test_file_structure(self):
        """Test file system structure"""
        self.print_header("File System Structure")
        
        # Required directories
        required_dirs = [
            "services",
            "services/backend_api",
            "services/backend_api/app",
            "services/agents",
            "services/agents/adapters",
            "services/entrance_manager",
            "services/exit_manager",
            "services/security_agent",
            "services/payments",
            "services/iot_gateway",
            "services/cv_services",
            "test",
            "test/general_tests",
            "docs",
            "scripts",
        ]
        
        for dir_path in required_dirs:
            full_path = PROJECT_ROOT / dir_path
            if full_path.exists() and full_path.is_dir():
                self.test_pass(f"Directory exists: {dir_path}")
            else:
                self.test_fail(f"Directory missing: {dir_path}")
        
        # Required files
        self.print_header("Critical Files")
        
        critical_files = [
            "services/backend_api/app/main.py",
            "services/backend_api/app/config.py",
            "services/backend_api/app/container.py",
            "services/agents/orchestrator_autogen.py",
            "services/agents/tools_autogen.py",
            "services/agents/run_adapters.py",
            "services/agents/message_bus.py",
            "services/agents/memory.py",
            "services/agents/adapters/mqtt_bridge.py",
            "services/agents/adapters/telegram_adapter.py",
            "services/entrance_manager/entrance_service.py",
            "README.md",
        ]
        
        for file_path in critical_files:
            full_path = PROJECT_ROOT / file_path
            if full_path.exists() and full_path.is_file():
                # Check file size
                size = full_path.stat().st_size
                if size > 0:
                    self.test_pass(f"File exists: {file_path} ({size} bytes)")
                else:
                    self.test_warn(f"File empty: {file_path}", "File exists but has 0 bytes")
            else:
                self.test_fail(f"File missing: {file_path}")
        
        # Configuration files
        self.print_header("Configuration Files")
        
        config_files = [
            ("services/agents/requirements.txt", False),
            ("services/backend_api/requirements.txt", False),
            (".env", True),  # Optional
            ("services/security_agent/camera_map.json", True),  # Optional
        ]
        
        for file_path, optional in config_files:
            full_path = PROJECT_ROOT / file_path
            if full_path.exists():
                size = full_path.stat().st_size
                self.test_pass(f"Config file exists: {file_path} ({size} bytes)")
            else:
                if optional:
                    self.test_warn(f"Config file missing: {file_path}", "Optional but recommended")
                else:
                    self.test_fail(f"Config file missing: {file_path}")
    
    def test_imports(self):
        """Test critical imports"""
        self.print_header("Module Imports")
        
        # Test backend imports
        try:
            from backend_api.app import main
            self.test_pass("Import: backend_api.app.main")
        except Exception as e:
            self.test_fail("Import: backend_api.app.main", str(e))
        
        try:
            from backend_api.app import config
            self.test_pass("Import: backend_api.app.config")
        except Exception as e:
            self.test_fail("Import: backend_api.app.config", str(e))
        
        try:
            from backend_api.app.repositories import sqlite_db
            self.test_pass("Import: backend_api.app.repositories.sqlite_db")
        except Exception as e:
            self.test_fail("Import: backend_api.app.repositories.sqlite_db", str(e))
        
        # Test agent imports
        try:
            from agents import tools_autogen
            self.test_pass("Import: agents.tools_autogen")
        except Exception as e:
            self.test_fail("Import: agents.tools_autogen", str(e))
        
        try:
            from agents import orchestrator_autogen
            self.test_pass("Import: agents.orchestrator_autogen")
        except Exception as e:
            self.test_fail("Import: agents.orchestrator_autogen", str(e))
        
        try:
            from agents import message_bus
            self.test_pass("Import: agents.message_bus")
        except Exception as e:
            self.test_fail("Import: agents.message_bus", str(e))
        
        try:
            from agents import memory
            self.test_pass("Import: agents.memory")
        except Exception as e:
            self.test_fail("Import: agents.memory", str(e))
        
        # Test adapter imports
        try:
            from agents.adapters import mqtt_bridge
            self.test_pass("Import: agents.adapters.mqtt_bridge")
        except Exception as e:
            self.test_fail("Import: agents.adapters.mqtt_bridge", str(e))
        
        try:
            from agents.adapters import telegram_adapter
            self.test_pass("Import: agents.adapters.telegram_adapter")
        except Exception as e:
            self.test_fail("Import: agents.adapters.telegram_adapter", str(e))
        
        # Test entrance manager
        try:
            from entrance_manager import entrance_service
            self.test_pass("Import: entrance_manager.entrance_service")
        except Exception as e:
            self.test_fail("Import: entrance_manager.entrance_service", str(e))
    
    def test_database_connections(self):
        """Test database connections"""
        self.print_header("Database Connections")
        
        # Test PostgreSQL
        try:
            import psycopg
            from backend_api.app.config import get_config
            
            config = get_config()
            conn = psycopg.connect(config.database.connection_string, connect_timeout=3)
            
            with conn.cursor() as cur:
                cur.execute("SELECT version();")
                version = cur.fetchone()[0]
                version_short = version.split(",")[0]
            
            conn.close()
            self.test_pass(f"PostgreSQL: Connected ({version_short})")
        except Exception as e:
            self.test_warn("PostgreSQL: Not connected", str(e))
        
        # Test MongoDB
        try:
            from pymongo import MongoClient
            from backend_api.app.config import get_config
            
            config = get_config()
            client = MongoClient(config.mongo.uri, serverSelectionTimeoutMS=3000)
            client.admin.command("ping")
            
            server_info = client.server_info()
            version = server_info['version']
            
            client.close()
            self.test_pass(f"MongoDB: Connected (v{version})")
        except Exception as e:
            self.test_warn("MongoDB: Not connected", str(e))
    
    def print_summary(self):
        """Print test summary"""
        self.print_header("Test Summary")
        
        total = self.passed + self.failed + self.warnings
        
        print(f"{Colors.BOLD}Total Tests: {total}{Colors.RESET}")
        print(f"{Colors.GREEN}✅ Passed: {self.passed}{Colors.RESET}")
        print(f"{Colors.RED}❌ Failed: {self.failed}{Colors.RESET}")
        print(f"{Colors.YELLOW}⚠️  Warnings: {self.warnings}{Colors.RESET}")
        print()
        
        if self.failed == 0:
            print(f"{Colors.GREEN}{Colors.BOLD}{'='*70}{Colors.RESET}")
            print(f"{Colors.GREEN}{Colors.BOLD}{'✅ ALL CRITICAL TESTS PASSED!':^70}{Colors.RESET}")
            print(f"{Colors.GREEN}{Colors.BOLD}{'System is ready to run':^70}{Colors.RESET}")
            print(f"{Colors.GREEN}{Colors.BOLD}{'='*70}{Colors.RESET}")
            
            if self.warnings > 0:
                print(f"\n{Colors.YELLOW}Note: {self.warnings} warning(s) found. System will work but may have reduced functionality.{Colors.RESET}")
            
            return True
        else:
            print(f"{Colors.RED}{Colors.BOLD}{'='*70}{Colors.RESET}")
            print(f"{Colors.RED}{Colors.BOLD}{'❌ TESTS FAILED':^70}{Colors.RESET}")
            print(f"{Colors.RED}{Colors.BOLD}{f'{self.failed} critical error(s) must be fixed':^70}{Colors.RESET}")
            print(f"{Colors.RED}{Colors.BOLD}{'='*70}{Colors.RESET}")
            
            print(f"\n{Colors.RED}Critical Errors:{Colors.RESET}")
            for status, message in self.results:
                if status == "FAIL":
                    print(f"  • {message}")
            
            return False
    
    def run_all_tests(self):
        """Run all tests"""
        print(f"\n{Colors.BOLD}{'='*70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'Smart Parking System - System Requirements Test':^70}{Colors.RESET}")
        print(f"{Colors.BOLD}{'='*70}{Colors.RESET}")
        
        self.test_python_version()
        self.test_packages()
        self.test_environment_variables()
        self.test_file_structure()
        self.test_imports()
        self.test_database_connections()
        
        success = self.print_summary()
        
        return success


def main():
    """Main test function"""
    tester = SystemRequirementsTest()
    success = tester.run_all_tests()
    
    return 0 if success else 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}⚠️  Tests interrupted by user{Colors.RESET}")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n{Colors.RED}❌ Fatal error: {e}{Colors.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
