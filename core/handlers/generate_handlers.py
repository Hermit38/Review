from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from services.user_service import UserService
from services.card_service import CardService
from services.review_service import ReviewService
from core.states import AddReviewStates
from core.states import AddCardStates
from .base_handler import BaseHandler
from .mixins import (
    CardDataMixin,
    GenerationParamsMixin,
    GenerationExecutionMixin,
    PublicationDatesMixin
)
import logging

logger = logging.getLogger(__name__)


class GenerateHandlers(
    BaseHandler,
    CardDataMixin,
    GenerationParamsMixin,
    GenerationExecutionMixin,
    PublicationDatesMixin
):
    """Обработчики для генерации отзывов"""
    
    def register(self, dp: Dispatcher):
        # Обработчики для работы с данными карточки
        dp.register_callback_query_handler(
            self._handle_generate_review,
            lambda callback: callback.data.startswith("generate_review_")
        )
        dp.register_callback_query_handler(
            self._handle_skip_description,
            lambda callback: callback.data.startswith("skip_description_")
        )
        dp.register_callback_query_handler(
            self._handle_add_description,
            lambda callback: callback.data.startswith("add_description_")
        )
        dp.register_callback_query_handler(
            self._handle_skip_employees,
            lambda callback: callback.data.startswith("skip_employees_")
        )
        dp.register_callback_query_handler(
            self._handle_add_employees,
            lambda callback: callback.data.startswith("add_employees_")
        )
        
        # Обработчики для параметров генерации
        dp.register_callback_query_handler(
            self._handle_gender_update,
            lambda callback: callback.data.startswith("gender_update_")
        )
        dp.register_callback_query_handler(
            self._handle_size_update,
            lambda callback: callback.data.startswith("size_update_")
        )
        dp.register_callback_query_handler(
            self._handle_count_update,
            lambda callback: callback.data.startswith("count_update_")
        )
        dp.register_callback_query_handler(
            self._handle_set_gender,
            lambda callback: callback.data.startswith("set_gender_")
        )
        dp.register_callback_query_handler(
            self._handle_set_size,
            lambda callback: callback.data.startswith("set_size_")
        )
        dp.register_callback_query_handler(
            self._handle_set_count,
            lambda callback: callback.data.startswith("set_count_")
        )
        dp.register_callback_query_handler(
            self._handle_cancel_parameter,
            lambda callback: callback.data.startswith("cancel_param_")
        )
        
        # Обработчики для выполнения генерации
        dp.register_callback_query_handler(
            self._handle_start_generation,
            lambda callback: callback.data.startswith("start_generation_")
        )
        dp.register_callback_query_handler(
            self._handle_continue_generation,
            lambda callback: callback.data.startswith("continue_generation_")
        )
        
        # Обработчики для редактирования отзывов
        dp.register_callback_query_handler(
            self._handle_edit_review,
            lambda callback: callback.data.startswith("edit_review_")
        )
        dp.register_callback_query_handler(
            self._handle_select_review_to_edit,
            lambda callback: callback.data.startswith("select_review_to_edit_")
        )
        dp.register_callback_query_handler(
            self._handle_cancel_edit,
            lambda callback: callback.data.startswith("cancel_edit_")
        )
        
        # Обработчики для перегенерации отзывов
        dp.register_callback_query_handler(
            self._handle_regenerate_all,
            lambda callback: callback.data.startswith("regenerate_all_")
        )
        dp.register_callback_query_handler(
            self._handle_select_review_to_regenerate,
            lambda callback: callback.data.startswith("regenerate_review_")
        )
        dp.register_callback_query_handler(
            self._handle_cancel_regenerate,
            lambda callback: callback.data.startswith("cancel_regenerate_")
        )
        
        # Обработчики сообщений (FSM состояния)
        dp.register_message_handler(
            self.handle_description_input,
            state=AddCardStates.waiting_for_description
        )
        dp.register_message_handler(
            self.handle_employee_name_input,
            state=AddCardStates.waiting_for_employee_name
        )
        dp.register_message_handler(
            self.handle_employee_position_input,
            state=AddCardStates.waiting_for_employee_position
        )
        dp.register_message_handler(
            self.handle_publication_date_input,
            state=AddReviewStates.waiting_for_publication_date
        )
        dp.register_message_handler(
            self.handle_review_edit_input,
            state=AddReviewStates.waiting_for_review_edit
        )

    async def _handle_generate_review(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик начала процесса генерации отзывов"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Сохраняем card_id в состоянии
        await state.update_data(card_id=card_id)
        
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        
        # Проверяем наличие описания
        if not card.description or card.description.strip() == "":
            await self._ask_for_description(callback_query, card_id)
            return
        
        # Проверяем наличие сотрудников
        if not employees:
            await self._ask_for_employees(callback_query, card_id)
            return
        
        # Если все есть - продолжаем генерацию с параметрами по умолчанию
        await self._continue_generation(
            callback_query, 
            card, 
            employees,
            gender=None,
            size=None,
            count=1,
            state=state
        )
