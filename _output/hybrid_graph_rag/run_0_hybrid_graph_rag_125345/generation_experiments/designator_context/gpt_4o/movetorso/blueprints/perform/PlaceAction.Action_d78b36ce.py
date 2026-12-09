# Node: PlaceAction.Action
# ID: PlaceAction.Action_d78b36ce
# Score: 0.8790407682382233
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be place
        """
        arm: str
        """
        Arm that is currently holding the object
        """
        target_location: Pose
        """
        Pose in the world at which the object should be placed
        """

    {:METHOD:PlaceAction.Action.perform_d78b36ce}

    {:METHOD:PlaceAction.Action.to_sql_d78b36ce}

    {:METHOD:PlaceAction.Action.insert_d78b36ce}