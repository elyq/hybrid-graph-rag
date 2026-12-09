# Node: PickUpAction.Action.to_sql
# ID: PickUpAction.Action.to_sql_d78b36ce
# Score: 0.83764820172419
# Source: framework

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, self.grasp)