# Node: MoveTorsoAction.Action.to_sql
# ID: MoveTorsoAction.Action.to_sql_d78b36ce
# Score: 0.836185001548285
# Source: framework

        def to_sql(self):
            return ORMMoveTorsoAction(self.position)