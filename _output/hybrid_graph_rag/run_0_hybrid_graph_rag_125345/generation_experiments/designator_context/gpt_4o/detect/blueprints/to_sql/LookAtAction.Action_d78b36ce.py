# Node: LookAtAction.Action
# ID: LookAtAction.Action_d78b36ce
# Score: 0.7410254545227393
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Position at which the robot should look, given as 6D pose
        """

    {:METHOD:LookAtAction.Action.perform_d78b36ce}

    {:METHOD:LookAtAction.Action.to_sql_d78b36ce}

    {:METHOD:LookAtAction.Action.insert_d78b36ce}