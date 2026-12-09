# Node: MixingAction.Action
# ID: MixingAction.Action_d78b36ce
# Score: 1.0
# Source: sibling

object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be mixed.
        """
        object_tool_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the mixing tool.
        """
        arm: str
        """
        The arm that should be used for mixing.
        """
        grasp: str
        """
        The grasp that should be used for mixing. For example, 'left' or 'right'.
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """