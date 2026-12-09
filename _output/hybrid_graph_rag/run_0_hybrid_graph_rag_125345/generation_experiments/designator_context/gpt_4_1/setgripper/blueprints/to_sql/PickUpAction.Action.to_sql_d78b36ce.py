# Node: PickUpAction.Action.to_sql
# ID: PickUpAction.Action.to_sql_d78b36ce
# Score: 0.8672523498535156
# Source: framework

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, self.grasp)