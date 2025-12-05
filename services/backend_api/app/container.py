# Dependency Injection Container following Dependency Inversion Principle
from typing import Dict, Any, Type, TypeVar, Callable
from functools import lru_cache
import sys
import os

from .repositories.interfaces import (
    ISessionRepository, IParkingSlotRepository,
    IChatRepository, IAnomalyRepository, ITheftRepository, ICameraRepository, ISecurityRepository,
)
from .repositories.sqlite_db import SQLiteDB
from .repositories.sqlite_repository import (
    SQLiteSessionRepository, SQLiteParkingSlotRepository,
    ChatManager, AnomalyManager, TheftManager, CameraManager, SecurityManager,
)
from .services.interfaces import (
    IEntryService, ITelegramService, IAllocationService, 
    ISecurityService, IBillingService, IPaymentService, IValidationService
)
from .services.implementations import (
    EntryService, TelegramService, AllocationService, 
    SecurityService, BillingService, PaymentService, ValidationService
)

from .services.strategies import ISlotAllocationStrategy, OptimalAllocationStrategy
from .services.events import EventPublisher

T = TypeVar('T')


class Container:
    """Simple dependency injection container"""
    
    def __init__(self):
        self._services: Dict[Type, Any] = {}
        self._factories: Dict[Type, Callable] = {}
        self._singletons: Dict[Type, Any] = {}
        self._configure_default_bindings()
    
    def register_singleton(self, interface: Type[T], implementation: Type[T]) -> None:
        """Register a singleton service"""
        self._services[interface] = implementation
        self._singletons[interface] = None
    
    def register_transient(self, interface: Type[T], implementation: Type[T]) -> None:
        """Register a transient service (new instance each time)"""
        self._services[interface] = implementation
    
    def register_factory(self, interface: Type[T], factory: Callable[[], T]) -> None:
        """Register a factory function"""
        self._factories[interface] = factory
    
    def register_instance(self, interface: Type[T], instance: T) -> None:
        """Register a specific instance"""
        self._singletons[interface] = instance
    
    def resolve(self, interface: Type[T]) -> T:
        """Resolve a service instance"""
        # Check for registered instance first
        if interface in self._singletons and self._singletons[interface] is not None:
            return self._singletons[interface]
        
        # Check for factory
        if interface in self._factories:
            instance = self._factories[interface]()
            if interface in self._singletons:
                self._singletons[interface] = instance
            return instance
        
        # Check for registered service
        if interface in self._services:
            implementation = self._services[interface]
            instance = self._create_instance(implementation)
            
            # Store singleton if registered as such
            if interface in self._singletons:
                self._singletons[interface] = instance
            
            return instance
        
        raise ValueError(f"Service {interface} not registered")
    
    def _create_instance(self, implementation_type: Type[T]) -> T:
        """Create instance with dependency injection"""
        import inspect
        
        # Get constructor signature
        sig = inspect.signature(implementation_type.__init__)
        params = {}
        
        # Resolve dependencies
        for param_name, param in sig.parameters.items():
            if param_name == 'self':
                continue
            
            if param.annotation != inspect.Parameter.empty:
                params[param_name] = self.resolve(param.annotation)
        
        return implementation_type(**params)
    
    def _configure_default_bindings(self):
        """Configure default service bindings"""
        # Initialize databases (best-effort). Repositories are PostgreSQL-backed.
        try:
            SQLiteDB.initialize()
        except Exception:
            pass

        # Always register PostgreSQL-backed repositories
        self.register_singleton(ISessionRepository, SQLiteSessionRepository)
        self.register_singleton(IParkingSlotRepository, SQLiteParkingSlotRepository)

        # Register ANPR service (cv_services) behind its interface if available
        try:
            # Ensure 'services' directory is importable (two levels up from this file: services/backend_api/app)
            services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            if services_path not in sys.path:
                sys.path.insert(0, services_path)
            from cv_services.anpr.interfaces import IANPRService  # type: ignore
            from cv_services.anpr.implementation import FastALPRANPR  # type: ignore
            self.register_singleton(IANPRService, FastALPRANPR)
        except Exception:
            # ANPR optional; skip if dependencies are missing
            pass

        # Register Face service (cv_services) behind its interface if available
        try:
            services_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            if services_path not in sys.path:
                sys.path.insert(0, services_path)
            from cv_services.face.interfaces import IFaceService  # type: ignore
            # Prefer DeepFaceService if installed; otherwise fallback to AverageHashFaceService
            try:
                from cv_services.face.implementation import DeepFaceService  # type: ignore
                self.register_singleton(IFaceService, DeepFaceService)
            except Exception:
                from cv_services.face.implementation import AverageHashFaceService  # type: ignore
                self.register_singleton(IFaceService, AverageHashFaceService)
        except Exception:
            # Face service optional
            pass

        # Register auxiliary repositories/managers
        try:
            # Chat in MongoDB
            self.register_singleton(IChatRepository, ChatManager)
        except Exception:
            pass
        try:
            self.register_singleton(IAnomalyRepository, AnomalyManager)
            self.register_singleton(ITheftRepository, TheftManager)
            self.register_singleton(ICameraRepository, CameraManager)
            self.register_singleton(ISecurityRepository, SecurityManager)
        except Exception:
            pass
        
        # Strategies (singletons)
        self.register_singleton(ISlotAllocationStrategy, OptimalAllocationStrategy)
        
        # Services (transient - could be singleton for stateless services)
        self.register_transient(IEntryService, EntryService)
        self.register_transient(ITelegramService, TelegramService)
        
        # AllocationService uses direct SQL, needs db_url
        from .config import get_config
        config = get_config()
        self.register_factory(
            IAllocationService,
            lambda: AllocationService(config.database.connection_string)
        )
        
        self.register_transient(ISecurityService, SecurityService)
        self.register_transient(IBillingService, BillingService)
        self.register_transient(IPaymentService, PaymentService)
        self.register_transient(IValidationService, ValidationService)
        
        # Event publisher (singleton)
        self.register_singleton(EventPublisher, EventPublisher)

    def _seed_slots_if_empty(self) -> None:
        # Deprecated: seeding function for old SQLite schema. No-op for Postgres.
        return


# Global container instance
_container = Container()


@lru_cache(maxsize=None)
def get_container() -> Container:
    """Get the global container instance"""
    return _container


def get_service(service_type: Type[T]) -> T:
    """Convenient function to get a service"""
    return get_container().resolve(service_type)