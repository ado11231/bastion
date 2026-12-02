"""Every place Bastion can update packages from."""

from bastion.sources.base import Source
from bastion.sources.brew import BrewSource
from bastion.sources.cask import CaskSource
from bastion.sources.macos import MacosSource
from bastion.sources.mas import MasSource
from bastion.sources.npm import NpmSource
from bastion.sources.pipx import PipxSource


def all_sources() -> list[Source]:
    """A fresh instance of every source, in the order a run updates them."""
    return [CaskSource(), MasSource(), BrewSource(), NpmSource(), PipxSource(), MacosSource()]
