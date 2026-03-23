from aiogram.dispatcher.filters.state import State, StatesGroup

class AddReviewStates(StatesGroup):
    waiting_for_review_text = State()
    waiting_for_gender = State()
    waiting_for_review_date = State()
    waiting_for_review_number = State()
    waiting_for_publication_date = State()
    waiting_for_review_edit = State()
    
class AddCardStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_link = State()
    waiting_for_description = State()
    waiting_for_employee_name = State()
    waiting_for_employee_position = State()


class EditCardStates(StatesGroup):
    waiting_for_choice = State()
    waiting_for_new_name = State()
    waiting_for_new_link = State()


class AddAccount2GisStates(StatesGroup):
    waiting_for_phone = State()