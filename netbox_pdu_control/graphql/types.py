from typing import TYPE_CHECKING, Annotated

import strawberry
import strawberry_django
from netbox.graphql.types import NetBoxObjectType

from .. import models
from . import filters

if TYPE_CHECKING:
    from dcim.graphql.types import DeviceType
    from ipam.graphql.types import IPAddressType


# api_password is stored in plaintext and must never be readable through the API. Do not add fields="__all__" here:
# strawberry_django ignores `exclude` when it is set.
@strawberry_django.type(models.ManagedPDU, exclude=["api_password"], filters=filters.ManagedPDUFilter)
class ManagedPDUType(NetBoxObjectType):
    device: Annotated["DeviceType", strawberry.lazy("dcim.graphql.types")]
    ip_address: Annotated["IPAddressType", strawberry.lazy("ipam.graphql.types")] | None
    outlets: list[Annotated["PDUOutletType", strawberry.lazy("netbox_pdu_control.graphql.types")]]


@strawberry_django.type(models.PDUOutlet, fields="__all__", filters=filters.PDUOutletFilter)
class PDUOutletType(NetBoxObjectType):
    managed_pdu: Annotated["ManagedPDUType", strawberry.lazy("netbox_pdu_control.graphql.types")]
    connected_device: Annotated["DeviceType", strawberry.lazy("dcim.graphql.types")] | None


@strawberry_django.type(models.PDUInlet, fields="__all__", filters=filters.PDUInletFilter)
class PDUInletType(NetBoxObjectType):
    managed_pdu: Annotated["ManagedPDUType", strawberry.lazy("netbox_pdu_control.graphql.types")]
