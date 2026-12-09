# Node: PickUpAction.to_sql
# ID: PickUpAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, self.grasp)