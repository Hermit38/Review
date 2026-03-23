from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from services.user_service import UserService
from services.card_service import CardService
from services.review_service import ReviewService
from core.states import AddAccount2GisStates
from .base_handler import BaseHandler
import logging
import re

logger = logging.getLogger(__name__)


def _normalize_phone(phone: str) -> str:
    """Нормализация номера телефона: оставляем только цифры"""
    digits = re.sub(r'\D', '', phone)
    if digits.startswith('8') and len(digits) == 11:
        return '7' + digits[1:]
    if digits.startswith('7') and len(digits) == 11:
        return digits
    return digits


def _is_valid_phone(phone: str) -> bool:
    """Проверка формата номера телефона (Россия 10-11 цифр)"""
    digits = re.sub(r'\D', '', phone)
    return len(digits) in (10, 11) and digits[0] in ('7', '8', '9')


class MainHandlers(BaseHandler):
    """Обработчики главного меню и общих команд"""

    def register(self, dp: Dispatcher):
        dp.register_message_handler(
            self._handle_start,
            commands=['start']
        )
        
        dp.register_callback_query_handler(
            self._handle_my_cards,
            lambda callback: callback.data == "my_cards",
            state="*"
        )
        
        # Обработчик для пагинации карточек
        dp.register_callback_query_handler(
            self._handle_my_cards,
            lambda callback: callback.data.startswith("cards_page_"),
            state="*"
        )
        
        dp.register_callback_query_handler(
            self._handle_help,
            lambda callback: callback.data == "help"
        )
        
        # Обработчик для кнопки "Назад в меню"
        dp.register_callback_query_handler(
            self._handle_back_main,
            lambda callback: callback.data == "back_main",
            state="*"
        )

        dp.register_callback_query_handler(
            self._handle_add_account,
            lambda callback: callback.data == "add_account",
            state="*"
        )

        dp.register_callback_query_handler(
            self._handle_cancel_add_account,
            lambda callback: callback.data == "cancel_add_account",
            state="*"
        )

        dp.register_message_handler(
            self._handle_phone_input,
            state=AddAccount2GisStates.waiting_for_phone
        )

    
    async def _handle_start(self, message: types.Message):
        """Главное меню"""
        user_id = await self.user_service.register_user(message.from_user)
        
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        buttons = [
            types.InlineKeyboardButton(text="📋 Мои карточки", callback_data="my_cards"),
            types.InlineKeyboardButton(text="➕ Добавить аккаунт", callback_data="add_account"),
            types.InlineKeyboardButton(text="❓ Помощь", callback_data="help")
        ]
        keyboard.add(*buttons)
        
        welcome_text = f'{user_id.name} добро пожаловать в EasyReview!' if user_id else 'Обучение.'
        await message.answer(welcome_text, reply_markup=keyboard)


    async def _handle_back_main(self, callback_query: types.CallbackQuery, state: FSMContext = None):
        """Обработчик кнопки 'Назад в меню'"""
        if state:
            await state.finish()  # Сбрасываем состояние
        await self._handle_start(callback_query.message)


    async def _handle_my_cards(self, callback_query: types.CallbackQuery, state: FSMContext = None):
        """Перенаправление на обработчик карточек"""
        # Импортируем здесь, чтобы избежать циклических импортов
        from .card_handlers import CardHandlers
        
        # Создаем временный экземпляр CardHandlers и вызываем его метод
        card_handler = CardHandlers(self.user_service, self.card_service, self.review_service)
        await card_handler._handle_my_cards(callback_query, state)
    
    
    async def _handle_add_account(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Запрос номера телефона для добавления аккаунта"""
        await callback_query.answer()

        if not self.account_2gis_service:
            await self._send_or_edit_message(callback_query, "❌ Функция недоступна.")
            return

        cancel_keyboard = types.InlineKeyboardMarkup()
        cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_add_account"))

        await self._send_or_edit_message(
            callback_query,
            "📱 Отправьте номер телефона в формате +7XXXXXXXXXX или 8XXXXXXXXXX:",
            cancel_keyboard
        )
        await AddAccount2GisStates.waiting_for_phone.set()

    async def _handle_cancel_add_account(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Отмена добавления аккаунта"""
        await callback_query.answer("Добавление аккаунта отменено")
        await state.finish()
        await self._handle_start(callback_query.message)

    async def _handle_phone_input(self, message: types.Message, state: FSMContext):
        """Обработка введённого номера телефона"""
        phone = message.text.strip()

        if not _is_valid_phone(phone):
            await message.answer(
                "❌ Неверный формат номера. Введите номер в формате:\n"
                "• +7XXXXXXXXXX\n"
                "• 8XXXXXXXXXX\n"
                "• XXXXXXXXXX (10 цифр)"
            )
            return

        normalized_phone = _normalize_phone(phone)
        if len(normalized_phone) == 10:
            normalized_phone = '7' + normalized_phone

        account_id = await self.account_2gis_service.add_account_by_phone(normalized_phone)
        await state.finish()

        if account_id:
            await message.answer(f"✅ Аккаунт с номером +{normalized_phone} успешно добавлен в базу данных.")
        else:
            await message.answer("❌ Не удалось добавить аккаунт. Попробуйте позже.")

    async def _handle_help(self, callback_query: types.CallbackQuery):
        """Помощь"""
        await self._update_user_activity(callback_query.from_user)

        help_text = (
            "❓ Помощь:\n\n"
            "• /start - Главное меню\n"
            "• 📋 Мои карточки - Просмотр ваших карточек\n"
            "• 🏷️ Рубрики - Группировка карточек по категориям\n"
            "• 📊 Статистика - Аналитика по отзывам\n"
            "• ❓ Помощь - Это сообщение\n\n"
            "По всем вопросам обращайтесь к администратору."
        )
        await self._send_or_edit_message(callback_query, help_text)