"""The WorkItem hierarchy. Importing this wires the subclass registry used by WorkItem.load()."""
from .work_item import WorkItem
from .project import Project
from .capability import Capability
from .unit import Unit

WorkItem._registry = [Project, Capability, Unit]

__all__ = ["WorkItem", "Project", "Capability", "Unit"]
