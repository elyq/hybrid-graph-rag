# Node: CuttingAction.Action
# ID: CuttingAction.Action_d78b36ce
# Score: 0.6768791162273586
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut.
        """

        arm: str
        """
        The arm that should be used for cutting.
        """

        grasp: str
        """
        The grasp that should be used for cutting. For example, 'left' or 'right'.
        """

        slice_thickness: float
        """
        The upper bound thickness of the slices.
        """

        tool: str
        """
        The tool to cut with.
        """

        technique: str
        """
        Technique used to cut the object.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False, repr=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

    {:METHOD:CuttingAction.Action.perform_d78b36ce}

    {:METHOD:CuttingAction.Action.to_sql_d78b36ce}

    {:METHOD:CuttingAction.Action.insert_d78b36ce}