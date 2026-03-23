from aiogram import Dispatcher
from services.user_service import UserService
from services.account_2gis_service import Account2GisService
from services.card_service import CardService
from services.review_service import ReviewService
from .handlers.main_handlers import MainHandlers
from .handlers.card_handlers import CardHandlers
from .handlers.review_handlers import ReviewHandlers
from .handlers.generate_handlers import GenerateHandlers
from .handlers.base_handler import BaseHandler

class Router:
    """Класс для регистрации всех обработчиков"""

    def __init__(self, user_service: UserService, account_2gis_service: Account2GisService,
                 card_service: CardService, review_service: ReviewService):
        self.user_service = user_service
        self.account_2gis_service = account_2gis_service
        self.card_service = card_service
        self.review_service = review_service

        # Инициализируем обработчики
        self.main_handlers = MainHandlers(user_service, card_service, review_service, account_2gis_service)
        self.card_handlers = CardHandlers(user_service, card_service, review_service, account_2gis_service)
        self.review_handlers = ReviewHandlers(user_service, card_service, review_service, account_2gis_service)
        self.generate_service = GenerateHandlers(user_service, card_service, review_service, account_2gis_service)
    
    def register_handlers(self, dp: Dispatcher):
        self.main_handlers.register(dp)
        self.card_handlers.register(dp)
        self.review_handlers.register(dp)
        self.generate_service.register(dp)
    
    # Обработчик неизвестных команд
        dp.register_callback_query_handler(
        BaseHandler.handle_unknown_callback,
        lambda callback: True
        )
