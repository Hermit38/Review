"""Миксин для выполнения генерации и показа результатов"""
from aiogram import types
from aiogram.dispatcher import FSMContext
from core.states import AddReviewStates
from AI.ai import generate_review_service
import logging

logger = logging.getLogger(__name__)


class GenerationExecutionMixin:
    """Миксин для выполнения генерации отзывов и показа результатов"""
    
    async def _handle_start_generation(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик начала генерации отзывов"""
        await callback_query.answer("Начинаем генерацию...")
        
        # Получаем card_id из callback_data
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем все параметры из состояния
        data = await state.get_data()
        selected_gender = data.get('selected_gender')
        selected_size = data.get('selected_size')
        selected_count = data.get('selected_count', 1)
        
        # Проверяем, что все обязательные параметры выбраны
        if not selected_gender:
            selected_gender = "Рандомно"
        if not selected_size:
            selected_size = "Рандомно"
        
        # Получаем данные карточки
        card = await self.card_service.get_card_by_id(card_id)
        if not card:
            await callback_query.message.answer("❌ Карточка не найдена!")
            return
        
        employees = await self.card_service.get_card_employees(card_id)
        
        # Сохраняем все данные для генерации в состоянии
        await state.update_data({
            'generation_params': {
                'card': card,
                'employees': employees,
                'gender': selected_gender,
                'size': selected_size,
                'count': selected_count,
                'current_reviews': []  # Будет хранить сгенерированные отзывы
            }
        })
        
        # Показываем сообщение о начале генерации
        await callback_query.message.edit_text(
            "⏳ <b>Генерация отзывов началась...</b>\n\n"
            f"Параметры:\n"
            f"• Карточка: {card.name}\n"
            f"• Пол: {selected_gender}\n"
            f"• Размер: {selected_size}\n"
            f"• Количество: {selected_count}\n\n"
            "Пожалуйста, подождите...",
            parse_mode="HTML"
        )
        
        # ЗДЕСЬ ВАШ СЕРВИС ДЛЯ ГЕНЕРАЦИИ ОТЗЫВОВ
        # generated_reviews = generate_review_service(
        #     gis_id=card.card_2gis_id,
        #     card_id=card.id,
        #     company_name=card.name,
        #     company_description=card.description,
        #     size_text=selected_size,
        #     company_employees=employees,
        #     value_reviews=selected_count,
        #     gender=selected_gender
        # )

        # Временные заглушечные отзывы для демонстрации
        generated_reviews = [
            {'review': f'Отличный сервис! {card.name} превзошел все ожидания. Очень рекомендую.', 'gender': "Мужской"},
            {'review': f"Быстро, качественно, профессионально. Обязательно вернусь в {card.name} снова.",'gender':  "Женский"},
            {'review': f"Прекрасное обслуживание в {card.name}. Сотрудники внимательны и компетентны.",'gender':  "Мужской"}
        ][:selected_count]
        
        # Сохраняем сгенерированные отзывы в состоянии
        await state.update_data({
            'generation_params': {
                'current_reviews': generated_reviews  # Будет хранить сгенерированные отзывы
            }
        })
        
        # Показываем результаты генерации
        await self._show_generation_results(callback_query, card, generated_reviews, state)

    async def _show_generation_results(self, callback_query: types.CallbackQuery, card, reviews: list, state: FSMContext):
        """
        Показывает результаты генерации отзывов
        
        Args:
            callback_query: объект CallbackQuery
            card: объект Card
            reviews: список сгенерированных отзывов
            state: контекст состояния
        """
        if not reviews:
            await callback_query.message.edit_text(
                "❌ Не удалось сгенерировать отзывы. Попробуйте еще раз.",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton(
                        text="↩️ Назад",
                        callback_data=f"cancel_param_{card.id}"
                    )
                )
            )
            return
        
        # Формируем текст с отзывами
        reviews_text = "<b>✅ Сгенерированные отзывы:</b>\n\n"
        
        for i, review in enumerate(reviews, 1):
            # Обрезаем длинные отзывы для лучшего отображения
            display_review = review['review'][:200] + "..." if len(review['review']) > 200 else review['review']
            emoji = ''
            if review['gender'] == 'Мужской':
                emoji = '👨'
            else:
                emoji = '👩'
            reviews_text += f"<b>{i}.</b>{emoji} {display_review}\n"
            
            if len(review) > 200:
                reviews_text += f"<i>(полный текст: {len(review['review'])} символов)</i>\n"
            
            reviews_text += "─" * 30 + "\n"
        
        # Создаем клавиатуру с указанными кнопками
        keyboard = types.InlineKeyboardMarkup(row_width=1)
        
        # Указанные кнопки
        keyboard.row(
            types.InlineKeyboardButton(
                text="▶️ Продолжить",
                callback_data=f"continue_generation_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="✏️ Редактировать",
                callback_data=f"edit_review_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="🔄 Перегенерировать",
                callback_data=f"regenerate_all_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Назад к параметрам",
                callback_data=f"cancel_param_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="🏠 В меню карточки",
                callback_data=f"card_{card.id}"
            )
        )
        
        await callback_query.message.edit_text(
            f"{reviews_text}\n"
            f"<b>Всего отзывов:</b> {len(reviews)}\n\n",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    async def _show_generation_results_from_message(self, message: types.Message, reviews: list, state: FSMContext, card):
        """Аналог _show_generation_results для работы с Message"""
        if not reviews:
            await message.answer(
                "❌ Не удалось сгенерировать отзывы. Попробуйте еще раз.",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton(
                        text="↩️ Назад",
                        callback_data=f"cancel_param_{card.id}"
                    )
                )
            )
            return

        # Формируем текст с отзывами
        reviews_text = "<b>✅ Сгенерированные отзывы:</b>\n\n"

        for i, review in enumerate(reviews, 1):
            # Обрабатываем как словарь (если это словарь) или как строку
            if isinstance(review, dict):
                review_text = review.get('review', '')
                display_review = review_text[:200] + "..." if len(review_text) > 200 else review_text
                emoji = '👨' if review.get('gender') == 'Мужской' else '👩'
                reviews_text += f"<b>{i}.</b>{emoji} {display_review}\n"
                
                if len(review_text) > 200:
                    reviews_text += f"<i>(полный текст: {len(review_text)} символов)</i>\n"
            else:
                # Если это строка (для обратной совместимости)
                display_review = review[:200] + "..." if len(review) > 200 else review
                reviews_text += f"<b>{i}.</b> {display_review}\n"
                
                if len(review) > 200:
                    reviews_text += f"<i>(полный текст: {len(review)} символов)</i>\n"
            
            reviews_text += "─" * 30 + "\n"

        # Создаем клавиатуру
        keyboard = types.InlineKeyboardMarkup(row_width=1)

        keyboard.row(
            types.InlineKeyboardButton(
                text="▶️ Продолжить",
                callback_data=f"continue_generation_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="✏️ Редактировать",
                callback_data=f"edit_review_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="🔄 Перегенерировать",
                callback_data=f"regenerate_all_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Назад к параметрам",
                callback_data=f"cancel_param_{card.id}"
            )
        )
        keyboard.row(
            types.InlineKeyboardButton(
                text="🏠 В меню карточки",
                callback_data=f"card_{card.id}"
            )
        )

        await message.answer(
            f"{reviews_text}\n"
            f"<b>Всего отзывов:</b> {len(reviews)}\n\n"
            "<b>Доступные действия:</b>\n"
            "• ▶️ Продолжить - указать даты публикации\n"
            "• ✏️ Редактировать - редактировать отзывы\n"
            "• 🔄 Перегенерировать - сгенерировать заново\n"
            "• ↩️ Назад к параметрам - изменить настройки\n"
            "• 🏠 В меню карточки - вернуться к карточке",
            parse_mode="HTML",
            reply_markup=keyboard
        )

    async def _handle_edit_review(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик кнопки 'Редактировать' - показывает меню выбора отзыва"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        
        if not current_reviews:
            await callback_query.answer("Нет отзывов для редактирования!", show_alert=True)
            return
        
        # Сохраняем отзывы для редактирования
        await state.update_data({
            'reviews_to_edit': current_reviews,
            'card_id': card_id
        })
        
        # Получаем текущий текст сообщения (оставляем его без изменений)
        current_text = callback_query.message.text
        
        # Создаем клавиатуру с кнопками выбора отзыва
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        
        # Добавляем кнопки для каждого отзыва (1, 2, 3, 4, 5...)
        for i in range(len(current_reviews)):
            keyboard.insert(
                types.InlineKeyboardButton(
                    text=str(i + 1),
                    callback_data=f"select_review_to_edit_{card_id}_{i}"
                )
            )
        
        # Кнопка отмены
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_edit_{card_id}"
            )
        )
        
        # Обновляем только клавиатуру, текст остается прежним
        await callback_query.message.edit_reply_markup(reply_markup=keyboard)

    async def _handle_select_review_to_edit(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик выбора отзыва для редактирования"""
        await callback_query.answer()
        parts = callback_query.data.split('_')
        card_id = int(parts[4])
        review_index = int(parts[5])
        
        # Получаем данные из состояния
        data = await state.get_data()
        reviews_to_edit = data.get('reviews_to_edit', [])
        
        if review_index >= len(reviews_to_edit):
            await callback_query.answer("Ошибка: отзыв не найден!", show_alert=True)
            return
        
        # Получаем выбранный отзыв
        selected_review = reviews_to_edit[review_index]
        
        # Сохраняем индекс редактируемого отзыва
        await state.update_data({
            'editing_review_index': review_index,
            'original_review': selected_review
        })
        
        # Устанавливаем состояние для ввода отредактированного текста
        await AddReviewStates.waiting_for_review_edit.set()
        
        # Формируем текст сообщения
        message_text = (
            "✏️ <b>Редактирование отзыва</b>\n\n"
            "Скопируйте текст ниже и введите новый отредактированный текст:\n\n"
            f"<b>Текущий отзыв:</b>\n"
            f"<code>{selected_review['review']}</code>"
        )
        
        # Создаем клавиатуру с кнопкой отмены
        keyboard = types.InlineKeyboardMarkup()
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_edit_{card_id}"
            )
        )
        
        await callback_query.message.edit_text(
            message_text,
            parse_mode="HTML",
            reply_markup=keyboard
        )

    async def handle_review_edit_input(self, message: types.Message, state: FSMContext):
        """Обработка введенного отредактированного текста отзыва"""
        data = await state.get_data()
        reviews_to_edit = data.get('reviews_to_edit', [])
        editing_index = data.get('editing_review_index')
        card_id = data.get('card_id')
        
        if editing_index is None or editing_index >= len(reviews_to_edit):
            await message.answer("❌ Ошибка: не удалось найти отзыв для редактирования.")
            await state.finish()
            return
        
        # Обновляем отзыв новым текстом
        original_review = reviews_to_edit[editing_index]
        reviews_to_edit[editing_index] = {
            'review': message.text,
            'gender': original_review.get('gender', 'Мужской')
        }
        
        # Обновляем данные в состоянии
        await state.update_data({
            'reviews_to_edit': reviews_to_edit
        })
        
        # Обновляем generation_params
        gen_params = data.get('generation_params', {})
        gen_params['current_reviews'] = reviews_to_edit
        await state.update_data(generation_params=gen_params)
        
        # Получаем карточку для отображения результатов
        card = await self.card_service.get_card_by_id(card_id)
        
        await message.answer("✅ Отзыв успешно отредактирован!")
        
        # Показываем обновленные результаты генерации
        await self._show_generation_results_from_message(message, reviews_to_edit, state, card)
        
        # Завершаем состояние редактирования
        await state.finish()

    async def _handle_cancel_edit(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик отмены редактирования"""
        await callback_query.answer("Отмена редактирования")
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        
        # Получаем карточку
        card = await self.card_service.get_card_by_id(card_id)
        
        # Возвращаемся к результатам генерации
        if isinstance(callback_query.message, types.Message):
            await self._show_generation_results_from_message(callback_query.message, current_reviews, state, card)
        else:
            # Если это CallbackQuery, используем edit_text
            await self._show_generation_results(callback_query, card, current_reviews, state)
        
        # Завершаем состояние редактирования, если оно было активно
        current_state = await state.get_state()
        if current_state == AddReviewStates.waiting_for_review_edit.state:
            await state.finish()

    async def _handle_regenerate_all(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик кнопки 'Перегенерировать' - показывает меню выбора отзыва для перегенерации"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        
        if not current_reviews:
            await callback_query.answer("Нет отзывов для перегенерации!", show_alert=True)
            return
        
        # Сохраняем отзывы для перегенерации
        await state.update_data({
            'reviews_to_regenerate': current_reviews,
            'card_id': card_id
        })
        
        # Получаем текущий текст сообщения (оставляем его без изменений)
        current_text = callback_query.message.text
        
        # Создаем клавиатуру с кнопками выбора
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        
        # Первая кнопка "Все"
        keyboard.insert(
            types.InlineKeyboardButton(
                text="Все",
                callback_data=f"regenerate_review_{card_id}_all"
            )
        )
        
        # Добавляем кнопки для каждого отзыва (1, 2, 3, 4, 5...)
        for i in range(len(current_reviews)):
            keyboard.insert(
                types.InlineKeyboardButton(
                    text=str(i + 1),
                    callback_data=f"regenerate_review_{card_id}_{i}"
                )
            )
        
        # Кнопка отмены
        keyboard.row(
            types.InlineKeyboardButton(
                text="↩️ Отмена",
                callback_data=f"cancel_regenerate_{card_id}"
            )
        )
        
        # Обновляем только клавиатуру, текст остается прежним
        await callback_query.message.edit_reply_markup(reply_markup=keyboard)

    async def _handle_select_review_to_regenerate(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик выбора отзыва для перегенерации"""
        await callback_query.answer("Перегенерируем отзыв...")
        
        parts = callback_query.data.split('_')
        
        # Формат: regenerate_review_{card_id}_{choice}
        # parts[0] = "regenerate"
        # parts[1] = "review"
        # parts[2] = "{card_id}"
        # parts[3] = "{choice}" (либо "all", либо индекс)
        
        if len(parts) < 4:
            await callback_query.answer("Ошибка: неверный формат данных!", show_alert=True)
            return
        
        card_id = int(parts[2])
        review_choice = parts[3]  # "all" или индекс отзыва
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        reviews_to_regenerate = data.get('reviews_to_regenerate', [])
        
        if not reviews_to_regenerate:
            await callback_query.answer("Ошибка: отзывы не найдены!", show_alert=True)
            return
        
        # Получаем параметры генерации
        card = gen_params.get('card')
        employees = gen_params.get('employees', [])
        selected_gender = gen_params.get('gender', 'Рандомно')
        selected_size = gen_params.get('size', 'Рандомно')
        
        if not card:
            card = await self.card_service.get_card_by_id(card_id)
            if not card:
                await callback_query.message.answer("❌ Карточка не найдена!")
                return
        
        # Показываем сообщение о начале перегенерации
        if review_choice == 'all':
            await callback_query.message.edit_text(
                "⏳ <b>Перегенерация всех отзывов...</b>\n\n"
                "Пожалуйста, подождите...",
                parse_mode="HTML"
            )
        else:
            review_index = int(review_choice)
            await callback_query.message.edit_text(
                f"⏳ <b>Перегенерация отзыва {review_index + 1}...</b>\n\n"
                "Пожалуйста, подождите...",
                parse_mode="HTML"
            )
        
        # Перегенерируем отзывы
        if review_choice == 'all':
            # Перегенерируем все отзывы
            regenerated_reviews = await self._regenerate_reviews(
                card, employees, selected_gender, selected_size, len(reviews_to_regenerate)
            )
            
            # Обновляем все отзывы
            updated_reviews = regenerated_reviews
        else:
            # Перегенерируем только один отзыв
            review_index = int(review_choice)
            if review_index >= len(reviews_to_regenerate):
                await callback_query.answer("Ошибка: отзыв не найден!", show_alert=True)
                return
            
            # Генерируем один новый отзыв
            regenerated_review = await self._regenerate_reviews(
                card, employees, selected_gender, selected_size, 1
            )
            
            if regenerated_review:
                # Обновляем только выбранный отзыв
                updated_reviews = reviews_to_regenerate.copy()
                updated_reviews[review_index] = regenerated_review[0]
            else:
                await callback_query.answer("Ошибка при перегенерации!", show_alert=True)
                return
        
        # Обновляем состояние
        gen_params['current_reviews'] = updated_reviews
        await state.update_data({
            'generation_params': gen_params,
            'reviews_to_regenerate': updated_reviews
        })
        
        # Показываем обновленные результаты
        await self._show_generation_results(callback_query, card, updated_reviews, state)

    async def _regenerate_reviews(self, card, employees, gender, size, count):
        """
        Вспомогательный метод для перегенерации отзывов
        
        Args:
            card: объект Card
            employees: список сотрудников
            gender: пол автора
            size: размер отзыва
            count: количество отзывов для генерации
            
        Returns:
            list: список сгенерированных отзывов
        """
        # ЗДЕСЬ ВАШ СЕРВИС ДЛЯ ГЕНЕРАЦИИ ОТЗЫВОВ
        # generated_reviews = generate_review_service(
        #     gis_id=card.card_2gis_id,
        #     card_id=card.id,
        #     company_name=card.name,
        #     company_description=card.description,
        #     size_text=size,
        #     company_employees=employees,
        #     value_reviews=count,
        #     gender=gender
        # )

        # Временные заглушечные отзывы для демонстрации (с небольшими вариациями)
        import random
        review_templates = [
            {'review': f'Отличный сервис! {card.name} превзошел все ожидания. Очень рекомендую.', 'gender': "Мужской"},
            {'review': f"Быстро, качественно, профессионально. Обязательно вернусь в {card.name} снова.", 'gender': "Женский"},
            {'review': f"Прекрасное обслуживание в {card.name}. Сотрудники внимательны и компетентны.", 'gender': "Мужской"},
            {'review': f"Замечательный опыт! {card.name} оставил только положительные впечатления.", 'gender': "Женский"},
            {'review': f"Высокий уровень сервиса в {card.name}. Всем советую обратиться сюда.", 'gender': "Мужской"},
            {'review': f"Очень довольна результатом! {card.name} - это то, что нужно.", 'gender': "Женский"},
        ]
        
        # Выбираем случайные отзывы из шаблонов
        generated_reviews = random.sample(review_templates, min(count, len(review_templates)))
        
        # Если нужно больше отзывов, чем есть в шаблонах, дублируем случайные
        while len(generated_reviews) < count:
            generated_reviews.append(random.choice(review_templates))
        
        return generated_reviews[:count]

    async def _handle_cancel_regenerate(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик отмены перегенерации"""
        await callback_query.answer("Отмена перегенерации")
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        
        # Получаем карточку
        card = await self.card_service.get_card_by_id(card_id)
        
        # Возвращаемся к результатам генерации
        await self._show_generation_results(callback_query, card, current_reviews, state)

