"""Customer profession ("Siz kimsiz?"): choose / change / remove / skip, history in CustomerProfessionChange.
Profession prorab <=> role prorab (PRO): a change here moves the role (`roles.write_role`, so it is in the role history)
and a role change moves the profession (`follow_role`)."""
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.authorization import roles
from apps.authorization.models import Customer, CustomerProfessionChange, CustomerRoleChange, Profession

ADMIN = CustomerRoleChange.ADMIN
Source = Customer.ProfessionSource
# the question is asked after the login and once more after the first order
MAX_SKIPS = 2


def active_professions():
    return Profession.objects.filter(is_active=True)


def profession_of(request):
    """Active profession of the request's customer (None for a guest) - what the home page is ordered by."""
    customer = request.user if isinstance(request.user, Customer) else None
    if customer is None or not customer.profession_id:
        return None
    return active_professions().filter(pk=customer.profession_id).first()


def cache_part(profession):
    """Part of a cache key: a saved profession (other categories) starts new entries."""
    return f":p{profession.pk}-{profession.updated_at.timestamp()}" if profession else ""


def linked_category_ids(profession):
    return list(profession.category_links.values_list("category_id", flat=True)) if profession else []


def linked_first(categories, profession):
    """`categories` with the ones linked to the profession first, in their order there."""
    order = {pk: index for index, pk in enumerate(linked_category_ids(profession))}
    return sorted(categories, key=lambda category: order.get(category.pk, len(order)))


def for_profession(queryset, profession, *ordering):
    """Rows of a model with `professions` (banner, ad block): without the ones made for other professions, the
    customer's own first. Without a profession only the common rows, in the queryset's order."""
    through = queryset.model.professions.through
    links = through.objects.filter(**{queryset.model._meta.model_name: OuterRef("pk")})
    if profession is None:
        return queryset.filter(~Exists(links))
    mine = Exists(links.filter(profession=profession))
    return queryset.annotate(_mine=mine).filter(Q(_mine=True) | ~Exists(links)).order_by("-_mine", *ordering)


def ask_profession(customer):
    """Whether the client should ask "Siz kimsiz?" now. A customer who has already answered (also the one who removed
    the profession later) is not asked again."""
    if customer.profession_id or customer.is_pro or customer.profession_skips >= MAX_SKIPS:
        return False
    if customer.profession_changes.exists():
        return False
    if customer.profession_skips:
        return customer.order_set.filter(created_at__gt=customer.profession_skipped_at).exists()
    return True


def _write(customer, profession, source, channel, user=None):
    CustomerProfessionChange.objects.create(
        customer=customer, old_profession_id=customer.profession_id, new_profession=profession, source=source,
        channel=channel, changed_by=user if channel == ADMIN else None)
    customer.profession = profession
    chosen = profession is not None
    customer.profession_source = source if chosen else None
    customer.profession_platform = channel if chosen and channel != ADMIN else None
    customer.profession_set_at = timezone.now() if chosen else None
    customer.save(update_fields=["profession", "profession_source", "profession_platform", "profession_set_at",
                                 "updated_at"])


@transaction.atomic
def set_profession(customer_id, profession, source, channel=None):
    """The customer's own choice; `profession` None = removed. PRO goes on / off with prorab: every such change but the
    one of the first choice is one of the customer's role changes per day (`roles.RoleLimitError`)."""
    customer = Customer.objects.select_for_update().get(pk=customer_id)
    if customer.profession_id == (profession.pk if profession else None):
        return customer
    becomes_pro = profession is not None and profession.code == Profession.PRORAB
    if becomes_pro != customer.is_pro:
        first_choice = not customer.profession_changes.exists()
        if not first_choice and not roles.self_changes_left(customer.pk):
            raise roles.RoleLimitError(f"At most {roles.SELF_CHANGES_PER_DAY} changes in 24 hours.")
        roles.write_role(customer, Customer.Role.PRORAB if becomes_pro else Customer.Role.USER, channel=channel,
                         counted=not first_choice)
    _write(customer, profession, source, channel)
    return customer


def follow_role(customer, user=None, channel=ADMIN):
    """The role was changed on its own (PRO switch, admin panel) -> the profession follows; `customer` is locked.
    A deleted account stays without one: the profession and its history were erased with it."""
    if customer.is_deleted:
        return
    source = Source.ADMIN if channel == ADMIN else Source.PROFILE
    if customer.is_pro:
        prorab = Profession.objects.filter(code=Profession.PRORAB).first()
        if prorab and customer.profession_id != prorab.pk:
            _write(customer, prorab, source, channel, user)
    elif customer.profession_id and customer.profession.code == Profession.PRORAB:
        _write(customer, None, source, channel, user)


@transaction.atomic
def skip(customer_id):
    """"O'tkazib yuborish": counted only while the question is due, so a repeated request changes nothing."""
    customer = Customer.objects.select_for_update().get(pk=customer_id)
    if ask_profession(customer):
        customer.profession_skips += 1
        customer.profession_skipped_at = timezone.now()
        customer.save(update_fields=["profession_skips", "profession_skipped_at", "updated_at"])
    return customer
