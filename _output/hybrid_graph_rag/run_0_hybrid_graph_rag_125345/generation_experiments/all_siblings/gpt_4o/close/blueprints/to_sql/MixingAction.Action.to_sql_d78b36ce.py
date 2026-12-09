# Node: MixingAction.to_sql
# ID: MixingAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> ORMMixingAction:
            return ORMMixingAction(self.arm, self.grasp)