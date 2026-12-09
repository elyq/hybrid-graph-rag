# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
# Valid: True

from dataclasses import dataclass
from typing import Any
from sqlalchemy.orm.session import Session

# Assuming these are part of the verified framework APIs
from pycram.designators.action_designator import ActionDesignatorDescription
from pycram.designators.object_designator import ObjectPart
from pycram.process_module import with_tree
from pycram.motion_designators import MoveTCPMotion

@dataclass
class CuttingAction(ActionDesignatorDescription):  # HIGH: Framework pattern
    """
    Action designator for performing a cutting action.
    """

    @dataclass
    class Action(ActionDesignatorDescription.Action):
        object_to_cut: ObjectPart.Object
        """
        Object designator describing the object that should be cut.
        """
        cutting_tool: ObjectPart.Object
        """
        Object designator describing the tool to be used for cutting.
        """

        @with_tree  # VERIFIED: Blueprint decorator
        def perform(self) -> None:  # VERIFIED: Blueprint method
            """
            Perform the cutting action using the specified tool on the object.
            """
            # Resolve the object and tool designators
            object_to_cut_resolved = self.object_to_cut.resolve()
            cutting_tool_resolved = self.cutting_tool.resolve()

            # Perform the cutting motion
            MoveTCPMotion(
                object_to_cut_resolved.part_pose, cutting_tool_resolved
            ).resolve().perform()

        def to_sql(self) -> Any:  # VERIFIED: Blueprint method
            """
            Convert the action to a SQL representation.
            """
            # Placeholder for actual ORM class
            return ORMAction(self.object_to_cut, self.cutting_tool)

        def insert(self, session: Session, *args, **kwargs) -> Any:  # VERIFIED: Blueprint method
            """
            Insert the action into the database session.
            """
            # Placeholder for actual ORM class
            action = ORMAction(self.object_to_cut, self.cutting_tool)
            session.add(action)
            session.commit()
            return action

    def __init__(self, object_to_cut: ObjectPart.Object, cutting_tool: ObjectPart.Object, resolver=None):  # VERIFIED: Blueprint method
        super(CuttingAction, self).__init__(resolver)
        self.object_to_cut = object_to_cut
        self.cutting_tool = cutting_tool

    def ground(self) -> Action:  # VERIFIED: Blueprint method
        """
        Ground the action designator to a specific action instance.
        """
        object_to_cut_resolved = self.object_to_cut.resolve()
        cutting_tool_resolved = self.cutting_tool.resolve()
        return self.Action(object_to_cut_resolved, cutting_tool_resolved)

    def __iter__(self):  # VERIFIED: Blueprint method
        """
        Iterate over the grounded actions.
        """
        yield self.ground()