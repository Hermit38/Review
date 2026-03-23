from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from services.user_service import UserService
from services.card_service import CardService
from services.review_service import ReviewService
from core.states import AddCardStates, EditCardStates
from .base_handler import BaseHandler
import asyncio
import logging
import re
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class CardHandlers(BaseHandler):
    """Обработчики для работы с карточками"""
    
    def register(self, dp: Dispatcher):
        dp.register_callback_query_handler(
            self._handle_add_card,
            lambda callback: callback.data == "add_card"
        )
        
        dp.register_callback_query_handler(
            self._handle_cancel_add_card,
            lambda callback: callback.data == "cancel_add_card"
        )
        
        dp.register_message_handler(
            self._handle_card_name_input,
            state=AddCardStates.waiting_for_name
        )
        
        dp.register_message_handler(
            self._handle_card_link_input,
            state=AddCardStates.waiting_for_link
        )
        
        dp.register_callback_query_handler(
            self._handle_card_selection,
            lambda callback: callback.data.startswith("card_")
        )
        
        dp.register_callback_query_handler(
            self._handle_edit_card,
            lambda callback: callback.data.startswith("edit_card_")
        )

        dp.register_callback_query_handler(
            self._handle_delete_card,
            lambda callback: callback.data.startswith("delete_card_")
        )
        
        dp.register_callback_query_handler(
            self._handle_edit_choice,
            lambda callback: callback.data in ["edit_card_name", "edit_card_link"],
            state=EditCardStates.waiting_for_choice
        )
        
        dp.register_callback_query_handler(
            self._handle_cancel_edit_card,
            lambda callback: callback.data.startswith("cancel_edit_card_"),
            state="*"
        )
        
        # Заменяем на обработчик из main_handlers
        dp.register_callback_query_handler(
            self._handle_my_cards,
            lambda callback: callback.data == "back_to_my_cards",
            state="*"
        )
        
        dp.register_message_handler(
            self._handle_new_card_name_input,
            state=EditCardStates.waiting_for_new_name
        )
        
        dp.register_message_handler(
            self._handle_new_card_link_input,
            state=EditCardStates.waiting_for_new_link
        )

        dp.register_callback_query_handler(
            self._handle_confirm_delete_card,
            lambda callback: callback.data.startswith("confirm_delete_")
        )
        
    #     dp.register_callback_query_handler(
    #         self._handle_manage_rubric,
    #         lambda callback: callback.data.startswith("manage_rubric_") or callback.data.startswith("set_rubric_") or callback.data.startswith("input_rubric_") or callback.data.startswith("remove_rubric_")
    #     )
    
    async def _handle_add_card(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        
        cancel_keyboard = types.InlineKeyboardMarkup()
        cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_add_card"))
        
        await self._send_or_edit_message(
            callback_query,
            "Введите название карточки:",
            cancel_keyboard
        )
        
        await AddCardStates.waiting_for_name.set()
        await state.update_data(message_id=callback_query.message.message_id)
    
    async def _handle_cancel_add_card(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer("Добавление карточки отменено")
        await state.finish()
        
        # Используем существующий обработчик
        callback_query.data = "my_cards"
        await self._handle_my_cards(callback_query)
    
    async def _handle_card_name_input(self, message: types.Message, state: FSMContext):
        card_name = message.text.strip()
        await state.update_data(card_name=card_name)
        
        cancel_keyboard = types.InlineKeyboardMarkup()
        cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_add_card"))
        
        try:
            await message.bot.edit_message_text(
                chat_id=message.chat.id,
                message_id=(await state.get_data()).get('message_id'),
                text="Введите ссылку на карточку:",
                reply_markup=cancel_keyboard
            )
        except Exception:
            pass
        
        await message.delete()
        await AddCardStates.waiting_for_link.set()
    
    async def _handle_card_link_input(self, message: types.Message, state: FSMContext):
        card_link = message.text.strip()
        user_data = await state.get_data()
        card_name = user_data.get('card_name')
        
        # Валидация ссылки 2GIS (только английские)
        if not self._is_valid_2gis_link(card_link):
            await message.answer(
                "❌ Неверный формат ссылки. Ссылка должна быть с сайта 2GIS в формате:\n"
                "• https://2gis.ru/город/geo/цифры\n"
                "• https://2gis.ru/город/firm/цифры/tab/reviews\n\n"
                "Город должен быть указан английскими буквами.\n"
                "Пожалуйста, введите корректную ссылку:"
            )
            return
        
        # Нормализация ссылки (замена geo на firm и извлечение ID)
        normalized_link = self._normalize_2gis_link(card_link)
        city_from_link = self._city_from_2gis_link(card_link)
        id_from_link = self._id_from_2gis_link(normalized_link)
        card_data = {
            'name': card_name,
            'url': normalized_link,
            'admin': message.from_user.id,
            'city': city_from_link,
            'id_2gis': id_from_link
        }
        
        card_id = await self.card_service.create_card(card_data)
        
        if card_id:
            await state.finish()
            success_msg = await message.answer("✅ Карточка успешно добавлена!")
            
            # Используем существующий обработчик
            callback_query = types.CallbackQuery(
                id="temp",
                from_user=message.from_user,
                chat_instance="temp",
                message=message,
                data="my_cards"
            )
            await self._handle_my_cards(callback_query)
            await asyncio.sleep(10)
            await message.delete()
            # await asyncio.sleep(2)
            await success_msg.delete()
        else:
            await message.answer("❌ Ошибка при создании карточки. Попробуйте снова.")
            await state.finish()
    
    def _id_from_2gis_link(self, url: str) -> int:
        try:
            if '/firm/' in url:
                # Берем часть после '/firm/'
                id_part = url.split('/firm/', 1)[1]
                # Берем цифры до следующего слеша или конца строки
                firm_id = id_part.split('/')[0]
                
                # Проверяем что это действительно цифры
                if firm_id.isdigit():
                    return int(firm_id)
        except:
            return None

    def _city_from_2gis_link(self, url: str) -> str:
        if not url.startswith(('https://2gis.ru/', 'http://2gis.ru/')):
            return None
        
        try:
            # Разбираем URL
            parsed_url = urlparse(url)
            path_parts = parsed_url.path.strip('/').split('/')
            
            # Город всегда второй элемент после домена
            if len(path_parts) >= 2:
                return path_parts[0]  # Первый элемент пути - город
            return None
            
        except Exception as e:
            print(f"Ошибка при обработке URL: {e}")
            return None
    
    def _is_valid_2gis_link(self, link: str) -> bool:
        """
        Проверяет, является ли ссылка валидной ссылкой 2GIS (только английские)
        """
        # Базовые проверки
        if not link.startswith('https://2gis.ru/'):
            return False
        
        try:
            parsed = urlparse(link)
            path_parts = parsed.path.strip('/').split('/')
            
            # Должно быть минимум 3 части: город, тип, ID
            if len(path_parts) < 3:
                return False
            
            # Проверяем структуру пути
            city, link_type, entity_id = path_parts[0], path_parts[1], path_parts[2]
            
            # Город должен содержать только английские буквы, цифры и дефисы
            if not re.match(r'^[a-zA-Z0-9_-]+$', city):
                return False
            
            # Тип должен быть 'geo' или 'firm'
            if link_type not in ['geo', 'firm']:
                return False
            
            # ID должен состоять только из цифр
            if not entity_id.isdigit():
                return False
            
            # Для типа 'firm' проверяем наличие '/tab/reviews'
            if link_type == 'firm' and len(path_parts) >= 5:
                if path_parts[3] != 'tab' or path_parts[4] != 'reviews':
                    return False
            
            return True
            
        except Exception:
            return False
    
    def _normalize_2gis_link(self, link: str) -> str:
        """
        Нормализует ссылку 2GIS: заменяет geo на firm
        """
        try:
            parsed = urlparse(link)
            path_parts = parsed.path.strip('/').split('/')
            
            city = path_parts[0]
            link_type = path_parts[1]
            entity_id = path_parts[2]
            
            # Заменяем geo на firm
            if link_type == 'geo':
                return f"https://2gis.ru/{city}/firm/{entity_id}"
            else:
                # Для firm ссылок возвращаем базовую часть (без /tab/reviews)
                return f"https://2gis.ru/{city}/firm/{entity_id}"
                
        except Exception:
            return link
    

    async def _handle_card_selection(self, callback_query: types.CallbackQuery):
        await callback_query.answer()
        await self._update_user_activity(callback_query.from_user)
        
        card_id = int(callback_query.data.split('_')[1])
        card = await self.card_service.get_card_by_id(card_id)
        
        if not card:
            await callback_query.message.answer("❌ Карточка не найдена.")
            return
        
        review_stats = await self.review_service.get_review_stats_by_card(card_id)
        
        card_info_text = (
            f"📋 Информация о карточке:\n\n"
            f"1. Название карточки: {card.name}\n"
            f"2. Ссылка карточки: {card.url}\n"
            # f"3. Рубрика: {card.rubric or 'Не указана'}\n"
            f"3. Заказанных отзывов: {review_stats['total_reviews']}\n"
            f"4. Выполненных отзывов: {review_stats['completed_reviews']}\n"
            f"5. Не оплаченных: {review_stats['paid_reviews']}\n"
            # f"7. Мужских/Женских: {review_stats['male_reviews']}/{review_stats['female_reviews']}\n"
            # f"8. Прогресс: {review_stats['completion_rate']:.1f}%\n"
            # f"9. Оплата: {review_stats['payment_rate']:.1f}%"
        )
        
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        buttons = [
            types.InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_my_cards"),  # Используем общий обработчик
            types.InlineKeyboardButton(text="❓ Помощь", callback_data="help"),
            types.InlineKeyboardButton(text="📝 Мои отзывы", callback_data=f"reviews_{card_id}"),
            types.InlineKeyboardButton(text="✏️ Изменить карточку", callback_data=f"edit_card_{card_id}"),
            types.InlineKeyboardButton(text="🗑 Удалить карточку", callback_data=f"delete_card_{card.id}")
        ]
        keyboard.add(*buttons[:2])
        keyboard.add(*buttons[2:4])
        keyboard.add(buttons[4])
        # keyboard.add(buttons[5])
        
        await self._send_or_edit_message(callback_query, card_info_text, keyboard)
    

    async def _handle_edit_card(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        await self._update_user_activity(callback_query.from_user)
        
        card_id = int(callback_query.data.split('_')[2])
        # can_edit = await self.card_service.can_user_edit_card(card_id, callback_query.from_user.id)
        
        # if not can_edit:
        #     await callback_query.message.answer("❌ У вас нет прав для редактирования этой карточки.")
        #     return
        
        card = await self.card_service.get_card_by_id(card_id)
        # if not card:
        #     await callback_query.message.answer("❌ Карточка не найдена.")
        #     return
        
        # Получаем сотрудников карточки
        employees = await self.card_service.get_card_employees(card_id)
        
        await state.update_data(card_id=card_id, message_id=callback_query.message.message_id)
        
        # Формируем список имен сотрудников
        employee_names = []
        for employee in employees:
            employee_names.append(employee.employee_name)
        
        employees_text = ", ".join(employee_names) if employee_names else "Не указано"
        
        # Формируем текст с информацией о карточке
        card_info_text = (
            f"📋 Информация о карточке:\n\n"
            f"• Название: {card.name}\n"
            f"• Ссылка: {card.url}\n"
            f"• Описание: {card.description or 'Не указано'}\n"
            f"• Сотрудники: {employees_text}\n"
            f"• Рубрика: {card.rubric or 'Не указана'}\n\n"
            f"Что вы хотите изменить?"
        )
        
        keyboard = types.InlineKeyboardMarkup()
        buttons = [
            types.InlineKeyboardButton(text="✏️ Изменить название", callback_data="edit_card_name"),
            types.InlineKeyboardButton(text="🔗 Изменить ссылку", callback_data="edit_card_link"),
            types.InlineKeyboardButton(text="📝 Изменить описание", callback_data=f"edit_description_{card_id}"),
            types.InlineKeyboardButton(text="👥 Управление сотрудниками", callback_data=f"manage_employees_{card_id}"),
            # types.InlineKeyboardButton(text="🏷️ Изменить рубрику", callback_data=f"edit_rubric_{card_id}"),
            types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_edit_card_{card_id}")
        ]
        
        for button in buttons:
            keyboard.add(button)
        
        await self._send_or_edit_message(
            callback_query,
            card_info_text,
            keyboard
        )
        
        await EditCardStates.waiting_for_choice.set()
    
    async def _handle_edit_choice(self, callback_query: types.CallbackQuery, state: FSMContext):
        await callback_query.answer()
        
        user_data = await state.get_data()
        card_id = user_data.get('card_id')
        
        if callback_query.data == "edit_card_name":
            await EditCardStates.waiting_for_new_name.set()
            
            cancel_keyboard = types.InlineKeyboardMarkup()
            cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_edit_card_{card_id}"))
            
            await self._send_or_edit_message(
                callback_query,
                "Введите новое название карточки:",
                cancel_keyboard
            )
            
        elif callback_query.data == "edit_card_link":
            await EditCardStates.waiting_for_new_link.set()
            
            cancel_keyboard = types.InlineKeyboardMarkup()
            cancel_keyboard.add(types.InlineKeyboardButton(text="❌ Отмена", callback_data=f"cancel_edit_card_{card_id}"))
            
            await self._send_or_edit_message(
                callback_query,
                "Введите новую ссылку карточки:",
                cancel_keyboard
            )
        # elif callback_query.data.startswith("edit_rubric_"):
        #     await self._handle_manage_rubric(callback_query)
    
    async def _handle_new_card_name_input(self, message: types.Message, state: FSMContext):
        new_name = message.text.strip()
        user_data = await state.get_data()
        card_id = user_data.get('card_id')
        
        if not new_name:
            await message.answer("❌ Название не может быть пустым.")
            return
        
        await self.card_service.update_card(card_id, {'name': new_name})
        await message.delete()
        await state.finish()
        
        success_msg = await message.answer("✅ Название карточки успешно обновлено!")
        
        card = await self.card_service.get_card_by_id(card_id)
        if card:
            await message.answer(
                f"✅ Название карточки успешно изменено на: {new_name}\n\n"
                f"Вернитесь к карточке через меню \"📋 Мои карточки\"",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton(text="📋 Мои карточки", callback_data="my_cards")
                )
            )
        
        await asyncio.sleep(2)
        await success_msg.delete()
    
    async def _handle_new_card_link_input(self, message: types.Message, state: FSMContext):
        new_link = message.text.strip()
        user_data = await state.get_data()
        card_id = user_data.get('card_id')
        
        # Валидация ссылки 2GIS (только английские)
        if not self._is_valid_2gis_link(new_link):
            await message.answer(
                "❌ Неверный формат ссылки. Ссылка должна быть с сайта 2GIS в формате:\n"
                "• https://2gis.ru/город/geo/цифры\n"
                "• https://2gis.ru/город/firm/цифры/tab/reviews\n\n"
                "Город должен быть указан английскими буквами.\n"
                "Пожалуйста, введите корректную ссылку:"
            )
            return
        
        # Нормализация ссылки (замена geo на firm и извлечение ID)
        normalized_link = self._normalize_2gis_link(new_link)
        city_from_link = self._city_from_2gis_link(new_link)
        id_from_link = self._id_from_2gis_link(normalized_link)
        await self.card_service.update_card(card_id, {
                                                        'url': normalized_link,
                                                        'city': city_from_link,
                                                        'id_2gis': id_from_link}
                                                        )
        await message.delete()
        await state.finish()
        
        success_msg = await message.answer("✅ Ссылка карточки успешно обновлена!")
        
        card = await self.card_service.get_card_by_id(card_id)
        if card:
            await message.answer(
                f"✅ Ссылка карточки успешно изменена на: {normalized_link}\n\n"
                f"Вернитесь к карточке через меню \"📋 Мои карточки\"",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton(text="📋 Мои карточки", callback_data="my_cards")
                )
            )
        
        await asyncio.sleep(2)
        await success_msg.delete()
    
    async def _handle_cancel_edit_card(self, callback_query: types.CallbackQuery, state: FSMContext):
        print(f"DEBUG: _handle_cancel_edit_card вызван с data: {callback_query.data}")
        await callback_query.answer("Редактирование отменено")
        await state.finish()
        
        card_id = int(callback_query.data.split('_')[3])
        
        # Используем существующий обработчик
        callback_query.data = f"card_{card_id}"
        await self._handle_card_selection(callback_query)
    




    # async def _handle_manage_rubric(self, callback_query: types.CallbackQuery):
    #     await callback_query.answer()
    #     await self._update_user_activity(callback_query.from_user)
        
    #     if callback_query.data.startswith("manage_rubric_"):
    #         card_id = int(callback_query.data.split('_')[2])
    #     elif callback_query.data.startswith("set_rubric_"):
    #         card_id = int(callback_query.data.split('_')[2])
    #     elif callback_query.data.startswith("input_rubric_"):
    #         card_id = int(callback_query.data.split('_')[2])
    #     elif callback_query.data.startswith("remove_rubric_"):
    #         card_id = int(callback_query.data.split('_')[2])
    #     else:
    #         return
        
    #     card = await self.card_service.get_card_by_id(card_id)
    #     if not card:
    #         await callback_query.message.answer("❌ Карточка не найдена.")
    #         return
        
    #     user_rubrics = await self.card_service.get_user_available_rubrics(callback_query.from_user.id)
        
    #     keyboard = types.InlineKeyboardMarkup()
        
    #     for rubric in user_rubrics[:5]:
    #         keyboard.add(types.InlineKeyboardButton(text=f"🏷️ {rubric}", callback_data=f"set_rubric_{card_id}_{rubric}"))
        
    #     keyboard.add(types.InlineKeyboardButton(text="✏️ Ввести свою рубрику", callback_data=f"input_rubric_{card_id}"))
    #     keyboard.add(types.InlineKeyboardButton(text="❌ Удалить рубрику", callback_data=f"remove_rubric_{card_id}"))
    #     keyboard.add(types.InlineKeyboardButton(text="⬅️ Назад", callback_data=f"card_{card_id}"))
        
    #     rubric_info = f"Текущая рубрика: {card.rubric or 'Не указана'}"
    #     if user_rubrics:
    #         rubric_info += f"\n\nВаши рубрики: {', '.join(user_rubrics[:5])}"
        
    #     await self._send_or_edit_message(
    #         callback_query,
    #         f"🏷️ Управление рубрикой для карточки \"{card.name}\":\n\n{rubric_info}",
    #         keyboard
    #     )
    

    async def _handle_my_cards(self, callback_query: types.CallbackQuery, state: FSMContext = None):
        """Обработчик для отображения списка карточек с пагинацией"""
        try:
            await self._update_user_activity(callback_query.from_user)
        except:
            pass
        # Определяем номер страницы из callback_data или берем из состояния
        current_page = 1
        if callback_query.data.startswith("cards_page_"):
            # Извлекаем номер страницы из callback_data
            try:
                current_page = int(callback_query.data.split("_")[2])
            except (IndexError, ValueError):
                current_page = 1
        
        # Получаем все карточки пользователя
        cards = await self.card_service.get_user_cards(callback_query.from_user.id)
        
        # Настройки пагинации
        CARDS_PER_PAGE = 5
        total_pages = max(1, (len(cards) + CARDS_PER_PAGE - 1) // CARDS_PER_PAGE)  # Округление вверх
        
        # Корректируем текущую страницу, если она выходит за пределы
        if current_page < 1:
            current_page = 1
        elif current_page > total_pages:
            current_page = total_pages
        
        # Получаем карточки для текущей страницы
        start_idx = (current_page - 1) * CARDS_PER_PAGE
        end_idx = start_idx + CARDS_PER_PAGE
        current_cards = cards[start_idx:end_idx]
        
        # Создаем клавиатуру
        keyboard = types.InlineKeyboardMarkup()
        
        # Добавляем кнопки карточек для текущей страницы
        for card in current_cards:
            keyboard.add(types.InlineKeyboardButton(text=card.name, callback_data=f"card_{card.id}"))
        
        # Строка навигации (пагинация и добавление карточки)
        navigation_buttons = []
        
        # Кнопка "Назад" в пагинации (без текста, только стрелка)
        if current_page > 1:
            navigation_buttons.append(types.InlineKeyboardButton(
                text="⬅️", 
                callback_data=f"cards_page_{current_page - 1}"
            ))
        
        # Кнопка добавления карточки
        navigation_buttons.append(types.InlineKeyboardButton(
            text="➕ Добавить карточку", 
            callback_data="add_card"
        ))
        
        # Кнопка "Вперед" в пагинации (без текста, только стрелка)
        if current_page < total_pages:
            navigation_buttons.append(types.InlineKeyboardButton(
                text="➡️", 
                callback_data=f"cards_page_{current_page + 1}"
            ))
        
        if navigation_buttons:
            keyboard.row(*navigation_buttons)
        
        # Статические кнопки (Назад в меню и Помощь)
        buttons_static = [
            types.InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="back_main"),
            types.InlineKeyboardButton(text="❓ Помощь", callback_data="help")
        ]
        keyboard.row(*buttons_static)
        
        # Текст сообщения
        if cards:
            message_text = (
                f"📋 Ваши карточки (страница {current_page}/{total_pages}):\n"
                f"Всего карточек: {len(cards)}\n\n"
                "Выберите карточку для просмотра или создайте новую:"
            )
        else:
            message_text = (
                "📋 У вас пока нет карточек.\n\n"
                "Создайте свою первую карточку, нажав кнопку ниже:"
            )
        
        await self._send_or_edit_message(
            callback_query,
            message_text,
            keyboard
        )


    async def _handle_delete_card(self, callback_query: types.CallbackQuery):
        """Обработчик удаления карточки"""
        await callback_query.answer()
        
        try:
            # Извлекаем ID карточки из callback_data
            card_id = int(callback_query.data.split('_')[2])
            
            # Получаем карточку для проверки существования
            card = await self.card_service.get_card_by_id(card_id)
            if not card:
                await callback_query.message.answer("❌ Карточка не найдена.")
                return
            
            # Проверяем, принадлежит ли карточка пользователю
            if card.admin != callback_query.from_user.id:
                await callback_query.message.answer("❌ У вас нет прав для удаления этой карточки.")
                return
            
            # Создаем клавиатуру с подтверждением удаления
            confirm_keyboard = types.InlineKeyboardMarkup(row_width=2)
            confirm_keyboard.add(
                types.InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"confirm_delete_{card_id}"),
                types.InlineKeyboardButton(text="❌ Нет, отменить", callback_data=f"card_{card_id}")
            )
            
            # Запрашиваем подтверждение
            await self._send_or_edit_message(
                callback_query,
                f"⚠️ Вы уверены, что хотите удалить карточку?\n\n"
                f"📌 Название: {card.name}\n"
                f"🔗 Ссылка: {card.url}\n\n"
                f"После удаления карточка будет недоступна.",
                confirm_keyboard
            )
            
        except (IndexError, ValueError) as e:
            logger.error(f"Ошибка при обработке удаления карточки: {e}")
            await callback_query.message.answer("❌ Ошибка при обработке запроса.")


    async def _handle_confirm_delete_card(self, callback_query: types.CallbackQuery):
        """Обработчик подтверждения удаления карточки"""
        await callback_query.answer()
        
        try:
            card_id = int(callback_query.data.split('_')[2])
            
            # Выполняем удаление
            await self.card_service.delete_card(card_id)
            
            # Уведомляем об успешном удалении
            success_msg = await callback_query.message.answer("✅ Карточка успешно удалена!")
            
            # Возвращаемся к списку карточек
            callback_query.data = "my_cards"
            await self._handle_my_cards(callback_query)
            
            # Удаляем сообщение об успехе через несколько секунд
            await asyncio.sleep(3)
            await success_msg.delete()
            
        except Exception as e:
            logger.error(f"Ошибка при удалении карточки: {e}")
            await callback_query.message.answer("❌ Ошибка при удалении карточки.")