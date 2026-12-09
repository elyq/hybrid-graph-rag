# Node: SetGripperAction.Action.to_sql
# ID: SetGripperAction.Action.to_sql_d78b36ce
# Score: 0.6584610223770142
# Source: framework

        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.gripper, self.motion)