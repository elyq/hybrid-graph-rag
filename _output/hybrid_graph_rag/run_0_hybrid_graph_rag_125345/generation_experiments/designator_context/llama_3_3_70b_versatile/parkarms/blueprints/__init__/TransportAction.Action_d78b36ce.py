# Node: TransportAction.Action
# ID: TransportAction.Action_d78b36ce
# Score: 0.8689790964126587
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be transported.
        """
        arm: str
        """
        Arm that should be used
        """
        target_location: Pose
        """
        Target Location to which the object should be transported
        """

    {:METHOD:TransportAction.Action.perform_d78b36ce}

    {:METHOD:TransportAction.Action.to_sql_d78b36ce}

    {:METHOD:TransportAction.Action.insert_d78b36ce}