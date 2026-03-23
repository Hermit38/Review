"""Миксины для обработчиков генерации отзывов"""
from .card_data_mixin import CardDataMixin
from .generation_params_mixin import GenerationParamsMixin
from .generation_execution_mixin import GenerationExecutionMixin
from .publication_dates_mixin import PublicationDatesMixin

__all__ = [
    'CardDataMixin',
    'GenerationParamsMixin',
    'GenerationExecutionMixin',
    'PublicationDatesMixin',
]

