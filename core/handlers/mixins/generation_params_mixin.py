"""Миксин для работы с параметрами генерации (пол, размер, количество)"""
from aiogram import types
from aiogram.dispatcher import FSMContext
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class GenerationParamsMixin:
    """Миксин для работы с параметрами генерации отзывов"""
    
    async def _continue_generation(self, source, card, employees, 
                                  gender: Optional[str] = None,
                                  size: Optional[str] = None,
                                  count: int = 1,
                                  state: Optional[FSMContext] = None):
        """
        Универсальный метод для продолжения генерации отзывов
        
        Args:
            source: может быть types.Message или types.CallbackQuery
            card: объект Card
            employees: список сотрудников карточки
            gender: выбранный пол (Мужской, Женский, Рандомно)
            size: выбранный размер (Короткий, Средний, Длинный, Рандомно)
            count: количество отзывов (по умолчанию 1)
            state: контекст состояния для сохранения параметров
        """
        if gender is None:
            gender = "Рандомно"
        if size is None:
            size = "Рандомно"
        # Сохраняем параметры в состояние, если передан state
        if state:
            await state.update_data({
                'selected_gender': gender,
                'selected_size': size,
                'selected_count': count,
                'card_id': card.id
            })
        
        # Создаем клавиатуру для выбора параметров генерации
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        
        count_text = f"{count} шт"
        
        # Кнопки для изменения параметров
        keyboard.row(
            types.InlineKeyboardButton(
                text=f"Изменить пол", 
                callback_data=f"gender_update_{card.id}"
            ),
            types.InlineKeyboardButton(
                text=f"Изменить размер", 
                callback_data=f"size_update_{card.id}"
            ),
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text=f"Изменить количество: {count_text}", 
                callback_data=f"count_update_{card.id}"
            ),
        )
        
        # Кнопка для запуска генерации
        generate_button = types.InlineKeyboardButton(
            text="🚀 Начать генерацию",
            callback_data=f"start_generation_{card.id}"
        )
        
        keyboard.row(generate_button)
        
        # Формируем информацию о карточке
        info_text = f"📋 <b>Карточка:</b> {card.name}\n"
        
        if card.description:
            info_text += f"📝 <b>Описание:</b> {card.description[:100]}"
            if len(card.description) > 100:
                info_text += "..."
            info_text += "\n"
        
        if employees:
            employees_text = ", ".join([f"{e.employee_name}" for e in employees[:3]])
            if len(employees) > 3:
                employees_text += f" и ещё {len(employees) - 3}"
            info_text += f"👥 <b>Сотрудники:</b> {employees_text}\n"
        
        # Добавляем информацию о выбранных параметрах
        info_text += f"\n<b>Текущие параметры:</b>\n"
        info_text += f"• Пол автора: {gender}\n"
        info_text += f"• Размер отзыва: {size}\n"
        info_text += f"• Количество: {count} шт\n"
        
        full_text = (
            f"{info_text}\n"
            "Нажмите на параметр, чтобы изменить его значение:"
        )
        
        # Обрабатываем в зависимости от типа источника
        if isinstance(source, types.CallbackQuery):
            await source.message.edit_text(
                full_text,
                parse_mode="HTML",
                reply_markup=keyboard
            )
        elif isinstance(source, types.Message):
            await source.answer(
                full_text,
                parse_mode="HTML",
                reply_markup=keyboard
            )
        else:
            if hasattr(source, 'answer'):
                await source.answer(full_text, parse_mode="HTML", reply_markup=keyboard)
        
        logger.info(f"Продолжение генерации для карточки {card.id}: пол={gender}, размер={size}, количество={count}")
    
    async def _handle_gender_update(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик изменения пола"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем текущие данные из состояния
        data = await state.get_data()
        current_gender = data.get('selected_gender')
        
        # Создаем клавиатуру для выбора пола
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        
        # Кнопки выбора пола
        gender_options = [
            ("👨 Мужской", "Мужской"),
            ("👩 Женский", "Женский"),
            ("🎲 Рандомно", "Рандомно")
        ]
        
        for emoji, gender_text in gender_options:
            # Если это текущий выбранный пол, отмечаем его
            prefix = "✅ " if current_gender == gender_text else ""
            keyboard.add(
                types.InlineKeyboardButton(
                    text=f"{prefix}{emoji}",
                    callback_data=f"set_gender_{card_id}_{gender_text}"
                )
            )
        
        # Кнопка отмены
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_param_{card_id}"
            )
        )
        
        await callback_query.message.edit_text(
            "🎭 <b>Выберите пол автора отзыва:</b>\n\n"
            "Это повлияет на то, какие местоимения будут использоваться в сгенерированных отзывах.",
            parse_mode="HTML",
            reply_markup=keyboard
        )
    
    async def _handle_set_gender(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик установки пола"""
        await callback_query.answer("Пол выбран")
        parts = callback_query.data.split('_')
        card_id = int(parts[2])
        selected_gender = parts[3]
        
        # Сохраняем выбор пола
        await state.update_data(selected_gender=selected_gender)
        
        # Получаем текущие данные
        data = await state.get_data()
        current_size = data.get('selected_size')
        current_count = data.get('selected_count', 1)
        
        # Возвращаемся к основному меню
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        
        await self._continue_generation(
            callback_query, 
            card, 
            employees,
            gender=selected_gender,
            size=current_size,
            count=current_count,
            state=state
        )
    
    async def _handle_size_update(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик изменения размера отзыва"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем текущие данные из состояния
        data = await state.get_data()
        current_size = data.get('selected_size')
        
        # Создаем клавиатуру для выбора размера
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        
        # Кнопки выбора размера
        size_options = [
            ("Короткий (50-100 символов)", "Короткий"),
            ("Средний (100-150 символов)", "Средний"),
            ("Длинный (150-200 символов)", "Длинный"),
            ("🎲 Рандомно", "Рандомно")
        ]
        
        for text, size_text in size_options:
            # Если это текущий выбранный размер, отмечаем его
            prefix = "✅ " if current_size == size_text else ""
            keyboard.add(
                types.InlineKeyboardButton(
                    text=f"{prefix}{text}",
                    callback_data=f"set_size_{card_id}_{size_text}"
                )
            )
        
        # Кнопка отмены
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_param_{card_id}"
            )
        )
        
        await callback_query.message.edit_text(
            "📏 <b>Выберите размер отзыва:</b>\n\n"
            "Это определит примерное количество символов в сгенерированных отзывах.",
            parse_mode="HTML",
            reply_markup=keyboard
        )
    
    async def _handle_set_size(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик установки размера"""
        await callback_query.answer("Размер выбран")
        parts = callback_query.data.split('_')
        card_id = int(parts[2])
        selected_size = parts[3]
        
        # Сохраняем выбор размера
        await state.update_data(selected_size=selected_size)
        
        # Получаем текущие данные
        data = await state.get_data()
        current_gender = data.get('selected_gender')
        current_count = data.get('selected_count', 1)
        
        # Возвращаемся к основному меню
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        
        await self._continue_generation(
            callback_query, 
            card, 
            employees,
            gender=current_gender,
            size=selected_size,
            count=current_count,
            state=state
        )
    
    async def _handle_count_update(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик изменения количества отзывов"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем текущие данные из состояния
        data = await state.get_data()
        current_count = data.get('selected_count', 1)
        
        # Создаем клавиатуру для выбора количества
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        
        # Кнопки выбора количества (от 1 до 5)
        count_options = [1, 2, 3, 4, 5]
        
        for count_num in count_options:
            # Если это текущее количество, отмечаем его
            prefix = "✅ " if current_count == count_num else ""
            keyboard.add(
                types.InlineKeyboardButton(
                    text=f"{prefix}{count_num}",
                    callback_data=f"set_count_{card_id}_{count_num}"
                )
            )
        
        # Кнопка отмены
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_param_{card_id}"
            )
        )
        
        await callback_query.message.edit_text(
            "🔢 <b>Выберите количество отзывов:</b>\n\n"
            "Сколько отзывов сгенерировать за один раз?",
            parse_mode="HTML",
            reply_markup=keyboard
        )
    
    async def _handle_set_count(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик установки количества"""
        await callback_query.answer("Количество выбрано")
        parts = callback_query.data.split('_')
        card_id = int(parts[2])
        selected_count = int(parts[3])
        
        # Сохраняем выбор количества
        await state.update_data(selected_count=selected_count)
        
        # Получаем текущие данные
        data = await state.get_data()
        current_gender = data.get('selected_gender')
        current_size = data.get('selected_size')
        
        # Возвращаемся к основному меню
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        
        await self._continue_generation(
            callback_query, 
            card, 
            employees,
            gender=current_gender,
            size=current_size,
            count=selected_count,
            state=state
        )
    
    async def _handle_cancel_parameter(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик отмены изменения параметра"""
        await callback_query.answer("Отмена")
        card_id = int(callback_query.data.split('_')[2])
        
        # Возвращаемся к основному меню с текущими параметрами
        data = await state.get_data()
        current_gender = data.get('selected_gender')
        current_size = data.get('selected_size')
        current_count = data.get('selected_count', 1)
        
        card = await self.card_service.get_card_by_id(card_id)
        employees = await self.card_service.get_card_employees(card_id)
        
        await self._continue_generation(
            callback_query, 
            card, 
            employees,
            gender=current_gender,
            size=current_size,
            count=current_count,
            state=state
        )

