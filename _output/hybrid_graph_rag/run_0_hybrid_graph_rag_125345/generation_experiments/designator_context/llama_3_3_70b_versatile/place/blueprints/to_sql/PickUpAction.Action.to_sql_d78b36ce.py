# Node: PickUpAction.Action.to_sql
# ID: PickUpAction.Action.to_sql_d78b36ce
# Score: 0.8696614452678741
# Source: framework

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, self.grasp)