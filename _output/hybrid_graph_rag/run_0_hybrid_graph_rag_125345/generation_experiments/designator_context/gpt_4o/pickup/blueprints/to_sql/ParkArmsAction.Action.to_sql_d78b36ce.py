# Node: ParkArmsAction.Action.to_sql
# ID: ParkArmsAction.Action.to_sql_d78b36ce
# Score: 0.8014241391443138
# Source: framework

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm.name)