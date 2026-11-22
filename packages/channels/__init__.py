"""Channels gateway package exporting ChannelGateway and core primitives."""

from __future__ import annotations

from packages.channels.gateway import ChannelGateway, GatewayResult
from packages.channels.messages import InboundMessage, OutboundMessage
from packages.channels.registry import ChannelRegistry

__all__ = [
    "ChannelGateway",
    "ChannelRegistry",
    "GatewayResult",
    "InboundMessage",
    "OutboundMessage",
]
