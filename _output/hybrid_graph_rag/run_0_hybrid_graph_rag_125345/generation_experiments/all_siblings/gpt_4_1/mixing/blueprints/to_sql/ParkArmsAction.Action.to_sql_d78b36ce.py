# Node: ParkArmsAction.to_sql
# ID: ParkArmsAction.Action.to_sql_d78b36ce
# Score: 1.0
# Source: sibling

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm.name)