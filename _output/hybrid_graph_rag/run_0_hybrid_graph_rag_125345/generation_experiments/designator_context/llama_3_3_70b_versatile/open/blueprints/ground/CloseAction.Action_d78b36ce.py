# Node: CloseAction.Action
# ID: CloseAction.Action_d78b36ce
# Score: 0.8561084401550891
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing
        """

    {:METHOD:CloseAction.Action.perform_d78b36ce}

    {:METHOD:CloseAction.Action.to_sql_d78b36ce}

    {:METHOD:CloseAction.Action.insert_d78b36ce}