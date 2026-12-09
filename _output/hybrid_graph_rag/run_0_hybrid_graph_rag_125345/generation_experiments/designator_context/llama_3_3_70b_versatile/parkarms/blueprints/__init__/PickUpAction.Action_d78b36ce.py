# Node: PickUpAction.Action
# ID: PickUpAction.Action_d78b36ce
# Score: 0.8383803126343126
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """

        arm: str
        """
        The arm that should be used for pick up
        """

        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

    {:METHOD:PickUpAction.Action.perform_d78b36ce}

    {:METHOD:PickUpAction.Action.to_sql_d78b36ce}

    {:METHOD:PickUpAction.Action.insert_d78b36ce}