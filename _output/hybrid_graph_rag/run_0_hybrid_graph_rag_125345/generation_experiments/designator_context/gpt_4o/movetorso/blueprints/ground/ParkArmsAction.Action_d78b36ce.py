# Node: ParkArmsAction.Action
# ID: ParkArmsAction.Action_d78b36ce
# Score: 0.7941867918750543
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        """
        Entry from the enum for which arm should be parked
        """

    {:METHOD:ParkArmsAction.Action.perform_d78b36ce}

    {:METHOD:ParkArmsAction.Action.to_sql_d78b36ce}

    {:METHOD:ParkArmsAction.Action.insert_d78b36ce}