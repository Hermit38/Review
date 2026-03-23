"""Миксин для работы с датами публикации отзывов"""
from aiogram import types
from aiogram.dispatcher import FSMContext
from core.states import AddReviewStates
from datetime import datetime, date
import logging

logger = logging.getLogger(__name__)


class PublicationDatesMixin:
    """Миксин для работы с датами публикации отзывов"""
    
    async def _handle_continue_generation(self, callback_query: types.CallbackQuery, state: FSMContext):
        """Обработчик кнопки 'Продолжить' - запрашивает даты публикации"""
        await callback_query.answer()
        card_id = int(callback_query.data.split('_')[2])
        
        # Получаем данные из состояния
        data = await state.get_data()
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        
        if not current_reviews:
            await callback_query.answer("Нет отзывов для продолжения!")
            return
        
        # Сохраняем данные для дальнейшей обработки
        await state.update_data({
            'reviews_to_process': current_reviews,
            'current_review_index': 0,
            'publication_dates': [],
            'card_id': card_id
        })
        
        # Запрашиваем дату публикации для первого отзыва
        await AddReviewStates.waiting_for_publication_date.set()
        
        review_text = current_reviews[0]
        display_review = review_text[:150] + "..." if len(review_text) > 150 else review_text
        
        await callback_query.message.edit_text(
            f"📅 <b>Введите дату публикации для отзыва 1 из {len(current_reviews)}:</b>\n\n"
            f"<b>Текст отзыва:</b>\n{display_review}\n\n"
            "Формат даты: <code>ДД.ММ</code>\n"
            "Например: <code>15.02</code>\n\n"
            "<b>Доступные команды:</b>\n"
            "• <code>авто</code> - использовать текущую дату\n"
            "• <code>отмена</code> - отменить ввод дат\n\n"
            "Просто отправьте дату или одну из команд выше:",
            parse_mode="HTML"
        )

    async def handle_publication_date_input(self, message: types.Message, state: FSMContext):
        """Обработка введенной даты публикации"""
        data = await state.get_data()
        reviews_to_process = data.get('reviews_to_process', [])
        current_index = data.get('current_review_index', 0)
        publication_dates = data.get('publication_dates', [])
        card_id = data.get('card_id')
        
        # Получаем другие данные из состояния
        gen_params = data.get('generation_params', {})
        current_reviews = gen_params.get('current_reviews', [])
        selected_gender = current_reviews[0].get('gender')
        
        if message.text.lower() == 'отмена':
            await state.finish()
            await message.answer("❌ Ввод дат отменен.")
            
            # Возвращаемся к результатам генерации
            card = await self.card_service.get_card_by_id(card_id)
            reviews = reviews_to_process
            await self._show_generation_results_from_message(message, reviews, state, card)
            return
        
        date_text = message.text.strip()
        
        # Обработка "авто" - использовать текущую дату
        if date_text.lower() == 'авто':
            date_text = datetime.now().strftime("%d.%m")
            await message.answer(f"✅ Использована автоматическая дата: {date_text}")
        
        # Валидация даты (формат ДД.ММ)
        try:
            # Парсим дату из формата ДД.ММ
            day, month = map(int, date_text.split('.'))
            current_year = datetime.now().year
            
            # Проверяем корректность даты
            review_date = date(current_year, month, day)
            
            # Проверяем, что дата не в прошлом
            if review_date < date.today():
                await message.answer(
                    "❌ Дата отзыва не может быть в прошлом.\n"
                    "Введите корректную дату в формате ДД.ММ:"
                )
                return
            
            # Добавляем дату в список
            publication_dates.append({
                'date': review_date,
                'date_text': date_text
            })
            
            # Сохраняем обновленный список
            await state.update_data(publication_dates=publication_dates)
            
            # Проверяем, есть ли еще отзывы
            if current_index + 1 < len(reviews_to_process):
                # Запрашиваем дату для следующего отзыва
                next_index = current_index + 1
                await state.update_data(current_review_index=next_index)
                
                next_review_text = reviews_to_process[next_index]
                display_next_review = next_review_text[:150] + "..." if len(next_review_text) > 150 else next_review_text
                
                await message.answer(
                    f"✅ Дата для отзыва {current_index + 1} сохранена: {date_text}\n\n"
                    f"📅 <b>Введите дату публикации для отзыва {next_index + 1} из {len(reviews_to_process)}:</b>\n\n"
                    f"<b>Текст отзыва:</b>\n{display_next_review}\n\n"
                    "Формат даты: <code>ДД.ММ</code>\n"
                    "Например: <code>15.02</code>\n\n"
                    "Или отправьте 'авто' для автоматической даты\n"
                    "'отмена' - чтобы вернуться назад",
                    parse_mode="HTML"
                )
            else:
                # Все даты введены - сохраняем в базу данных
                await message.answer(
                    f"✅ Все даты публикации сохранены!\n"
                    f"Сохраняю отзывы в базу данных..."
                )
                
                # Сохраняем все отзывы в базу данных
                saved_count = 0
                errors = []
                
                for i, (review, date_info) in enumerate(zip(reviews_to_process, publication_dates)):
                    try:
                        # Подготавливаем данные для сохранения
                        if review['gender'] == 'Мужской':
                            gender = 'м'
                        else:
                            gender = 'ж'
                        review_data = {
                            'card_id': card_id,
                            'review': review['review'],
                            'review_date': date_info['date'],
                            'gender': gender
                        }
                        print(review_data)
                        # Вызываем ваш review_service для сохранения
                        # review_id = await self.review_service.create_review(review_data)
                        
                        # if review_id:
                        #     saved_count += 1
                        #     logger.info(f"Отзыв {i+1} сохранен с ID: {review_id}")
                        # else:
                        #     errors.append(f"Отзыв {i+1}: ошибка сохранения")
                            
                    except Exception as e:
                        errors.append(f"Отзыв {i+1}: {str(e)}")
                        logger.error(f"Ошибка сохранения отзыва {i+1}: {e}")
                
                # Формируем итоговое сообщение
                result_message = f"📊 <b>Результат сохранения:</b>\n\n"
                result_message += f"• Успешно сохранено: <b>{saved_count} из {len(reviews_to_process)}</b>\n"
                
                if errors:
                    result_message += f"• Ошибок: <b>{len(errors)}</b>\n"
                    result_message += "\n<b>Ошибки:</b>\n"
                    for error in errors[:5]:  # Показываем первые 5 ошибок
                        result_message += f"• {error}\n"
                    if len(errors) > 5:
                        result_message += f"• ... и еще {len(errors) - 5} ошибок\n"
                
                result_message += f"\n<b>Даты публикации:</b>\n"
                for i, date_info in enumerate(publication_dates, 1):
                    result_message += f"{i}. {date_info['date_text']}\n"
                
                # Создаем клавиатуру для навигации
                keyboard = types.InlineKeyboardMarkup(row_width=2)
                keyboard.add(
                    types.InlineKeyboardButton(
                        text="📝 К отзывам карточки",
                        callback_data=f"reviews_{card_id}"
                    ),
                    types.InlineKeyboardButton(
                        text="🏠 В меню карточки",
                        callback_data=f"card_{card_id}"
                    )
                )
                
                await message.answer(
                    result_message,
                    parse_mode="HTML",
                    reply_markup=keyboard
                )
                
                # Завершаем состояние
                await state.finish()
                    
        except (ValueError, IndexError):
            await message.answer(
                "❌ Неверный формат даты!\n\n"
                "Пожалуйста, введите дату в формате <code>ДД.ММ</code>\n"
                "Например: <code>15.02</code>\n\n"
                "Или отправьте 'авто' для автоматической даты\n"
                "'отмена' - чтобы вернуться назад",
                parse_mode="HTML"
            )
            return
        except Exception as e:
            logger.error(f"Ошибка в handle_publication_date_input: {e}")
            await message.answer(
                f"❌ Произошла ошибка: {str(e)[:100]}\n\n"
                "Попробуйте еще раз или отмените ввод."
            )
            return

