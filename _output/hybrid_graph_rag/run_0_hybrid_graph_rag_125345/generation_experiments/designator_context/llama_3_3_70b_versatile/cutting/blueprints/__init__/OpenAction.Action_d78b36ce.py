# Node: OpenAction.Action
# ID: OpenAction.Action_d78b36ce
# Score: 0.7009083555419353
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be opened
        """
        arm: str
        """
        Arm that should be used for opening the container
        """

    {:METHOD:OpenAction.Action.perform_d78b36ce}

    {:METHOD:OpenAction.Action.to_sql_d78b36ce}

    {:METHOD:OpenAction.Action.insert_d78b36ce}