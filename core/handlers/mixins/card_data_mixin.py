"""Миксин для работы с данными карточки (описание, сотрудники)"""
from aiogram import types
from aiogram.dispatcher import FSMContext
from core.states import AddCardStates
import logging

logger = logging.getLogger(__name__)


class CardDataMixin:
    """Миксин для работы с описанием и сотрудниками карточки"""
    
    async def _ask_for_description(self, callback_query: types.CallbackQuery, card_id: int):
        """Запрашиваем у пользователя добавление описания"""
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(
                text="✅ Добавить описание",
                callback_data=f"add_description_{card_id}"
            ),
            types.InlineKeyboardButton(
                text="⏭️ Пропустить",
                callback_data=f"skip_description_{card_id}"
            )
        )
        
        await callback_query.message.edit_text(
            "📝 У этой карточки нет описания.\n\n"
            "Описание помогает ИИ создавать более качественные и персонализированные отзывы.\n\n"
            "Хотите добавить описание сейчас?",
            reply_markup=keyboard
        )

    async def _handle_skip_description(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Пользователь решил пропустить добавление описания"""
        await callback_query.answer("Пропускаем добавление описания")
        card_id = int(callback_query.data.split('_')[2])
        
        # Проверяем наличие сотрудников
        employees = await self.card_service.get_card_employees(card_id)
        if not employees:
            await self._ask_for_employees(callback_query, card_id)
        else:
            card = await self.card_service.get_card_by_id(card_id)
            await self._continue_generation(callback_query, card, employees)

    async def _handle_add_description(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Пользователь хочет добавить описание"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Устанавливаем состояние для ввода описания
        await AddCardStates.waiting_for_description.set()
        await state.update_data(card_id=card_id)
        
        await callback_query.message.edit_text(
            "✍️ Пожалуйста, отправьте описание для этой карточки.\n\n"
            "Например:\n"
            "• 'Автосервис по ремонту японских автомобилей'\n"
            "• 'Салон красоты с парикмахерскими услугами и маникюром'\n"
            "• 'Кафе европейской кухни с летней верандой'\n\n"
            "Или просто отправьте 'отмена' чтобы вернуться назад."
        )

    async def handle_description_input(self, message: types.Message, state: FSMContext):
        """Обработка введенного описания"""
        if message.text.lower() == 'отмена':
            await state.finish()
            await message.answer("❌ Добавление описания отменено.")
            return
        
        data = await state.get_data()
        card_id = data.get('card_id')
        
        if card_id:
            # Обновляем описание карточки
            await self.card_service.update_card(card_id, {'description': message.text})
            
            await message.answer(f"✅ Описание успешно добавлено к карточке!")
            
            # Проверяем наличие сотрудников
            employees = await self.card_service.get_card_employees(card_id)
            if not employees:
                await self._ask_for_employees(message, card_id)
            else:
                card = await self.card_service.get_card_by_id(card_id)
                await self._continue_generation(message, card, employees)
        
        await state.finish()

    async def _ask_for_employees(self, source, card_id: int):
        """
        Универсальный метод для запроса сотрудников
        source: может быть types.Message или types.CallbackQuery
        """
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton(
                text="👥 Добавить сотрудников",
                callback_data=f"add_employees_{card_id}"
            ),
            types.InlineKeyboardButton(
                text="⏭️ Пропустить",
                callback_data=f"skip_employees_{card_id}"
            )
        )
        
        text = (
            "👥 У этой карточки нет информации о сотрудниках.\n\n"
            "Сотрудники делают отзывы более живыми и реалистичными, так как ИИ может "
            "упоминать конкретных специалистов в отзывах.\n\n"
            "Хотите добавить сотрудников сейчас?"
        )
        
        if isinstance(source, types.CallbackQuery):
            await source.message.edit_text(text, reply_markup=keyboard)
        elif isinstance(source, types.Message):
            await source.answer(text, reply_markup=keyboard)
        else:
            # Fallback
            if hasattr(source, 'answer'):
                await source.answer(text, reply_markup=keyboard)
            else:
                logger.error(f"Неизвестный тип источника: {type(source)}")

    async def _handle_skip_employees(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Пользователь решил пропустить добавление сотрудников"""
        await callback_query.answer("Пропускаем добавление сотрудников")
        card_id = int(callback_query.data.split('_')[2])
        
        # Продолжаем генерацию
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        await self._continue_generation(callback_query, card, employees)

    async def _handle_add_employees(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Пользователь хочет добавить сотрудников"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Устанавливаем состояние для добавления сотрудников
        await AddCardStates.waiting_for_employee_name.set()
        await state.update_data(card_id=card_id, employees=[])
        
        await callback_query.message.edit_text(
            "👤 Давайте добавим сотрудников.\n\n"
            "Отправьте имя первого сотрудника.\n"
            "Например: 'Алексей' или 'Мария Петрова'\n\n"
            "Или отправьте 'готово' чтобы завершить добавление сотрудников."
        )

    async def handle_employee_name_input(self, message: types.Message, state: FSMContext):
        """Обработка введенного имени сотрудника"""
        if message.text.lower() == 'готово':
            data = await state.get_data()
            card_id = data.get('card_id')
            employees_list = data.get('employees', [])
            
            if employees_list:
                # Сохраняем всех сотрудников в базу
                for emp in employees_list:
                    await self.card_service.add_employee_to_card(card_id, {
                        'employee_name': emp['name'],
                        'employee_description': emp.get('description', '')
                    })
                
                await message.answer(f"✅ Добавлено {len(employees_list)} сотрудников!")
            else:
                await message.answer("ℹ️ Сотрудники не были добавлены.")
            
            # Продолжаем генерацию
            card = await self.card_service.get_card_by_id(card_id)
            employees = await self.card_service.get_card_employees(card_id)
            await self._continue_generation(message, card, employees)
            
            await state.finish()
            return
        
        # Сохраняем имя сотрудника и запрашиваем должность
        await state.update_data(current_employee_name=message.text)
        await AddCardStates.waiting_for_employee_position.set()
        
        await message.answer(
            f"Отлично! Теперь укажите должность для сотрудника <b>{message.text}</b>.\n"
            "Например: 'мастер по ремонту', 'менеджер', 'администратор'\n\n"
            "Или отправьте 'пропустить' чтобы не указывать должность.",
            parse_mode="HTML"
        )

    async def handle_employee_position_input(self, message: types.Message, state: FSMContext):
        """Обработка введенной должности сотрудника"""
        data = await state.get_data()
        employee_name = data.get('current_employee_name')
        card_id = data.get('card_id')
        employees_list = data.get('employees', [])
        
        position = message.text if message.text.lower() != 'пропустить' else ""
        
        # Добавляем сотрудника в список
        employees_list.append({
            'name': employee_name,
            'description': position
        })
        
        await state.update_data(employees=employees_list)
        
        # Возвращаемся к добавлению следующего сотрудника
        await AddCardStates.waiting_for_employee_name.set()
        
        await message.answer(
            f"✅ Сотрудник <b>{employee_name}</b> добавлен!\n\n"
            "Отправьте имя следующего сотрудника или 'готово' чтобы завершить.",
            parse_mode="HTML"
        )

