# Node: CuttingAction.to_sql
# ID: CuttingAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> ORMCuttingAction:
            return ORMCuttingAction(self.arm, self.grasp)