# Node: DetectAction.Action
# ID: DetectAction.Action_d78b36ce
# Score: 0.6909601505527216
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator loosely describing the object, e.g. only type.
        """

    {:METHOD:DetectAction.Action.perform_d78b36ce}

    {:METHOD:DetectAction.Action.to_sql_d78b36ce}

    {:METHOD:DetectAction.Action.insert_d78b36ce}