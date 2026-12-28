from modeltranslation.translator import TranslationOptions, register

from apps.authorization.models import Profession


@register(Profession)
class ProfessionTranslationOptions(TranslationOptions):
    fields = ("name",)
