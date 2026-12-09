# Node: SetGripperAction.Action.to_sql
# ID: SetGripperAction.Action.to_sql_d78b36ce
# Score: 0.6804616928100586
# Source: framework

        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.gripper, self.motion)