# Node: SetGripperAction.to_sql
# ID: SetGripperAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> Base:
            return ORMSetGripperAction(self.gripper, self.motion)