"""Customer role: prorab = PRO. Changed by staff (admin API) or by the customer (client `auth/customer/role/`);
every change is kept in CustomerRoleChange. Role prorab <=> profession prorab (`professions.py`), a change of one
moves the other. Projects work for both roles and are never touched by a change."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.authorization import professions
from apps.authorization.activity import record
from apps.authorization.models import Customer, CustomerActivity, CustomerRoleChange

ADMIN = CustomerRoleChange.ADMIN
# changes a customer may make by themselves in 24 hours (staff changes don't count)
SELF_CHANGES_PER_DAY = 3


class RoleError(Exception):
    pass


class RoleLimitError(RoleError):
    pass


def self_changes_left(customer_id):
    since = timezone.now() - timedelta(days=1)
    used = CustomerRoleChange.objects.filter(customer_id=customer_id, created_at__gte=since, counted=True) \
        .exclude(channel=ADMIN).count()
    return max(SELF_CHANGES_PER_DAY - used, 0)


@transaction.atomic
def change_role(customer_id, new_role, user=None, reason="", channel=ADMIN):
    """Sets the customer's role and writes the history row. `channel` admin = staff `user` (revoking PRO needs a
    reason), else the customer's own change from that platform (site / ios / android / None), limited per day."""
    customer = Customer.objects.select_for_update().get(pk=customer_id)
    old_role = customer.role
    reason = (reason or "").strip()
    by_staff = channel == ADMIN
    if old_role == new_role:
        raise RoleError(f"Role is already {new_role}.")
    if by_staff and old_role == Customer.Role.PRORAB and not reason:
        raise RoleError("A reason is required to revoke PRO.")
    if not by_staff and not self_changes_left(customer.pk):
        raise RoleLimitError(f"At most {SELF_CHANGES_PER_DAY} changes in 24 hours.")

    write_role(customer, new_role, user=user, reason=reason, channel=channel)
    professions.follow_role(customer, user=user, channel=channel)
    return customer


def write_role(customer, new_role, user=None, reason="", channel=ADMIN, counted=True):
    """The change itself, `customer` is locked by the caller."""
    old_role = customer.role
    by_staff = channel == ADMIN
    customer.role = new_role
    customer.save(update_fields=["role", "updated_at"])
    CustomerRoleChange.objects.create(customer=customer, old_value=old_role, new_value=new_role,
                                      changed_by=user if by_staff else None, reason=reason, channel=channel,
                                      counted=counted)
    record(customer, CustomerActivity.Kind.ROLE_CHANGED, channel=channel, actor=user if by_staff else None,
           old_value=old_role, new_value=new_role, reason=reason, by_customer=not by_staff)
