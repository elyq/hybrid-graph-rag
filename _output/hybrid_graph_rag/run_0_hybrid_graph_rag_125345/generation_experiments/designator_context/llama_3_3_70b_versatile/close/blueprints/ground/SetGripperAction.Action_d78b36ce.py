# Node: SetGripperAction.Action
# ID: SetGripperAction.Action_d78b36ce
# Score: 0.7987271521189192
# Source: framework

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be set
        """
        motion: str
        """
        The motion that should be set on the gripper
        """

    {:METHOD:SetGripperAction.Action.perform_d78b36ce}

    {:METHOD:SetGripperAction.Action.to_sql_d78b36ce}

    {:METHOD:SetGripperAction.Action.insert_d78b36ce}