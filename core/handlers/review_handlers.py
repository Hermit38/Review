from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from services.user_service import UserService
from services.card_service import CardService
from services.review_service import ReviewService
from core.states import AddReviewStates
from .base_handler import BaseHandler
from datetime import datetime, date
import asyncio
import logging

logger = logging.getLogger(__name__)

class ReviewHandlers(BaseHandler):
    """Обработчики для работы с отзывами"""
    
    def register(self, dp: Dispatcher):
        dp.register_callback_query_handler(
            self._handle_my_reviews,
            lambda callback: callback.data.startswith("reviews_")
        )
        
    #     dp.register_callback_query_handler(
    #         self._handle_stats,
    #         lambda callback: callback.data.startswith("stats_")
    #     )
        
        dp.register_callback_query_handler(
            self._handle_add_review,
            lambda callback: callback.data.startswith("add_review_")
        )
        
        # dp.register_callback_query_handler(
        #     self._handle_generate_review,
        #     lambda callback: callback.data.startswith("generate_review_")
        # )
        
        dp.register_callback_query_handler(
            self._handle_write_review,
            lambda callback: callback.data.startswith("write_review_")
        )
        
        dp.register_callback_query_handler(
            self._handle_cancel_add_review,
            lambda callback: callback.data.startswith("cancel_add_review_")
        )
        
        dp.register_message_handler(
            self._handle_review_text_input,
            state=AddReviewStates.waiting_for_review_text
        )
        
        dp.register_callback_query_handler(
            self._handle_gender_selection,
            lambda callback: callback.data.startswith("gender_"),
            state=AddReviewStates.waiting_for_gender
        )
        
        dp.register_message_handler(
            self._handle_review_date_input,
            state=AddReviewStates.waiting_for_review_date
        )
        
        # dp.register_callback_query_handler(
        #     self._handle_use_generated_review,
        #     lambda callback: callback.data.startswith("use_generated_review_")
        # )

    #     dp.register_callback_query_handler(
    #         self._handle_cancel_generated_review,
    #         lambda callback: callback.data.startswith("cancel_generated_review_")
    #     )
    
    async def _handle_my_reviews(self, callback_query: types.CallbackQuery, page: int = 0):
        await callback_query.answer()
        await self._update_user_activity(callback_query.from_user)
        
        # Парсим данные: формат "reviews_{card_id}_{page}" или "reviews_{card_id}"
        data_parts = callback_query.data.split('_')
        card_id = int(data_parts[1])
        
        # Если в callback_data есть номер страницы
        page = int(data_parts[2]) if len(data_parts) > 2 else 0
        
        card = await self.card_service.get_card_by_id(card_id)
        
        if not card:
            await callback_query.message.answer("❌ Карточка не найдена.")
            return
        
        reviews = await self.review_service.get_reviews_by_card_id(card_id)
        active_reviews = [r for r in reviews if not r.is_deleted]
        
        # Пагинация
        PAGE_SIZE = 5
        total_reviews = len(active_reviews)
        total_pages = (total_reviews + PAGE_SIZE - 1) // PAGE_SIZE  # округление вверх
        
        # Корректируем номер страницы
        if page < 0:
            page = 0
        elif page >= total_pages and total_pages > 0:
            page = total_pages - 1
        
        start_idx = page * PAGE_SIZE
        end_idx = min(start_idx + PAGE_SIZE, total_reviews)
        
        reviews_text = f"📝 Отзывы для карточки \"{card.name}\":\n\n"
        
        if active_reviews:
            # Показываем информацию о пагинации
            reviews_text += f"📄 Страница {page + 1}/{total_pages}\n"
            reviews_text += f"📊 Всего отзывов: {total_reviews}\n\n"
            
            for i, review in enumerate(active_reviews[start_idx:end_idx], start_idx + 1):
                status = "✅ Выполнен" if review.completed_date else "⏳ Ожидает"
                gender_icon = "👨" if review.gender == 'м' else "👩"
                completed_date = f"\n   Завершен: {review.completed_date.strftime('%d.%m.%Y %H:%M')}" if review.completed_date else ""
                
                reviews_text += (
                    f"{i}. {status} | {gender_icon}\n"
                    f"   Текст: {review.review}\n"
                    f"   Дата: {review.review_date.strftime('%d.%m.%Y')}"
                    f"{completed_date}\n\n"
                )
        else:
            reviews_text = f"📝 Для карточки \"{card.name}\" пока нет отзывов.\n\nДобавьте первый отзыв!"
        
        # Создаем клавиатуру с пагинацией
        keyboard = types.InlineKeyboardMarkup(row_width=3)
        
        # Кнопки пагинации
        pagination_buttons = []
        
        if total_pages > 1:
            # Кнопка "Предыдущая"
            if page > 0:
                pagination_buttons.append(
                    types.InlineKeyboardButton(
                        text="◀️ Назад", 
                        callback_data=f"reviews_{card_id}_{page-1}"
                    )
                )
            else:
                pagination_buttons.append(
                    types.InlineKeyboardButton(text=" ", callback_data="noop")
                )
            
            # Информация о странице
            pagination_buttons.append(
                types.InlineKeyboardButton(
                    text=f"{page+1}/{total_pages}", 
                    callback_data=f"reviews_info_{card_id}"
                )
            )
            
            # Кнопка "Следующая"
            if page < total_pages - 1:
                pagination_buttons.append(
                    types.InlineKeyboardButton(
                        text="Вперед ▶️", 
                        callback_data=f"reviews_{card_id}_{page+1}"
                    )
                )
            else:
                pagination_buttons.append(
                    types.InlineKeyboardButton(text=" ", callback_data="noop")
                )
        
        # Основные кнопки
        main_buttons = [
            types.InlineKeyboardButton(text="⬅️ Назад к карточке", callback_data=f"card_{card_id}"),
            types.InlineKeyboardButton(text="➕ Добавить отзыв", callback_data=f"add_review_{card_id}"),
            types.InlineKeyboardButton(text="🗑 Удалить отзыв", callback_data=f"delete_reviews_{card_id}"),
        ]
        
        # Добавляем кнопки пагинации, если они есть
        if pagination_buttons:
            keyboard.row(*pagination_buttons)
        
        # Добавляем основные кнопки
        keyboard.row(main_buttons[0])
        keyboard.row(main_buttons[1], main_buttons[2])
        
        await self._send_or_edit_message(callback_query, reviews_text, keyboard)

    async def _handle_add_review(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        
        card_id = int(callback_query.data.split('_')[2])
        await state.update_data(card_id=card_id, message_id=callback_query.message.message_id)
        
        keyboard = types.InlineKeyboardMarkup()
        buttons = [
            types.InlineKeyboardButton(text="⬅️ Назад", callback_data=f"reviews_{card_id}"),
            types.InlineKeyboardButton(text="❓ Помощь", callback_data="help"),
            types.InlineKeyboardButton(text="🤖 Сгенерировать отзыв", callback_data=f"generate_review_{card_id}"),
            types.InlineKeyboardButton(text="✍️ Написать отзыв", callback_data=f"write_review_{card_id}")
        ]
        keyboard.add(buttons[0], buttons[1])
        keyboard.add(buttons[2])
        keyboard.add(buttons[3])
        
        await self._send_or_edit_message(
            callback_query,
            "Выберите способ добавления отзыва:",
            keyboard
        )
    
    # async def _handle_generate_review(self, callback_query: types.CallbackQuery):
        
    #     # await callback_query.answer("Пока в разработке", show_alert=True)

    #     await callback_query.answer()
    #     card_id = int(callback_query.data.split('_')[2])
    #     card = await self.card_service.get_card_by_id(card_id)
    #     if card.description == None:
    #         print("Нет описания")
    #     print(card.card_2gis_id, card.id, card.name)
        # if not card:
        #     await callback_query.answer("❌ Карточка не найдена", show_alert=True)
        #     return
        
        # # Показываем сообщение о начале генерации
        # generating_message = await callback_query.message.answer("🤖 Генерирую отзыв... Это может занять несколько секунд.")
        
        # try:
        #     # Импортируем здесь чтобы избежать циклических импортов
        #     from AI.ai import ReviewGenerator
            
        #     # Создаем генератор отзывов
        #     review_generator = ReviewGenerator()
            
        #     # Получаем отзывы для карточки
        #     reviews = review_generator.get_reviews_for_card(70000001092533316, str(card_id)) # card.gis_id - должно быть здесь вместо чисел
            
        #     if not reviews:
        #         await generating_message.edit_text("❌ Не удалось получить отзывы для генерации")
        #         return
            
        #     # Генерируем новый отзыв
        #     generated_review = review_generator.generate_review(
        #         # company=card.name,
        #         # description="Салон красоты",# card.description or -было перед нет описания
        #         reviews=reviews
        #     )
            
        #     # Форматируем результат
        #     result_text = (
        #         f"🤖 Сгенерированный отзыв для \"{card.name}\":\n\n"
        #         f"💬 {generated_review}\n\n"
        #         f"---\n"
        #         f"📊 Использовано отзывов для обучения: {len(reviews)}\n"
        #         f"🆔 ID карточки: {card_id}"
        #     )
            
        #     # Создаем клавиатуру с действиями
        #     keyboard = types.InlineKeyboardMarkup()
        #     buttons = [
        #         types.InlineKeyboardButton(text="✅ Использовать этот отзыв", callback_data=f"use_generated_review_{card_id}"),
        #         types.InlineKeyboardButton(text="🔄 Сгенерировать еще", callback_data=f"generate_review_{card_id}"),
        #         types.InlineKeyboardButton(text="📝 К отзывам", callback_data=f"reviews_{card_id}"),
        #         types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_generated_review_{card_id}")
        #     ]
        #     keyboard.add(buttons[0])
        #     keyboard.add(buttons[1])
        #     keyboard.add(buttons[2], buttons[3])
            
        #     await generating_message.edit_text(result_text, reply_markup=keyboard)
            
        # except Exception as e:
        #     error_text = f"❌ Ошибка при генерации отзыва: {str(e)}"
        #     await generating_message.edit_text(
        #         error_text,
        #         reply_markup=types.InlineKeyboardMarkup().add(
        #             types.InlineKeyboardButton(text="📝 К отзывам", callback_data=f"reviews_{card_id}")
        #         )
        #     )
        #     logger.error(f"Error generating review for card {card_id}: {e}")
    





    # async def _handle_use_generated_review(self, callback_query: types.CallbackQuery, state: FSMContext):
    #     """Обработчик использования сгенерированного отзыва"""
    #     await callback_query.answer()
        
    #     card_id = int(callback_query.data.split('_')[3])
        
    #     # Получаем текст отзыва из сообщения
    #     message_text = callback_query.message.text
    #     # Извлекаем сгенерированный отзыв (между 💬 и ---)
    #     if "💬" in message_text and "---" in message_text:
    #         review_text = message_text.split("💬")[1].split("---")[0].strip()
            
    #         # Сохраняем в состоянии и переходим к выбору пола
    #         await state.update_data(
    #             card_id=card_id,
    #             review_text=review_text,
    #             is_generated=True
    #         )
            
    #         gender_keyboard = types.InlineKeyboardMarkup()
    #         gender_keyboard.add(
    #             types.InlineKeyboardButton(text="👨 Мужской", callback_data="gender_м"),
    #             types.InlineKeyboardButton(text="👩 Женский", callback_data="gender_ж")
    #         )
    #         gender_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_add_review_{card_id}"))
            
    #         await callback_query.message.answer("Выберите пол аккаунта:", reply_markup=gender_keyboard)
    #         await AddReviewStates.waiting_for_gender.set()
    #     else:
    #         await callback_query.answer("❌ Не удалось извлечь текст отзыва", show_alert=True)

    # async def _handle_cancel_generated_review(self, callback_query: types.CallbackQuery):
    #     """Обработчик отмены сгенерированного отзыва"""
    #     await callback_query.answer("Генерация отменена")
        
    #     card_id = int(callback_query.data.split('_')[3])
        
    #     await callback_query.message.edit_text(
    #         "Генерация отзыва отменена.",
    #         reply_markup=types.InlineKeyboardMarkup().add(
    #             types.InlineKeyboardButton(text="📝 К отзывам", callback_data=f"reviews_{card_id}")
    #         )
    #     )





    async def _handle_write_review(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        
        card_id = int(callback_query.data.split('_')[2])
        await state.update_data(card_id=card_id)
        
        cancel_keyboard = types.InlineKeyboardMarkup()
        cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_add_review_{card_id}"))
        
        await self._send_or_edit_message(
            callback_query,
            "Напишите текст отзыва:",
            cancel_keyboard
        )
        
        await AddReviewStates.waiting_for_review_text.set()
    




    async def _handle_review_text_input(self, message: types.Message, state: FSMContext):
        review_text = message.text.strip()
        
        if not review_text:
            await message.answer("❌ Текст отзыва не может быть пустым.")
            return
        
        await state.update_data(review_text=review_text)
        
        gender_keyboard = types.InlineKeyboardMarkup()
        gender_keyboard.add(
            types.InlineKeyboardButton(text="👨 Мужской", callback_data="gender_м"),
            types.InlineKeyboardButton(text="👩 Женский", callback_data="gender_ж")
        )
        gender_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_add_review_{(await state.get_data()).get('card_id')}"))
        
        await message.answer("Выберите пол аккаунта:", reply_markup=gender_keyboard)
        await message.delete()
        
        await AddReviewStates.waiting_for_gender.set()
    



    async def _handle_gender_selection(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        
        gender = callback_query.data.split('_')[1]
        await state.update_data(gender=gender)
        
        card_id = (await state.get_data()).get('card_id')
        cancel_keyboard = types.InlineKeyboardMarkup()
        cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_add_review_{card_id}"))
        
        await self._send_or_edit_message(
            callback_query,
            "Введите дату отзыва в формате ДД.ММ (например, 10.10):",
            cancel_keyboard
        )
        
        await AddReviewStates.waiting_for_review_date.set()
    



    async def _handle_review_date_input(self, message: types.Message, state: FSMContext):
        date_text = message.text.strip()
        user_data = await state.get_data()
        
        try:
            day, month = map(int, date_text.split('.'))
            current_year = datetime.now().year
            review_date = date(2026, month, day)
            
            if review_date < date.today():
                await message.answer("❌ Дата отзыва не может быть в прошлом. Введите корректную дату:")
                return
            
        except (ValueError, IndexError):
            await message.answer("❌ Неверный формат даты. Введите дату в формате ДД.ММ (например, 10.10):")
            return
        
        review_data = {
            'card_id': user_data.get('card_id'),
            'review': user_data.get('review_text'),
            'review_date': review_date,
            'gender': user_data.get('gender')
        }
        print(review_data)
        try:
            review_id = await self.review_service.create_review(review_data)
            # if review_id:
            await message.answer("✅ Отзыв успешно добавлен!")
            
            class TempCallback:
                def __init__(self, message, card_id):
                    self.message = message
                    self.from_user = message.from_user
                    self.data = f"reviews_{card_id}"
            
            temp_callback = TempCallback(message, user_data.get('card_id'))
            
            await message.answer(
                "Отзыв успешно добавлен!",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton(text="📝 К отзывам", callback_data=f"reviews_{user_data.get('card_id')}")
                )
            )
            # else:
            #     await message.answer("❌ Ошибка при создании отзыва.")
        except Exception as e:
            await message.answer(f"❌ Ошибка: {str(e)}")
        
        await state.finish()
        await message.delete()
    
    async def _handle_cancel_add_review(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer("Добавление отзыва отменено")
        await state.finish()
        
        card_id = int(callback_query.data.split('_')[3])
        
        await callback_query.message.answer(
            "Добавление отзыва отменено.",
            reply_markup=types.InlineKeyboardMarkup().add(
                types.InlineKeyboardButton(text="📝 К отзывам", callback_data=f"reviews_{card_id}")
            )
        )