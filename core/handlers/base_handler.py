from abc import ABC, abstractmethod
from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from services.user_service import UserService
from services.card_service import CardService
from services.review_service import ReviewService
from services.account_2gis_service import Account2GisService
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

class BaseHandler(ABC):
    """Базовый класс для всех обработчиков"""
    
    def __init__(self, user_service: UserService, card_service: CardService, review_service: ReviewService, account_2gis_service: Account2GisService):
        self.user_service = user_service
        self.card_service = card_service
        self.review_service = review_service
        self.account_2gis_service = account_2gis_service
    
    @abstractmethod
    def register(self, dp: Dispatcher):
        """Регистрация обработчиков"""
        pass
    
    async def _send_or_edit_message(
        self, 
        callback_query: types.CallbackQuery, 
        text: str, 
        keyboard: Optional[types.InlineKeyboardMarkup] = None
    ) -> None:
        """Утилита для отправки/редактирования сообщений"""
        try:
            await callback_query.message.edit_text(text, reply_markup=keyboard)
        except Exception as e:
            logger.warning(f"Could not edit message, sending new one: {e}")
            await callback_query.message.answer(text, reply_markup=keyboard)
    
    async def _update_user_activity(self, user: types.User):
        """Обновление активности пользователя"""
        await self.user_service.update_user_activity(user)
      
    @staticmethod
    async def handle_unknown_callback(callback_query: types.CallbackQuery):
        """Статический метод для обработки неизвестных команд"""
        await callback_query.answer("Неизвестная команда 🫤")